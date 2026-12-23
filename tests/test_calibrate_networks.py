"""Checks for exact empirical calibration and held-out evaluation."""

import pytest

from extension import calibrate_networks as calibration


def test_reference_ties_hit_the_target_in_expectation():
    reference = [.01, .05, .05, .05, .7, None]
    boundary = calibration.threshold(reference, .4)
    assert boundary == calibration.Boundary(.05, 1 / 3, 1, 3)
    assert calibration.evaluate(reference, .4, boundary).calibrated == pytest.approx(2)
    held_out = calibration.evaluate([.01, .05, .051, None], .05, boundary)
    stats = calibration.describe("power", held_out)
    assert stats["power_failed"] == 1
    assert stats["native_power_valid_rate"] == pytest.approx(2 / 3)
    assert stats["calibrated_power_valid_rate"] == pytest.approx(4 / 9)
    assert stats["calibrated_power_missing_low"] == pytest.approx(1 / 3)
    assert stats["calibrated_power_missing_high"] == pytest.approx(7 / 12)


def test_calibration_excludes_evaluation_nulls_from_reference():
    rows = [
        dict(null_p=[.001] * 10, alt_p=[.01]),
        dict(null_p=[.2] * 10, alt_p=[.01]),
    ]
    primary, reverse, pooled = calibration.calibration_rows({}, rows, .05)
    assert primary["cutoff"] == .001
    assert primary["tie_fraction"] == .05
    assert primary["calibrated_type_i_valid_rate"] == 0
    assert primary["calibrated_power_valid_rate"] == 0
    assert reverse["cutoff"] == .2
    assert reverse["calibrated_type_i_valid_rate"] == 1
    assert reverse["calibrated_power_valid_rate"] == 1
    assert pooled["calibrated_type_i_valid_rate"] == .5
    assert pooled["calibrated_power_valid_rate"] == .5


def test_missing_reference_prevents_calibration_but_not_native_estimates():
    rows = [dict(null_p=[None], alt_p=[.01]), dict(null_p=[.01], alt_p=[.5])]
    primary, reverse, pooled = calibration.calibration_rows({}, rows, .05)
    assert not primary["calibration_available"]
    assert primary["native_type_i_valid_rate"] == 1
    assert primary["calibrated_type_i_missing_low"] is None
    assert reverse["calibration_available"]
    assert reverse["calibrated_type_i_valid_rate"] is None
    assert reverse["calibrated_type_i_missing_low"] == 0
    assert reverse["calibrated_type_i_missing_high"] == 1
    assert not pooled["calibration_available"]
    assert pooled["native_type_i_valid_rate"] == 1
