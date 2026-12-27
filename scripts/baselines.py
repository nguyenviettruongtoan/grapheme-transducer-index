"""Independent segmentation via regex, with full or LF-bounded repair."""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from itertools import accumulate

import regex

CLUSTER = regex.compile(r"\X")


def starts(text):
    return tuple(m.start() for m in CLUSTER.finditer(text))


def delta(before, after, old_end, new_end):
    old = {i - old_end for i in before if i >= old_end}
    new = {i - new_end for i in after if i >= new_end}
    return [(i + new_end, i in new) for i in sorted(old ^ new)]


@dataclass(frozen=True)
class Flat:
    text: str
    cuts: tuple

    @classmethod
    def build(cls, text):
        return cls(text, starts(text))

    @property
    def count(self):
        return len(self.cuts)

    def rank(self, pos):
        return bisect_left(self.cuts, pos)

    def select(self, k):
        return len(self.text) if k == self.count else self.cuts[k]

    def edit(self, a, b, text):
        nxt = Flat.build(self.text[:a] + text + self.text[b:])
        return nxt, delta(self.cuts, nxt.cuts, b, a + len(text))


def scan_lines(text):
    """Keep LF with its left context (CR LF is one cluster)."""
    lines = text.split("\n")
    for part in lines[:-1]:
        yield Flat.build(part + "\n")
    if lines[-1]:
        yield Flat.build(lines[-1])


class Lines:
    def __init__(self, lines):
        self.lines = lines
        self.positions = list(accumulate((len(line.text) for line in lines), initial=0))
        self.counts = list(accumulate((line.count for line in lines), initial=0))
        self.count = self.counts[-1]

    @classmethod
    def build(cls, text):
        return cls(tuple(scan_lines(text)))

    def rank(self, pos):
        if pos == self.positions[-1]:
            return self.count
        i = bisect_right(self.positions, pos) - 1
        return self.counts[i] + self.lines[i].rank(pos - self.positions[i])

    def select(self, k):
        if k == self.count:
            return self.positions[-1]
        i = bisect_right(self.counts, k) - 1
        return self.positions[i] + self.lines[i].select(k - self.counts[i])

    def edit(self, a, b, text):
        # EOF of an unterminated line is still inside its segmentation context.
        limit = len(self.lines)
        if self.lines and not self.lines[-1].text.endswith("\n"):
            limit -= 1
        i = min(limit, bisect_right(self.positions, a) - 1)
        j = min(limit, bisect_right(self.positions, b) - 1)
        left = self.lines[i].text[:a - self.positions[i]] if i < len(self.lines) else ""
        right = self.lines[j].text[b - self.positions[j]:] if j < len(self.lines) else ""
        patch = tuple(scan_lines(left + text + right))
        nxt = Lines(self.lines[:i] + patch + self.lines[j + 1:])
        if not right:
            return nxt, []
        # Only the surviving part of line j can change. Store local offsets.
        old_end = b - self.positions[j]
        new_end = len(patch[-1].text) - len(right)
        changes = delta(self.lines[j].cuts, patch[-1].cuts, old_end, new_end)
        shift = a + len(text) - new_end
        return nxt, [(k + shift, bit) for k, bit in changes]
