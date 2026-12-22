"""Tests for reproduce.py (task T25). Run: pytest tests/test_reproduce.py

They only check the plan of steps; a full rebuild takes minutes and is run by hand.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("reproduce", ROOT / "reproduce.py")
reproduce = importlib.util.module_from_spec(spec)
sys.modules["reproduce"] = reproduce
spec.loader.exec_module(reproduce)


def test_every_script_of_the_plan_is_a_python_file_of_the_repo_or_optional():
    optional = {"experiments/e4_cost_sample.py", "analysis/a3_cost_vs_distance.py"}
    for step in reproduce.plan():
        if step.script and step.script not in optional:
            assert (ROOT / step.script).is_file(), step.script


def test_tests_run_first_and_figures_last():
    steps = reproduce.plan()
    assert steps[0].args[:2] == ["-m", "pytest"]
    assert steps[-2].script == "analysis/make_figures.py"


def test_skip_tests_drops_pytest():
    assert all("pytest" not in s.args for s in reproduce.plan(skip_tests=True))


def test_the_published_benchmark_is_only_verified_by_default():
    args = [a for s in reproduce.plan() for a in s.args]
    assert "--verify" in args
    assert "--output-dir" not in args


def test_a_new_benchmark_feeds_the_figures():
    steps = reproduce.plan(benchmark="new_run")
    measure = [s for s in steps if "--output-dir" in s.args]
    assert len(measure) == 1 and measure[0].args[-1] == "new_run"
    figures = next(s for s in steps if s.script == "analysis/make_figures.py")
    assert figures.args[figures.args.index("--results") + 1] == "new_run/results.csv"


def test_seed_2026_for_the_cost_sample():
    e4 = next(s for s in reproduce.plan() if s.script == "experiments/e4_cost_sample.py")
    assert e4.args[e4.args.index("--seed") + 1] == "2026"


def test_dry_run_runs_nothing(capsys):
    assert reproduce.main(["--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "make_figures.py" in out and "done in" not in out


def test_a_non_empty_benchmark_folder_is_refused():
    assert reproduce.main(["--dry-run", "--benchmark", "search_benchmarks"]) == 2
