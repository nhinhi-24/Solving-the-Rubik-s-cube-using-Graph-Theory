from collections import Counter
from pathlib import Path
from cube import SOLVED, MOVE_NAMES, apply_move, cost
from experiments.e2_table1 import (
    build_cumulative_cost_counts,
    expected_total,
    export_reality_table1,
)
from experiments.e2_compare_table1 import (
    compare_and_export,
    load_table1_csv,
)


def _reference_bfs_cumulative(max_level: int) -> dict[int, Counter[int]]:
    """Simple BFS reference implementation for cross-checking DFS results."""
    cumulative: dict[int, Counter[int]] = {}
    running: Counter[int] = Counter({cost(SOLVED): 1})
    cumulative[0] = running.copy()
    current_layer: list[tuple[bytes, str | None]] = [(SOLVED, None)]

    for d in range(1, max_level + 1):
        next_layer: list[tuple[bytes, str | None]] = []
        layer_costs: Counter[int] = Counter()
        for state, last_move in current_layer:
            moves = (
                MOVE_NAMES
                if last_move is None
                else [m for m in MOVE_NAMES if m[0] != last_move[0]]
            )
            for move in moves:
                new_state = apply_move(state, move)
                next_layer.append((new_state, move))
                layer_costs[cost(new_state)] += 1
        running.update(layer_costs)
        cumulative[d] = running.copy()
        current_layer = next_layer

    return cumulative


def test_expected_total_formula() -> None:
    assert expected_total(0) == 1
    assert expected_total(3) == 4339
    assert expected_total(4) == 65089
    assert expected_total(5) == 976339


def test_dfs_matches_bfs_on_levels_3_and_4() -> None:
    dfs_counts = build_cumulative_cost_counts(max_level=4)
    bfs_counts = _reference_bfs_cumulative(max_level=4)

    for lv in (0, 1, 2, 3, 4):
        assert dfs_counts[lv] == bfs_counts[lv]


def test_load_table1_csv_handles_missing_rows(tmp_path: Path) -> None:
    csv_file = tmp_path / "partial_table1.csv"
    csv_file.write_text(
        "cost,level_3,level_4,level_5\n0,1,55,163\n",
        encoding="utf-8",
    )

    table = load_table1_csv(str(csv_file), levels=(3, 4, 5))
    assert table[3][0] == 1
    assert table[4].get(12, 0) == 0


def test_export_and_compare_pipeline(tmp_path: Path) -> None:
    counts = build_cumulative_cost_counts(max_level=3)
    reality_csv = tmp_path / "reality_table1.csv"
    paper_csv = tmp_path / "paper_table1.csv"
    comp_csv = tmp_path / "comparison.csv"
    diff_csv = tmp_path / "discrepancies.csv"

    export_reality_table1(counts, filepath=str(reality_csv), levels=(3,))
    paper_csv.write_text("cost,level_3\n0,2\n", encoding="utf-8")

    paper = load_table1_csv(str(paper_csv), levels=(3,))
    reality = load_table1_csv(str(reality_csv), levels=(3,))
    discrepancies = compare_and_export(
        paper,
        reality,
        levels=(3,),
        table_csv=str(comp_csv),
        diff_csv=str(diff_csv),
    )

    assert comp_csv.exists()
    assert diff_csv.exists()
    assert any(
        d["cost"] == 0 and d["level"] == 3 and d["diff"] == -1
        for d in discrepancies
    )