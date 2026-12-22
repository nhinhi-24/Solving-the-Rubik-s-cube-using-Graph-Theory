"""Tests for analysis/make_figures.py (task T21). Run: pytest tests/test_make_figures.py

All results.csv data below is synthetic and only exercises the code.
"""
import csv
import importlib.util
import math
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_figures", ROOT / "analysis" / "make_figures.py")
mf = importlib.util.module_from_spec(spec)
sys.modules["make_figures"] = mf
spec.loader.exec_module(mf)

# Exact layer sizes (also Hoang's Table 6.3), used as fixture input.
EXACT = {0: 1, 1: 18, 2: 243, 3: 3240, 4: 43239, 5: 574908, 6: 7618438}


def write_layer_counts(path, header=("depth", "states"), rows=EXACT):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for d, n in rows.items():
            w.writerow([d, n])


def write_results(path, algorithms=("bfs", "iddfs", "bidirectional"), k_max=6, fail_from=None, seed=2026):
    """Synthetic runs: time grows like 13^k, a few runs per length."""
    rng = random.Random(seed)
    base = {"bfs": 1e-5, "iddfs": 3e-6, "bidirectional": 2e-6}
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(mf.RESULT_COLUMNS)
        rid = 0
        for algo in algorithms:
            for k in range(1, k_max + 1):
                for _ in range(5):
                    rid += 1
                    t = base[algo] * 13.0 ** k * rng.uniform(0.8, 1.25)
                    # a run that hits the 120 s limit is recorded as unsolved
                    solved = t <= 120.0 and not (fail_from and algo == "bfs" and k >= fail_from)
                    w.writerow([rid, "U R", k, algo, solved, "R' U'" if solved else "", k if solved else "",
                                min(t, 120.0), int(13 ** k), 5 * 1.5 ** k])


# -- pure helpers --------------------------------------------------------

def test_canonical_word_counts_match_known_values():
    assert mf.canonical_word_counts(6) == [1, 18, 243, 3240, 43254, 577368, 7706988]


def test_canonical_sum_to_17_is_below_group_order():
    assert sum(mf.canonical_word_counts(17)) == 19973266111335481264 < mf.GROUP_ORDER


def test_paper_estimate():
    assert [mf.paper_estimate(d) for d in range(5)] == [1, 18, 270, 4050, 60750]


def test_fit_exponential_recovers_rate():
    xs = [1, 2, 3, 4, 5]
    a, b, r2 = mf.fit_exponential(xs, [3 * 2 ** x for x in xs])
    assert math.exp(b) == pytest.approx(2.0)
    assert math.exp(a) == pytest.approx(3.0)
    assert r2 == pytest.approx(1.0)


def test_fit_exponential_needs_two_points():
    with pytest.raises(ValueError):
        mf.fit_exponential([1], [5])


def test_effective_branching_factor():
    assert mf.effective_branching_factor(1 + 2 + 4 + 8, 3) == pytest.approx(2.0)
    assert mf.effective_branching_factor(5, 0) == 1.0


def test_format_seconds():
    assert mf.format_seconds(30) == "30 s"
    assert mf.format_seconds(7200) == "2 h"
    assert mf.format_seconds(2 * mf.SECONDS_PER_YEAR).endswith("years")


def test_tex_thousands_keeps_halves():
    assert mf.tex_thousands(279115.5) == "279\\,115.5"
    assert mf.tex_thousands(422.5) == "422.5"
    assert mf.tex_thousands(68811) == "68\\,811"


def test_format_kib():
    assert mf.format_kib(512) == "512 KiB"
    assert mf.format_kib(2e13 * 1024 ** 4) == "$2.0\\times 10^{13}$ PiB"
    assert mf.tex_sci(9.96e9) == "$1.0\\times 10^{10}$"
    assert mf.format_kib(2048) == "2 MiB"
    assert mf.format_kib(3 * 1024 ** 3) == "3 TiB"


def test_macro_names_must_be_letters():
    with pytest.raises(ValueError):
        mf.write_numbers_tex(Path("unused.tex"), {"Bad1": "x"})


# -- reading CSV ---------------------------------------------------------

def test_read_layer_counts_accepts_other_header_names(tmp_path):
    p = tmp_path / "layer_counts.csv"
    write_layer_counts(p, header=("d", "count"))
    assert mf.read_layer_counts(p) == EXACT


def test_read_layer_counts_reports_missing_column(tmp_path):
    p = tmp_path / "layer_counts.csv"
    write_layer_counts(p, header=("depth", "something"))
    with pytest.raises(ValueError, match="count column"):
        mf.read_layer_counts(p)


def test_read_results_rejects_missing_columns(tmp_path):
    p = tmp_path / "results.csv"
    p.write_text("run_id,algorithm\n1,bfs\n")
    with pytest.raises(ValueError, match="missing columns"):
        mf.read_results(p)


def test_read_results_rejects_unknown_algorithm(tmp_path):
    p = tmp_path / "results.csv"
    write_results(p, algorithms=("bfs",), k_max=1)
    p.write_text(p.read_text().replace(",bfs,", ",astar,"))
    with pytest.raises(ValueError, match="unknown algorithm"):
        mf.read_results(p)


REPO_HEADER = ["algorithm", "scramble_length", "trial", "seed", "scramble", "solved", "valid",
               "timed_out", "solution_length", "time_sec", "nodes_expanded", "peak_memory_kb"]


def test_read_results_repository_layout(tmp_path):
    p = tmp_path / "results.csv"
    with open(p, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(REPO_HEADER)
        w.writerow(["bfs", 1, 0, 2026, "U2", True, True, False, 1, 6.5e-05, 1, 1024.0])
        w.writerow(["bfs", 7, 0, 2026, "B2 U'", False, False, True, "", 120.0, "", ""])
        w.writerow(["iddfs", 2, 0, 2026, "R U", True, False, False, 2, 0.001, 5, 2.0])
    runs = mf.read_results(p)
    assert [r.k for r in runs] == [1, 7, 2]
    assert runs[0].solved and runs[0].mem_kib == pytest.approx(1024.0)
    assert not runs[1].solved and runs[1].mem_kib is None and runs[1].solution_len is None
    assert not runs[2].solved                                        # invalid solution


def test_read_layer_counts_repository_header(tmp_path):
    p = tmp_path / "layer_counts.csv"
    with open(p, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["depth", "exact_count", "paper_formula"])
        for d, n in EXACT.items():
            w.writerow([d, n, mf.paper_estimate(d)])
    assert mf.read_layer_counts(p) == EXACT


# -- analysis ------------------------------------------------------------

def test_summary_excludes_unsolved_runs_and_reach_stops(tmp_path):
    p = tmp_path / "results.csv"
    write_results(p, fail_from=5)
    summary = mf.summarise(mf.read_results(p))
    bfs5 = next(r for r in summary if r["algorithm"] == "BFS" and r["scramble_len"] == 5)
    assert bfs5["success_rate"] == 0 and bfs5["median_time_s"] is None
    assert mf.reach(summary, "BFS") == 4
    assert mf.reach(summary, "IDDFS") == 6


def test_time_fit_skips_lengths_with_timeouts(tmp_path):
    p = tmp_path / "results.csv"
    write_results(p, fail_from=5)
    summary = mf.summarise(mf.read_results(p))
    f = mf.fit_growth(summary, "BFS", "median_time_s", min_k=3)
    assert f["k_max"] == 4


def test_time_fit_recovers_synthetic_growth(tmp_path):
    p = tmp_path / "results.csv"
    write_results(p, k_max=7)
    summary = mf.summarise(mf.read_results(p))
    f = mf.fit_growth(summary, "IDDFS", "median_time_s", min_k=3)
    assert f["factor_per_move"] == pytest.approx(13.0, rel=0.1)
    assert f["at_20"] > f["k_max"]


# -- end to end ----------------------------------------------------------

def test_main_writes_all_outputs(tmp_path):
    data, out = tmp_path / "data", tmp_path / "figures"
    data.mkdir()
    write_layer_counts(data / "layer_counts.csv")
    write_results(data / "results.csv")
    assert mf.main(["--data", str(data), "--out", str(out)]) == 0
    for name in ("fig_state_counts.pdf", "fig_state_counts.png", "fig_search_growth.pdf",
                 "fig_search_growth.png", "summary_by_depth.csv", "fits.csv", "numbers.tex",
                 "table_search_medians.tex"):
        assert (out / name).stat().st_size > 0, name
    tex = (out / "numbers.tex").read_text()
    assert "\\newcommand{\\GrowthExact}" in tex and "\\BFSReach" in tex
    assert "\\IDDFSMemAtTwenty" not in tex


def test_medians_table_marks_unsolved_lengths(tmp_path):
    p = tmp_path / "results.csv"
    write_results(p, fail_from=5)
    summary = mf.summarise(mf.read_results(p))
    out = tmp_path / "table.tex"
    mf.write_medians_table(out, summary)
    lines = out.read_text().splitlines()
    row5 = next(l for l in lines if l.startswith("5 & "))
    assert row5.split(" & ")[1] == "--"            # BFS failed at length 5
    assert row5.split(" & ")[2] != "--"            # IDDFS solved it
    assert lines[1].startswith("\\begin{tabular}") and lines[-1] == "\\end{tabular}"


def test_main_without_results_still_draws_state_counts(tmp_path):
    data, out = tmp_path / "data", tmp_path / "figures"
    data.mkdir()
    write_layer_counts(data / "layer_counts.csv")
    assert mf.main(["--data", str(data), "--out", str(out)]) == 0
    assert (out / "fig_state_counts.pdf").exists()
    assert not (out / "fig_search_growth.pdf").exists()


def test_growth_factor_of_exact_counts_is_near_13():
    ds = [2, 3, 4, 5, 6]
    _, b, _ = mf.fit_exponential(ds, [EXACT[d] for d in ds])
    assert 13.0 < math.exp(b) < 13.5
