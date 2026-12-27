"""Public immutable snapshots, rank/select and edit invalidations."""
from __future__ import annotations

from dataclasses import dataclass
from . import tree


def validate(position, limit):
    if type(position) is not int or not 0 <= position <= limit:
        raise ValueError(f"position must be an integer in [0, {limit}]")


def width_index(unit):
    try:
        return ("scalar", "utf8", "utf16").index(unit)
    except ValueError:
        raise ValueError("choose scalar, utf8 or utf16") from None


@dataclass(frozen=True, slots=True, init=False)
class Index:
    _root: tree.Node | None
    _options: tree.Options

    def __init__(self, text="", *, capacity=128, synchronize=True, partition=True):
        options = tree.Options(capacity, synchronize, partition)
        object.__setattr__(self, "_options", options)
        object.__setattr__(self, "_root", tree.build(text, options))

    def __str__(self):
        return "".join(tree.fragments(self._root))

    def __len__(self):
        return self.size()

    def size(self, unit="scalar"):
        column = width_index(unit)
        return self._root.sizes[column] if self._root else 0

    @property
    def count(self):
        return self._root.counts[0] if self._root else 0

    def convert(self, pos, source="scalar", target="utf8"):
        """Re-encode an exact scalar boundary. Reject split encodings."""
        validate(pos, self.size(source))
        src, dst = width_index(source), width_index(target)
        node = self._root
        if not node:
            return 0
        result = 0
        while node.left:
            if pos < node.left.sizes[src]:
                node = node.left
            else:
                pos -= node.left.sizes[src]
                result += node.left.sizes[dst]
                node = node.right
        fragment = node.text
        if src:
            encoding = "utf-8" if src == 1 else "utf-16-le"
            fragment = fragment.encode(encoding)[:pos * src].decode(encoding)
        else:
            fragment = fragment[:pos]
        return result + tree.sizes(fragment)[dst]

    def select(self, k):
        """Scalar offset of cluster k. count selects the end sentinel."""
        validate(k, self.count)
        if k == self.count:
            return len(self)
        node = self._root
        state = base = 0
        while node.left:
            n = node.left.counts[state]
            if k < n:
                node = node.left
            else:
                k -= n
                base += node.left.sizes[0]
                state = node.left.exits[state]
                node = node.right
        mask = node.masks[state]
        for _ in range(k):
            mask &= mask - 1
        return base + (mask & -mask).bit_length() - 1

    def rank(self, pos):
        """Number of cluster starts strictly before this scalar position."""
        validate(pos, len(self))
        node = self._root
        state = total = 0
        if not node:
            return 0
        while node.left:
            if pos < node.left.sizes[0]:
                node = node.left
            else:
                pos -= node.left.sizes[0]
                total += node.left.counts[state]
                state = node.left.exits[state]
                node = node.right
        return total + (node.masks[state] & ((1 << pos) - 1)).bit_count()

    def edit(self, start, end, text):
        """Replace [start,end). Return new index and suffix flips in new coordinates."""
        validate(start, len(self))
        validate(end, len(self))
        if end < start:
            raise ValueError("end precedes start")
        options = self._options
        middle = tree.build(text, options)
        head, tail = tree.split(self._root, end, options)
        prefix, _ = tree.split(head, start, options)
        old = head.exits[0] if head else 0
        front = tree.splice(prefix, middle, options)
        new = front.exits[0] if front else 0
        flips = []
        tree.changed(tail, old, new, start + len(text), flips)
        snapshot = object.__new__(Index)
        object.__setattr__(snapshot, "_options", options)
        object.__setattr__(snapshot, "_root", tree.splice(front, tail, options))
        return snapshot, flips
