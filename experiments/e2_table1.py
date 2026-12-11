"""Reproduce the paper's Table 1."""
import csv
import os
from collections import Counter
from cube import SOLVED, MOVE_NAMES, apply_move, cost

ALL_LEVELS: tuple[int, ...] = (3, 4, 5)


def expected_total(level: int) -> int:
    """Exact cumulative node count up to `level` under the 15-branching rule."""
    return 1 + 18 * (15**level - 1) // 14


def build_cumulative_cost_counts(max_level: int = 5) -> dict[int, Counter[int]]:
    """
    Traverse the 15-branching back tree (duplicates allowed) via recursive DFS
    and accumulate node counts per cost for levels 0..max_level.
    """
    depth_counts: dict[int, Counter[int]] = {
        d: Counter() for d in range(max_level + 1)
    }
    depth_counts[0][cost(SOLVED)] = 1

    # Paper's strict 15-branching rule: forbid repeating the exact same face consecutively
    next_moves: dict[str | None, tuple[str, ...]] = {
        None: tuple(MOVE_NAMES),
        **{
            move: tuple(m for m in MOVE_NAMES if m[0] != move[0])
            for move in MOVE_NAMES
        },
    }

    def dfs(state: bytes, last_move: str | None, depth: int) -> None:
        if depth == max_level:
            return
        next_depth = depth + 1
        counter = depth_counts[next_depth]
        for move in next_moves[last_move]:
            new_state = apply_move(state, move)
            counter[cost(new_state)] += 1
            dfs(new_state, move, next_depth)

    dfs(SOLVED, None, 0)

    cumulative: dict[int, Counter[int]] = {}
    running: Counter[int] = Counter()
    for d in range(max_level + 1):
        running.update(depth_counts[d])
        total_nodes = sum(running.values())
        assert total_nodes == expected_total(d), (
            f"Node count mismatch at level {d}: got {total_nodes}, expected {expected_total(d)}"
        )
        cumulative[d] = running.copy()
        if d in ALL_LEVELS:
            print(f"Finished Level {d}: cumulative nodes = {total_nodes:,}")

    return cumulative


def export_reality_table1(
    counts: dict[int, Counter[int]],
    filepath: str = "data/reality_table1.csv",
    levels: tuple[int, ...] = ALL_LEVELS,
) -> None:
    """Save generated node counts per cost in the exact schema of paper_table1.csv."""
    dirname = os.path.dirname(filepath)
    if dirname:
        os.makedirs(dirname, exist_ok=True)
    header = ["cost"] + [f"level_{lv}" for lv in levels]

    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for c in range(49):
            row = [c] + [counts[lv].get(c, 0) for lv in levels]
            writer.writerow(row)

    print(f"Saved reality counts to: {filepath}")


if __name__ == "__main__":
    counts = build_cumulative_cost_counts(max_level=max(ALL_LEVELS))
    export_reality_table1(counts, filepath="data/reality_table1.csv", levels=ALL_LEVELS)