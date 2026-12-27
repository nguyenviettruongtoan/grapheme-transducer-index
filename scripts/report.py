"""Recreate the figures and Word study using the published measurement files."""
import csv
from pathlib import Path
from statistics import median

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DOCS = Path(__file__).resolve().parents[1] / "docs"
INK = "12304B"
TEAL = "006960"


def read(name):
    with (DOCS / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


main = read("results.csv")
pilot = read("pilot.csv")
stress = read("crossover.csv")
cases = list(dict.fromkeys(row["case"] for row in main))
sizes = list(dict.fromkeys(row["scalars"] for row in stress))


def values(case, method, metric="median_us", rows=main):
    key = "scalars" if rows is stress else "case"
    return [float(row[metric]) for row in rows if row[key] == case and row["method"] == method]


def mid(*args, **kwargs):
    return median(values(*args, **kwargs))


def figure():
    fig, (a, b) = plt.subplots(1, 2, figsize=(11.8, 4.8), gridspec_kw={"width_ratios": [1.28, 1]})
    colors = ["#00796B", "#C15212", "#455CAC"]
    for method, name, color, marker in zip(("index", "flat", "lines"),
                                          ("Tree", "Full regex", "LF repair"), colors, "os^"):
        for j, case in enumerate(cases):
            samples = values(case, method)
            a.plot([min(samples), max(samples)], [j, j], color=color, lw=1.5)
            a.scatter(median(samples), j, marker=marker, s=55, color=color, edgecolors="white",
                      linewidth=0.65, zorder=3, label=name if j == 0 else None)
    a.set_yticks(range(len(cases)), cases)
    a.invert_yaxis()
    a.set_xscale("log")
    a.set_xlabel("Edit + delta + queries (µs, log scale)")
    a.set_title("Held-out traces", loc="left", fontweight="bold")
    a.legend(loc="upper center", bbox_to_anchor=(.5, -.18), ncol=3, frameon=False, fontsize=9)
    for method, name, color in zip(("index", "no-labels"), ("With labels", "Without labels"), colors):
        b.plot(range(len(sizes)), [mid(n, method, rows=stress) for n in sizes],
               "o-", color=color, lw=2.3, label=name)
    b.set_xticks(range(len(sizes)), [int(n) // 1024 for n in sizes])
    b.set_title("One distant Indic change", loc="left", fontweight="bold")
    b.set_xlabel("Input length (1,024 scalars per unit)")
    b.set_ylabel("Median time (µs)")
    b.set_ylim(bottom=0)
    b.legend(frameon=False, loc="upper left")
    for ax in (a, b):
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.grid(alpha=.22)
        ax.set_axisbelow(True)
    fig.tight_layout(pad=1.4)
    fig.savefig(DOCS / "latency.png", dpi=160)
    plt.close(fig)


doc = Document()
doc.core_properties.author = "Grapheme Transducer Index"
doc.core_properties.title = "What an edit changes beyond the cursor"
section = doc.sections[0]
section.page_width, section.page_height = Inches(8.27), Inches(11.69)
section.left_margin = section.right_margin = Inches(.82)
section.top_margin = section.bottom_margin = Inches(.87)
normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(11)
normal.font.color.rgb = RGBColor.from_string(INK)
normal.paragraph_format.space_after = Pt(8)
normal.paragraph_format.line_spacing = 1.15
for style, size in (("Heading 1", 22), ("Heading 2", 14)):
    doc.styles[style].font.size = Pt(size)
    doc.styles[style].font.color.rgb = RGBColor.from_string(TEAL)
section.header.paragraphs[0].text = "TEXT SYSTEMS     /     GRAPHEME TRANSDUCER INDEX                                      UAX #29"
footer = section.footer.paragraphs[0]
footer.add_run("Unicode 17.0     •     Reproducibility study                                        Page   ")
field = OxmlElement("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
footer._p.append(field)
p = doc.add_paragraph


def page(title):
    doc.add_page_break()
    doc.add_heading(title, level=1)


def heading(title):
    doc.add_heading(title, level=2)


def grid(columns, rows):
    table = doc.add_table(rows=0, cols=len(columns))
    table.style = "Light Shading Accent 1"
    for i, row in enumerate([columns] + rows):
        for cell, item in zip(table.add_row().cells, row):
            para = cell.paragraphs[0]
            para.paragraph_format.space_after = Pt(3)
            para.paragraph_format.space_before = Pt(3)
            run = para.add_run(str(item))
            run.font.size = Pt(9)
            run.bold = i == 0
    p("")


def results(metric, methods):
    return [[case] + [f"{mid(case, m, metric):,.2f}" for m in methods] for case in cases]


def report():
    doc.add_heading("What an edit changes beyond the cursor", level=1)
    p("A persistent index for Unicode grapheme boundaries • December 2026")
    heading("Decision problem")
    p("An editor stores cursor stops, deletion units and annotations on a document. Inserting one scalar can change a stop far beyond the inserted text. Can a snapshot identify every changed start in surviving text and answer ordinal queries without walking that entire suffix?")
    p("We apply the Unicode 17 default extended grapheme rules to scalar strings and compare an augmented AVL tree with two regex-based indexes. All three return the same kind of edit result. The study measures Python implementations and excludes rendering and text shaping.")
    doc.add_picture(str(DOCS / "latency.png"), width=Inches(6.55))
    p("Left, points show medians across five runs. Bars show the minimum and maximum of run medians. Right, a separate exploratory sweep isolates an edit with one changed boundary at the far end of the document.")
    heading("Findings")
    p(f"At 32,768 scalars in one paragraph, median time was {mid('single','index'):.0f} µs for the tree and {mid('single','lines'):.0f} µs for LF-local repair. On short lines at the same length, LF repair took {mid('lines','lines'):.0f} µs and the tree took {mid('lines','index'):.0f} µs. The decision depends on line structure and reuse.")
    page("01    Problem and prior work")
    p("Use half-open scalar offsets [a,b). After inserting a replacement of length m, the surviving character at old position j ≥ b is at j + a + m − b. Emit a pair only when its start bit differs. The Boolean refers to the new document. Inserted and deleted characters belong to the edit itself. The end sentinel is excluded.")
    heading("Why fixed windows fail")
    p("A run of regional indicators is grouped in pairs. Inserting one at the left flips every old start bit. In an Indic conjunct, a consonant can be followed by many extending marks and a linker. Removing that consonant can affect only the last start. A bounded neighborhood misses at least one of these cases for a sufficiently long input.")
    heading("Scope relative to existing implementations")
    p("Xi describes the regional-indicator parity summary and discusses the limitations of adding leaf counts [2]. GraphemeCursor [3] supports context requests when a cursor runs out of a chunk. GraphemeMachine [4] emphasizes one-way streaming. an-rope [5] presents scalar grapheme metrics. zwj [6] describes static bitmaps and rank/select. These interfaces motivate the edit contract here. No cross-language speed comparison is made.")
    heading("Two hypotheses")
    p("H1. Maintaining summaries should reduce repeated edit latency against both full and LF-local resegmentation for long single paragraphs. Short lines should reduce the advantage. H2. Exact equivalence labels should let the comparison skip a long unchanged output even when the two automaton states remain different. Label construction has a cost on ordinary edits.")
    p("This is an engineering study of a particular output contract. It makes no priority claim about finite-state composition, ropes or equivalence classes.")
    page("02    Construction and correctness")
    heading("Finite context")
    p("A state holds the previous break class, parity of trailing regional indicators, progress through Extended_Pictographic Extend* ZWJ, and the Indic consonant/linker context. The machine enumerates all reachable states over observed Unicode property combinations. There are 24 including start-of-text. Controls precede attachment rules, so CR LF stays together and other controls force boundaries.")
    heading("Weighted transitions")
    p("For text X and entry q store exit Eₓ(q), number Cₓ(q) of starts, and a local class for its emitted bit string. For XY let r = Eₓ(q). The exit is Eᵧ(r) and the count is Cₓ(q) + Cᵧ(r). A left fold therefore agrees with every parenthesization by determinism. Tree rotations preserve both values.")
    p("A leaf interns exact bit masks. A parent interns pairs of its left and right class IDs, with the right ID looked up under r. Those component lengths are fixed for that node. By induction, equal IDs within a node are equivalent to equal output strings. A Python dictionary resolves key collisions by equality. Comparing IDs across nodes would be invalid.")
    heading("Skipping without losing changes")
    p("Split at b. Apply the old and replacement prefixes to the start state. Traverse the shared suffix under their two exits. If labels agree, all emitted bits agree, but the exits may still differ. Always compute the two entries of the right child separately. At a differing leaf, enumerate XOR bits in ascending order. Prefix starts cannot change because the machine emits using only past and current input.")
    heading("Cost model")
    p("For fixed state count and bounded leaf size, tree work for split and join is logarithmic in leaf count L. A replacement also costs time proportional to its length. Comparison visits O(1 + k log(L+1)) nodes for k changes, capped by the number of nodes. Materializing k pairs costs Ω(k). Python object reclamation may also traverse detached nodes. A retained snapshot keeps referenced subtrees alive.")
    page("03    Protocol and checks")
    heading("Pilot selection")
    p("Three pilot seeds (3, 7, 11) used 16 edits on 512 or 8,192 scalars. We chose 128 scalars per leaf for a latency/storage compromise. Cells show medians in microseconds. Candidate selection was a judgment call before the main run.")
    grid(["Pilot", "32", "64", "128", "256"], [[case] + [round(mid(case, m, rows=pilot)) for m in ("32", "64", "128", "256")] for case in ("notes", "lines", "single", "indic")])
    heading("Reported runs")
    p("Seeds 101, 211, 307, 401, 503 define five runs of 24 operations on each fixture. Mixed-script bases repeat a fixed string, with CRLF separators only in the lines case. Emoji repeats fully-qualified Unicode 17 sequences in file order. Random edits replace zero to three scalars with a short fragment. Stress traces alternate a single leading change. Their seeds vary the probe positions, while the edits repeat.")
    p("Warm up twice, shuffle method order per run, time edit, full delta materialization, count, random rank and middle select together with perf_counter_ns. Keep only the current version in timed loops. Compare every answer after timing. Build time excludes module load. tracemalloc measures Python allocations in a separate warm build per case and method. It excludes pre-existing input strings and native allocations. Memory readings repeat across seed rows.")
    heading("Validation")
    p("766 official vectors run with capacities 1, 2 and 128. Differential tests check 2,800 random edits against regex and 1,000 line-sensitive edits across all three methods. Separate tests verify all entry-state pairs on random subtrees, both pruning settings, persistent snapshots, encoded offsets, malformed traces, tree height and long contexts.")
    p("Same machine for all methods, Linux x86-64 VM, two visible Xeon CPUs, CPython 3.10.12, regex 2025.11.3. The runs share caches and OS noise. Summary dispersion describes these traces only.")
    page("04    Measured trade-offs")
    heading("Latency per operation in µs")
    grid(["Input", "Tree", "Full", "LF repair", "No labels", "No sync"], results("median_us", ["index", "flat", "lines", "no-labels", "no-sync"]))
    p("Notes start with 256 scalars, flags with 384 and single-large with 131,072. Other inputs start with 32,768. The table takes the median of five per-run medians. LF repair stores line-relative starts, resegments touched lines and rebuilds prefix arrays. Full uses one flat tuple. Both use the same native regex matcher plus Python set differences. These timings include representation costs.")
    heading("Construction, memory and tail latency")
    grid(["Input", "Tree ms", "Full ms", "Tree KiB", "Full KiB", "Tree p95 µs"],
         [[case] + [f"{mid(case,m,k):,.1f}" for m,k in (("index","build_ms"),("flat","build_ms"),("index","retained_kib"),("flat","retained_kib"),("index","p95_us"))] for case in cases])
    p("The p95 column uses the median of nearest-rank per-run p95s. Each run has only 24 edits. Build and retained bytes can dominate for short sessions. In the Indic case the flat index has only a few starts and retains very little additional memory. Repeated input strings and native buffers are outside the allocation measure.")
    p("For flags, each transaction reports 384 changes. This stress case has a different size and shape, so its row should only be compared across methods. Python regex performance on RI runs also affects this comparison.")
    page("05    Ablations and external validity")
    heading("Label cost versus output sparsity")
    p("No labels disables equivalence pruning and label construction, retaining the equal-state shortcut. No sync computes all entry-state leaf paths from scratch. The main workloads show a cost for constructing labels even on the 32,768-scalar Indic chain. Leaf synchronization helps most on mixed text. Dense flags often keep alternative contexts alive.")
    p("After the main run we investigated the scale at which labels pay off. This exploratory sweep repeats 32 toggles per run between a leading Indic consonant and ASCII before a long combining sequence ending in a linker and consonant. Each edit must toggle the final start. Values are medians across five runs in µs.")
    grid(["Scalars", "Labels", "No labels"], [[n] + [round(mid(n, m, rows=stress)) for m in ("index","no-labels")] for n in sizes])
    p("The crossover depends on machine, allocator, input and capacity. This stress test was added after observing main results. It provides a mechanism check and cannot estimate the prevalence of such sequences in editing sessions.")
    heading("Limits and reproduction")
    p("These are generated edits on repeated fixtures. Pilot and report share generators and some content. There is no language-generalization or user-typing claim. Default Unicode rules exclude custom tailoring. Bidirectional layout, glyph shaping, line wrap and annotation migration need separate logic. The CLI retains all trace versions.")
    p("See the repository README for installation, benchmark entry points and raw CSV paths. Rebuild the figures from the published CSV files with python -m scripts.report. Independent runs may change the timing order.")
    page("06    Sources and artifacts")
    for label, url in [
        ("[1] UAX #29 revision 47, extended grapheme clusters", "https://www.unicode.org/reports/tr29/tr29-47.html"),
        ("[2] xi-editor, grapheme metrics and chunk boundaries", "https://github.com/xi-editor/xi-editor/pull/520"),
        ("[3] unicode-segmentation, GraphemeCursor", "https://github.com/unicode-rs/unicode-segmentation/blob/master/src/grapheme.rs"),
        ("[4] Streaming state machine", "https://github.com/apparentlymart/rust-grapheme-machine"),
        ("[5] an-rope metrics", "https://github.com/an-cabal/an-rope/blob/master/src/metric.rs"),
        ("[6] zwj bitmap representation", "https://github.com/mightsleep/zwj"),
        ("[7] Unicode 17 properties and official vectors", "https://github.com/unicode-org/unicodetools/tree/main/unicodetools/data/ucd/17.0.0"),
        ("[8] Unicode 17 emoji data", "https://github.com/unicode-org/unicodetools/tree/main/unicodetools/data/emoji/17.0"),
        ("[9] Independent matcher", "https://pypi.org/project/regex/2025.11.3/"),
    ]:
        para = p()
        para.add_run(label + "\n").bold = True
        para.add_run(url).font.size = Pt(9)
    heading("Interpreting the demo")
    p("Version 1 inserts a regional indicator before six others. The first surviving indicator loses its start and the following one gains it. All six alternate. Version 2 removes the insertion in UTF-8 coordinates. Later versions branch from snapshot 0 to isolate combining-mark, Indic and ZWJ edits.")
    doc.save(DOCS / "study.docx")


if __name__ == "__main__":
    figure()
    report()
