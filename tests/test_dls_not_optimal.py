"""Tests for experiments/dls_not_optimal.py (task T11). Run: pytest tests/test_dls_not_optimal.py

The example of Section 5.1.3 must stay true: D2 F2 B2 U is 4 moves from solved,
but depth-limited search with limit 5 returns 5 moves.
"""
from cube import SOLVED, apply_sequence
from experiments.dls_not_optimal import SCRAMBLE
from search import bfs_solve, dls_solve, iddfs_solve

STATE = apply_sequence(SOLVED, SCRAMBLE)


def test_scramble_is_four_moves_from_solved():
    solution, _ = bfs_solve(STATE, 6)
    assert len(solution) == 4


def test_dls_with_limit_5_returns_five_moves():
    solution, _ = dls_solve(STATE, 5)
    assert len(solution) == 5 and apply_sequence(STATE, solution) == SOLVED


def test_iddfs_returns_four_moves():
    solution, _ = iddfs_solve(STATE, 6)
    assert len(solution) == 4
