import pytest
from cube import SOLVED, apply_move, cost
from search.backtree import (
    build_back_tree,
    group_by_cost,
    invert_move,
    reconstruct_path,
)


def test_invert_move():
    assert invert_move("U") == "U'"
    assert invert_move("U'") == "U"
    assert invert_move("U2") == "U2"


def test_build_back_tree_sizes_k0_to_k4():
    expected_sizes = {
        0: 1,
        1: 19,
        2: 262,
        3: 3502,
        4: 46741,
    }
    for k, expected in expected_sizes.items():
        tree = build_back_tree(max_depth=k)
        assert len(tree) == expected


def test_reconstruct_path_solves_cube():
    tree = build_back_tree(max_depth=3)

    # Scramble the cube by 3 moves
    scrambled = SOLVED
    for move in ["R", "U", "F'"]:
        scrambled = apply_move(scrambled, move)

    # Reconstruct solution from back_tree and verify it returns to SOLVED
    solution = reconstruct_path(scrambled, tree)
    assert len(solution) == 3

    curr = scrambled
    for move in solution:
        curr = apply_move(curr, move)
    assert curr == SOLVED


def test_reconstruct_path_unknown_state_raises():
    tree = build_back_tree(max_depth=1)
    deep_state = SOLVED
    for move in ["R", "U", "F"]:
        deep_state = apply_move(deep_state, move)

    with pytest.raises(ValueError):
        reconstruct_path(deep_state, tree)


def test_group_by_cost():
    tree = build_back_tree(max_depth=3)
    grouped = group_by_cost(tree)

    # The total number of states across all cost groups must equal the back_tree size
    assert sum(len(states) for states in grouped.values()) == len(tree)

    # The cost = 0 group must contain only the SOLVED state
    assert grouped[0] == [SOLVED]

    # Every state in group c must have cost(state) == c
    for c, states in grouped.items():
        assert 0 <= c <= 48
        assert all(cost(st) == c for st in states)