from hashlib import sha256

import pytest

from extension.network_rank_calibration import PANEL_KEYS, POLICIES, ROOT
from extension.replay_network_panels import csv_bytes, read_calibration, run, shared_power


def test_published_panel_tables_rebuild_without_raw_shards(tmp_path):
    source = ROOT / "results/networks/rank-calibration"
    dest = tmp_path / "panels"
    run(source, dest)
    for name in (*PANEL_KEYS, "shared_power.csv"):
        assert (dest / name).read_bytes() == (source / name).read_bytes()


def test_shared_power_uses_shared_conditions_and_equal_network_weights():
    def cells(powers, keep):
        return [dict(panel="p", case=case, population=case, n=n, method="a",
                     retained=retained, calibrated_power=power)
                for (case, n), power, retained in zip(
                    (("one", 100), ("one", 200), ("two", 100), ("two", 200)), powers, keep, strict=True)]

    panels = {
        POLICIES[0]: {"method_cells.csv": cells((.2, .4, .8, .9), (True,) * 4)},
        POLICIES[1]: {"method_cells.csv": cells((.1, .3, .6, .7), (True, True, True, False))},
    }
    row, = shared_power(panels)
    assert row["shared_conditions"] == 3
    assert row["shared_networks"] == 2
    assert row["fractional_boundary_power_pct"] == 55
    assert row["inclusive_rank_power_pct"] == 40
    assert row["inclusive_minus_fractional_pp"] == -15


def test_calibration_hash_and_schedule_are_checked(tmp_path):
    path = tmp_path / "calibration.csv"
    plan = {"cases": [{"id": "case", "panel": "p"}], "n": [100], "panels": {"p": ["a"]}}
    rows = [dict(policy=policy, case="case", panel="p", n=100, method="a", split=split,
                 type_i_scheduled=10, type_i_valid=10, calibrated_type_i_valid_rate=.05,
                 power_scheduled=10, power_valid=10, calibrated_power_valid_rate=.4)
            for policy in POLICIES for split in ("even_to_odd", "odd_to_even", "cross_fitted")]
    content = csv_bytes(rows)
    path.write_bytes(content)
    receipt = dict(tables_sha256={"calibration.csv": sha256(content).hexdigest()},
                   calibration_rows={policy: 3 for policy in POLICIES})
    result = read_calibration(path, plan, receipt)
    assert all(len(cross_fitted) == 1 and cross_fitted[0]["n"] == 100
               for cross_fitted in result.values())

    incomplete = csv_bytes(rows[:-1])
    path.write_bytes(incomplete)
    with pytest.raises(ValueError, match="digest"):
        read_calibration(path, plan, receipt)
    receipt["tables_sha256"]["calibration.csv"] = sha256(incomplete).hexdigest()
    with pytest.raises(ValueError, match="Incomplete"):
        read_calibration(path, plan, receipt)
