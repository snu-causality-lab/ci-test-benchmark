"""Small counterexamples for the independent KCI table replay."""

import pytest

from extension.check_kci_tables import compare, decisions, estimates


def test_tied_spectral_rank_and_denominators(tmp_path):
    # With 19 references the add-one test admits only p below the sample minimum.
    row = estimates([.001, .002, None], [.002] * 19, .05)
    assert row["native_rate"] == 1 and row["rank_rate"] == .5
    assert row["rank_rejected"] == 1
    assert row["rank_worst_low"] == 1 / 3 and row["rank_worst_high"] == 2 / 3
    path = tmp_path / "rates.csv"
    path.write_text("method,rank_rate\nspectral,1.0\n")
    with pytest.raises(ValueError, match="rank_rate"):
        compare(path, ("method",), {("spectral",): {"rank_rate": row["rank_rate"]}})
    partial = estimates([.001, None], [None] + [.002] * 18, .05)
    assert partial["native_rejected"] == 1 and partial["rank_rejected"] is None


def test_manifest_order_and_no_tuning_on_evaluation(tmp_path):
    plan = dict(methods=["base", "z", "a"], band=[.025, .075], alpha=.05)
    data = {}
    for m in plan["methods"]:
        data[0, m, "dev_null"] = [.05] + [1.] * 19
        data[0, m, "dev_local_3"] = [.01, 1.]
        data[0, m, "dev_localized"] = [.01]
    data[0, "base", "dev_null"][1] = 0
    data[0, "base", "dev_local_3"][1] = 0
    data[0, "a", "local_3"] = [0.] * 240
    choices = decisions(plan, 0, data)
    assert choices["z"]["chosen"] and choices["z"]["dev_power"] == 2 / 3
    assert not choices["base"]["eligible"] and not choices["a"]["chosen"]
    path = tmp_path / "selection.csv"
    path.write_text("method,chosen\nz,False\n")
    with pytest.raises(ValueError, match="chosen"):
        compare(path, ("method",), {("z",): {"chosen": choices["z"]["chosen"]}})
    for m in ("z", "a"):
        data[0, m, "dev_localized"] = [None]
    fallback = decisions(plan, 0, data)
    assert fallback["base"]["chosen"] and all(row["fallback"] for row in fallback.values())
