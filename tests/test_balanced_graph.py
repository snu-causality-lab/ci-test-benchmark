"""Balanced kernel settings, graph pairing and conditional query diagnostics."""
from itertools import product

import numpy as np
import pytest

from extension import balanced_graph as study, balanced_graph_summary as summary
from extension.balanced_graph_summary import scores


def test_every_graph_is_paired_across_both_sizes_and_thresholds():
    tasks = study.schedule()
    assert len(tasks) == 384
    assert {t["method"] for t in tasks} == {"balanced_wide_1_gamma"}
    expected = set(product(scores.prior.graph_ids(), (.4, 1.6), (.05, .10), (256, 1024)))
    assert {(t["graph_id"], t["omega"], t["alpha"], t["n"]) for t in tasks} == expected
    for t in tasks[:1] + tasks[-1:]:
        arcs, data = study.prior.population(t)
        original, full = summary.prior.regenerate(t)
        assert original == list(map(list, arcs))
        np.testing.assert_array_equal(data, full[:t["n"]])


def test_hsic_routes_raw_xy_and_balanced_gamma_matches_eigenbasis(monkeypatch):
    rng = np.random.default_rng(413)
    data = rng.normal(size=(45, 5))
    x, y = data[:, :2].T
    calls = []

    def marginal(adapter, x, y, z, rng):
        calls.append((adapter, z.shape))
        return .41

    monkeypatch.setattr(study.ng, "run", marginal)
    assert study.test_query("kci_causal_learn", x, y, data[:, :0], rng) == .41
    with pytest.raises(ValueError, match="marginal"):
        study.test_query(scores.BALANCED, x, y, data[:, :0], rng)
    trace = []
    for order in range(1, 4):
        z = list(range(2, 2 + order))
        p = study.test_query(scores.BALANCED, x, y, data[:, z], rng)
        trace.append([0, 1, z, p])
    assert calls == [("kci_causal_learn", (45, 0))]
    task = dict(rep=0, graph_id=12)
    assert summary.probes(task, data, dict(trace=trace, alpha=.05)) == 3
    assert summary.probes(dict(task, rep=1), data, dict(trace=trace, alpha=.05)) == 0


def test_unreached_separators_and_rejected_marginal_or_conditional_nulls():
    # 0 -> 1 -> 2 -> 3, with isolated nodes 4 and 5.
    graph = frozenset({(0, 1), (1, 2), (2, 3)})
    separate = summary.oracle(6, graph)
    trace = [[0, 2, [], .001], [0, 3, [], .002], [0, 4, [], .05], [0, 5, [], .001],
             [0, 2, [1], .02], [0, 3, [4], .04], [0, 5, [2], .02], [1, 4, [2], .3]]
    r = dict(status="ok", alpha=.05, edges=[[0, 2], [0, 3], [0, 4], [0, 5]], trace=trace)
    queries, extra = scores.classify(r, graph, separate)
    assert queries == {(0, 2, (1,)): True, (0, 5, (2,)): True, (1, 4, (2,)): False}
    assert extra == dict(fp=4, tested=3, untested=1, marginal_only=1, positive_only=1, both=1)
    assert scores.classify(dict(r, status="QueryLimit"), graph, separate) == (None, None)
    with pytest.raises(ValueError, match="surviving"):
        scores.classify(dict(r, trace=[[0, 2, [1], .051]]), graph, separate)


def test_adaptive_query_intersection_uses_conditioning_set_and_graph(monkeypatch):
    monkeypatch.setattr(scores.prior, "graph_ids", lambda: [12, 13])
    k, g, b = scores.EMPIRICAL, scores.GCM, scores.BALANCED
    zero = dict(fp=0, tested=0, untested=0, marginal_only=0, positive_only=0, both=0)
    q, other = (0, 1, (2,)), (0, 1, (3,))
    panel = {k: ({q: False, other: True}, zero), b: ({q: True}, zero), g: ({q: True}, zero)}
    swapped = {k: ({q: True}, zero), b: ({other: False}, zero), g: ({other: True}, zero)}
    output = scores.diagnostics({(256, .4, .05, 12): panel, (256, .4, .05, 13): swapped},
                                [dict(n=256, omega=.4, alpha=.05, method=k, completed=2, fp=0)])
    own, common = [r for r in output["nulls"] if r["order"] == "all"]
    assert (own["tested"], own["rejected"]) == (3, 2)
    assert (common["tested"], common["rejected"]) == (1, 0)
    assert next(r for r in output["nulls"] if r["order"] == 2)["rate"] is None


def test_paired_bands_score_failures_as_zero_and_reject_missing_graphs(monkeypatch):
    def resample(count, key):
        return np.array([[i]*count + [i+count]*count for i in (0, 1, count-1)])

    monkeypatch.setattr(scores.prior.base, "resamples", resample)
    old, new = [], []
    for task in study.schedule():
        for m, f in zip(scores.METHODS, (.75, .625, .5), strict=True):
            r = dict(task, method=m, status="ok", adj_f1=f, collider_f1=.5, queries=245,
                     rss_mib=42., cpu_s=2., wall_s=2.3, true_edges=7, retained=5, fp=1,
                     lost_at_0=0, lost_at_1=0, lost_at_2=1, lost_at_3=1)
            (new if m == scores.BALANCED else old).append(r)
    failed = next(r for r in new if r["n"] == 256 and r["omega"] == .4 and r["alpha"] == .05
                  and r["density"] == "sparse" and r["rep"] == 0)
    failed.update(status="method_error", fp=None, retained=None, adj_f1=None, collider_f1=None)
    result = scores.analyze(old, new[::-1])
    assert len(result["fixed"]) == 24
    assert result["fixed"][0]["completed"] == 47
    rows = result["contrasts"]
    assert len(rows) == 48
    assert sum(r["simultaneous_8_lo"] is not None for r in rows) == 8
    assert sum(r["simultaneous_24_lo"] is not None for r in rows) == 24
    assert rows[0]["difference"] == pytest.approx(47*.75/48 - .5)
    assert rows[0]["simultaneous_24_lo"] <= rows[0]["simultaneous_8_lo"] < rows[0]["difference"]
    assert rows[4]["difference"] == .125
    assert rows[4]["simultaneous_24_lo"] == rows[4]["simultaneous_24_hi"] == .125
    for invalid in (new[:-1], new + new[:1], [dict(new[0], rep=99)] + new[1:]):
        with pytest.raises(ValueError, match="balanced search"):
            scores.analyze(old, invalid)


def test_readme_graph_differences_use_all_24_contrasts():
    import csv
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    with (root / "results/frequency/balanced/contrasts.csv").open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["metric"] == "adj_f1" and r["right"] == "gcm_krr"]
    assert len(rows) == 16
    table = (root / "EVIDENCE.md").read_text().split("| Empirical KCI − GCM | Balanced KCI − GCM |\n")[1]
    data = table.split("\n\n")[0].splitlines()[1:]
    assert len(data) == 8
    for line in data:
        n, w, a, empirical, balanced = line.strip("|").split(" | ")
        for left, value in (("kci_causal_learn", empirical), ("balanced_wide_1_gamma", balanced)):
            row, = [r for r in rows if r["n"] == n.strip().replace(",", "") and r["omega"] == w
                    and float(r["alpha"]) == float(a) and r["left"] == left]
            d, lo, hi = [f"{float(row[k]):+.3f}".replace("-0.", "−.").replace("+0.", "+.")
                         for k in ("difference", "simultaneous_24_lo", "simultaneous_24_hi")]
            assert value.strip() == f"{d} [{lo}, {hi}]"
