from collections import Counter
from itertools import combinations
from math import comb

import pytest

from extension import grade_counts as study
from extension.build_method_profiles import power_grade


@pytest.mark.parametrize("values", [
    [-.10, .10, .10, -.10, .04, .06, 0],
    [-.3, -.21, -.16, -.08, -.04, .09, .17, .19],
    [-.15, -.05, .05, .15, .2, 0],
    [.0, .0, .0, .0],
    [-.1 + 1e-13, .1 - 1e-13, .099, .138, .062, .1 - 2e-12],
])
def test_exact_grade_counts_match_direct_enumeration(values):
    for k in range(2, len(values) + 1):
        expected = Counter(power_grade(group) for group in combinations(values, k))
        assert study.grade_counts(values, k) == {g: expected[g] for g in study.GRADES}


def test_reject_invalid_subsets():
    for values, k in (([.1], 1), ([.1, .2], 3), ([.1, float("nan")], 2)):
        with pytest.raises(ValueError):
            study.grade_counts(values, k)


def test_full_panel_and_screened_baseline():
    rows, summary = study.analyze()
    assert len(rows) == summary["graded"] == 29
    assert summary["switches"] == 13 and summary["to_variable"] == 10
    assert summary["from_variable"] == 0
    assert summary["expected_switches"] == pytest.approx(sum(r["p_switch"] for r in rows))
    assert summary["expected_to_variable"] == pytest.approx(sum(
        r["p_variable"] for r in rows if r["screened"] != "Variable"))
    for row in rows:
        assert row["subsets"] == comb(row["complete_comparisons"], row["screened_comparisons"])
        assert sum(row["p_" + g.lower()] for g in study.GRADES) == pytest.approx(1)
        if row["subsets"] == 1:
            assert row["p_" + row["complete"].lower()] == 1
        assert row["p_" + row["fixed_conditions"].lower()] > 0
