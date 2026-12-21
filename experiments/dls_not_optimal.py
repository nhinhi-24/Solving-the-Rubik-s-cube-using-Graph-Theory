"""Depth-limited search is not optimal, while BFS and IDDFS are (task T11, Section 5.1.3).

The scramble D2 F2 B2 U is 4 moves from solved, but dls_solve with limit 5
returns a 5-move solution. MOVE_NAMES starts with U, and the branch that starts
with U holds a 5-move solution, so DLS finds it before it reaches the branch of U'.

Usage, from the repository root:

    python experiments/dls_not_optimal.py
"""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from cube import SOLVED, apply_sequence, is_solved
from search import bfs_solve, dls_solve, iddfs_solve

SCRAMBLE = "D2 F2 B2 U"


def main() -> None:
    state = apply_sequence(SOLVED, SCRAMBLE)
    print(f"Scramble: {SCRAMBLE}")
    calls = [
        ("bfs_solve(r, 6)", bfs_solve(state, 6)),
        ("iddfs_solve(r, 6)", iddfs_solve(state, 6)),
        ("dls_solve(r, 4)", dls_solve(state, 4)),
        ("dls_solve(r, 5)", dls_solve(state, 5)),
    ]
    for name, (solution, _) in calls:
        if not is_solved(apply_sequence(state, solution)):
            raise RuntimeError(f"{name} returned a word that does not solve the scramble")
        print(f"{name:18s} {' '.join(solution):16s} length {len(solution)}")

    # IDDFS runs DLS with limits 0, 1, 2, ... until one succeeds.
    for limit in range(5):
        solution, _ = dls_solve(state, limit)
        print(f"  iddfs limit {limit}: {' '.join(solution) if solution else 'fail'}")


if __name__ == "__main__":
    main()
