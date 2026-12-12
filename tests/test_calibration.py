import pytest

from ci_benchmark.calibration import null_diagnostics, summarize


def test_null_diagnostics_distinguishes_cdf_excess_and_conservatism():
    zero = null_diagnostics([0, 0, 0])
    one = null_diagnostics([1, 1, 1])
    assert zero["max_cdf_excess_over_uniform"] == 1
    assert zero["max_cdf_deficit_below_uniform"] == 0
    assert one["max_cdf_deficit_below_uniform"] == 1
    assert one["max_cdf_excess_over_uniform"] == 0
    assert null_diagnostics([])["fraction_at_zero"] is None


def test_reference_floor_includes_ties_and_requires_complete_reference():
    rows = {
        0: {"status": "ok", "pvalue": "0"},
        1: {"status": "ok", "pvalue": "0"},
        2: {"status": "ok", "pvalue": "0.99"},
    }
    reference = dict(rows)
    groups = {
        ("case", "null", "null", 0.0, "method"): rows,
        ("case", "reference", "null", 0.0, "method"): reference,
    }
    summary = list(summarize(groups))[0]
    assert summary["matched_p_if_raw_p_is_zero"] == pytest.approx(0.75)
    assert summary["evaluation_min_matched_p"] == pytest.approx(0.75)
    assert summary["reference_count_at_min"] == 2
    reference[2] = {"status": "timeout", "pvalue": ""}
    assert list(summarize(groups))[0]["matched_p_if_raw_p_is_zero"] is None
    # A discrete test's smallest reported p-value can be above zero.
    reference[0] = rows[0] = {"status": "ok", "pvalue": "0.005"}
    reference[1] = rows[1] = {"status": "ok", "pvalue": "0.005"}
    reference[2] = rows[2]
    summary = list(summarize(groups))[0]
    assert summary["matched_p_if_raw_p_is_zero"] == pytest.approx(0.25)
    assert summary["evaluation_min_matched_p"] == pytest.approx(0.75)
