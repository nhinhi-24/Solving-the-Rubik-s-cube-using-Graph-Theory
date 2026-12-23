"""Tests for analysis/a3_cost_vs_distance.py (task T15). Run: pytest tests/test_a3_cost_vs_distance.py

The histograms and samples below are small synthetic examples that only exercise the code.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("a3_cost_vs_distance",
                                              ROOT / "analysis" / "a3_cost_vs_distance.py")
a3 = importlib.util.module_from_spec(spec)
sys.modules["a3_cost_vs_distance"] = a3
spec.loader.exec_module(a3)

# A toy histogram {d: {cost: count}} in the format of data/layer_cost_counts.csv.
HIST = {0: {0: 1}, 1: {12: 4}, 2: {20: 1, 24: 3}, 3: {20: 2, 30: 2}}


def test_quantile_of_a_histogram():
    values, counts = np.array([1, 2, 3]), np.array([1, 2, 1])
    assert a3.quantile(values, counts, 0.25) == 1
    assert a3.quantile(values, counts, 0.5) == 2
    assert a3.quantile(values, counts, 0.75) == 2


def test_layer_table_rejects_a_cost_above_12_d():
    with pytest.raises(ValueError):
        a3.layer_table({1: {13: 1}})


def test_layer_table_skips_d_0():
    assert [r["d"] for r in a3.layer_table(HIST)] == [1, 2, 3]


def test_rank_of_depth_gives_average_places():
    rows = a3.rank_of_depth(np.array([1, 2, 3, 3, 4, 4]))
    assert [(r["first"], r["last"], r["rank"]) for r in rows] == [
        (1, 1, 1.0), (2, 2, 2.0), (3, 4, 3.5), (5, 6, 5.5)]


@pytest.mark.parametrize("seed", range(5))
def test_spearman_by_layer_equals_scipy(seed):
    rng = np.random.default_rng(seed)
    depths = np.repeat([1, 2, 3, 4], [3, 10, 30, 30])
    cost_values = rng.integers(0, 49, len(depths))
    s = a3.spearman_by_layer(depths, cost_values)
    assert s["rho"] == pytest.approx(stats.spearmanr(depths, cost_values)[0], rel=1e-12)
    assert s["cross"] == pytest.approx(sum(r["cross"] for r in s["rows"]))


def test_t_test_equals_pearson_p_on_ranks():
    rng = np.random.default_rng(0)
    depths = np.repeat([1, 2, 3], 20)
    cost_values = depths * 5 + rng.integers(0, 12, len(depths))
    rd, rc = stats.rankdata(depths), stats.rankdata(cost_values)
    rho = stats.pearsonr(rd, rc)[0]
    assert a3.t_test(rho, len(depths))[1] == pytest.approx(stats.pearsonr(rd, rc)[1], rel=1e-9)


def test_p_text_prints_small_p_as_below_0_001():
    assert a3.p_text(0.0) == "p < 0.001 (approximate, t distribution)"
    assert a3.p_text(0.0004) == "p < 0.001 (approximate, t distribution)"
    assert a3.p_text(0.0123) == "p = 0.012 (approximate, t distribution)"


def test_conditional_shares_sum_to_100_in_every_layer():
    shares = a3.conditional_shares(HIST, [1, 2, 3])
    for d in (1, 2, 3):
        assert sum(row[d] for row in shares.values()) == pytest.approx(100)


def test_guess_accuracy_on_the_toy_histogram():
    g = a3.guess_accuracy(a3.conditional_shares(HIST, [1, 2, 3]), [1, 2, 3])
    # cost 12 -> d=1 (100), cost 20 -> d=3 (50), cost 24 -> d=2 (75), cost 30 -> d=3 (50)
    assert g["guess"] == {12: 1, 20: 3, 24: 2, 30: 3}
    assert g["accuracy"] == pytest.approx((100 + 75 + 100) / 3)


def test_share_text():
    assert a3.share_text(0) == "-"
    assert a3.share_text(0.001) == "<0.01"
    assert a3.share_text(11.854) == "11.85"
