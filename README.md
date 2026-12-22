# Solving the Rubik's cube using Graph Theory

Group project, USTH, 17 November – 31 December 2026. We model the cube as a
Cayley graph with 18 moves, check the claims of Khemani et al. (2019), and
compare breadth-first search, iterative deepening and bidirectional search.
Every number in the report is produced by a script in this repository.

## Setup

Python 3.10 or newer. The benchmark in `search_benchmarks/` was measured with
Python 3.11.9 (see `machine_specs.txt`). The full rebuild below was last checked
with Python 3.13, NumPy 2.5, SciPy 1.18, Matplotlib 3.11 and pytest 9.2.

```
pip install -r requirements.txt
python -m pytest -q        # the complete test suite
python demo.py             # scrambles a cube, prints it, undoes it
```

## Rebuild everything with one command

```
python reproduce.py
```

This runs the tests, rebuilds every data file in `data/`, checks the published
benchmark in `search_benchmarks/`, and writes all figures and LaTeX numbers to
`report/figures/`. It takes about three minutes on the laptop used for the
report. At the end it asks git whether any rebuilt data file differs from the
committed one, and fails if so. Every random choice uses seed 2026.

| Step | Script | Writes | Time |
|---|---|---|---|
| Tests | `python -m pytest -q` | | about 55 s |
| E1 positions per depth | `experiments/e1_layer_counts.py` | `data/layer_counts.csv` | about 45 s |
| E2 the paper's Table 1 | `experiments/e2_table1.py`, `experiments/e2_compare_table1.py` | `data/reality_table1.csv`, `data/table1_comparison.csv`, `data/table1_discrepancies.csv` | about 15 s |
| E4 cost per position | `experiments/e4_cost_sample.py` | `data/layer_cost_counts.csv`, `data/cost_sample.csv` | about 50 s |
| E3 benchmark check | `experiments/benchmark_search_algorithms.py --verify`, `experiments/verify_shortest_solutions.py` | nothing, checks only | about 20 s |
| A1, A2 figures | `analysis/make_figures.py` | `report/figures/` | about 15 s |
| A3 cost against distance | `analysis/a3_cost_vs_distance.py` | `report/figures/` | about 10 s |

E4 and A3 come from pull request #11 (T15). Until it is merged, `reproduce.py`
skips those two steps and says so.

The benchmark itself (E3) is not measured again by default. It took about an
hour on the report's laptop, and its times depend on the machine. To measure
it again, give a new folder; the figures are then built from the new run:

```
python reproduce.py --benchmark my_benchmark
```

Other options: `--skip-tests` leaves out pytest, and `--dry-run` prints the
steps without running them.

`data/paper_table1.csv` is Table 1 of the paper typed in by hand, and
`results.csv` in the root folder is the T09 reference run. Neither is rebuilt.

## Repository layout

```
cube/                cube model: states, the 18 moves, cost, scrambles
search/              bfs.py, dls.py, iddfs.py, bidirectional.py, backtree.py
experiments/         E1 to E4 and the benchmark runner (run.py, benchmark_search_algorithms.py)
analysis/            make_figures.py (A1, A2), a3_cost_vs_distance.py (A3)
data/                CSV files written by E1, E2 and E4
search_benchmarks/   the published E3 run with its logs, hashes and machine specs
tests/               pytest tests, one file per module
reproduce.py         rebuilds everything (see above)
demo.py, bfs_demo.py small examples
report/              figures for the report, written by the scripts (not in git)
```

## The cube module (`cube/`)

| Function | What it does |
|---|---|
| `SOLVED` / `solved()` | The solved cube (a 54-byte `bytes` object) |
| `MOVE_NAMES` | The 18 moves: `U U2 U' D D2 D' F F2 F' B B2 B' L L2 L' R R2 R'` |
| `apply_move(state, "R'")` | State after one move |
| `apply_sequence(state, "R U2 F'")` | State after a sequence |
| `inverse("R U2 F'")` | The sequence that undoes it: `"F U2 R'"` |
| `is_solved(state)` | True if solved |
| `cost(state)` | Paper's cost: number of stickers of the wrong colour (0–48) |
| `allowed_after(last_move)` | Moves allowed next (no same face twice; opposite faces in fixed order) |
| `random_scramble(length, seed)` | Reproducible random scramble |
| `to_string(state)` | Prints the cube as a net |

A state is `bytes`, so it can be put directly into a `set` or used as a `dict` key
(BFS visited set, the paper's HashMap, ...).

Sticker numbering, colours and move directions are explained at the top of `cube/cube.py`.

## Experiments one by one

All commands run from the repository root.

### E1: positions per depth (T05)

```
python experiments/e1_layer_counts.py
```

Breadth-first search from the solved cube to depth 6 with both pruning rules,
counting the new positions at each depth next to the paper's estimate
18·15^(d−1). Writes `data/layer_counts.csv` (depth, exact_count, paper_formula).

### E2: the paper's Table 1 (T13)

```
python experiments/e2_table1.py
python experiments/e2_compare_table1.py
```

The first script rebuilds Table 1 the way the paper builds its back tree:
15 moves after each move, duplicates allowed, levels 3 to 5. The second compares
it cell by cell with `data/paper_table1.csv` and writes
`data/table1_comparison.csv` and `data/table1_discrepancies.csv`. One cell
differs (level 5, cost 30).

### E3: comparing BFS, IDDFS and bidirectional search (T19, research question 2)

From the Git working tree, run the unit tests first. Then run the benchmark with
one command. A complete run can take over an hour.

```bash
python -B -m pytest -q -p no:cacheprovider
python -B -u experiments/benchmark_search_algorithms.py --output-dir my_benchmark
```

The published data is in [search_benchmarks](search_benchmarks/). The runner writes
directly to that directory by default and refuses to overwrite an existing run.
The example uses a separate folder named `my_benchmark` to protect the published data.
The runner records
the system, Git revision, source hashes and runner diff. It first runs nine small
cases per solver (lengths 1–3, three trials per length, 10 seconds per attempt).
Each returned solution is replayed. If every check passes, the main experiment
runs BFS, IDDFS and bidirectional BFS sequentially, each on the same seeded
sequence of 50 trials per length, lengths 1–10, seed 2026. Repeated scrambles
are allowed. A half turn is one move. A scramble's length is an upper bound
on its shortest solution.

Each solver stops at its first 120-second timeout. The timed-out trial is
recorded and the next solver starts independently. Unattempted trials appear
only in the coverage counts. A run can be complete under this rule with
fewer than 1,500 rows. Process errors and invalid solutions fail the check.
Keep the failed run for diagnosis and use a new output folder if retrying.

- `results.csv` **inside the run directory** contains the three main CSVs in
  execution order. Keep the root `results.csv` as the T09 reference.
- `coverage.csv` reports attempted, valid, timed out and unrun trials per length.
- `main_*.jsonl` records the actual move lists alongside metrics for replay.
  Timeout rows use null moves and blank solution lengths, node counts and memory.
- `machine_specs.txt`, `timeline.txt`, logs and hashes document the run.
  On Windows the **Windows** line is the OS name detected by CIM.

To recheck the published results without measuring again, use the commands
below. Verification checks every file recorded in `source_hashes.json` (allowing
LF or CRLF line endings across platforms). Keep the benchmarked source files
unchanged throughout the run and verification.

```bash
python -B experiments/benchmark_search_algorithms.py --verify search_benchmarks
python -B experiments/verify_shortest_solutions.py search_benchmarks
```

The second check uses exhaustive BFS over the 18 moves to rule out shorter
solutions. It works from the saved evidence and the cube model without calling
the three measured solvers. It may take several seconds.

For a single solver use a new CSV path, for example

```bash
python -B experiments/run.py --algo bfs --min-len 1 --max-len 4 --num-scrambles 50 --seed 2026 --time-limit 120 --stop-on-timeout --output sample.csv --evidence sample.jsonl
```

Keep seed and trial count fixed for consistent overlapping ranges. An existing
CSV is protected unless `--append` is explicitly supplied. Append does not skip
existing trials. Evidence files must always be new. `--no-stop-on-timeout`
continues after a timeout and changes the protocol.

`time_sec` measures successful solver calls with Python allocation tracing
enabled. The timeout caps the parent's wait for the worker and is not a
successful solve time. `peak_memory_kb` is the peak of allocations tracked
by Python's tracemalloc divided by 1024 (KiB), not total process RAM. For
head-to-head comparisons use matched, successful inputs only and report
coverage alongside the measurements.

### Bidirectional search acceptance check (T16)

`search.bidirectional_solve(state, max_depth=10)` uses alternating layers of
breadth-first search from the scramble and the solved cube. It returns a shortest
move list (or `None` within the depth limit) and the number of nodes expanded
across both frontiers.

Run the T16 acceptance check (seed 2026; 10 distinct scrambles at each length
1–10, with IDDFS comparisons through length 7):

```bash
python experiments/verify_t16_bidirectional_search.py --workers 4
```

Smoke-test the benchmark integration without replacing `results.csv`:

```bash
python experiments/run.py --algo bidirectional --min-len 1 --max-len 4 \
  --num-scrambles 2 --seed 2026 --output rubik_m3_smoke.csv
```

### E4 and A3: does the paper's cost tell the distance? (T15, research question 3)

```
python experiments/e4_cost_sample.py --out-dir data --seed 2026
python analysis/a3_cost_vs_distance.py --out report/figures
```

E4 finds every position up to depth 6 again, with NumPy, and records its cost.
It writes the exact cost histogram of each layer to `data/layer_cost_counts.csv`
and a sample to `data/cost_sample.csv`: all positions of layers 1 and 2 and
1,000 from each of layers 3 to 6, so 4,261 in total. A3 prints every number of
the RQ3 section and its appendix, and draws `fig_cost_by_distance.pdf/.png`.
These two scripts arrive with pull request #11.

### Figures and numbers for the report (T21)

`analysis/make_figures.py` builds the figures and numbers of analyses A1 and A2
from `data/layer_counts.csv` (T05) and `search_benchmarks/results.csv` (T19).
Run it from the repository root:

```bash
python -m pytest -q tests/test_make_figures.py
python analysis/make_figures.py --out report/figures
```

It writes to `report/figures/`:

| File | Content |
|---|---|
| `fig_state_counts.pdf/.png` | Exact positions per depth against the paper's 18·15^(d−1), and each estimate divided by the exact count |
| `fig_search_growth.pdf/.png` | Median time (with an exponential fit extended to k = 20) and median peak Python memory per scramble length |
| `summary_by_depth.csv` | Per algorithm and length: runs, success rate, median time, nodes, memory (KiB), solution length, effective branching factor |
| `fits.csv` | Each fit: range used, growth per move, R², value at k = 20 |
| `numbers.tex` | `\newcommand` macros for the report, for example `\GrowthExact`, `\BFSReach`, `\BidirTimeAtTwenty` |
| `table_search_medians.tex` | Median time (ms) and median nodes expanded per length and solver, for the RQ2 table |

A run counts as solved only if `solved` and `valid` are true and `timed_out` is
false. The time fit uses lengths 3 and up where every run was solved, because
at lengths with time-outs the median of the finished runs is too low
(`--fit-min-k`, `--fit-min-success`). IDDFS memory gets no exponential fit,
since it grows linearly with depth. Values at k = 20 are extrapolations far
beyond the data and only show the order of magnitude. Memory is the
`tracemalloc` peak in KiB, not total process RAM. The test data in
`tests/test_make_figures.py` is synthetic and must not be quoted.

To use the figures in Overleaf, copy `report/figures/` to `figures/` in the
project and add `\input{figures/numbers.tex}` to the preamble.

## Rules

- Never change `cube/` without telling the group and re-running all tests.
- One branch per person; merge by pull request reviewed by another member.
- `python -m pytest -q` must pass before every merge.
- Use seed 2026 for anything random.
- No number goes into the report unless a script in this repository produces it.
