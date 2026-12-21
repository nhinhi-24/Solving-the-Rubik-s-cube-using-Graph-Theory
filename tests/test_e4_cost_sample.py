"""Tests for experiments/e4_cost_sample.py (task T15). Run: pytest tests/test_e4_cost_sample.py

The vectorised moves and cost must agree with cube/ on random scrambles.
"""
import numpy as np
import pytest

from cube import SOLVED, MOVE_NAMES, apply_move, apply_sequence, cost, random_scramble
from experiments.e4_cost_sample import SOLVED_ROW, apply_all, bfs_layers, costs, keys


def as_row(state: bytes) -> np.ndarray:
    return np.frombuffer(state, dtype=np.uint8)[None, :]


@pytest.mark.parametrize("seed", range(20))
def test_costs_equals_cube_cost(seed):
    state = apply_sequence(SOLVED, random_scramble(25, seed=seed))
    assert int(costs(as_row(state))[0]) == cost(state)


@pytest.mark.parametrize("i", range(18))
def test_apply_all_equals_apply_move(i):
    state = apply_sequence(SOLVED, random_scramble(10, seed=i))
    new = apply_all(as_row(state), i)
    assert new.tobytes() == apply_move(state, MOVE_NAMES[i])


def test_layer_sizes_up_to_depth_3():
    assert [len(layer) for layer in bfs_layers(3)] == [1, 18, 243, 3240]


def test_keys_are_distinct_on_a_layer():
    layer = bfs_layers(3)[3]
    a, b = keys(layer)
    assert len(set(zip(a.tolist(), b.tolist()))) == len(layer)


def test_solved_has_cost_zero():
    assert int(costs(SOLVED_ROW[None, :])[0]) == 0
