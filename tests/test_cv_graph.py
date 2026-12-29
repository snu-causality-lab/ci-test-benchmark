import numpy as np
import pytest

from extension import cv_graph as study, cv_graph_summary as scores


def test_cv_search_preserves_evaluation_graphs_and_folds():
    tasks = study.schedule()
    assert len(tasks) == 192
    assert len({(t["graph_id"], t["omega"], t["alpha"]) for t in tasks}) == 192
    assert {t["split"] for t in tasks} == {"evaluation"}
    assert {t["n"] for t in tasks} == {256}
    assert {t["method"] for t in tasks} == {"gcm_cv"}
    task = tasks[0]
    _, data = study.balanced.prior.population(task)
    for order in (1, 2, 3):
        args = data[:, 0], data[:, 1], data[:, 2:2+order], task["graph_id"]
        assert study.conditional(*args) == pytest.approx(scores.cv_probe(*args), abs=1e-9)


def test_cv_adapter_keeps_hsic_marginals_and_passes_graph_id(monkeypatch):
    task = study.schedule()[0]
    rng = np.random.default_rng(3)
    data = rng.normal(size=(40, 3))
    recorded = []

    def raw(method, x, y, z, rng):
        assert method == study.hsic.PLAN["marginal"] and not z.shape[1]
        return .001

    def regression(x, y, z, graph_id):
        recorded.append((graph_id, z.shape[1]))
        return .7

    monkeypatch.setattr(study.ng, "run", raw)
    monkeypatch.setattr(study, "conditional", regression)
    search = study.search(data, task)
    assert search["status"] == "ok"
    assert [p for _, _, _, p in search["trace"]] == [.001] * 3 + [.7] * 3
    assert recorded == [(task["graph_id"], 1)] * 3


def test_cv_graph_contrasts_preserve_graphs_and_treat_failures_as_zero(monkeypatch):
    # A tiny deterministic paired sample of each density for the benchmark arithmetic.
    def resample(count, key):
        return np.array([[i]*count + [count+i]*count for i in (0, 1, count-1)])

    planned = study.schedule()
    monkeypatch.setattr(scores.scores.base, "resamples", resample)
    monkeypatch.setitem(scores.PLAN, "bootstrap", 3)
    rows = []
    for t in planned:
        for m, f in zip(scores.METHODS, (.75, .5, .625, .875), strict=True):
            rows.append(dict(t, method=m, status="ok", adj_f1=f, collider_f1=.5, queries=250,
                             rss_mib=22., cpu_s=3., wall_s=4., warning_count=0, true_edges=7, retained=5, fp=1,
                             lost_at_0=1, lost_at_1=0, lost_at_2=0, lost_at_3=1))
    failed = next(r for r in rows if r["method"] == study.METHOD and r["density"] == "sparse"
                  and r["rep"] == 0 and r["omega"] == .4 and r["alpha"] == .05)
    failed.update(status="QueryLimit", adj_f1=None, collider_f1=None, retained=None, fp=None)
    fixed, comparisons = scores.analyze(rows)
    assert len(fixed) == 16 and len(comparisons) == 12
    assert fixed[0]["completed"] == 47 and fixed[0]["tp"] == 235
    assert comparisons[0]["difference"] == pytest.approx(.75*47/48 - .5)
    assert comparisons[0]["wins"] == 47 and comparisons[0]["losses"] == 1
    assert comparisons[0]["simultaneous_lo"] < comparisons[0]["difference"] < comparisons[0]["simultaneous_hi"]
    with pytest.raises(ValueError):
        scores.analyze(rows[1:])
    with pytest.raises(ValueError):
        scores.analyze(rows + [rows[0]])
