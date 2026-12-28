from dataclasses import replace

import pytest

from extension.build_method_profiles import (
    Cell, omission_label, power_grade, rank_evidence, read_csv, reference_differences,
    render, stability_rows,
)


def cell(method, outcome, rate, completed=100):
    return Cell("test", "", "Continuous", "fixture", 200, method, outcome, "",
                "calibrated", 100, completed, rate, None, None)


def test_power_compares_families_and_excludes_failed_or_oracle_rows():
    rates = {"a1": .8, "a2": .9, "b": .2, "c": .5, "failed": .9, "oracle": .95}
    families = {"a1": "a", "a2": "a", "b": "b", "c": "c", "failed": "d", "oracle": "e"}
    nulls = [cell(method, "null", .05) for method in rates]
    alts = [cell(method, "dependence", value, 99 if method == "failed" else 100)
            for method, value in rates.items()]
    differences = reference_differences(nulls + alts, families, {"oracle"})
    assert len(differences) == 4
    assert differences[alts[0].key] == pytest.approx(.30)
    assert differences[alts[2].key] == pytest.approx(-.30)
    assert differences[alts[3].key] == 0


def test_inclusive_power_boundaries_and_minimum_coverage():
    margin = .7 - .6
    assert power_grade([margin, margin]) == "Strong"
    assert power_grade([-margin, -margin]) == "Weak"
    assert power_grade([-margin, margin]) == "Variable"
    assert power_grade([margin]) == "—"


def test_omissions_count_only_contributing_designs_and_separate_lost_grades():
    base = dict(method="demo", input_type="Mixed")
    row = dict(base, observed_power_grade="Variable", power_comparisons="3", power_designs="2")
    rows = [dict(base, omitted_design=name, power_comparisons=str(n), power_grade=grade)
            for name, n, grade in [("native_only", 3, "Variable"), ("a", 2, "Standard"), ("b", 1, "—")]]
    result = stability_rows([row], rows)["demo", "Mixed"]
    assert result["omissions"] == {"a": "Standard", "b": "—"}
    assert omission_label(result) == "1/2 changed<br>1/2 unrated"
    for broken in (rows[:-1], rows + [rows[1]], [*rows[:2], dict(rows[2], power_comparisons="2")]):
        with pytest.raises(ValueError):
            stability_rows([row], broken)


def test_design_sensitivity_in_the_overall_guide():
    ratings = stability_rows(read_csv("results/rating-stability/stability.csv"),
                             read_csv("results/rating-stability/omit-design.csv"))
    graded = [r for (_, scope), r in ratings.items() if scope == "All" and r["observed_power_grade"] != "—"]
    frequent = [r for r in graded if float(r["power_same_grade"]) >= .80 and int(r["power_designs"]) >= 2]
    assert (len(graded), len(frequent)) == (29, 7)
    retained = {r["method"]: r["observed_power_grade"] for r in frequent
                if set(r["omissions"].values()) == {r["observed_power_grade"]}}
    assert retained == {"gcm_linear": "Standard", "g2_stratified_asymptotic": "Standard"}
    assert all(r["observed_power_grade"] == "Variable" and set(r["omissions"].values()) == {"Variable", "Standard"}
               for r in frequent if r["method"] not in retained)
    assert omission_label(ratings["gfcm_author", "All"]) == "1/14 changed"
    assert omission_label(ratings["gfcm_author", "Mixed"]) == "2/5 changed"
    assert omission_label(ratings["gcm_linear", "All"]) == "3/3 same"
    assert omission_label(ratings["ciml_author", "Mixed"]) == "1/1 unrated"


def test_rank_evidence_only_replaces_calibrated_network_rows_on_identical_draw_counts():
    standalone = cell("a", "null", .05)
    original = replace(standalone, source="External networks")
    native = replace(original, mode="native", rate=.169)
    ranked = replace(original, rate=0.)
    cells = [standalone, native, original]
    assert rank_evidence(cells, [ranked]) == [standalone, native, ranked]
    for wrong in ([], [ranked, ranked], [replace(ranked, completed=99)],
                  [replace(ranked, method="b")], [replace(ranked, panel="Mixed")]):
        with pytest.raises(ValueError, match="network"):
            rank_evidence(cells, wrong)


def test_all_profiles_rebuild_byte_for_byte(tmp_path):
    from extension.build_method_profiles import GUIDE

    configs, profiles, evidence = render(tmp_path)
    assert configs > profiles > 0 and evidence > configs
    expected = {p.name for p in GUIDE.iterdir() if p.suffix in {".md", ".csv"}}
    assert {p.name for p in tmp_path.iterdir()} == expected
    for name in expected:
        assert (tmp_path / name).read_bytes() == (GUIDE / name).read_bytes()
