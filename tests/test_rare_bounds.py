import json
from itertools import product

import pytest
from scipy.stats import binomtest

from extension import rare_bounds as bounds


def trial(p=.5, status="ok", **changes):
    return dict(dict(p=p, status=status, cpu_s=.25, wall_s=.5, peak_mib=32., warnings=0), **changes)


def panel():
    return {(method, split, n, design): [trial()] * count
            for method in "abcdef" for split, count in (("null", 500), ("alternative", 300))
            for n in (160, 256) for design in ("balanced", "rare")}


def test_rare_rates_preserve_failures_costs_and_boundary():
    calls = panel()
    calls["a", "null", 160, "rare"][:5] = [
        trial(.05), trial(.050001), trial(None, "small_stratum", warnings=2, peak_mib=48., cpu_s=1.),
        trial(None, "variance", wall_s=2.), trial(None, "small_stratum", warnings=1),
    ]
    calls["a", "null", 160, "balanced"][:2] = [trial(.04), trial(None, "variance")]
    calls["f", "alternative", 256, "rare"] = [trial(None, "variance")] * 300
    rates, contrasts = bounds.analyze(calls)
    assert len(rates) == 48 and len(contrasts) == 24
    assert sum(row["scheduled"] for row in rates) == 19200
    json.dumps([rates, contrasts], allow_nan=False)
    rows = {(r["method"], r["split"], r["n"], r["design"]): r for r in rates}
    row = rows["a", "null", 160, "rare"]
    assert (row["completed"], row["rejected"], row["failures"]) == (497, 1, 3)
    assert json.loads(row["failure_counts"]) == {"small_stratum": 2, "variance": 1}
    assert row["complete_case_rate"] == 1/497 and row["failure_rate"] == 3/500
    assert (row["lower"], row["upper"]) == (1/500, 4/500)
    assert (row["warnings"], row["warned_calls"], row["max_peak_mib"]) == (3, 2, 48.)
    assert (row["median_cpu_s"], row["total_cpu_s"]) == (.25, 125.75)
    assert (row["median_wall_s"], row["total_wall_s"]) == (.5, 251.5)
    missing = rows["f", "alternative", 256, "rare"]
    assert missing["complete_case_rate"] is None
    assert (missing["lower"], missing["upper"]) == (0., 1.)
    contrast = next(r for r in contrasts if (r["method"], r["split"], r["n"]) == ("a", "null", 160))
    assert (contrast["lower"], contrast["upper"], contrast["failure"]) == (-1/500, 3/500, 2/500)
    for name, plus, minus in (("lower", 0, 1), ("upper", 3, 0), ("failure", 3, 1)):
        assert (contrast[name+"_rare_only"], contrast[name+"_balanced_only"]) == (plus, minus)
        pos, neg = (binomtest(k, 500).proportion_ci(confidence_level=1-.05/144) for k in (plus, minus))
        assert contrast[name+"_lo"] == pytest.approx(pos.low - neg.high, abs=1e-10)
        assert contrast[name+"_hi"] == pytest.approx(pos.high - neg.low, abs=1e-10)


def test_rare_bounds_are_attainable_even_with_paired_failures():
    calls = panel()
    rare, balanced = [None, 1, None, 0], [None, 0, 1, None]
    for design, decisions in (("rare", rare), ("balanced", balanced)):
        calls["a", "alternative", 256, design][:4] = [
            trial(None, "failed") if x is None else trial(.01 if x else .9) for x in decisions
        ]
    _, contrasts = bounds.analyze(calls)
    row = next(r for r in contrasts if (r["method"], r["split"], r["n"]) == ("a", "alternative", 256))
    # Enumerate the 16 completions of the four missing decisions independently.
    values = [(sum(r) - sum(b))/300
              for r in product(*[(0, 1) if x is None else (x,) for x in rare])
              for b in product(*[(0, 1) if x is None else (x,) for x in balanced])]
    assert (row["lower"], row["upper"]) == (min(values), max(values))
    assert (row["failure_rare_only"], row["failure_balanced_only"]) == (1, 1)


def test_rare_intervals_use_pairing_and_include_zero_discordance_uncertainty():
    calls = panel()
    for design in ("rare", "balanced"):
        calls["a", "null", 160, design][0] = trial(.03)
    calls["b", "null", 160, "rare"][0] = trial(.03)
    calls["b", "null", 160, "balanced"][1] = trial(.03)
    calls["a", "alternative", 160, "balanced"] = [trial(0.)] * 300
    _, contrasts = bounds.analyze(calls)
    rows = {(r["method"], r["split"], r["n"]): r for r in contrasts}
    paired, unpaired = (rows[m, "null", 160] for m in ("a", "b"))
    assert paired["lower"] == paired["upper"] == unpaired["lower"] == unpaired["upper"] == 0.
    radius = 1 - (.05/(2*144)) ** (1/500)
    for name in ("lower", "upper", "failure"):
        assert (paired[name+"_lo"], paired[name+"_hi"]) == pytest.approx((-radius, radius))
    assert unpaired["lower_hi"] > paired["lower_hi"]
    extreme = rows["a", "alternative", 160]
    assert extreme["lower_lo"] == extreme["upper_lo"] == -1.
    assert -1. < extreme["upper_hi"] < 0.


@pytest.mark.parametrize("record", [
    trial(None), trial(.2, "small_stratum"), trial(None, ""), trial(float("nan")), trial(-.1), trial(1.1),
    trial(warnings=-1), trial(warnings=.5), trial(cpu_s=float("inf")), trial(wall_s=-.5), trial(peak_mib=-1),
])
def test_rare_invalid_attempt(record):
    calls = panel()
    calls["a", "null", 160, "balanced"][0] = record
    with pytest.raises(ValueError):
        bounds.analyze(calls)


def test_rare_requires_full_schedule():
    calls = panel()
    calls["a", "null", 160, "balanced"].pop()
    with pytest.raises(ValueError):
        bounds.analyze(calls)
    del calls["a", "null", 160, "balanced"]
    with pytest.raises(ValueError):
        bounds.analyze(calls)
