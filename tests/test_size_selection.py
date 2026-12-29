from math import isclose

import numpy as np
import pytest
from scipy.stats import betabinom

from extension import size_selection as selection


@pytest.mark.parametrize("m,n", [(100, 160), (240, 240), (320, 400), (1000, 1000), (19, 81)])
def test_exclusion_matches_beta_binomial_tails(m, n):
    result = selection.ideal(m, n)
    k = (m + 1) // 20
    lo, hi = (n + 39) // 40, 3 * n // 40
    dist = betabinom(n, k, m + 1 - k)
    assert (result["rank"], result["minimum"], result["maximum"]) == (k, lo, hi)
    assert isclose(result["ideal_excluded"], dist.cdf(lo - 1) + dist.sf(hi), abs_tol=1e-10)


def test_tie_checks_include_both_sides_of_the_boundary():
    refs = np.arange(1, 40) / 100
    null = np.array([.001, .011, .04, .04])
    alt = np.array([.001, .02, .03, .05])
    assert selection.tied(refs, null, .02) is False
    assert selection.tied(refs, alt, .02) is True
    refs[2] = .02
    assert selection.tied(refs, null, .02) is True


def test_network_ties_use_only_opposite_fold_cutoffs():
    null = np.array([[.1, .2], [.2, .3], [.3, .4], [.4, .5]])
    boundary = np.array([[.5], [.1], [.5], [.1]])
    assert not selection.boundary_tie(None, null, null, boundary)
    alt = null.copy()
    alt[3, 0] = .1
    assert selection.boundary_tie(None, null, alt, boundary)


def test_separate_completion_attained_size_and_ties():
    for size in (.025, .075):
        flags = selection.policies(True, size, True)
        assert flags["screened"] and flags["complete"] and not flags["no_cutoff_ties"]
    flags = selection.policies(True, .01, False)
    assert not flags["screened"] and flags["complete"] and flags["no_cutoff_ties"]
    assert not any(selection.policies(False, .05, False).values())


def test_grade_comparator_does_not_reward_duplicate_configurations():
    estimates = dict(a=.8, b=.6, c=.1, d=.5)
    groups = dict(a="A", b="A", c="C", d="D")
    assert selection.differences(estimates, groups) == pytest.approx(dict(a=.3, b=.1, c=-.4, d=0))
    assert selection.differences(dict(a=.8, b=.6, c=.1), groups) == {}


def test_published_contrasts_use_same_cases_and_direction_as_panel_means():
    from extension.build_method_profiles import read_csv

    prefix = "results/size-selection/"
    panels = {(r["panel"], r["effect"], r["rule"], r["method"]): r
              for r in read_csv(prefix + "panel-power.csv")}
    contrasts = read_csv(prefix + "challenge-paired.csv")
    assert len(contrasts) == 60
    for row in contrasts:
        key = "challenge-" + row["panel"], row["effect"], row["rule"]
        a = panels[*key, row["method"]]
        b = panels[*key, row["baseline"]]
        assert row["retained"] == a["retained"] == b["retained"]
        assert float(row["diff"]) == pytest.approx(float(a["mean_power"]) - float(b["mean_power"]))
        assert int(row["empty"]) == ({"continuous": 148, "categorical": 1013, "mixed": 995}[row["panel"]]
                                     if row["rule"] == "screened" else 0)


def test_independent_check_detects_false_eligibility_and_order_ties(tmp_path):
    from extension import check_size_selection as check

    assert check.rank_rate([([.1] * 19, [.01, .1])]) == (.5, True)
    sample = tmp_path / "grades.csv"
    sample.write_text("id,screened\na,True\n")
    with pytest.raises(ValueError, match="screened"):
        check.verify(sample, "id", {("a",): dict(screened=False)})


def test_published_tables_match_recorded_hashes():
    path = selection.guide.ROOT / "results/size-selection"
    for name in ("challenge-diagnostics.json", "summary.json", "independent.json"):
        receipt = selection.inputs.read(path / name)
        for table, pin in receipt["tables"].items():
            assert selection.digest(path / table) == pin
