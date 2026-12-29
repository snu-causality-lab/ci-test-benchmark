"""The configuration guide separates unlike null designs and exact method settings."""

import pytest

from extension import build_method_profiles as guide


def test_null_ranges_reject_incomplete_or_mismatched_draws():
    panels = {("kci", "median"): "kci_causal_learn_median"}
    row = dict(scheduled="1000", completed="1000", rejections="71", rate="0.071")
    a = ("kci", "median"), 2, row
    b = ("kci", "median"), 3, dict(row, rejections="60", rate="0.06")
    other = ("kci", "median_xy"), 2, dict(row, rate="1", rejections="1000")
    assert guide.fixed_null_ranges([b, other, a], panels, [2, 3], 1000) == {
        "kci_causal_learn_median": ("6.00–7.10%", 2)}
    for rows in ([b], [b, a, a], [b, (a[0], 1, row)], [b, (*a[:2], dict(row, completed="999"))],
                 [b, (*a[:2], dict(row, rejections="72"))]):
        with pytest.raises(ValueError):
            guide.fixed_null_ranges(rows, panels, [2, 3], 1000)


def test_followups_use_catalog_settings_and_native_evaluation_only():
    spans = {method: " ".join(lines) for method, lines in guide.additional_nulls().items()}
    median = spans["kci_causal_learn_median"]
    assert "Linear d ≥ 20 28.30–85.15%" in median
    assert "Four designs 6.88–10.63%" in median and "Shared parent 6.20–7.10%" in median
    assert "kci_rbf_median" not in spans and "kci_causal_learn_0138" not in spans
    assert "Linear d" not in spans["kci_causal_learn"]  # already in the five-dimension panel
    assert "Shared parent 5.20%" in spans["kci_causal_learn_gp"]
    assert "Four designs 13.13–26.88%" in spans["rcit_causal_learn"]
    assert "Linear d ≥ 20 7.15–76.80%" in spans["rcot_causal_learn_rff25"]
    assert "Four designs 8.13–81.25%" in spans["rcot_causal_learn_rff25"]
    assert "Four designs 13.13–35.63%" in spans["rcot_causal_learn"]
    assert "Linear d ≥ 20 10.35–14.50%" in spans["gcm_krr_low_ridge"]
    assert "Shared parent 6.00–9.00%" in spans["gcm_krr"]
    assert "Shared parent 8.00–46.70%" in spans["crt_local_kde"]
    assert "Binary signs 4.65–5.45%" in spans["g2_stratified_perm"]
    assert "Binary signs" not in spans["fisher_z"]  # marginal control only


def test_network_order_denominators_and_reconciliation():
    cases = guide.nonempty_network_counts(guide.published_table("networks", "methods.csv"),
                                         guide.published_table("networks", "strata.csv"))
    assert cases["alarm", "100", "dg_lrt_tetrad"] == (384, 384, 18)
    assert cases["healthcare", "100", "ffci_tetrad"] == (384, 384, 19)
    # The second network has no marginal nulls. Some networks also omit order 1.
    base = dict(case="a", n="200", method="m", null_queries="100", null_ok="95", null_rejections="10")
    zero = dict(base, stratum="order", value="0", null_queries="50", null_ok="50", null_rejections="8")
    two = dict(base, stratum="order", value="2", null_queries="50", null_ok="45", null_rejections="2")
    f = guide.nonempty_network_counts
    assert f([base], [zero, two]) == {("a", "200", "m"): (50, 45, 2)}
    for rows in ([two], [zero, two, two], [zero, dict(two, value="3")],
                 [zero, dict(two, null_ok="44")], [zero, dict(two, method="other")]):
        with pytest.raises(ValueError):
            f([base], rows)


def test_connected_requires_questions_and_rechecks_95_percent_completion():
    sizes = ("100", "250", "500")
    bank = {("a", n, "m"): (192, 189, 50) for n in sizes}
    base = dict(case="a", method="m", stratum="connected", questions="1", scheduled="48")
    empty = dict(base, n=sizes[0], questions="0", scheduled="0", valid="0", rejected="0", rate="")
    zero = dict(base, n=sizes[1], valid="46", rejected="0", rate="0")
    missed = dict(base, n=sizes[2], valid="45", rejected="45", rate="1")
    summary = dict(panel="all", method="m", stratum="connected", cells="3", observed="2",
                   rate_min="0", rate_max="1")
    rows = [empty, zero, missed]
    assert guide.connected_ranges(bank, rows, [summary]) == {
        "m": "Connected 0.0% [1/3 cells, 1 below 95%]"}
    assert guide.connected_ranges({("a", "100", "m"): (192, 189, 50)}, [empty], [
        dict(summary, cells="1", observed="0", rate_min="", rate_max="")]) == {
        "m": "Connected — [0/1 cells]"}
    for wrong in (rows[1:], rows + [zero], [dict(empty, rate="0"), zero, missed],
                  [empty, zero, dict(missed, questions="0")]):
        with pytest.raises(ValueError):
            guide.connected_ranges(bank, wrong, [summary])
    for wrong in ([], [summary, summary], [dict(summary, observed="3")], [dict(summary, rate_max="0")]):
        with pytest.raises(ValueError):
            guide.connected_ranges(bank, rows, wrong)


def test_guide_keeps_simulations_apart_from_network_and_designed_graphs():
    matrix = (guide.GUIDE / "README.md").read_text().split("## Compare configurations")[1]
    matrix = matrix.split("## Historical power grades")[0]
    assert "Shared simulations | Other simulations | Graph queries" in matrix
    assert "order 0 (empty Z)" in matrix and "results/networks/adjustment/README.md" in matrix
    rows = [line for line in matrix.splitlines() if line.startswith("| [")]
    assert len(rows) == 38
    assert sum("Connected " in row for row in rows) == 9
    for row in rows:
        _, _, shared, other, graphs, _, _, _ = row.replace(r"\|", "").split("|")
        assert "Network " not in shared + other and "Standalone " not in graphs
        if "Network " in graphs:
            assert "(all orders)" in graphs and "Orders 1–2 " in graphs and "<br>Connected " in graphs
        else:
            assert "Connected " not in graphs
        if "#kci-causal-learn-median)" in row:
            assert "28.30–85.15%" in shared and "4.2–12.5%" in other
        if "#gcm-linear)" in row:
            assert "Network 3.8–7.3%" in graphs and "Designed 1.7–28.7%" in graphs
            assert "Connected 0.0–10.4% [10/15 cells]" in graphs
        if "#dg-lrt-tetrad)" in row:
            assert "Connected 0.0–22.9% [25/30 cells]" in graphs
        if "#gfcm-author)" in row:
            assert "Connected 0.0–19.3% [35/45 cells]" in graphs
