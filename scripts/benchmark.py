"""Run from the project root with python -m scripts.benchmark."""
import argparse
import csv
from pathlib import Path
import random
from statistics import median
from time import perf_counter_ns
import tracemalloc

from grapheme_index import Index
from .baselines import Flat, Lines

ROOT = Path(__file__).resolve().parents[1]
FLAG = "\U0001f1e6"
REPORT = {"notes": 256, "lines": 32768, "single": 32768, "emoji": 32768,
          "indic": 32768, "flags": 384, "single-large": 131072}
METHODS = {"index": Index, "flat": Flat.build, "lines": Lines.build,
           "no-labels": lambda s: Index(s, partition=False),
           "no-sync": lambda s: Index(s, synchronize=False)}


def workload(case, size, seed, steps):
    rng = random.Random(seed)
    unit = "Tiếng Việt e\u0301 là chữ ghép. 漢字 नमस्ते 한글 123 "
    if case == "lines":
        unit += "\r\n"
    if case == "emoji":
        unit = (ROOT / "data/emoji.txt").read_text(encoding="utf8").strip()
    if case == "indic":
        unit = "क" + "\u0300" * (size - 3) + "्क"
    if case == "flags":
        unit = FLAG
    text = (unit * (1 + size // len(unit)))[:size]
    ops = []
    length = len(text)
    for i in range(steps):
        if case == "indic":
            op = (0, 1, "x" if i % 2 == 0 else "क")
        elif case == "flags":
            op = (0, 0, FLAG) if i % 2 == 0 else (0, 1, "")
        else:
            a = rng.randint(0, length)
            op = (a, min(length, a + rng.randrange(4)),
                  rng.choice(["", "b", "👩\u200d💻", "\u0300", "कि", "한", "\u200d", "abc"]))
        length += len(op[2]) - (op[1] - op[0])
        ops.append((*op, rng.randrange(length + 1)))
    return text, ops


def measure(factory, text, ops):
    start = perf_counter_ns()
    current = factory(text)
    build = (perf_counter_ns() - start) / 1e6
    answers = []
    elapsed = []
    for a, b, word, probe in ops:
        start = perf_counter_ns()
        current, flips = current.edit(a, b, word)
        n = current.count
        rank = current.rank(probe)
        offset = current.select(n // 2)
        elapsed.append((perf_counter_ns() - start) / 1e3)
        answers.append((n, rank, offset, flips))
    elapsed.sort()
    return (build, median(elapsed), elapsed[(95 * len(elapsed) - 1) // 100]), answers


def memory(factory, text):
    tracemalloc.start()
    snapshot = factory(text)
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del snapshot
    return round(retained / 1024, 2), round(peak / 1024, 2)


def run(output, pilot):
    cases = {"notes": 512, "lines": 8192, "single": 8192, "indic": 8192} if pilot else REPORT
    seeds = [3, 7, 11] if pilot else [101, 211, 307, 401, 503]
    methods = METHODS
    if pilot:
        methods = {str(n): lambda s, n=n: Index(s, capacity=n) for n in (32, 64, 128, 256)}
        methods = {**methods, "flat": Flat.build, "lines": Lines.build}
    order = random.Random(347)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case", "scalars", "seed", "method", "build_ms", "median_us",
                         "p95_us", "retained_kib", "peak_kib", "flips", "steps"])
        for case, size in cases.items():
            print(case, flush=True)
            text, warm = workload(case, size, 0, 2)
            for factory in methods.values():
                measure(factory, text, warm)
            storage = {name: memory(factory, text) for name, factory in methods.items()}
            for seed in seeds:
                text, ops = workload(case, size, seed, 16 if pilot else 24)
                expected = None
                names = list(methods)
                order.shuffle(names)
                for name in names:
                    times, answers = measure(methods[name], text, ops)
                    if expected is not None and expected != answers:
                        raise AssertionError((case, seed, name))
                    expected = answers
                    writer.writerow([case, size, seed, name, *times, *storage[name],
                                     sum(len(a[-1]) for a in answers), len(ops)])
            handle.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    run(args.output, args.pilot)
