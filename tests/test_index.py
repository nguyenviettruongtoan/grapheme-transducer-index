import json
from pathlib import Path
import random
import unittest

import regex

from grapheme_index import Index, tree
from grapheme_index.__main__ import replay
from grapheme_index.machine import STATES, leaf_outputs

ROOT = Path(__file__).resolve().parents[1]
ALPHABET = "AĂß\u0302\u0300\u200d\u200c\n\r\u0600क्षअनก👩💻\U0001f1e6\U0001f1e7각나각\0"
PATTERN = regex.compile(r"\X")


def oracle(text):
    return [m.start() for m in PATTERN.finditer(text)]


def official():
    for raw in (ROOT / "data/GraphemeBreakTest.txt").read_text(encoding="utf8").splitlines():
        tokens = raw.partition("#")[0].split()
        if tokens:
            text = "".join(chr(int(cp, 16)) for cp in tokens[1::2])
            expected = [i for i, b in enumerate(tokens[::2]) if b == "÷"]
            yield text, expected


class IndexTests(unittest.TestCase):
    def check(self, index, text):
        self.assertEqual(str(index), text)
        offsets = oracle(text) + [len(text)]
        self.assertEqual(index.count + 1, len(offsets))
        for k, pos in enumerate(offsets):
            self.assertEqual(index.select(k), pos)
            self.assertEqual(index.rank(pos), k)
        for pos in range(len(text) + 1):
            self.assertEqual(index.rank(pos), sum(i < pos for i in offsets))
            for unit, size in zip(("utf8", "utf16"), tree.sizes(text[:pos])[1:]):
                self.assertEqual(index.convert(pos, target=unit), size)
                self.assertEqual(index.convert(size, unit, "scalar"), pos)

    def test_unicode_17_every_scalar_is_a_seam(self):
        cases = list(official())
        self.assertGreater(len(cases), 700)
        for text, expected in cases:
            for capacity in (1, 2, 128):
                index = Index(text, capacity=capacity)
                self.assertEqual([index.select(k) for k in range(index.count + 1)], expected, ascii(text))
            self.assertEqual(oracle(text) + [len(text)], expected)

    def test_composition_all_states(self):
        rng = random.Random(127)
        for _ in range(250):
            text = "".join(rng.choices(ALPHABET, k=rng.randint(1, 110)))
            node = Index(text, capacity=rng.randint(1, 11))._root
            reference = leaf_outputs(text, False)
            self.assertEqual(reference, leaf_outputs(text))
            for state, (exit_state, mask) in enumerate(reference):
                self.assertEqual(node.exits[state], exit_state)
                self.assertEqual(node.counts[state], mask.bit_count())
                for other in STATES:
                    self.assertEqual(node.classes[state] == node.classes[other],
                                     mask == reference[other][1])

    def assert_balanced(self, node, cap):
        if not node:
            return
        if node.text:
            self.assertLessEqual(len(node.text), cap)
            self.assertEqual(node.height, 1)
            return
        a, b = node.left, node.right
        self.assertLessEqual(abs(a.height - b.height), 1)
        self.assertEqual(node.height, 1 + max(a.height, b.height))
        self.assert_balanced(a, cap)
        self.assert_balanced(b, cap)

    def test_random_snapshots(self):
        rng = random.Random(49091)
        for cap in (1, 3, 16, 128):
            text = ""
            index = Index(capacity=cap)
            for iteration in range(700):
                a = rng.randrange(len(text) + 1)
                b = min(len(text), a + rng.randrange(10))
                inserted = "".join(rng.choices(ALPHABET, k=rng.randrange(9)))
                nxt, flips = index.edit(a, b, inserted)
                self.assertEqual(str(index), text)
                new = text[:a] + inserted + text[b:]
                end = a + len(inserted)
                old_starts = {i + end - b for i in oracle(text) if i >= b}
                new_starts = {i for i in oracle(new) if i >= end}
                self.assertEqual(flips, [(i, i in new_starts) for i in sorted(old_starts ^ new_starts)])
                self.assert_balanced(nxt._root, cap)
                if iteration % 25 == 0:
                    self.check(nxt, new)
                text, index = new, nxt

    def test_many_keystrokes(self):
        index = Index(capacity=32)
        for i in range(1500):
            index, _ = index.edit(i, i, "a")
        self.assert_balanced(index._root, 32)
        self.assertLess(index._root.height, 10)
        self.assertEqual(index.count, 1500)

    def test_unbounded_context(self):
        flag = "\U0001f1ef"
        for partition in (True, False):
            original = Index(flag * 4096, partition=partition)
            result, flips = original.edit(0, 0, flag)
            self.assertEqual(len(flips), 4096)
            self.assertEqual(result.select(2048), 4096)
            for a, b, tail in [("👩", "a", "\u200d💻"), ("क", "a", "्क")]:
                text = a + "\u0300" * 9000 + tail
                result, flips = Index(text, partition=partition).edit(0, 1, b)
                self.assertEqual(flips, [(9002, True)])
                self.assertEqual(result.count, 2)

    def test_reject_invalid(self):
        index = Index("💻")
        for value in (-1, 2, True, 1.0):
            with self.assertRaises(ValueError):
                index.select(value)
            with self.assertRaises(ValueError):
                index.rank(value)
        for unit in ("utf8", "utf16", "bogus"):
            with self.assertRaises(ValueError):
                index.convert(1, unit)
        with self.assertRaises(ValueError):
            index.edit(1, 0, "")
        with self.assertRaises(ValueError):
            index.edit(0, 1, "\ud800")
        with self.assertRaises(TypeError):
            index.edit(0, 0, None)
        for cap in (0, -1, 0.5, 4097):
            with self.assertRaises(ValueError):
                Index(capacity=cap)
        self.check(index, "💻")

    def test_trace(self):
        example = json.loads((ROOT / "examples/branches.json").read_text())
        events = replay(example)
        self.assertEqual(events[0]["clusters"], events[2]["clusters"])
        self.assertEqual(events[-1]["flips"], [(1, True)])
        for bad in ([], {}, {"text": "", "edits": [None]}, {"text": "", "edits": [
            {"start": 0, "end": 0, "base": 1, "text": ""}
        ]}):
            with self.assertRaises(ValueError):
                replay(bad)
