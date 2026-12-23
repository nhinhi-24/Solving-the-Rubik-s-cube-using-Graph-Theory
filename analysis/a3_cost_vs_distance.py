"""Does the paper's cost tell the distance? Numbers and figure for RQ3 (task T15).

Reads the CSV files written by experiments/e4_cost_sample.py and prints every
number of Section 6.1 and Appendix A of the report:

    Table 6.1        cost by true distance d (all positions of each layer)
    Table 6.2        rank of d in the sample
    Table 6.3        Spearman's rho between d and the cost in the sample
    Table 6.4        accuracy of guessing d from the cost
    Tables A.1, A.2  Spearman's rho layer by layer, for d = 1..6 and d = 3..6
    Table A.3        conditional distribution of the cost given d (%)
    Table A.4        accuracy of the guess within each layer (%)

and writes

    <out>/fig_cost_by_distance.pdf / .png   Figure 6.1, exact box plot by layer

Inputs:

    data/layer_cost_counts.csv   depth, cost, count for every position with d <= 6
    data/cost_sample.csv         depth, cost for the 4,261 sampled positions

Usage, from the repository root:

    python analysis/a3_cost_vs_distance.py --out report/figures

Only the standard library, NumPy, SciPy and Matplotlib are needed.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import numpy as np
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# --------------------------------------------------------------------------
# Constants

MAX_COST = 48             # 54 stickers minus the 6 centres, which never move
COST_PER_MOVE = 12        # a move changes the colour match of at most 12 stickers
MEAN_RANDOM_COST = 40     # Proposition 6.2: 48 * 5/6


# --------------------------------------------------------------------------
# Reading the CSV files

def read_layer_cost_counts(path: Path) -> dict[int, dict[int, int]]:
    """{d: {cost: number of positions at distance d with that cost}}."""
    hist: dict[int, dict[int, int]] = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            hist.setdefault(int(row["depth"]), {})[int(row["cost"])] = int(row["count"])
    return dict(sorted(hist.items()))


def read_cost_sample(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """The sampled positions as two arrays, distances and costs."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = [(int(r["depth"]), int(r["cost"])) for r in csv.DictReader(f)]
    data = np.array(rows, dtype=int)
    return data[:, 0], data[:, 1]


# --------------------------------------------------------------------------
# Pure helpers (tested in tests/test_a3_cost_vs_distance.py)

def quantile(values: np.ndarray, counts: np.ndarray, q: float) -> int:
    """Smallest value c with F(c) >= q, F the cumulative distribution of the histogram."""
    cum = np.cumsum(counts) / counts.sum()
    return int(values[np.searchsorted(cum, q)])


def layer_table(hist: dict[int, dict[int, int]]) -> list[dict]:
    """Table 6.1: summary of the cost in every layer d >= 1."""
    rows = []
    for d, by_cost in hist.items():
        if d == 0:
            continue
        v = np.array(sorted(by_cost))
        c = np.array([by_cost[x] for x in v])
        bound = min(COST_PER_MOVE * d, MAX_COST)
        if v.max() > bound:
            raise ValueError(f"cost {v.max()} > 12 d at d = {d}, Proposition 6.1 fails")
        rows.append(dict(d=d, n=int(c.sum()), min=int(v.min()), q1=quantile(v, c, 0.25),
                         med=quantile(v, c, 0.5), q3=quantile(v, c, 0.75), max=int(v.max()),
                         mean=float((v * c).sum() / c.sum()), bound=bound))
    return rows


def rank_of_depth(depths: np.ndarray) -> list[dict]:
    """Table 6.2: the block of places of each layer and the average rank it shares."""
    ranks = stats.rankdata(depths)
    line = np.sort(depths)
    rows = []
    for d in np.unique(depths):
        places = np.flatnonzero(line == d) + 1
        rows.append(dict(d=int(d), positions=len(places), first=int(places[0]),
                         last=int(places[-1]), rank=float(ranks[depths == d][0])))
    return rows


def spearman_by_layer(depths: np.ndarray, cost_values: np.ndarray) -> dict:
    """Tables A.1 and A.2: Spearman's rho as the Pearson correlation of average ranks.

    All positions of a layer share one rank of d, so the sum of cross-products
    and the sum of squares of the centred rank of d are added layer by layer.
    """
    rank_d = stats.rankdata(depths)
    rank_c = stats.rankdata(cost_values)
    mean_rank = (len(depths) + 1) / 2
    rows = []
    for d in np.unique(depths):
        in_layer = depths == d
        n = int(in_layer.sum())
        centred_d = float(rank_d[in_layer][0] - mean_rank)
        mean_rank_cost = float(rank_c[in_layer].mean())
        rows.append(dict(d=int(d), positions=n, rank_d=float(rank_d[in_layer][0]),
                         centred_d=centred_d, mean_rank_cost=mean_rank_cost,
                         centred_cost=mean_rank_cost - mean_rank,
                         cross=float(((rank_d[in_layer] - mean_rank)
                                      * (rank_c[in_layer] - mean_rank)).sum()),
                         squares=n * centred_d ** 2))
    cross = sum(r["cross"] for r in rows)
    squares_d = sum(r["squares"] for r in rows)
    squares_cost = float(((rank_c - mean_rank) ** 2).sum())
    rho = cross / math.sqrt(squares_d * squares_cost)
    return dict(n=len(depths), mean_rank=mean_rank, rows=rows, cross=cross,
                squares_d=squares_d, squares_cost=squares_cost, rho=rho)


def t_test(rho: float, n: int) -> tuple[float, float]:
    """t = rho sqrt((n - 2) / (1 - rho^2)) on n - 2 degrees of freedom, two-sided p."""
    t = rho * math.sqrt((n - 2) / (1 - rho ** 2))
    return t, float(2 * stats.t.sf(abs(t), n - 2))


def conditional_shares(hist: dict[int, dict[int, int]], depths: list[int]) -> dict[int, dict[int, float]]:
    """Table A.3: {cost: {d: % of the positions of layer d that have this cost}}."""
    totals = {d: sum(hist[d].values()) for d in depths}
    all_costs = sorted({c for d in depths for c in hist[d]})
    return {c: {d: 100 * hist[d].get(c, 0) / totals[d] for d in depths} for c in all_costs}


def guess_accuracy(shares: dict[int, dict[int, float]], depths: list[int]) -> dict:
    """Guess the d at which the observed cost has the largest share (smallest d on a tie).

    With every layer equally likely, P(guessed d = true d) is the sum over the
    costs of their largest share, divided by the number of layers.
    """
    guess = {c: max(depths, key=lambda d: (row[d], -d)) for c, row in shares.items()}
    largest = {c: shares[c][guess[c]] for c in shares}
    within = {d: sum(largest[c] for c in shares if guess[c] == d) for d in depths}
    total = sum(largest.values())
    return dict(guess=guess, largest=largest, within=within, total=total,
                accuracy=total / len(depths))


# --------------------------------------------------------------------------
# Printing

def print_spearman(label: str, s: dict) -> None:
    t, p = t_test(s["rho"], s["n"])
    print(f"\n{label}: n = {s['n']:,}, mean rank {s['mean_rank']:,}")
    print(" d  positions  rank of d  centred  mean rank of cost  centred  cross-products  squares")
    for r in s["rows"]:
        print(f"{r['d']:2d} {r['positions']:10,d} {r['rank_d']:10,.1f} {r['centred_d']:9,.1f}"
              f" {r['mean_rank_cost']:18,.1f} {r['centred_cost']:8,.1f}"
              f" {r['cross']:15,.0f} {r['squares']:15,.0f}")
    print(f"sums: cross-products {s['cross']:,.0f}, squares (rank of d) {s['squares_d']:,.0f},"
          f" squares (rank of cost) {s['squares_cost']:,.0f}")
    print(f"rho = {s['rho']:.5f}, t = {t:.2f} on {s['n'] - 2:,} degrees of freedom, {p_text(p)}")


def p_text(p: float) -> str:
    """A p-value as the report gives it: "p < 0.001" when it is that small.

    A tiny p underflows to 0.0 in floating point, so its digits mean nothing.
    """
    value = "p < 0.001" if p < 0.001 else f"p = {p:.3f}"
    return f"{value} (approximate, t distribution)"


def share_text(share: float) -> str:
    """A share as printed in Table A.3: two decimals, "<0.01" if tiny, "-" if none."""
    if share == 0:
        return "-"
    return "<0.01" if share < 0.005 else f"{share:.2f}"


def print_guess(label: str, shares: dict, depths: list[int]) -> dict:
    g = guess_accuracy(shares, depths)
    print(f"\n{label}")
    print("cost " + " ".join(f"{'d=' + str(d):>7}" for d in depths) + "   most likely d (share)")
    for c, row in shares.items():
        cells = " ".join(f"{share_text(row[d]):>7}" for d in depths)
        print(f"{c:4d} {cells}   {g['guess'][c]} ({share_text(g['largest'][c])})")
    print("sum  " + " ".join(f"{sum(r[d] for r in shares.values()):7.2f}" for d in depths)
          + f"   {g['total']:.2f}")
    print("within each layer (%): " + ", ".join(f"d={d} {g['within'][d]:.2f}" for d in depths))
    print(f"P(guessed d = true d) = {g['total']:.2f} / {len(depths)} = {g['accuracy']:.2f}%,"
          f" chance {100 / len(depths):.1f}%")
    return g


def save_figure(table: list[dict], out_dir: Path) -> None:
    """Figure 6.1: exact box plot, whiskers at the minimum and the maximum."""
    fig, ax = plt.subplots(figsize=(5.4, 3.3))
    boxes = [dict(med=r["med"], q1=r["q1"], q3=r["q3"], whislo=r["min"], whishi=r["max"],
                  mean=r["mean"], label=str(r["d"])) for r in table]
    ax.bxp(boxes, showmeans=True, showfliers=False, widths=0.55,
           boxprops=dict(color="black"), medianprops=dict(color="black", lw=1.6),
           meanprops=dict(marker="o", markerfacecolor="white", markeredgecolor="black", ms=4))
    ax.axhline(MEAN_RANDOM_COST, ls="--", lw=0.9, color="grey")
    ax.text(0.55, MEAN_RANDOM_COST + 0.8, "Mean of a random position = 40", fontsize=9,
            color="grey", ha="left", va="bottom")
    ax.set_xlabel("True distance $d$ (moves)")
    ax.set_ylabel("Cost (misplaced stickers)")
    ax.set_ylim(0, 50)
    ax.set_yticks(range(0, MAX_COST + 1, COST_PER_MOVE))
    ax.grid(axis="y", lw=0.3, alpha=0.5)
    fig.tight_layout()
    out_dir.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out_dir / f"fig_cost_by_distance.{ext}", dpi=150)
    plt.close(fig)
    print(f"\nSaved figure to: {out_dir / 'fig_cost_by_distance.pdf'}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", type=Path, default=Path("data"),
                        help="folder holding layer_cost_counts.csv and cost_sample.csv")
    parser.add_argument("--out", type=Path, default=Path("report/figures"), help="output folder")
    args = parser.parse_args(argv)
    plt.rcParams.update({"font.family": "serif", "mathtext.fontset": "cm", "font.size": 11})

    hist = read_layer_cost_counts(args.data_dir / "layer_cost_counts.csv")
    depths, cost_values = read_cost_sample(args.data_dir / "cost_sample.csv")

    table = layer_table(hist)
    print("Table 6.1, cost by true distance d (all positions of each layer)")
    print(" d          N_d  min  Q1  median  Q3  max   mean  min(12d,48)")
    for r in table:
        print(f"{r['d']:2d} {r['n']:12,d} {r['min']:4d} {r['q1']:3d} {r['med']:7d} {r['q3']:3d}"
              f" {r['max']:4d} {r['mean']:6.2f} {r['bound']:12d}")

    print(f"\nTable 6.2, rank of d in the sample (n = {len(depths):,})")
    for r in rank_of_depth(depths):
        print(f"d={r['d']}  positions {r['positions']:,}  places {r['first']:,}-{r['last']:,}"
              f"  rank of d {r['rank']:,.1f}")
    later = depths >= 3
    print("d = 3..6 only, ranks redone: " + ", ".join(
        f"d={r['d']} {r['rank']:,.1f}" for r in rank_of_depth(depths[later])))

    s16 = spearman_by_layer(depths, cost_values)
    s36 = spearman_by_layer(depths[later], cost_values[later])
    for s, d, c in ((s16, depths, cost_values), (s36, depths[later], cost_values[later])):
        if not math.isclose(s["rho"], stats.spearmanr(d, c)[0], rel_tol=1e-12):
            raise RuntimeError("layer-by-layer rho differs from scipy.stats.spearmanr")
    print_spearman("Table A.1, Spearman's rho, d = 1..6", s16)
    print_spearman("Table A.2, Spearman's rho, d = 3..6", s36)

    g16 = print_guess("Table A.3, conditional distribution of the cost given d (%), d = 1..6",
                      conditional_shares(hist, [1, 2, 3, 4, 5, 6]), [1, 2, 3, 4, 5, 6])
    g36 = print_guess("Guessing among d = 3..6 only",
                      conditional_shares(hist, [3, 4, 5, 6]), [3, 4, 5, 6])
    print("\nTable A.4, accuracy within each layer (%)")
    print("d = 1..6: " + ", ".join(f"{g16['within'][d]:.2f}" for d in range(1, 7))
          + f", mean {g16['accuracy']:.2f}")
    print("d = 3..6: " + ", ".join(f"{g36['within'][d]:.2f}" for d in range(3, 7))
          + f", mean {g36['accuracy']:.2f}")

    t16, p16 = t_test(s16["rho"], s16["n"])
    t36, p36 = t_test(s36["rho"], s36["n"])
    print("\nTable 6.3")
    print(f"Spearman rho, d = 1..6 (sample, n = {s16['n']:,}): {s16['rho']:.3f}, {p_text(p16)}")
    print(f"Spearman rho, d = 3..6 (sample, n = {s36['n']:,}): {s36['rho']:.3f}, {p_text(p36)}")

    print("\nTable 6.4")
    print(f"P(guessed d = true d), d = 1..6 (layers equally likely): {g16['accuracy']:.1f}%, chance 16.7%")
    print(f"P(guessed d = true d), d = 3..6 (layers equally likely): {g36['accuracy']:.1f}%, chance 25.0%")

    save_figure(table, args.out)


if __name__ == "__main__":
    main()
