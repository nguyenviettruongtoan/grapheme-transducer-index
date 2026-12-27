"""Exploratory stress test for the cost of unequal states with identical output."""
import argparse
import csv
from pathlib import Path
import random

from .benchmark import measure, workload, METHODS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    target.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(5702)
    with target.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["scalars", "run", "method", "build_ms", "median_us", "p95_us"])
        for power in (14, 15, 16, 17, 18, 19):
            size = 2 ** power
            for run in range(5):
                text, ops = workload("indic", size, 911 + run, 32)
                methods = ["index", "no-labels"]
                rng.shuffle(methods)
                for name in methods:
                    times, answers = measure(METHODS[name], text, ops)
                    for i, (count, rank, offset, flips) in enumerate(answers):
                        if flips != [(size - 1, i % 2 == 0)]:
                            raise AssertionError((name, i, flips))
                    writer.writerow([size, run, name, *times])


if __name__ == "__main__":
    main()
