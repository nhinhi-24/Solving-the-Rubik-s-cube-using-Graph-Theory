"""BFS back tree (HashMap) centered at SOLVED up to max_depth."""
from collections import defaultdict
import tracemalloc
from cube import SOLVED, MOVE_NAMES, inverse, apply_move, allowed_after, cost

# Precompute the inverse of all 18 moves once for O(1) lookups in the BFS loop
_INV = {m: inverse(m) for m in MOVE_NAMES}


def invert_move(move):
    """Return the inverse of a single Rubik's cube move (e.g., U -> U', U' -> U, U2 -> U2)."""
    return _INV[move]


def build_back_tree(max_depth=5):
    """
    Build a BFS back tree (HashMap) centered at SOLVED up to max_depth.
    Maps each visited state -> (parent_state, move_to_parent).
    """
    back_tree = {SOLVED: (None, None)}
    current_layer = [(SOLVED, None)]

    for _ in range(1, max_depth + 1):
        next_layer = []

        for state, last_move in current_layer:
            possible_moves = MOVE_NAMES if last_move is None else allowed_after(last_move)

            for move in possible_moves:
                new_state = apply_move(state, move)
                if new_state not in back_tree:
                    back_tree[new_state] = (state, _INV[move])
                    next_layer.append((new_state, move))

        current_layer = next_layer

    return back_tree


def reconstruct_path(state, back_tree):
    """Trace from a state in back_tree back to SOLVED, returning the sequence of moves."""
    if state not in back_tree:
        raise ValueError("State not found in back_tree.")

    path = []
    curr = state
    while curr != SOLVED:
        parent, move_to_parent = back_tree[curr]
        path.append(move_to_parent)
        curr = parent

    return path


def group_by_cost(back_tree):
    """
    Group all visited states in back_tree into a HashMap keyed by `cube.cost` (0..48),
    matching the paper's HashMap structure.
    """
    grouped = defaultdict(list)
    for state in back_tree:
        grouped[cost(state)].append(state)
    return dict(sorted(grouped.items()))


if __name__ == "__main__":
    # Check the tree size for k = 0..4 (expected: 1, 19, 262, 3502, 46741)
    for k in range(5):
        bt = build_back_tree(max_depth=k)
        print(f"k = {k}: {len(bt):,} states")

    # RAM usage for k = 5
    tracemalloc.start()
    bt_5 = build_back_tree(max_depth=5)
    bt_cur, bt_peak = tracemalloc.get_traced_memory()

    grouped_5 = group_by_cost(bt_5)
    all_cur, all_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(
        f"k = 5 back_tree: {len(bt_5):,} states | "
        f"Current = {bt_cur / (1024**2):.2f} MB, Peak = {bt_peak / (1024**2):.2f} MB"
    )
    print(
        f"k = 5 + cost HashMap ({len(grouped_5)} buckets): "
        f"Current = {all_cur / (1024**2):.2f} MB, Peak = {all_peak / (1024**2):.2f} MB"
    )