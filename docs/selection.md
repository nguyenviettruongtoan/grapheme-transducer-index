# Selection record • 27 December 2026

Judgment scores out of five, equally weighted. “Gap” estimates the distance to the cited interface on the proposed task. It cannot establish global novelty.

| Candidate | Gap | Use | Difficulty | Downloadable checks | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Static bitmap for fast random access | 1 | 4 | 4 | 5 | 14 |
| Streaming extended grapheme iterator | 1 | 4 | 3 | 5 | 13 |
| Persistent rank/select with exact boundary changes on surviving text | 4 | 5 | 5 | 5 | 19 |

[zwj](https://github.com/mightsleep/zwj) documents static pieces with Rank9.
[GraphemeMachine](https://github.com/apparentlymart/rust-grapheme-machine)
already exposes a streaming stepper. [an-rope](https://github.com/an-cabal/an-rope/blob/master/src/metric.rs)
defines a scalar grapheme metric, and [xi #520](https://github.com/xi-editor/xi-editor/pull/520)
gives a concrete failure mode for adding independent leaf counts.
[Rope science](https://github.com/xi-editor/xi-editor/blob/master/docs/docs/rope_science_03.md)
already proposes a summary for regional indicators. [GraphemeCursor](https://github.com/unicode-rs/unicode-segmentation/blob/master/src/grapheme.rs)
asks for additional context. The target here is to return **all changed start positions on the
unchanged suffix** as well as a new queryable snapshot, even if entry states differ and
never converge. This is an application of finite-state composition. The extra per-node
equivalence partition distinguishes equal emitted bit strings from equal exit states or counts.

Use [Unicode 17 test data](https://github.com/unicode-org/unicodetools/tree/main/unicodetools/data/ucd/17.0.0)
and controlled traces. Compare against full resegmentation and LF-local repair. Hypothesis:
the additional index work pays for itself on repeated edits to long single paragraphs
with few surviving changes. Expect losses on small documents, short lines and dense changes.
