"""UAX #29 revision 47. Each transition emits the bit *before* its scalar."""
from bisect import bisect_right
from functools import lru_cache
import json
from pathlib import Path
from typing import NamedTuple


class State(NamedTuple):
    previous: str = "sot"
    ri_odd: bool = False
    pictograph: int = 0  # 1 for EP Extend*, 2 after its ZWJ
    conjunct: int = 0  # 1 for active consonant, 2 once a linker occurs


CONTROL = {"CR", "LF", "Control"}


def starts(state, current, indic, ep):
    prev = state.previous
    if prev == "sot":
        return True
    if prev == "CR" and current == "LF":
        return False
    if prev in CONTROL or current in CONTROL:
        return True
    if prev == "L" and current in {"L", "V", "LV", "LVT"}:
        return False
    if prev in {"LV", "V"} and current in {"V", "T"}:
        return False
    if prev in {"LVT", "T"} and current == "T":
        return False
    if current in {"Extend", "ZWJ", "SpacingMark"} or prev == "Prepend":
        return False
    if state.conjunct == 2 and indic == "Consonant":  # GB9c
        return False
    if state.pictograph == 2 and ep:  # GB11
        return False
    return not (state.ri_odd and current == "Regional_Indicator")


def step(state, symbol):
    current, indic, ep = symbol
    odd = current == "Regional_Indicator" and not state.ri_odd
    picture = 0
    if ep or (state.pictograph == 1 and current == "Extend"):
        picture = 1
    elif state.pictograph == 1 and current == "ZWJ":
        picture = 2

    conjunct = 0
    if indic == "Consonant":
        conjunct = 1
    elif indic == "Extend":
        conjunct = state.conjunct
    elif indic == "Linker" and state.conjunct:
        conjunct = 2
    return State(current, odd, picture, conjunct), starts(state, *symbol)


def compile_machine():
    runs = json.loads(Path(__file__).with_name("ucd.json").read_text())
    alphabet = list(dict.fromkeys(tuple(row) for _, row in runs))
    states = [State()]
    table = []
    for state in states:  # work list, closed under all observed property combinations
        transitions = []
        for symbol in alphabet:
            successor, bit = step(state, symbol)
            if successor not in states:
                states.append(successor)
            transitions.append((states.index(successor), bit))
        table.append(tuple(transitions))
    limits = [start for start, _ in runs]
    classes = [alphabet.index(tuple(row)) for _, row in runs]
    return tuple(table), limits, classes


TABLE, LIMITS, CLASSES = compile_machine()
STATES = range(len(TABLE))


@lru_cache(maxsize=4096)
def classify(char):
    return CLASSES[bisect_right(LIMITS, ord(char)) - 1]


def leaf_outputs(text, synchronize=True):
    """Return (exit state, boundary bitmap) for each possible entry."""
    symbols = tuple(map(classify, text))
    reference = []
    outputs = []
    for entry in STATES:
        state = entry
        mask = 0
        for i, symbol in enumerate(symbols):
            state, start = TABLE[state][symbol]
            if start:
                mask |= 1 << i
            if entry == 0:
                reference.append(state)
            elif synchronize and state == reference[i]:
                # Deterministic machines emit identical tails after coalescing.
                state, base = outputs[0]
                mask |= base & (-2 << i)
                break
        outputs.append((state, mask))
    return outputs
