"""Build the results figures and numbers for the report (task T21).

Reads the CSV files written by the experiment scripts and writes:

    <out>/fig_state_counts.pdf / .png   A1: positions per depth, log scale
    <out>/fig_search_growth.pdf / .png  A2: time and peak memory per depth
    <out>/summary_by_depth.csv          per algorithm and scramble length
    <out>/fits.csv                      exponential fits and extrapolation
    <out>/numbers.tex                   \\newcommand macros for the report
    <out>/table_search_medians.tex      LaTeX table of median time and nodes

Inputs (see the T21 section of README.md):

    data/layer_counts.csv            from T05 (E1): depth, exact_count, ...
    search_benchmarks/results.csv    from T19 (E3), Vinh's published run

results.csv may use the repository's columns (scramble_length, time_sec,
solution_length, peak_memory_kb, valid, timed_out) or the proposal's
(scramble_len, time_s, solution_len, peak_mem_mb).

Usage, from the repository root:

    python analysis/make_figures.py --out report/figures

Only the standard library, NumPy, SciPy and Matplotlib are needed.
"""
from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import median

import numpy as np
from scipy.optimize import brentq

# --------------------------------------------------------------------------
# Constants

GROUP_ORDER = 43_252_003_274_489_856_000
GODS_NUMBER = 20
SECONDS_PER_YEAR = 365.25 * 24 * 3600

RESULT_COLUMNS = ["run_id", "scramble", "scramble_len", "algorithm", "solved",
                  "solution", "solution_len", "time_s", "nodes_expanded", "peak_mem_mb"]

# The two results.csv layouts: (length, time, solution length, memory, scale to KiB)
SCHEMAS = {
    "repository": ("scramble_length", "time_sec", "solution_length", "peak_memory_kb", 1.0),
    "proposal": ("scramble_len", "time_s", "solution_len", "peak_mem_mb", 1024.0),
}

# Accepted spellings of the two columns of layer_counts.csv.
DEPTH_NAMES = ("depth", "d", "distance", "layer")
COUNT_NAMES = ("exact_count", "states", "count", "n_states", "new_states", "positions", "n", "exact")

# Fixed display order and colours: colour follows the algorithm, never its rank.
# First three slots of the reference categorical palette (light mode).
ALGORITHMS = [
    ("bfs", "BFS", "#257de0"),
    ("iddfs", "IDDFS", "#f47230"),
    ("bidirectional", "Bidirectional", "#00b894"),
]
ALIASES = {"bfs": "bfs", "breadth_first": "bfs",
           "iddfs": "iddfs", "ids": "iddfs", "iterative_deepening": "iddfs",
           "bidirectional": "bidirectional", "bidir": "bidirectional", "bi": "bidirectional"}
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
PAPER_GREY = "#8a8a8a"


# --------------------------------------------------------------------------
# Pure helpers (tested in tests/test_make_figures.py)

def canonical_word_counts(max_depth: int) -> list[int]:
    """q_d, the number of canonical words of length d (Hoang, Prop. 3.12)."""
    q = [1, 18, 243]
    while len(q) <= max_depth:
        q.append(12 * q[-1] + 18 * q[-2])
    return q[: max_depth + 1]


def paper_estimate(d: int) -> int:
    """Khemani et al.'s count 18 * 15^(d-1) of nodes at depth d (1 at depth 0)."""
    return 1 if d == 0 else 18 * 15 ** (d - 1)


def fit_exponential(xs, ys) -> tuple[float, float, float]:
    """Least-squares fit of log(y) = a + b x. Returns (a, b, r^2), natural log."""
    x = np.asarray(xs, dtype=float)
    y = np.log(np.asarray(ys, dtype=float))
    if len(x) < 2:
        raise ValueError("need at least two points to fit")
    b, a = np.polyfit(x, y, 1)
    pred = a + b * x
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 if ss_tot == 0 else 1.0 - ss_res / ss_tot
    return float(a), float(b), r2


def effective_branching_factor(nodes: float, depth: int) -> float:
    """The b* that solves N = 1 + b + ... + b^d (slide 106 of [1])."""
    if depth <= 0 or nodes <= depth + 1:
        return 1.0
    f = lambda b: sum(b ** i for i in range(depth + 1)) - nodes
    return float(brentq(f, 1.0, max(2.0, nodes)))


def tex_sci(x: float) -> str:
    """2.3e10 -> $2.3\\times 10^{10}$, for macros used in running text."""
    e = int(math.floor(math.log10(abs(x))))
    m = x / 10 ** e
    if round(m, 1) >= 10:
        m, e = m / 10, e + 1
    return f"${m:.1f}\\times 10^{{{e}}}$"


def format_seconds(s: float) -> str:
    """A readable duration, used in the figure annotation and numbers.tex."""
    if s < 60:
        return f"{s:.2g} s"
    if s < 3600:
        return f"{s / 60:.2g} min"
    if s < 86400:
        return f"{s / 3600:.2g} h"
    if s < SECONDS_PER_YEAR:
        return f"{s / 86400:.2g} days"
    y = s / SECONDS_PER_YEAR
    return f"{y:.2g} years" if y < 1e4 else f"{tex_sci(y)} years"


# --------------------------------------------------------------------------
# Reading the CSV files

def _pick(fieldnames, wanted, what, path):
    low = {f.strip().lower(): f for f in fieldnames}
    for name in wanted:
        if name in low:
            return low[name]
    raise ValueError(f"{path}: no {what} column; expected one of {', '.join(wanted)}, "
                     f"found {', '.join(fieldnames)}")


def read_layer_counts(path: Path) -> dict[int, int]:
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        dcol = _pick(rd.fieldnames or [], DEPTH_NAMES, "depth", path)
        ncol = _pick(rd.fieldnames or [], COUNT_NAMES, "count", path)
        counts = {int(r[dcol]): int(r[ncol]) for r in rd if r[ncol].strip()}
    if not counts:
        raise ValueError(f"{path}: no rows")
    return dict(sorted(counts.items()))


@dataclass
class Run:
    algorithm: str
    k: int
    solved: bool
    solution_len: int | None
    time_s: float
    nodes: float | None
    mem_kib: float | None


def _num(v):
    v = (v or "").strip()
    return None if v == "" or v.lower() in ("nan", "none", "null") else float(v)


def _true(v) -> bool:
    return (v or "").strip().lower() in ("true", "1", "yes")


def read_results(path: Path) -> list[Run]:
    """Read results.csv in either layout. A run counts as solved only if it is
    solved, valid (when that column exists) and not timed out."""
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        cols = rd.fieldnames or []
        for name, (kc, tc, sc, mc, scale) in SCHEMAS.items():
            if all(c in cols for c in ("algorithm", "solved", "nodes_expanded", kc, tc, sc, mc)):
                break
        else:
            missing = [c for c in RESULT_COLUMNS if c not in cols]
            raise ValueError(f"{path}: missing columns {', '.join(missing)} "
                             f"(and not the repository layout either)")
        runs = []
        for r in rd:
            algo = ALIASES.get(r["algorithm"].strip().lower())
            if algo is None:
                raise ValueError(f"{path}: unknown algorithm {r['algorithm']!r}; "
                                 f"add it to ALIASES in make_figures.py")
            ok = _true(r["solved"]) and ("valid" not in cols or _true(r["valid"])) \
                and not ("timed_out" in cols and _true(r["timed_out"]))
            sl = _num(r[sc])
            mem = _num(r[mc])
            runs.append(Run(algo, int(r[kc]), ok, None if sl is None else int(sl),
                            float(r[tc]), _num(r["nodes_expanded"]),
                            None if mem is None else mem * scale))
    if not runs:
        raise ValueError(f"{path}: no rows")
    return runs


# --------------------------------------------------------------------------
# Analysis

def summarise(runs: list[Run]) -> list[dict]:
    """One row per algorithm and scramble length, medians over solved runs."""
    rows = []
    for algo, label, _ in ALGORITHMS:
        for k in sorted({r.k for r in runs if r.algorithm == algo}):
            group = [r for r in runs if r.algorithm == algo and r.k == k]
            ok = [r for r in group if r.solved]
            row = {"algorithm": label, "scramble_len": k, "runs": len(group),
                   "solved": len(ok), "success_rate": len(ok) / len(group)}
            for key, attr in (("median_time_s", "time_s"), ("median_nodes", "nodes"),
                              ("median_peak_mem_kib", "mem_kib"), ("median_solution_len", "solution_len")):
                vals = [getattr(r, attr) for r in ok if getattr(r, attr) is not None]
                row[key] = median(vals) if vals else None
            bstar = [effective_branching_factor(r.nodes, r.solution_len) for r in ok
                     if r.nodes is not None and r.solution_len]
            row["median_b_star"] = median(bstar) if bstar else None
            rows.append(row)
    return rows


def reach(summary: list[dict], label: str, min_rate: float = 1.0) -> int | None:
    """Largest scramble length up to which every length is solved at min_rate."""
    best = None
    for row in sorted((r for r in summary if r["algorithm"] == label), key=lambda r: r["scramble_len"]):
        if row["success_rate"] >= min_rate:
            best = row["scramble_len"]
        else:
            break
    return best


def fit_growth(summary: list[dict], label: str, column: str, min_k: int,
               min_success: float = 1.0) -> dict | None:
    """Fit log(value) = a + b k. Lengths where some runs timed out are left out by
    default (min_success=1.0): the median of the surviving runs is biased low."""
    pts = [(r["scramble_len"], r[column]) for r in summary
           if r["algorithm"] == label and r["scramble_len"] >= min_k
           and r["success_rate"] >= min_success and r[column] and r[column] > 0]
    if len(pts) < 2:
        return None
    a, b, r2 = fit_exponential(*zip(*pts))
    return {"a": a, "b": b, "factor_per_move": math.exp(b), "r2": r2,
            "k_min": min(p[0] for p in pts), "k_max": max(p[0] for p in pts),
            "at_20": math.exp(a + b * GODS_NUMBER)}


# --------------------------------------------------------------------------
# Figures

def _style(ax):
    ax.grid(True, which="major", color=GRID, linewidth=0.8, linestyle="-")
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bdbdbd")
    ax.tick_params(colors=TEXT_2, labelsize=9)
    ax.xaxis.label.set_color(TEXT)
    ax.yaxis.label.set_color(TEXT)


def _place_end_labels(ax, items, min_gap_pt=11):
    """Direct labels at line ends, pushed apart vertically so they never overlap.
    items: (x, y, text) in data coordinates."""
    if not items:
        return
    fig = ax.figure
    fig.canvas.draw()
    to_disp = ax.transData.transform
    # place from the top down, so the stack never climbs into the title
    pts = sorted(((to_disp((x, y))[1], x, y, t) for x, y, t in items), reverse=True)
    gap = min_gap_pt * fig.dpi / 72
    top = ax.transAxes.transform((0, 1))[1] - gap / 2
    placed = []
    for ydisp, x, y, t in pts:
        target = min(ydisp, top) if not placed else min(ydisp, placed[-1][0] - gap)
        placed.append((target, ydisp, x, y, t))
    for target, ydisp, x, y, t in placed:
        ax.annotate(t, (x, y), xytext=(6, (target - ydisp) * 72 / fig.dpi), textcoords="offset points",
                    va="center", fontsize=9, color=TEXT, fontweight="bold")


def _memory_ticks(ax):
    """Ticks at 1 KiB, 32 KiB, 1 MiB, 32 MiB, 1 GiB, ... with unit labels."""
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

    def label(v, _):
        for unit, size in (("GiB", 1024 ** 2), ("MiB", 1024), ("KiB", 1)):
            if v >= size:
                return f"{v / size:g} {unit}"
        return f"{v:g} KiB"

    ax.yaxis.set_major_locator(FixedLocator([32 ** i for i in range(-1, 6)]))
    ax.yaxis.set_major_formatter(FuncFormatter(label))
    ax.yaxis.set_minor_locator(NullLocator())


def figure_state_counts(counts: dict[int, int], out: Path, fit: dict):
    import matplotlib.pyplot as plt
    ds = [d for d in counts if d >= 1]
    q = canonical_word_counts(max(ds))
    exact = [counts[d] for d in ds]
    paper = [paper_estimate(d) for d in ds]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.3, 3.3), dpi=150,
                                 gridspec_kw={"width_ratios": [1.25, 1]})
    for ys, color, marker, name in ((paper, PAPER_GREY, "^", "paper"), (exact, ALGORITHMS[0][2], "o", "$N_d$")):
        ax.plot(ds, ys, color=color, linewidth=1.5, marker=marker, markersize=5.5,
                markeredgecolor="white", markeredgewidth=1.2)
    ax.set_yscale("log")
    ax.set_xticks(ds)
    ax.set_xlim(ds[0] - 0.3, ds[-1] + 1.1)
    ax.set_xlabel("Depth $d$ (moves from solved)")
    ax.set_ylabel("Count at depth $d$ (log scale)")
    ax.set_title(f"(a) Exact counts grow by about {fit['factor_per_move']:.1f} per move",
                 loc="left", fontsize=9.5, color=TEXT)
    _style(ax)
    _place_end_labels(ax, [(ds[-1], exact[-1], "exact $N_d$"), (ds[-1], paper[-1], "paper")])

    for ys, color, marker, name in (([p / n for p, n in zip(paper, exact)], PAPER_GREY, "^", "paper"),
                                    ([q[d] / counts[d] for d in ds], ALGORITHMS[2][2], "s", "canonical $q_d$")):
        bx.plot(ds, ys, color=color, linewidth=1.5, marker=marker, markersize=5.5,
                markeredgecolor="white", markeredgewidth=1.2)
    bx.axhline(1.0, color=ALGORITHMS[0][2], linewidth=1.0)
    bx.set_xticks(ds)
    bx.set_xlim(ds[0] - 0.3, ds[-1] + 1.6)
    bx.set_xlabel("Depth $d$")
    bx.set_ylabel("Estimate / exact count")
    bx.set_title("(b) Overcount of each estimate", loc="left", fontsize=9.5, color=TEXT)
    _style(bx)
    _place_end_labels(bx, [(ds[-1], paper[-1] / exact[-1], "paper"),
                           (ds[-1], q[ds[-1]] / counts[ds[-1]], "$q_d$"),
                           (ds[-1] + 0.05, 1.0, "exact")])
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_state_counts.{ext}")
    plt.close(fig)


def figure_search_growth(summary: list[dict], fits: dict, out: Path):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 3.4), dpi=150)
    panels = [("median_time_s", "Median time (s, log scale)", "time"),
              ("median_peak_mem_kib", "Median peak Python memory (log scale)", "mem")]
    from matplotlib.ticker import MaxNLocator
    for ax, (col, ylabel, key) in zip(axes, panels):
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        labels = []
        for algo, label, color in ALGORITHMS:
            pts = [(r["scramble_len"], r[col]) for r in summary
                   if r["algorithm"] == label and r["success_rate"] > 0 and r[col]]
            if not pts:
                continue
            ks, vs = zip(*pts)
            ax.plot(ks, vs, color=color, linewidth=1.5, marker="o", markersize=5.5,
                    markeredgecolor="white", markeredgewidth=1.2)
            f = fits.get((label, key))
            if f and key == "time":
                xs = np.linspace(f["k_min"], GODS_NUMBER, 50)
                ys = np.exp(f["a"] + f["b"] * xs)
                ax.plot(xs, ys, color=color, linewidth=1.0, linestyle=(0, (4, 3)))
                labels.append((GODS_NUMBER, ys[-1], label))
            else:
                labels.append((ks[-1], vs[-1], label))
        ax.set_yscale("log")
        ax.set_xlabel("Scramble length $k$")
        ax.set_ylabel(ylabel)
        _style(ax)
        if key == "time":
            lo, hi = ax.get_ylim()
            for sec, name in ((3600, "1 hour"), (86400, "1 day"), (SECONDS_PER_YEAR, "1 year")):
                if lo < sec < hi:
                    ax.axhline(sec, color="#cfcfcf", linewidth=0.8)
                    ax.annotate(name, (0.7, sec), xytext=(0, 2), textcoords="offset points",
                                fontsize=7.5, color=TEXT_2, va="bottom")
            ax.set_xlim(0.5, GODS_NUMBER + 4.5)
            ax.axvline(GODS_NUMBER, color="#bdbdbd", linewidth=0.8)
            ax.annotate("God's\nnumber", (GODS_NUMBER, lo), xytext=(-3, 3), textcoords="offset points",
                        ha="right", va="bottom", fontsize=7.5, color=TEXT_2)
        else:
            _memory_ticks(ax)
            tmax = max((r["scramble_len"] for r in summary), default=10)
            ax.set_xlim(0.5, tmax + 4)
        _place_end_labels(ax, labels)
    axes[0].set_title("(a) Time; dashed = fit to $k=20$", loc="left", fontsize=9.5, color=TEXT)
    axes[1].set_title("(b) Peak memory", loc="left", fontsize=9.5, color=TEXT)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_search_growth.{ext}")
    plt.close(fig)


# --------------------------------------------------------------------------
# Output files

def write_csv(path: Path, rows: list[dict]):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else (f"{v:.6g}" if isinstance(v, float) else v))
                        for k, v in r.items()})


def write_medians_table(path: Path, summary: list[dict]):
    """A LaTeX tabular of median time (ms) and nodes per scramble length.
    "--" marks a length with no solved run. Wrap it in a table environment."""
    labels = [label for _, label, _ in ALGORITHMS]
    ks = sorted({r["scramble_len"] for r in summary})
    cell = {(r["algorithm"], r["scramble_len"]): r for r in summary}

    def fmt(row, col, kind):
        v = None if row is None or row["success_rate"] == 0 else row[col]
        if v is None:
            return "--"
        if kind == "time":
            ms = v * 1000
            return f"{ms:.3g}" if ms < 1000 else tex_thousands(round(ms))
        return tex_thousands(v)

    lines = ["% Generated by analysis/make_figures.py. Do not edit by hand.",
             "\\begin{tabular}{r" + "r" * len(labels) * 2 + "}",
             "\\hline",
             " & \\multicolumn{3}{c}{Median time (ms)} & \\multicolumn{3}{c}{Median nodes expanded} \\\\",
             "$k$ & " + " & ".join(labels + labels) + " \\\\",
             "\\hline"]
    for k in ks:
        vals = [fmt(cell.get((lb, k)), "median_time_s", "time") for lb in labels]
        vals += [fmt(cell.get((lb, k)), "median_nodes", "nodes") for lb in labels]
        lines.append(f"{k} & " + " & ".join(vals) + " \\\\")
    lines += ["\\hline", "\\end{tabular}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def macro_name(*parts: str) -> str:
    return "".join(p for p in parts if p).replace("-", "")


def write_numbers_tex(path: Path, numbers: dict[str, str]):
    lines = ["% Generated by analysis/make_figures.py. Do not edit by hand.",
             "% Use in the report as \\GrowthExact, \\BFSReach, ..."]
    for name, value in numbers.items():
        if not name.isalpha():
            raise ValueError(f"macro name {name!r} must contain letters only")
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def format_kib(kib: float) -> str:
    """A memory size given in KiB, in the largest binary unit below it."""
    def sig(x):
        return f"{x:.3g}" if x < 1e4 else tex_sci(x)
    for unit, size in (("PiB", 1024 ** 4), ("TiB", 1024 ** 3), ("GiB", 1024 ** 2), ("MiB", 1024)):
        if kib >= size:
            return f"{sig(kib / size)} {unit}"
    return f"{sig(kib)} KiB"


def tex_thousands(x: float, decimals: int | None = None) -> str:
    """279115.5 -> 279\\,115.5 and 7 -> 7. Halves are kept, never rounded to even."""
    if decimals is None:
        decimals = 0 if float(x).is_integer() else 1
    s = f"{x:,.{decimals}f}"
    return s.replace(",", "\\,")


def tex_number(x: float, digits: int = 3) -> str:
    """1.2e+05 -> 1.2\\times 10^{5} in math mode, small numbers as is."""
    if x == 0:
        return "0"
    e = int(math.floor(math.log10(abs(x))))
    if -2 <= e < 5:
        return f"{x:.{digits}g}"
    return f"${x / 10 ** e:.2f}\\times 10^{{{e}}}$"


# --------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=None,
                    help="one folder holding layer_counts.csv and results.csv (overrides the two paths below)")
    ap.add_argument("--layer-counts", type=Path, default=Path("data/layer_counts.csv"))
    ap.add_argument("--results", type=Path, default=Path("search_benchmarks/results.csv"))
    ap.add_argument("--out", type=Path, default=Path("report/figures"), help="output folder")
    ap.add_argument("--fit-min-k", type=int, default=3,
                    help="smallest scramble length used in the time fit (short runs are noise)")
    ap.add_argument("--growth-min-d", type=int, default=2,
                    help="smallest depth used in the growth fit of N_d")
    ap.add_argument("--fit-min-success", type=float, default=1.0,
                    help="only fit lengths whose success rate is at least this")
    args = ap.parse_args(argv)

    import matplotlib
    matplotlib.use("Agg")
    args.out.mkdir(parents=True, exist_ok=True)
    numbers: dict[str, str] = {}
    fit_rows: list[dict] = []

    # A1: state counts
    if args.data is not None:
        args.layer_counts, args.results = args.data / "layer_counts.csv", args.data / "results.csv"
    counts = read_layer_counts(args.layer_counts)
    ds = [d for d in counts if d >= args.growth_min_d]
    a, b, r2 = fit_exponential(ds, [counts[d] for d in ds])
    growth = {"factor_per_move": math.exp(b), "r2": r2}
    figure_state_counts(counts, args.out, growth)
    dmax = max(counts)
    q = canonical_word_counts(dmax)
    numbers["GrowthExact"] = f"{math.exp(b):.2f}"
    numbers["GrowthCanonical"] = f"{6 + 3 * math.sqrt(6):.3f}"
    numbers["MaxDepthCounted"] = str(dmax)
    numbers["OvercountPaperAtMax"] = f"{paper_estimate(dmax) / counts[dmax]:.2f}"
    numbers["CanonicalSurplusAtMax"] = f"{q[dmax] - counts[dmax]:,}".replace(",", "\\,")
    fit_rows.append({"what": "N_d (exact)", "algorithm": "", "k_or_d_min": min(ds), "k_or_d_max": max(ds),
                     "factor_per_move": math.exp(b), "r2": r2, "value_at_20": ""})

    # A2: algorithms
    results_path = args.results
    if results_path.exists():
        runs = read_results(results_path)
        summary = summarise(runs)
        write_csv(args.out / "summary_by_depth.csv", summary)
        write_medians_table(args.out / "table_search_medians.tex", summary)
        numbers["RunsTotal"] = tex_thousands(len(runs))
        numbers["RunsSolved"] = tex_thousands(sum(r.solved for r in runs))
        numbers["RunsTimedOut"] = str(sum(not r.solved for r in runs))
        reaches = [reach(summary, label) for _, label, _ in ALGORITHMS]
        if all(r is not None for r in reaches):
            common = min(reaches)
            numbers["CommonMaxLength"] = str(common)
            for _, label, _ in ALGORITHMS:
                short = {"BFS": "BFS", "IDDFS": "IDDFS", "Bidirectional": "Bidir"}[label]
                row = next(r for r in summary if r["algorithm"] == label and r["scramble_len"] == common)
                numbers[macro_name(short, "TimeCommon")] = format_seconds(row["median_time_s"])
                numbers[macro_name(short, "NodesCommon")] = tex_thousands(row["median_nodes"])
                numbers[macro_name(short, "MemCommonKiB")] = tex_thousands(row["median_peak_mem_kib"], 3)
        fits = {}
        for _, label, _ in ALGORITHMS:
            short = {"BFS": "BFS", "IDDFS": "IDDFS", "Bidirectional": "Bidir"}[label]
            r = reach(summary, label)
            if r is not None:
                numbers[macro_name(short, "Reach")] = str(r)
            for key, col in (("time", "median_time_s"), ("mem", "median_peak_mem_kib")):
                if key == "mem" and label == "IDDFS":
                    continue  # IDDFS memory grows linearly O(k), not exponentially
                f = fit_growth(summary, label, col, args.fit_min_k, args.fit_min_success)
                if not f:
                    continue
                fits[(label, key)] = f
                fit_rows.append({"what": col, "algorithm": label, "k_or_d_min": f["k_min"],
                                 "k_or_d_max": f["k_max"], "factor_per_move": f["factor_per_move"],
                                 "r2": f["r2"], "value_at_20": f["at_20"]})
                cap = "Time" if key == "time" else "Mem"
                numbers[macro_name(short, cap, "Factor")] = f"{f['factor_per_move']:.1f}"
                if key == "time":
                    numbers[macro_name(short, "TimeAtTwenty")] = format_seconds(f["at_20"])
                else:
                    numbers[macro_name(short, "MemAtTwenty")] = format_kib(f["at_20"])
        figure_search_growth(summary, fits, args.out)
    else:
        print(f"note: {results_path} not found, skipping figure (b) and its numbers")

    write_csv(args.out / "fits.csv", fit_rows)
    write_numbers_tex(args.out / "numbers.tex", numbers)
    print(f"wrote figures and numbers to {args.out}")
    for k, v in numbers.items():
        print(f"  \\{k} = {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
