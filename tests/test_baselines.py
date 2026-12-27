import random
import unittest

from scripts.baselines import Flat, Lines
from grapheme_index import Index


class LineTests(unittest.TestCase):
    def test_line_edits(self):
        rng = random.Random(777)
        flat = Flat.build("")
        lines = Lines.build("")
        index = Index()
        for _ in range(1000):
            a = rng.randrange(len(flat.text) + 1)
            b = min(len(flat.text), a + rng.randrange(6))
            patch = "".join(rng.choices("a\n\n\r\r\u0300\u0600\u200d", k=rng.randrange(6)))
            flat, expected = flat.edit(a, b, patch)
            lines, actual = lines.edit(a, b, patch)
            index, flips = index.edit(a, b, patch)
            self.assertEqual(expected, actual)
            self.assertEqual(expected, flips)
            self.assertEqual(flat.count, lines.count)
            for k in range(flat.count + 1):
                self.assertEqual(flat.select(k), lines.select(k))
                self.assertEqual(lines.rank(flat.select(k)), k)
