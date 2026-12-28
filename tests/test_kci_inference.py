"""Fixed p-values separate tuning and inference from kernel computation."""

import numpy as np
import pytest

from extension.kci_inference import analyze


@pytest.fixture
def inputs():
    counts = {"dev_null": 160, "dev_local_3": 80, "dev_localized": 80, "reference": 240,
              "null": 240, "local_1.5": 240, "local_3": 240, "localized": 240}
    plan = dict(methods=["base", "wide", "spectral"], pairs=[["wide", "base"], ["spectral", "wide"]],
                alpha=.05, band=[.025, .075], seed=912, bootstrap=39, counts=counts)
    data = {(m, split): np.ones(n) for m in plan["methods"] for split, n in counts.items()}
    for method in plan["methods"]:
        data[method, "dev_null"][:8] = .05
        data[method, "reference"] = np.arange(1, 241) / 240
        for split in ("null", "local_1.5", "local_3", "localized"):
            data[method, split][:12] = .01
    return plan, data


def test_dev_only_selection_inclusive_band_and_manifest_tie(inputs):
    plan, data = inputs
    data["base", "dev_null"][:13] = 0
    data["base", "dev_local_3"][:] = 0
    data["wide", "dev_null"][4:8] = 1
    data["wide", "dev_localized"][:20] = .05
    data["spectral", "dev_null"][:12] = 0
    data["spectral", "dev_local_3"][:20] = 0
    data["spectral", "local_3"][:] = 0
    report = analyze(plan, 0, data)
    decisions = report["selection"]
    assert [r["eligible"] for r in decisions] == [False, True, True]
    assert [r["chosen"] for r in decisions] == [False, True, False]
    assert decisions[1]["dev_power"] == 20 / 160
    assert all(not r["fallback"] for r in decisions)
    assert {r["method"] for r in report["rates"] if r["chosen"]} == {"wide"}
    assert len(report["paired"]) == 4 * 3
    pair = next(r for r in report["paired"] if r["control"] == "wide" and r["split"] == "local_3")
    assert pair["native_diff"] == pytest.approx(.95)
    assert pair["rank_diff"] == pytest.approx(.95)


def test_inclusive_ties_and_shared_two_stage_resampling(inputs):
    plan, data = inputs
    for method in plan["methods"]:
        data[method, "local_3"][:] = .05  # Equal to reference order statistic 12.
    report = analyze(plan, 1, data)
    cell = next(r for r in report["rates"] if r["split"] == "local_3")
    assert cell["native_rate"] == 1 and 0 < cell["native_rate_lo"] < 1
    assert cell["rank_rate"] == 0
    # Only the reference can make the cutoff change on a constant alternative.
    assert cell["rank_rate_hi"] > 0
    for row in report["paired"]:
        for mode in ("native", "rank"):
            assert row[mode + "_diff_lo"] == row[mode + "_diff_hi"] == 0


def test_failures_and_fallback(inputs):
    plan, data = inputs
    for method in plan["methods"]:
        data[method, "dev_localized"][0] = np.nan
    data["wide", "null"][0] = np.nan
    data["spectral", "reference"][0] = np.nan
    report = analyze(plan, 2, data)
    assert all(r["fallback"] and not r["eligible"] for r in report["selection"])
    assert [r["method"] for r in report["selection"] if r["chosen"]] == ["base"]
    rates = {(r["method"], r["split"]): r for r in report["rates"]}
    partial = rates["wide", "null"]
    assert partial["native_rate"] == 11 / 239
    assert partial["rank_worst_low"] == 11 / 240 and partial["rank_worst_high"] == 12 / 240
    assert not rates["wide", "local_3"]["native_eligible"]
    rank = rates["spectral", "local_3"]
    assert rank["native_eligible"] and not rank["rank_eligible"]
    assert rank["rank_rate"] is rank["rank_rate_lo"] is rank["rank_worst_low"] is None
    assert all(r["rank_diff"] is None for r in report["paired"] if r["split"] == "null")
    assert all(r["native_diff"] is None for r in report["paired"]
               if r["split"] == "null" and "wide" in (r["method"], r["control"]))


def test_invalid_pvalues_and_unpaired_lengths_fail_closed(inputs):
    plan, data = inputs
    data["base", "null"][0] = 1.01
    with pytest.raises(ValueError):
        analyze(plan, 3, data)
    data["base", "null"] = np.ones(239)
    with pytest.raises(ValueError):
        analyze(plan, 3, data)
