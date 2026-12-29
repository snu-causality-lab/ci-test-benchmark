"""Small checks on the shared-parent calibration, paired resampling and missing outcomes."""
from itertools import product

import numpy as np
import pytest
from scipy.stats import binomtest

from extension import shared_parent_scores as scores


def test_published_design_counts_and_pairs():
    assert len(set(scores.SETTINGS)) == 23
    assert all((m, x) in scores.SETTINGS for m, a, b in scores.PAIRS for x in (a, b))
    assert len(scores.PAIRS) == 5
    assert sum(scores.PLAN["counts"].values()) * len(scores.SETTINGS) * 4 == 276000
    assert scores.PLAN["bootstrap_seed"] == 22112947


@pytest.fixture
def rows(monkeypatch):
    settings = [("kci", "empirical"), ("kci", "balanced_wide_1_gamma")]
    values = dict(reference=[.05, .05, .05] + [.6]*36, null=[0., .05, .05, .1, .6],
                  positive=[.4]*5, negative=[.6]*5)
    plan = dict(scores.PLAN, omega=[.4, 1.6], dz=[2], bootstrap=32,
                counts={s: len(p) for s, p in values.items()})
    monkeypatch.setattr(scores, "PLAN", plan)
    monkeypatch.setattr(scores, "SETTINGS", settings)
    monkeypatch.setattr(scores, "PAIRS", [("kci", "balanced_wide_1_gamma", "empirical")])
    return [dict(method=m, setting=k, split=s, omega=w, dz=2, rep=i, status="ok",
                 p=p, wall_s=1., cpu_s=.5, warnings=i % 2, rss_mib=16.)
            for (m, k), w, s in product(settings, plan["omega"], values)
            for i, p in enumerate(values[s])]


def test_ties_strict_cutoff_shared_bootstrap_and_native_intervals(rows):
    tables = scores.analyze(rows)
    assert tables == scores.analyze(rows[::-1])
    assert {k: len(v) for k, v in tables.items()} == {"rates": 24, "paired": 12, "costs": 16}
    rates = {(r["rule"], r["split"]): r for r in tables["rates"]}
    raw, matched = rates["native", "null"], rates["matched", "null"]
    assert raw["rate"] == .6
    assert (raw["simultaneous_lo"], raw["simultaneous_hi"]) == pytest.approx(
        binomtest(3, 5).proportion_ci(1-.05/4))
    assert (matched["rate"], matched["cutoff"], matched["reference_at_cutoff"],
            matched["evaluation_at_cutoff"]) == (.2, .05, 3, 2)
    # The entire positive stream is constant. Only reference resampling can move its rate.
    shifted = rates["matched", "positive"]
    assert shifted["cutoff_lo"] == .05 and shifted["cutoff_hi"] == .6
    assert (shifted["rate"], shifted["lo"], shifted["hi"]) == (0., 0., 1.)
    assert all(r["diff"] == r["lo"] == r["hi"] == 0 for r in tables["paired"])
    for r in tables["paired"]:
        if r["rule"] == "native" and r["split"] == "null":
            assert r["simultaneous_lo"] < 0 < r["simultaneous_hi"]
        else:
            assert r["simultaneous_lo"] is r["simultaneous_hi"] is None
    cost = next(c for c in tables["costs"] if c["split"] == "null")
    assert (cost["warnings"], cost["total_cpu_s"], cost["max_worker_mib"]) == (2, 2.5, 16.)


def test_paired_direction_counts_discordance_and_shared_draws(rows):
    for r in rows:
        if r["setting"] == "balanced_wide_1_gamma" and r["split"] == "null":
            r["p"] = [1., .05, .05, .05, .05][r["rep"]]
    result = scores.analyze(rows)
    a, b = [r for r in result["paired"] if r["split"] == "null" and r["rule"] == "native"]
    assert (a["left_only"], a["right_only"], a["diff"]) == (2, 1, .2)
    assert (a["lo"], a["hi"]) == (b["lo"], b["hi"])
    left = binomtest(2, 5).proportion_ci(1-.05/4)
    right = binomtest(1, 5).proportion_ci(1-.05/4)
    assert (a["simultaneous_lo"], a["simultaneous_hi"]) == pytest.approx(
        (left.low - right.high, left.high - right.low))


def test_zero_reference_cutoff_cannot_reject_even_with_missing_evaluation(rows):
    for r in rows:
        if r["split"] == "reference":
            r["p"] = 0.
        elif r["split"] == "positive":
            r.update(p=None, status="ValueError")
    rates = scores.analyze(rows)["rates"]
    matched = next(r for r in rates if r["split"] == "positive" and r["rule"] == "matched")
    assert matched["rate"] is None
    assert matched["cutoff"] == matched["worst_low"] == matched["worst_high"] == 0.


def test_incomplete_reference_and_evaluation_are_bounded_separately(rows):
    for r in rows:
        if r["omega"] == .4 and r["setting"] == "empirical" and r["rep"] < 2:
            if r["split"] in ("reference", "negative"):
                r.update(p=None, status="ValueError")
    tables = scores.analyze(rows)
    rates = {(r["rule"], r["split"]): r for r in tables["rates"]
             if r["omega"] == .4 and r["setting"] == "empirical"}
    assert rates["native", "null"]["rate"] == .6
    for key, bounds in [(("matched", "null"), (0., .8)), (("native", "negative"), (0., .4))]:
        row = rates[key]
        assert row["rate"] is row["lo"] is row["hi"] is None
        assert (row["worst_low"], row["worst_high"]) == bounds
    pair = next(r for r in tables["paired"] if r["omega"] == .4 and r["rule"] == "matched")
    assert pair["diff"] is pair["lo"] is pair["hi"] is None


def test_require_unique_scheduled_answers_and_consistent_status(rows):
    for invalid in (rows[:-1], rows + [rows[0]], [dict(rows[0], rep=-1)] + rows[1:],
                    [dict(rows[0], p=np.nan)] + rows[1:], [dict(rows[0], status="error")] + rows[1:]):
        with pytest.raises(ValueError):
            scores.analyze(invalid)
