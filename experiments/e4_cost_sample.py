"""Cost of every position at distance d <= 6, and the sample used for RQ3 (task T15).

Breadth-first search from the solved cube finds every position at distance
d = 0, ..., 6 (the depth limit chosen in T05), using the moves and the cost of
cube/, vectorised with NumPy so that depth 6 (7,618,438 positions) takes under
a minute. Writes:

    <out-dir>/layer_cost_counts.csv   depth, cost, count   exact cost histogram of every layer
    <out-dir>/cost_sample.csv         depth, cost          min(1000, N_d) positions per layer

The sample has all 18 positions of layer 1, all 243 of layer 2 and 1,000 drawn
without replacement from each of layers 3 to 6, so 4,261 positions in total.

Usage, from the repository root:

    python experiments/e4_cost_sample.py --out-dir data --seed 2026

Only the standard library and NumPy are needed.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from cube import SOLVED, MOVE_NAMES, MOVE_PERMS

# --------------------------------------------------------------------------
# Constants

SAMPLE_PER_LAYER = 1000
# Exact layer sizes N_0, ..., N_6 (Rokicki et al. 2013, Table 5.1; also T05).
EXACT_SIZES = [1, 18, 243, 3240, 43239, 574908, 7618438]

PERMS = np.array([MOVE_PERMS[m] for m in MOVE_NAMES], dtype=np.intp)  # (18, 54)
SOLVED_ROW = np.frombuffer(SOLVED, dtype=np.uint8)
CENTRES = [9 * f + 4 for f in range(6)]
NON_CENTRE = np.array([i for i in range(54) if i not in CENTRES])
POW6 = 6 ** np.arange(24, dtype=np.uint64)


# --------------------------------------------------------------------------
# Vectorised moves and cost (tested against cube/ in tests/test_e4_cost_sample.py)

def apply_all(states: np.ndarray, move_index: int) -> np.ndarray:
    """Same as cube.apply_move, for every row of `states` at once."""
    return states[:, PERMS[move_index]]


def costs(states: np.ndarray) -> np.ndarray:
    """Same as cube.cost, for every row of `states` at once."""
    return (states != SOLVED_ROW).sum(axis=1)


def keys(states: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two uint64 numbers per state, the 48 non-centre stickers in base 6 (24 + 24)."""
    s = states[:, NON_CENTRE].astype(np.uint64)
    return s[:, :24] @ POW6, s[:, 24:] @ POW6


# --------------------------------------------------------------------------
# Breadth-first search by layers

def new_rows(candidates: np.ndarray, previous: list[np.ndarray]) -> np.ndarray:
    """Rows of `candidates` that are in no previous layer, each kept once."""
    ca, cb = keys(candidates)
    pa = np.concatenate([keys(p)[0] for p in previous])
    pb = np.concatenate([keys(p)[1] for p in previous])
    a = np.concatenate([pa, ca])
    b = np.concatenate([pb, cb])
    is_new = np.concatenate([np.zeros(len(pa), np.int8), np.ones(len(ca), np.int8)])
    index = np.concatenate([np.full(len(pa), -1), np.arange(len(ca))])
    order = np.lexsort((is_new, b, a))  # old rows first within equal keys
    a, b, is_new, index = a[order], b[order], is_new[order], index[order]
    first = np.ones(len(a), bool)
    first[1:] = (a[1:] != a[:-1]) | (b[1:] != b[:-1])
    return candidates[index[first & (is_new == 1)]]


def bfs_layers(max_depth: int = 6) -> list[np.ndarray]:
    """Layer d holds every state at distance d from SOLVED (all 18 moves, no pruning)."""
    layers = [SOLVED_ROW[None, :].copy()]
    for d in range(1, max_depth + 1):
        current = layers[-1]
        candidates = np.concatenate([apply_all(current, i) for i in range(18)])
        # Neighbours of layer d - 1 lie in layers d - 2, d - 1 and d.
        layers.append(new_rows(candidates, layers[-2:]))
        print(f"Depth {d}: {len(layers[-1]):,} positions", flush=True)
    return layers


# --------------------------------------------------------------------------
# Writing the CSV files

def save_layer_cost_counts(layer_costs: list[np.ndarray], filepath: Path) -> None:
    """Write the exact cost histogram of every layer (depth, cost, count)."""
    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["depth", "cost", "count"])
        for d, layer in enumerate(layer_costs):
            values, counts = np.unique(layer, return_counts=True)
            for v, n in zip(values, counts):
                writer.writerow([d, int(v), int(n)])


def save_cost_sample(layer_costs: list[np.ndarray], filepath: Path, seed: int) -> None:
    """Write min(1000, N_d) costs drawn without replacement from each layer d >= 1."""
    rng = np.random.default_rng(seed)
    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["depth", "cost"])
        for d in range(1, len(layer_costs)):
            size = len(layer_costs[d])
            pick = rng.choice(size, size=min(SAMPLE_PER_LAYER, size), replace=False)
            for v in layer_costs[d][pick]:
                writer.writerow([d, int(v)])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--max-depth", type=int, default=6)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--out-dir", type=Path, default=Path("data"), help="output folder")
    args = parser.parse_args(argv)

    layers = bfs_layers(args.max_depth)
    sizes = [len(layer) for layer in layers]
    if sizes != EXACT_SIZES[: args.max_depth + 1]:
        raise RuntimeError(f"layer sizes {sizes} differ from {EXACT_SIZES}")
    layer_costs = [costs(layer) for layer in layers]

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    save_layer_cost_counts(layer_costs, out_dir / "layer_cost_counts.csv")
    save_cost_sample(layer_costs, out_dir / "cost_sample.csv", args.seed)
    print(f"Saved results to: {out_dir / 'layer_cost_counts.csv'} and {out_dir / 'cost_sample.csv'}")


if __name__ == "__main__":
    main()
