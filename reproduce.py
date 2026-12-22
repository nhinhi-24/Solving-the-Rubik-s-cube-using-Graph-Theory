"""Rebuild every data file and figure of the report with one command (task T25).

Usage, from the repository root:

    python reproduce.py                  # tests, E1, E2, E4, checks of E3, figures
    python reproduce.py --skip-tests     # the same without the test suite
    python reproduce.py --dry-run        # print the steps without running them
    python reproduce.py --benchmark new_run
                                         # also measure E3 again, in a new folder

What it does, in order:

    1. python -m pytest -q
    2. E1  experiments/e1_layer_counts.py      -> data/layer_counts.csv
    3. E2  experiments/e2_table1.py            -> data/reality_table1.csv
           experiments/e2_compare_table1.py    -> data/table1_comparison.csv,
                                                  data/table1_discrepancies.csv
    4. E4  experiments/e4_cost_sample.py       -> data/layer_cost_counts.csv,
                                                  data/cost_sample.csv
    5. E3  the published benchmark in search_benchmarks/ is checked, not
           measured again: every file hash, every solution replayed, and an
           exhaustive BFS that rules out shorter solutions. Measuring takes over
           an hour and the times depend on the machine, so it only runs with
           --benchmark DIR, into a new folder.
    6. A1, A2  analysis/make_figures.py        -> report/figures/
       A3      analysis/a3_cost_vs_distance.py -> report/figures/

Every random choice uses seed 2026. E1, E2 and E4 are deterministic, so their
CSV files must come out identical to the committed ones; the last step checks
this with git and fails if any of them changed. A step whose script is not in
the repository yet (E4 and A3 before Hoang's pull request is merged) is
skipped with a message.

On the machine used for the report the whole run takes about three minutes.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIGURES = "report/figures"
CHECKED_DIRS = ("data", "search_benchmarks")


@dataclass
class Step:
    name: str
    args: list[str]          # arguments after "python -B"
    script: str | None = None  # file that must exist, or the step is skipped


def plan(skip_tests: bool = False, benchmark: str | None = None) -> list[Step]:
    """The steps of a full rebuild, in the order they run."""
    steps: list[Step] = []
    if not skip_tests:
        steps.append(Step("Unit tests", ["-m", "pytest", "-q", "-p", "no:cacheprovider"]))
    steps += [
        Step("E1  positions per depth", ["experiments/e1_layer_counts.py"],
             "experiments/e1_layer_counts.py"),
        Step("E2  the paper's Table 1", ["experiments/e2_table1.py"],
             "experiments/e2_table1.py"),
        Step("E2  Table 1 comparison", ["experiments/e2_compare_table1.py"],
             "experiments/e2_compare_table1.py"),
        Step("E4  cost of every position up to depth 6",
             ["experiments/e4_cost_sample.py", "--out-dir", "data", "--seed", "2026"],
             "experiments/e4_cost_sample.py"),
        Step("E3  check the published benchmark files",
             ["experiments/benchmark_search_algorithms.py", "--verify", "search_benchmarks"],
             "experiments/benchmark_search_algorithms.py"),
        Step("E3  check that every solution is shortest",
             ["experiments/verify_shortest_solutions.py", "search_benchmarks"],
             "experiments/verify_shortest_solutions.py"),
    ]
    results = "search_benchmarks/results.csv"
    if benchmark:
        steps.append(Step(f"E3  measure again into {benchmark}/ (over an hour)",
                          ["-u", "experiments/benchmark_search_algorithms.py",
                           "--output-dir", benchmark],
                          "experiments/benchmark_search_algorithms.py"))
        results = f"{benchmark}/results.csv"
    steps += [
        Step("A1, A2  figures and numbers (T21)",
             ["analysis/make_figures.py", "--results", results, "--out", FIGURES],
             "analysis/make_figures.py"),
        Step("A3  cost against distance (T15)",
             ["analysis/a3_cost_vs_distance.py", "--data-dir", "data", "--out", FIGURES],
             "analysis/a3_cost_vs_distance.py"),
    ]
    return steps


def changed_data_files() -> list[str] | None:
    """Files under data/ and search_benchmarks/ that differ from the last commit.

    Returns None when git or the .git folder is not available.
    """
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        return None
    out = subprocess.run(["git", "status", "--porcelain", "--", *CHECKED_DIRS],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [line[3:] for line in out.splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skip-tests", action="store_true", help="do not run pytest first")
    parser.add_argument("--benchmark", metavar="DIR",
                        help="also measure E3 again into this new folder (over an hour)")
    parser.add_argument("--dry-run", action="store_true", help="print the steps only")
    args = parser.parse_args(argv)

    if args.benchmark and (ROOT / args.benchmark).exists() and any((ROOT / args.benchmark).iterdir()):
        print(f"{args.benchmark}/ is not empty. Use a new folder for a new benchmark run.")
        return 2

    before = None if args.dry_run else changed_data_files()
    if before:
        print("Note: these data files already had uncommitted changes before the run:")
        print("  " + "\n  ".join(before))

    steps = plan(args.skip_tests, args.benchmark)
    start_all = time.perf_counter()
    for i, step in enumerate(steps, 1):
        command = [sys.executable, "-B", *step.args]
        header = f"[{i}/{len(steps)}] {step.name}"
        if step.script and not (ROOT / step.script).exists():
            print(f"{header}: skipped, {step.script} is not in the repository yet")
            continue
        if args.dry_run:
            print(f"{header}\n    python -B {' '.join(step.args)}")
            continue
        print(f"\n{header}\n    python -B {' '.join(step.args)}", flush=True)
        start = time.perf_counter()
        result = subprocess.run(command, cwd=ROOT)
        if result.returncode != 0:
            print(f"\nFAILED at step {i} ({step.name}), exit code {result.returncode}.")
            return result.returncode
        print(f"    done in {time.perf_counter() - start:.0f} s", flush=True)

    if args.dry_run:
        return 0

    print(f"\nAll steps finished in {time.perf_counter() - start_all:.0f} s.")
    print(f"Figures and numbers for the report are in {FIGURES}/.")
    after = changed_data_files()
    if after is None:
        print("git is not available, so the data files were not compared with the commit.")
        return 0
    new = sorted(set(after) - set(before or []))
    if new:
        print("These data files differ from the committed version, so the run did not")
        print("reproduce them exactly:")
        print("  " + "\n  ".join(new))
        return 1
    print("Every rebuilt data file is identical to the committed version.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
