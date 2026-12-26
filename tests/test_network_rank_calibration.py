import pytest

from extension.calibrate_networks import calibration_rows
from extension.network_rank_calibration import evaluate_ranks, rank_rows, trials_from_cross_fitted


def test_inclusive_rank_excludes_boundary_ties_and_preserves_scheduled_denominator():
    reference = [.05, .1, .1] + [.9] * 16
    pvalues = [.02, .05, .1, None]
    outcome = evaluate_ranks(pvalues, .05, reference)
    # The first p-value has rank 1/20, while the first tie has rank 2/20.
    assert outcome.calibrated == 1
    assert outcome.scheduled == 4
    assert outcome.valid == 3
    assert outcome.native == 2


def test_healthcare_pattern_separates_the_two_policies():
    floor = 4.9960036108132044e-15
    rows = [dict(null_p=[floor] * 18 + [.4] * 174, alt_p=[floor / 2, floor, .5])] * 2
    rank = list(rank_rows({}, rows, .05))
    boundary = list(calibration_rows({}, rows, .05))
    assert rank[-1]["calibrated_type_i_valid_rate"] == 0
    assert rank[-1]["calibrated_power_valid_rate"] == pytest.approx(1 / 3)
    assert boundary[-1]["calibrated_type_i_valid_rate"] == pytest.approx(.05)
    assert boundary[-1]["calibrated_power_valid_rate"] == pytest.approx((1 + .05 * 192 / 18) / 3)


def test_incomplete_reference_disables_its_half_and_the_pooled_calibration():
    rows = [dict(null_p=[.25] * 18 + [None], alt_p=[.01]),
            dict(null_p=[.25] * 19, alt_p=[.01, None])]
    first, second, pooled = rank_rows(dict(case="test", n=100, method="ci"), rows, .05)
    assert first["reference_null_scheduled"] == 19
    assert first["reference_null_valid"] == 18
    assert not first["calibration_available"]
    assert second["calibration_available"]
    assert second["calibrated_power_valid_rate"] == 1
    assert not pooled["calibration_available"]
    nulls, alts = trials_from_cross_fitted([first, second, pooled])
    assert nulls["External networks", "test", 100, "ci"].rate is None
    alt = alts["External networks", "test", 100, "fixed query bank", None, "ci"]
    assert (alt.attempted, alt.completed, alt.rate) == (3, 2, None)
