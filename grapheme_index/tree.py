"""Persistent AVL sequence. Summary keys are local to each node."""
from __future__ import annotations

from dataclasses import dataclass
from .machine import leaf_outputs


@dataclass(frozen=True, slots=True)
class Options:
    capacity: int = 128
    synchronize: bool = True
    partition: bool = True

    def __post_init__(self):
        if type(self.capacity) is not int or not 1 <= self.capacity <= 4096:
            raise ValueError("capacity must be an integer in [1, 4096]")


@dataclass(frozen=True, slots=True)
class Node:
    height: int
    sizes: tuple[int, int, int]  # scalar, UTF-8, UTF-16
    exits: tuple[int, ...]
    counts: tuple[int, ...]
    classes: tuple[int, ...]
    text: str = ""
    masks: tuple[int, ...] = ()
    left: Node | None = None
    right: Node | None = None


def sizes(text):
    return len(text), len(text.encode()), len(text.encode("utf-16-le")) // 2


def partition(keys):
    labels = {}
    return tuple(labels.setdefault(key, len(labels)) for key in keys)


def leaf(text, options):
    if not text:
        return None
    widths = sizes(text)
    exits, masks = zip(*leaf_outputs(text, options.synchronize))
    counts = tuple(mask.bit_count() for mask in masks)
    labels = partition(masks) if options.partition else ()
    return Node(1, widths, exits, counts, labels, text, masks)


def branch(left, right):
    if left is None:
        return right
    if right is None:
        return left
    lengths = tuple(a + b for a, b in zip(left.sizes, right.sizes))
    exits = tuple(right.exits[mid] for mid in left.exits)
    counts = tuple(left.counts[q] + right.counts[mid] for q, mid in enumerate(left.exits))
    labels = ()
    if left.classes:
        labels = partition((left.classes[q], right.classes[mid]) for q, mid in enumerate(left.exits))
    return Node(1 + max(left.height, right.height), lengths, exits, counts, labels,
                left=left, right=right)


def balance(left, right):
    """Children already balanced, height gap at most two."""
    if left.height > right.height + 1:
        a, b = left.left, left.right
        if a.height >= b.height:
            return branch(a, branch(b, right))
        return branch(branch(a, b.left), branch(b.right, right))
    if right.height > left.height + 1:
        b, c = right.left, right.right
        if c.height >= b.height:
            return branch(branch(left, b), c)
        return branch(branch(left, b.left), branch(b.right, c))
    return branch(left, right)


def join(left, right):
    if not left or not right:
        return left or right
    if left.height > right.height + 1:
        return balance(left.left, join(left.right, right))
    if right.height > left.height + 1:
        return balance(join(left, right.left), right.right)
    return branch(left, right)


def build(text, options):
    if not isinstance(text, str):
        raise TypeError("expected a Unicode string")
    step = options.capacity
    leaves = [leaf(text[i:i + step], options) for i in range(0, len(text), step)]

    def pack(start, end):
        if end - start == 1:
            return leaves[start]
        mid = (start + end) // 2
        return branch(pack(start, mid), pack(mid, end))

    return pack(0, len(leaves)) if leaves else None


def split(node, pos, options):
    if not pos:
        return None, node
    if pos == node.sizes[0]:
        return node, None
    if node.text:
        return leaf(node.text[:pos], options), leaf(node.text[pos:], options)
    width = node.left.sizes[0]
    if pos < width:
        before, after = split(node.left, pos, options)
        return before, join(after, node.right)
    before, after = split(node.right, pos - width, options)
    return join(node.left, before), after


def splice(left, right, options):
    """Merge small seam fragments so typing does not leave one leaf per key."""
    if not left or not right:
        return left or right
    last, first = left, right
    while last.right:
        last = last.right
    while first.left:
        first = first.left
    if len(last.text) + len(first.text) > options.capacity:
        return join(left, right)
    prefix, _ = split(left, left.sizes[0] - len(last.text), options)
    _, suffix = split(right, len(first.text), options)
    return join(join(prefix, leaf(last.text + first.text, options)), suffix)


def changed(node, old, new, base, out):
    if not node or old == new:
        return
    if node.classes and node.classes[old] == node.classes[new]:
        return
    if node.text:
        bits = node.masks[old] ^ node.masks[new]
        while bits:
            bit = bits & -bits
            out.append((base + bit.bit_length() - 1, bool(node.masks[new] & bit)))
            bits ^= bit
        return
    changed(node.left, old, new, base, out)
    changed(node.right, node.left.exits[old], node.left.exits[new],
            base + node.left.sizes[0], out)


def fragments(node):
    if node:
        if node.text:
            yield node.text
        else:
            yield from fragments(node.left)
            yield from fragments(node.right)
