"""Regression checks for the expanded KCI roster and Wilson comparisons."""

import csv

import numpy as np
import pytest
from scipy.stats import binomtest

from extension import kci_conservative as study, kci_conservative_summary as summary


def test_complete_schedule_includes_every_candidate_below_the_upper_endpoint():
    with study.previous.RATES.open(newline="") as f:
        rows = list(csv.DictReader(f))
    expected = {r["method"]: int(r["native_rejected"]) for r in rows
                if r["case"] == "3" and r["split"] == "null" and int(r["native_rejected"]) <= 18}
    counts = study.screen(rows)
    assert counts == expected and len(counts) == 22
    assert sum(k < 6 for k in counts.values()) == 16
    assert counts["balanced_1_gamma"] == 18
    assert counts["cl_median_xy"] == 1 and counts["cl_empirical"] == 3
    assert counts["median_1_gamma"] == 0
    assert set(counts) & set(study.BASE["methods"]) == {
        "balanced_1_gamma", "wide_0.1_gamma", "balanced_wide_1_gamma", "cl_median_xy"}
    assert study.schedule() == [(s, r) for s in ("null", "local_3") for r in range(0, 2000, 40)]


def test_observed_size_below_cutoff_can_have_wilson_upper_above_it():
    def counts(k):
        return summary.rate(np.r_[np.zeros(k), np.ones(2000-k)])

    cells = {(i, s, "m"): counts(10 if s == "null" else 800)
             for i in (0, 1) for s in ("null", "local_3")}
    row = summary.overview("m", 0, cells)
    assert row["both_upper_at_most_075"] and row["reinforcement_power"] == .4
    assert row["cancellation_size_upper"] == pytest.approx(
        binomtest(10, 2000).proportion_ci(method="wilson").high)
    cells[1, "null", "m"] = counts(143)
    row = summary.overview("m", 3, cells)
    assert row["reinforcement_size"] < .075 < row["reinforcement_size_upper"]
    assert not row["both_upper_at_most_075"]


def test_incomplete_configuration_cannot_count_as_below_threshold():
    cells = {(i, s, "m"): summary.rate(np.ones(2000))
             for i in (0, 1) for s in ("null", "local_3")}
    missing = summary.rate(np.full(2000, np.nan))
    assert missing["rate"] is None and missing["rate_hi"] is None
    assert (missing["worst_low"], missing["worst_high"]) == (0, 1)
    cells[0, "null", "m"] = missing
    row = summary.overview("m", 0, cells)
    assert not row["complete"] and not row["both_upper_at_most_075"]


def test_screen_archive_pin_checked_before_reading(tmp_path):
    path = tmp_path / "other.tar.gz"
    path.write_bytes(b"wrong archive")
    with pytest.raises(ValueError, match="wrong screen"):
        summary.compare_screen(path, tmp_path, {})
