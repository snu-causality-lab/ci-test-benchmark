import pytest

from extension.high_dimensional import compare, table


def test_two_upper_bounds_use_distinct_sample_sizes():
    row = compare("shared", 100, "cl_median_xy", 58, 12)
    assert row["reinforcement_upper"] == pytest.approx(.03730546)
    assert row["curved_upper"] == pytest.approx(.08534822)
    assert row["both_upper_at_most_10pct"]
    # Both observed fractions are below 10%, yet either upper limit can exceed it.
    for linear, curved in [(190, 12), (58, 21)]:
        assert not compare("shared", 100, "method", linear, curved)["both_upper_at_most_10pct"]


def test_two_null_comparison_preserves_coverage_and_selection():
    rows = table()
    shared = [r for r in rows if r["panel"] == "shared"]
    assert len({(r["method"], r["dz"]) for r in shared}) == len(shared) == 21
    assert [(r["method"], r["dz"]) for r in shared if r["both_upper_at_most_10pct"]] == [
        ("cl_median_xy", 100)]
    all_settings = [r for r in rows if r["panel"] == "equal_grid"]
    assert len(all_settings) == 36
    assert [(r["method"], r["dz"]) for r in all_settings if r["both_upper_at_most_10pct"]] == [
        ("cl_median_xy", 100)]
    selected = [r for r in rows if r["panel"] == "selected_kci"]
    assert len(selected) == 22 and {r["dz"] for r in selected} == {100}
    retained = [r for r in selected if r["both_upper_at_most_10pct"]]
    assert len(retained) == 13
    assert [r["method"] for r in retained if max(r["cancellation_power"], r["reinforcement_power"]) > .003] == [
        "cl_median_xy"]
