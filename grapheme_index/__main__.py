"""Replay a versioned JSON trace or inspect the coordinates of a UTF-8 file."""
import argparse
import json
from pathlib import Path
import sys

from .index import Index, validate


def replay(spec):
    if not isinstance(spec, dict) or set(spec) != {"text", "edits"}:
        raise ValueError("expected text and edits")
    if not isinstance(spec["edits"], list):
        raise ValueError("edits must be an array")
    history = [Index(spec["text"])]
    events = [record(0, None, history[0], [])]
    for version, command in enumerate(spec["edits"], 1):
        if not isinstance(command, dict) or not {"start", "end", "text"} <= command.keys():
            raise ValueError(f"edit {version} requires start, end and text")
        if command.keys() - {"start", "end", "text", "base", "unit"}:
            raise ValueError(f"unknown field in edit {version}")
        base = command.get("base", version - 1)
        validate(base, version - 1)
        before = history[base]
        unit = command.get("unit", "scalar")
        start = before.convert(command["start"], unit, "scalar")
        end = before.convert(command["end"], unit, "scalar")
        after, flips = before.edit(start, end, command["text"])
        history.append(after)
        events.append(record(version, base, after, flips))
    return events


def record(version, base, index, flips):
    return dict(version=version, base=base, scalars=len(index), bytes=index.size("utf8"),
                utf16=index.size("utf16"), clusters=index.count, flips=flips)


def display(events):
    color = sys.stdout.isatty()

    def accent(s):
        return f"\033[1;36m{s}\033[0m" if color else s

    print(accent("GRAPHEME  /  VERSION TRACE") + "     Unicode 17.0   ·   UAX #29")
    print("─" * 74)
    print(" REV  BASE   SCALARS   UTF-8   UTF-16   CLUSTERS   SUFFIX FLIPS")
    for event in events:
        base = event["base"] if event["base"] is not None else "·"
        flips = event["flips"]
        changes = " ".join(("+" if on else "-") + str(i) for i, on in flips[:4]) or "·"
        if len(flips) > 4:
            changes += f" … ({len(flips)})"
        print(f"{event['version']:>4}{base:>6}{event['scalars']:>10}{event['bytes']:>8}"
              f"{event['utf16']:>9}{event['clusters']:>11}   {accent(changes)}")
    print("─" * 74)
    print("+ start added    - start removed    positions in new scalar coordinates")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    trace = commands.add_parser("replay")
    trace.add_argument("path", type=Path)
    trace.add_argument("--json", action="store_true")
    inspect = commands.add_parser("inspect")
    inspect.add_argument("path", type=Path)
    inspect.add_argument("--from-cluster", type=int, default=0)
    inspect.add_argument("--limit", type=int, default=16)
    args = parser.parse_args()
    try:
        text = args.path.read_bytes().decode("utf8")
        if args.command == "replay":
            events = replay(json.loads(text))
            if args.json:
                print(json.dumps(events, indent=2))
            else:
                display(events)
        else:
            index = Index(text)
            validate(args.from_cluster, index.count)
            if args.limit < 1:
                raise ValueError("limit must be positive")
            print(f"{index.count} clusters | {len(index)} scalars | {index.size('utf8')} bytes")
            print("cluster    scalar    UTF-8    UTF-16    escaped content")
            for k in range(args.from_cluster, min(index.count, args.from_cluster + args.limit)):
                pos = index.select(k)
                value = text[pos:index.select(k + 1)]
                print(f"{k:7} {pos:9} {index.convert(pos):8} "
                      f"{index.convert(pos, target='utf16'):9}    {ascii(value[:24])}"
                      + (" …" if len(value) > 24 else ""))
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
