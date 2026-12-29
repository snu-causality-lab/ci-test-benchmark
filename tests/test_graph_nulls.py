"""Fixed graph nulls, query provenance and paired resampling."""
import numpy as np
import pytest

from extension import graph_nulls as study, graph_nulls_summary as summary


def test_design_and_parent_identity():
    tasks = study.schedule()
    assert len(tasks) == 144 and {t["omega"] for t in tasks} == {.4, .8, 1.6}
    assert all(t["split"] == "evaluation" for t in tasks)
    task = dict(nodes=6, graph_id=1)
    # 0 -> 1,2,3 -> 4 is a three-path motif. Vertex 5 is isolated.
    arcs = [(0, k, 1.) for k in (1, 2, 3)] + [(k, 4, 1.) for k in (1, 2, 3)]
    bank = list(study.nulls(task, arcs))
    assert (1, 2, (0,), (0,)) in bank
    assert (0, 4, (1, 2, 3), ()) in bank
    assert all(z and 5 not in (a, b) and set(pa) <= set(z) for a, b, z, pa in bank)


def test_seeded_cv_and_both_reference_probes():
    data = np.random.default_rng(42).normal(size=(64, 5))
    query = 0, 1, (2, 3), (2,)
    for method in study.PLAN["methods"]:
        row = study.call(data, 23, query, method)
        assert row["status"] == "ok"
        summary.probe(data, 23, query, method, row["p"])
        recorded = dict(row, z=[2, 3], common=[2], choice=list(row["choice"]) if row["choice"] else None)
        summary.validate(recorded, query, method)
        with pytest.raises(ValueError, match="question"):
            summary.validate(dict(recorded, common=[]), query, method)
        if method == study.GCM:
            with pytest.raises(ValueError, match="penalty"):
                summary.validate(dict(recorded, choice=[1, 4]), query, method)


def test_bootstrap_uses_totals_within_paired_draws_and_flags_sparse_groups():
    draws = np.array([[0, 0], [1, 1], [0, 1], [1, 0]])
    value, boot = summary.ratio(np.array([0, 9]), np.array([1, 9]), draws)
    assert value == .9 and np.array_equal(boot, [0, 1, .9, .9])
    assert summary.ratio(np.array([0, 2]), np.array([0, 5]), draws) == (.4, None)
    assert summary.ratio(np.array([1, 2]), np.array([2, 4]), draws) == (.5, None)
    assert summary.ratio(np.zeros(2), np.zeros(2), draws) == (None, None)


def test_pairing_and_incomplete_calls():
    x = np.array([[.05, .90, .14, .02, .2], [.2, .05, np.nan, .10, .04]])
    row = summary.count(x)
    assert row["balanced_wide_1_gamma_rejected"] == 1 and row["gcm_cv_rejected"] == 1
    assert row["kci_causal_learn_completed"] == 1
    assert row["balanced_wide_1_gamma_only"] == 1 and row["kci_causal_learn_only"] == 0
    assert row["gcm_cv_only"] == 1 and row["gcm_krr_only"] == 1
    assert row["balanced_wide_1_gamma_pairs"] == 1
    assert row["gcm_cv_pairs"] == 2


def test_simultaneous_intervals_share_resampling_indices():
    a = np.array([.5, .0, -.1, .2, .4])
    rows = [dict(difference=.2), dict(difference=-.2), dict(difference=0.)]
    summary.bands(rows, [a, -a, None])
    assert rows[0]["simultaneous_lo"] == -rows[1]["simultaneous_hi"]
    assert rows[0]["simultaneous_hi"] >= .5
    assert rows[2]["simultaneous_lo"] is None
    assert rows[2]["simultaneous_hi"] is None


def test_high_frequency_overview_counts():
    import csv
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    with (root/"results/frequency/nulls/rates.csv").open(newline="") as f:
        rates = {(r["order"], r["subset"], r["method"]): r for r in csv.DictReader(f) if r["omega"] == "1.6"}
    overview = (root/"EVIDENCE.md").read_text()
    lines = overview.split("| Conditioning variables | Null queries |")[1].split("\n\n", 1)[0].splitlines()[2:]
    assert len(lines) == 4
    methods = ["balanced_wide_1_gamma", "kci_causal_learn", "gcm_krr", "gcm_cv", "fisher_z"]
    for line in lines:
        group, total, *counts = line.strip("| ").split(" | ")
        order, subset = group.split(", ")
        for method, count in zip(methods, counts, strict=True):
            r = rates[order, subset.replace(" ", "_"), method]
            assert r["scheduled"] == r["completed"] == total.replace(",", "")
            assert r["rejected"] == count
