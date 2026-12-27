"""Compile Unicode data into non-overlapping property runs for offline use."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://raw.githubusercontent.com/unicode-org/unicodetools/main/unicodetools/data/ucd/17.0.0/"
INPUTS = {
    "auxiliary/GraphemeBreakTest.txt": "e2d134d2c52919bace503ebb6a551c1855fe1a1faec18478c78fff254a1793ec",
    "auxiliary/GraphemeBreakProperty.txt": "d6b51d1d2ae5c33b451b7ed994b48f1f4dc62b2272a5831e7fd418514a6bae89",
    "DerivedCoreProperties.txt": "24c7fed1195c482faaefd5c1e7eb821c5ee1fb6de07ecdbaa64b56a99da22c08",
    "emoji/emoji-data.txt": "2cb2bb9455cda83e8481541ecf5b6dfda66a3bb89efa3fa7c5297eccf607b72b",
}


def download(name):
    with urlopen(BASE + name, timeout=45) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != INPUTS[name]:
        raise ValueError(f"Unrecognized Unicode data: {name}")
    return data


def fields(data):
    for line in data.decode().splitlines():
        body = line.partition("#")[0].strip()
        if body:
            span, *values = map(str.strip, body.split(";"))
            endpoints = span.split("..")
            yield int(endpoints[0], 16), int(endpoints[-1], 16), values


def main():
    tests, grapheme, core, emoji = map(download, INPUTS)
    properties = {}
    for data, column in [(grapheme, 0), (core, 1), (emoji, 2)]:
        for start, end, values in fields(data):
            if column == 1 and values[0] != "InCB":
                continue
            if column == 2 and values[0] != "Extended_Pictographic":
                continue
            for cp in range(start, end + 1):
                properties.setdefault(cp, ["Other", "None", False])[column] = (
                    True if column == 2 else values[-1]
                )
    default = ["Other", "None", False]
    runs = []
    for cp in range(0x110000):
        row = properties.get(cp, default)
        if not runs or row != runs[-1][1]:
            runs.append([cp, row])
    (ROOT / "grapheme_index/ucd.json").write_text(json.dumps(runs) + "\n")
    (ROOT / "data/GraphemeBreakTest.txt").write_bytes(tests)
    source = "https://raw.githubusercontent.com/unicode-org/unicodetools/main/unicodetools/data/emoji/17.0/emoji-test.txt"
    with urlopen(source, timeout=45) as response:
        raw = response.read()
    if hashlib.sha256(raw).hexdigest() != "1d8a944f88d7952f7ef7c5167fef3c67995bcae24543949710231b03a201acda":
        raise ValueError("Unrecognized emoji corpus")
    samples = []
    for line in raw.decode().splitlines():
        if "; fully-qualified" in line:
            samples.append("".join(chr(int(s, 16)) for s in line.partition(";")[0].split()))
    if not samples:
        raise ValueError("No samples found")
    (ROOT / "data/emoji.txt").write_text(" ".join(samples) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
