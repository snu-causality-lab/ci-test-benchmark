from dataclasses import replace

import pytest

from extension.build_method_profiles import (
    Cell, GUIDE, challenge_followups, challenge_nulls, native_sources, omission_label, paired_nulls,
    power_grade, rank_evidence, read_csv, reference_differences, render, screening_rows, stability_rows,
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


def test_screening_comparison_checks_each_historical_grade_and_count():
    base = dict(method="demo", input_type="All", observed_power_grade="Weak", power_comparisons="2")
    ratings = {("demo", "All"): base}
    row = dict(method="demo", input_type="All", screened="Weak", screened_comparisons="2",
               complete="Standard", complete_comparisons="4")
    joined = screening_rows(ratings, [row])
    assert joined["demo", "All"]["complete"] == "Standard"
    for broken in ([], [row, row], [dict(row, input_type="Continuous")],
                   [dict(row, screened="Variable")], [dict(row, screened_comparisons="3")],
                   [dict(row, complete_comparisons="1")], [dict(row, complete="—")],
                   [dict(row, complete="Unknown")]):
        with pytest.raises(ValueError):
            screening_rows(ratings, broken)


def test_guide_separates_changed_power_grades_from_newly_rated_tests():
    guide = (GUIDE / "README.md").read_text(encoding="utf-8")
    assert "13 of 29" in guide and "all 4 Weak" in guide
    assert guide.count("**No screen") == 13
    assert "With screen · Unrated [1]<br>No screen · Standard [4]" in guide
    split = (GUIDE / "splitkci.md").read_text(encoding="utf-8")
    assert "With screen · Weak [4]" in split and "**No screen · Standard [8]**" in split
    gfcm = (GUIDE / "gfcm.md").read_text(encoding="utf-8")
    assert "**No screen · Variable [18]**" in gfcm and "No screen · Variable [60]" in gfcm


def test_historical_grades_show_stability_in_the_guide_and_profiles():
    guide = (GUIDE / "README.md").read_text(encoding="utf-8")
    section = guide.split("## Historical power grades")[1].split("## How to read the ratings")[0]
    rows = [line for line in section.splitlines() if line.startswith("| [")]
    assert len(rows) == 38
    assert sum("**Unstable grade** · With screen" in line for line in rows) == 27
    assert sum("**Passed both checks** · With screen" in line for line in rows) == 2
    assert all(("Stability untested" in line) == ("No screen · Unrated" not in line) for line in rows)
    assert all("**Unstable grade**" in line for line in rows if "With screen · Weak" in line)
    fast = (GUIDE / "fastkci.md").read_text(encoding="utf-8")
    assert "**Unstable grade** · With screen · Weak [2]" in fast
    assert "**No screen · Standard [4]** · Stability untested" in fast
    gfcm = (GUIDE / "gfcm.md").read_text(encoding="utf-8")
    assert "**Unstable grade** · With screen · Variable [51]<br>82.00% repeat<br>1/14 changed" in gfcm
    gcm = (GUIDE / "gcm.md").read_text(encoding="utf-8")
    assert "**Passed both checks** · With screen · Standard [15]" in gcm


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


def test_shared_nulls_require_the_complete_matched_panel():
    plan = dict(cases=[["linear", 100, 2]], panels={"continuous": ["a", "b"]},
                evaluation=20, alpha=.05)
    a = dict(case="0", family="linear", n="100", dz="2", panel="continuous", method="a",
             split="null", scheduled="20", completed="20", native_rate="0.05")
    b = dict(a, method="b", native_rate="0.25")
    rows = [b, dict(a, split="local_3", native_rate="1.0"), a]
    assert challenge_nulls(plan, rows) == {(0, "a"): .05, (0, "b"): .25}
    for broken in ([a], [a, b, b], [a, dict(b, method="c")], [a, dict(b, split="reference")],
                   [a, dict(b, completed="19")], [a, dict(b, panel="mixed")],
                   [a, dict(b, dz="3")], [a, dict(b, native_rate="nan")]):
        with pytest.raises(ValueError):
            challenge_nulls(plan, broken)


def test_followups_match_the_frozen_design_and_repeated_controls():
    plan = dict(cases=[["linear", 256, 2]], evaluation=20)
    frozen = {(0, "fisher_z"): .10, (0, "kci_rbf_median"): .25}
    row = dict(case="0", family="linear", n="256", dz="2", split="null", scheduled="20")
    base = dict(row, method="base", completed="20", native_rate="0.25", native_rejected="5")
    post = dict(base, method="cl_empirical", native_rate="0.15", native_rejected="3")
    control = dict(row, panel="continuous", marginal_rate="0.05", marginal_rejections="1",
                   adjusted_rate="0.1")
    assert challenge_followups(plan, frozen, [base, post], [control]) == ({0: .15}, {0: .05})
    for broken in ([post], [base], [base, post, post], [base, dict(post, dz="20")],
                   [base, dict(post, completed="19")], [base, dict(post, native_rejected="6")],
                   [dict(base, native_rate="0.3", native_rejected="6"), post]):
        with pytest.raises(ValueError):
            challenge_followups(plan, frozen, broken, [control])
    for broken in ([], [control, control], [dict(control, adjusted_rate="0.2")],
                   [dict(control, marginal_rate="0.1")], [dict(control, split="local_3")]):
        with pytest.raises(ValueError):
            challenge_followups(plan, frozen, [base, post], broken)


def test_guide_separates_matched_rates_from_historical_ratings():
    guide = (GUIDE / "README.md").read_text(encoding="utf-8")
    shared, configurations = guide.split("## Compare configurations")
    table, grades = configurations.split("## Historical power grades")
    assert "With screen" not in table and "With screen" in grades
    continuous, rest = shared.split("#### Linear nulls under both signs")
    paired, other = rest.split("### Categorical inputs")
    designs = [line for line in (continuous + other).splitlines() if line.startswith("| ") and "%" in line]
    assert len(designs) == 17 and sum(line.count("%") for line in designs) == 80 + 8 + 6 + 3
    split_rates = [line for line in paired.splitlines() if line.startswith("| ") and "%" in line]
    assert len(split_rates) == 9 and all(line.count("%") == 10 for line in split_rates)
    assert "8.80% / 8.60% | 12.40% / 12.95%" in paired and "11.03%–13.92%" in paired
    assert "4.55% / 57.40%" in paired and "0.65% / 7.15%" in paired
    assert "| Linear | 256 | 100 | 8.3% | 19.2% | 13.8% | 18.8% | 100.0% | 1.25% | 10.0% |" in shared
    assert "| Binary | 256 | 6 | 77.5% | 5.8% | 4.2% | 3.8% | 5.0% |" in shared
    assert "| Binary / binary | 256 | 4 | 7.9% | 3.8% | 6.7% | 8.3% | 15.0% |" in shared
    assert "54.2% |" in shared and "25.4% |" in shared and "results/sign-dimensions" in shared
    assert "Ignoring Z" in shared and "Post hoc" in shared and "results/sign-extension" in shared
    assert "○" not in table and "△" not in table
    ols, krr, dense = [next(line for line in table.splitlines() if suffix in line) for suffix in
                       ("gcm.md#gcm-linear)", "gcm.md#gcm-krr)", "kci.md#kci-rbf-median)")]
    assert "7.1–100.0%" in ols and "Network 3.8–7.3% [15]" in ols
    assert "5.4–36.7%" in krr and "Standalone 3.8–11.8% [8]" in krr
    assert "2.9–100.0%" in dense and "results/kci-dimension" in dense
    assert "Unmeasured" not in dense
    empirical = next(line for line in table.splitlines() if "kci.md#kci-causal-learn)" in line)
    assert "Post hoc" in empirical and "1.25–24.58%" in empirical and "[8]" in empirical
    kci = (GUIDE / "kci.md").read_text(encoding="utf-8")
    assert "1.25–24.58% across 8 continuous settings" in kci
    assert "results/kci-dimension/rates.csv" in kci
    gcm = (GUIDE / "gcm.md").read_text(encoding="utf-8")
    assert "○ [15] †<br>31.60% repeat" in gcm and "× [8]<br>98.95% repeat" in gcm
    assert "README.md#continuous-inputs" in gcm
    gfcm = (GUIDE / "gfcm.md").read_text(encoding="utf-8")
    assert "| All |" in gfcm and "Variable [51]<br>82.00% repeat<br>1/14 changed" in gfcm


def test_sign_ranges_are_configuration_specific():
    guide = (GUIDE / "README.md").read_text(encoding="utf-8")
    table = guide.split("## Compare configurations")[1].split("## Historical power grades")[0]
    paired = [line for line in table.splitlines() if "[Paired " in line]
    assert len(paired) == 7
    for name in ("gfcm", "ffci"):
        text = (GUIDE / f"{name}.md").read_text()
        assert text.count("**Paired linear nulls.**") == 1
        assert "results/sign-defaults/rates.csv" in text
    spans = {"fisher-z": "4.90–5.40%", "gcm-linear": "5.15–13.10%", "gcm-krr": "5.85–14.65%",
             "rcot-causal-learn": "6.10–48.55%", "kci-causal-learn": "0.65–20.05%"}
    for key, span in spans.items():
        row = next(line for line in paired if f"#{key})" in line)
        assert f"[Paired {span}](#linear-nulls-under-both-signs) [10]" in row
    assert "57.40%" not in table
    kci = (GUIDE / "kci.md").read_text(encoding="utf-8")
    assert kci.count("**Paired linear nulls.**") == 1
    assert "Sensitivity 3.25–6.75%" in table and "5.20% / 4.75%" in table
    assert "93.5% versus 10.0%" in kci and "36 of 58" in kci
    assert "| Near cancellation | 8.80% | 12.40% | 19.40% | 7.65% | 0.65% |" in kci
    assert "| Reinforcement | 8.60% | 12.95% | 20.05% | 10.80% | 7.15% |" in kci
    rcot = (GUIDE / "rcot.md").read_text(encoding="utf-8")
    assert rcot.count("**Paired linear nulls.**") == 1
    assert "6.10–48.55%" in rcot and "10.85%" in rcot and "10.75%" in rcot


def test_paired_nulls_require_both_signs_and_all_dimensions():
    import json
    from extension.build_method_profiles import ROOT
    plan = json.loads((ROOT / "suites/sign-dimensions.json").read_bytes())
    data = read_csv("results/sign-dimensions/rates.csv")
    assert paired_nulls(plan, data[::-1])["fisher_all"][2, 0] == 101 / 2000
    first, *rest = data
    for bad in (rest, data + [first], [dict(first, completed="1999"), *rest],
                [dict(first, design="reinforcement"), *rest], [dict(first, dz="100"), *rest],
                [dict(first, method="kci_rbf_median"), *rest], [dict(first, rejections="120"), *rest]):
        with pytest.raises(ValueError):
            paired_nulls(plan, bad)


def test_fastkci_results_identify_the_measured_port():
    guide = (GUIDE / "README.md").read_text(encoding="utf-8")
    page = (GUIDE / "fastkci.md").read_text(encoding="utf-8")
    label = "FastKCI (causal-learn 0.1.4.8)"
    assert guide.count(f"[{label}](fastkci.md#fastkci-author)") == 2
    assert f"### {label}" in page and "`fastkci_author`" in page
    assert "unnormalized" in page and "mixture CDF" in page
    assert "author package defaults" not in page


def test_binary_crt_endpoint_study_is_visible_but_ungraded():
    guide = (GUIDE / "README.md").read_text(encoding="utf-8")
    page = (GUIDE / "crt.md").read_text(encoding="utf-8")
    rows = [line for line in guide.splitlines() if "(crt.md#crt-local-binary)" in line]
    assert len(rows) == 2 and "Mixed" in rows[0] and "Unrated" in rows[1]
    binary = [r for r in read_csv("results/endpoint-order/summary.csv") if r["binary_x_method"] == "crt_local_binary"]
    null, alt = binary
    assert (null["split"], alt["split"]) == ("null", "alternative")
    assert (null["binary_x_completed"], alt["binary_x_completed"]) == ("1000", "600")
    assert all(r["alpha"] == "0.05" and r["attempted_pairs"] == r["binary_x_completed"] for r in binary)
    assert f"{float(null['binary_x_nominal_rejection']):.1%}" in rows[0] and "endpoint-order" in rows[0]
    counts = [round(float(r["binary_x_nominal_rejection"]) * int(r["binary_x_completed"])) for r in binary]
    assert f"{counts[0]} of 1,000 nulls and {counts[1]} of 600 alternatives" in page
    assert not any(r["method"] == "crt_local_binary" for r in read_csv("docs/ci-tests/evidence.csv"))


def test_all_profiles_rebuild_byte_for_byte(tmp_path):
    configs, profiles, evidence = render(tmp_path)
    assert configs > profiles > 0 and evidence > configs
    expected = {p.name for p in GUIDE.iterdir() if p.suffix in {".md", ".csv"}}
    assert {p.name for p in tmp_path.iterdir()} == expected
    for name in expected:
        assert (tmp_path / name).read_bytes() == (GUIDE / name).read_bytes()


def test_network_examples_match_the_shared_configurations_and_all_fifteen_cells():
    import json
    from extension.build_method_profiles import ROOT, network_examples
    shared = json.loads((ROOT / "suites/challenge-v2.json").read_bytes())["panels"]
    design = json.loads((ROOT / "suites/networks.json").read_bytes())
    rows = read_csv("results/networks/methods.csv")
    mixed = network_examples("mixed", shared["mixed"], design, rows)
    assert "FFCI 67.2% (HEALTHCARE, n = 2,000)" in mixed
    assert "GFCM 20.7% (MEHRA, n = 1,000)" in mixed
    cat = network_examples("categorical", shared["categorical"], design, rows)
    assert "GFCM 28.3% (ALARM, n = 500)" in cat
    assert "FFCI" not in cat and "Permutation" not in cat
    row = next(r for r in rows if r["panel"] == "mixed" and r["method"] == "gfcm_author")
    for bad in ([r for r in rows if r is not row], rows + [row],
                [dict(r, null_ok="0") if r is row else r for r in rows]):
        with pytest.raises(ValueError):
            network_examples("mixed", shared["mixed"], design, bad)


def test_coverage_counts_only_scheduled_native_null_settings():
    kept = replace(cell("a", "null", .05, 95), mode="native")
    lost = replace(kept, completed=94, rate=.9)
    missing = replace(lost, source="External networks", completed=0, rate=None)
    rows = [kept, lost, missing, replace(kept, mode="calibrated"), replace(kept, outcome="alt")]
    assert native_sources(rows) == "Standalone 5.0% [1/2 eligible]<br>Network — [0/1 eligible]"
    assert native_sources([kept]) == "Standalone 5.0% [1]"
    assert native_sources([]) == "—"
    guide = (GUIDE / "README.md").read_text(encoding="utf-8")
    assert "Network 2.6–67.2% [29/30 eligible]" in guide
    assert "Standalone 0.0–16.9% [2/5 eligible]" in guide
