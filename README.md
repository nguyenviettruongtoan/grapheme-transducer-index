# Grapheme Transducer Index

**Which cursor stops changed outside the edit?** Insert one regional indicator before six others. Every surviving start bit flips. Replace a consonant before a long chain of combining marks and an Indic linker, and a single change can occur thousands of scalars away.

This Python library maintains Unicode 17 extended grapheme clusters across immutable snapshots, converts offsets between scalar, UTF-8 and UTF-16 units, and reports the exact boundary changes in the surviving suffix. The CLI replays branching edit histories.

![Terminal showing the six alternating changes and a branch from revision zero](docs/demo.png)

## Run

Tested on Linux with CPython 3.10.12. Use Python 3.10 or newer. From this checkout, the library and CLI work with the standard library and bundled Unicode data.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
grapheme-index replay examples/branches.json
grapheme-index replay examples/branches.json --json
grapheme-index inspect examples/sample.txt --limit 5
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The inspect command preserves CRLF. The first few lines from the example are

```text
19 clusters | 22 scalars | 35 bytes
cluster    scalar    UTF-8    UTF-16    escaped content
      0         0        0         0    'C'
      1         1        1         1    'h'
      2         2        2         2    'a\u0300'
```

## Integrate

```python
from grapheme_index import Index

before = Index("a\u0300b")
after, changes = before.edit(0, 1, "")
assert changes == [(0, True)]
assert str(before) == "a\u0300b"
assert before.select(1) == 2
assert before.rank(1) == 1
assert before.convert(2, "scalar", "utf8") == 3
assert after.count == 2
```

- Offsets are zero-based. `edit(start, end, text)` replaces a half-open scalar range. The result is a new index plus sorted `(new_scalar_offset, now_starts_cluster)` pairs for **surviving suffix scalars**. The edit itself describes inserted and removed scalars. The end sentinel is excluded.
- `rank(p)` counts starts strictly before p. `select(k)` returns a scalar offset, with `count` selecting the end. `len(index)` counts scalars. `convert` and `size` accept `scalar`, `utf8` and `utf16`. A position inside an encoded scalar raises a ValueError subclass.
- Trace JSON has `text` and an `edits` array. Each edit provides `start`, `end`, replacement `text`, optional `unit` and optional `base` (earlier version number, default previous). Version 0 is the original. Terminal output previews four changes, JSON provides the full list.

## Design

```text
Unicode properties ──► reachable 24-state machine ──► leaf masks by entry state
                                                           │
                               persistent AVL ◄── exits + counts + output classes
                                  │       │
                       rank / select     split edit ──► compare shared suffix
```

An internal node composes left and right transitions. Each entry state receives a local equivalence label for its exact emitted start-bit string. A parent interns the pair of child labels using the left exit as right entry. Fixed child lengths make pair equality equivalent to whole-output equality. This permits skipping even when two states disagree for an entire subtree. For the next subtree both exits still matter.

With bounded leaves and fixed Unicode tables, rank and select take O(log(L+1)) tree work for L leaves. Editing includes rebuilding boundary fragments, scanning inserted text and reporting k changes. Comparison visits at most O(1 + k log(L+1)) nodes, bounded by tree size. The report discusses memory management and worst cases.

[Xi's counterexample](https://github.com/xi-editor/xi-editor/pull/520) and [RI parity sketch](https://github.com/xi-editor/xi-editor/blob/master/docs/docs/rope_science_03.md) motivate the design. [GraphemeCursor](https://github.com/unicode-rs/unicode-segmentation/blob/master/src/grapheme.rs) supports context requests, [GraphemeMachine](https://github.com/apparentlymart/rust-grapheme-machine) streams forward, [an-rope](https://github.com/an-cabal/an-rope/blob/master/src/metric.rs) exposes a scalar grapheme metric, and [zwj](https://github.com/mightsleep/zwj) provides bitmap queries. Our experiment combines persistent queries with exact suffix invalidation and measures the extra cost of output classes. [Candidate scores](docs/selection.md)

## Measurements

Hypothesis: for repeated edits in long single paragraphs, the tree saves enough resegmentation work to beat both full and LF-local regex repair. Short lines favor local repair. All methods return the same requested results in these runs.

![Median edit time, variation across runs and separate scaling experiment](docs/latency.png)

| Fixture | Initial scalars | Tree µs | Full regex µs | LF repair µs | No labels µs | No sync µs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Short note | 256 | 201 | 70 | 76 | 168 | 745 |
| Short lines | 32,768 | 518 | 8,659 | 134 | 339 | 1,204 |
| One paragraph | 32,768 | 499 | 8,514 | 8,368 | 349 | 1,219 |
| Emoji | 32,768 | 507 | 4,951 | 4,956 | 327 | 1,047 |
| Indic chain | 32,768 | 350 | 640 | 704 | 325 | 551 |
| Regional indicators | 384 | 105 | 411 | 425 | 96 | 101 |
| One paragraph | 131,072 | 593 | 32,997 | 32,030 | 365 | 1,141 |

Each entry is a rounded median of five run medians for edit + materialized suffix delta + count + rank + select. Each run uses 24 edits. Python regex supplies both baseline segmenters, with Python set differences. LF repair shares untouched lines and rebuilds prefix arrays. These are local implementations. No timing in this table measures the Rust projects above.

**The label optimization loses on every main row.** In a separate exploratory sweep with a single distant flip, labels reduced median time from 1,774 to 469 µs at 524,288 scalars. Disable with `Index(text, partition=False)` to trade away output-sensitive pruning. Disabling leaf state synchronization usually raises costs. The index also has an up-front build cost. At 32,768 scalars in one paragraph it took 11.23 ms versus 6.59 ms for a flat index.

[Word study](docs/study.docx) · [Pilot](docs/pilot.csv) · [Main runs](docs/results.csv) · [Exploratory sweep](docs/crossover.csv)

### Reproduce

```sh
python -m scripts.benchmark results/pilot.csv --pilot
python -m scripts.benchmark results/results.csv
python -m scripts.crossover results/crossover.csv
python -m scripts.report
```

The last command regenerates the chart and Word study from the **published** CSVs in `docs/`. New timing files stay in `results/`. Pilot seeds 3, 7, 11 and sizes 512 or 8,192 informed leaf capacity 128. Main seeds 101, 211, 307, 401, 503 use different sizes. The same generators and some repeated text appear in both. The stress runs repeat edits while varying probes. Main tests include all 766 official cases at three leaf sizes, randomized edit differentials, equivalence classes across all entry states, AVL invariants and encoding errors.

### Limits

Unicode 17 default rules only. Text shaping, locale tailoring and display width require additional work. The CLI retains every version in memory. Synthetic repeated text and emoji sequences cannot estimate the distribution of human edits. Machine, Python build, caches and input shape affect timing. Warm-build allocation measurements exclude pre-existing inputs and untracked native allocations.

## Sources and licensing

Original implementation under [MIT](LICENSE). Unicode data and the derived table and emoji fixture are covered by the [Unicode License v3](data/LICENSE). [UAX #29 revision 47](https://www.unicode.org/reports/tr29/tr29-47.html) · [ICU character rules](https://github.com/unicode-org/icu/blob/release-78.1/icu4c/source/data/brkitr/rules/char.txt) · [Unicode 17 UCD](https://github.com/unicode-org/unicodetools/tree/main/unicodetools/data/ucd/17.0.0) · [Emoji Test 17](https://github.com/unicode-org/unicodetools/tree/main/unicodetools/data/emoji/17.0)

Optional data refresh with network access: `python scripts/build_tables.py` validates SHA-256 digests of the five upstream inputs before using them. The script combines grapheme, Indic conjunct and extended pictographic properties. Tests and benchmarks use [regex](https://pypi.org/project/regex/2025.11.3/). The report uses [Matplotlib](https://matplotlib.org/) and [python-docx](https://python-docx.readthedocs.io/).
