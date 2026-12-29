"""Paired schedules, query checks and training-only selection for the linear comparator."""
import numpy as np
import pytest

from extension import frequency_fisher as study, frequency_fisher_summary as summary
from extension.frequency_fisher import METHOD, ng
from extension.frequency_fisher_summary import scores


def test_fisher_schedule_and_previous_overlap():
    tasks = study.schedule()
    assert len(tasks) == 216
    assert all(t["method"] == "fisher_z" and t["model"] == "curved" for t in tasks)
    assert {(t["graph_id"], t["omega"]) for t in tasks} == {
        (g, w) for g in range(72) for w in scores.OMEGAS}
    assert all(tuple(t["thresholds"]) == scores.ALPHAS for t in tasks)
    assert set(summary.previous_fisher()) == {(g, a) for g in range(72) for a in scores.ALPHAS[:3]}


def test_screen_and_independent_partial_correlations():
    x = np.random.default_rng(789).normal(size=(50, 5))
    x[:, 1] += .3*x[:, 0] + .9*x[:, 2]
    x[:, 4] += .7*x[:, 1]
    trace = [[0, 1, [], .10]]
    for z in ([2], [2, 3], [2, 3, 4]):
        p = ng.run(METHOD, x[:, 0], x[:, 1], x[:, z], np.random.default_rng(123))
        trace.append([0, 1, z, p])
    r = dict(alpha=.10, status="ok", trace=trace)
    ref = [[0, 1, [], .10]]
    corr = np.corrcoef(x, rowvar=False)
    assert summary.check_answers(r, ref, corr, len(x)) == {"marginal": 1, "conditional": 3}
    with pytest.raises(ValueError, match="HSIC"):
        summary.check_answers(r, [[0, 1, [], .10 + 1e-14]], corr, len(x))
    with pytest.raises(ValueError, match="Fisher Z"):
        summary.check_answers(r, ref, corr, len(x) + 1)
    failed = dict(r, status="method_error", trace=trace[:2] + [[0, 1, [2, 3], None]])
    assert summary.check_answers(failed, ref, corr, len(x)) == {"marginal": 1, "conditional": 1}


def test_selection_contrasts_keep_graphs_paired_and_reselect(monkeypatch):
    def resamples(count, stream):
        return np.array([[i]*count + [i + count]*count for i in (0, count-1)])

    monkeypatch.setattr(scores.base, "resamples", resamples)
    old, new = [], []
    for g, task in enumerate(ng.layers.schedule(ng.PLAN)):
        for w in scores.OMEGAS:
            for a in scores.ALPHAS:
                for m in (*scores.METHODS, METHOD):
                    f = .75 if m == scores.METHODS[0] else .5
                    if m == METHOD:
                        if task["split"] == "training":
                            f = float(task["rep"] < 6) if a == .1 else .75 if a == .5 else .5
                        else:
                            f = {.1: .25, .5: .75}.get(a, .5)
                    row = dict(graph_id=g, **task, method=m, omega=w, alpha=a, status="ok", adj_f1=f,
                               collider_f1=1-f, retained=6, fp=2, wall_s=3., cpu_s=2., rss_mib=50., queries=23)
                    (new if m == METHOD else old).append(row)
    results = summary.analyze(old, new[::-1])
    assert {k: len(v) for k, v in results.items()} == {
        "fixed": 54, "selection": 18, "frequencies": 81, "contrasts": 96}
    entries = [r for r in results["contrasts"] if r["omega"] == .4 and r["metric"] == "adj_f1"
               and r["rule"] == "expanded"]
    assert [r["difference"] for r in entries] == [0., -.25]
    kci, gcm = entries
    assert (gcm["alpha"], gcm["alpha_fisher"]) == (.05, .50)
    assert gcm["conditional_lo"] == gcm["conditional_hi"] == -.25
    # The first draw picks .10 for Fisher Z, the second .50.
    assert kci["reselected_lo"] == pytest.approx(.0125)
    assert kci["reselected_hi"] == pytest.approx(.4875)
    for wrong in (new[:-1], new + new[:1], [dict(new[0], split="evaluation")] + new[1:]):
        with pytest.raises(ValueError, match="Fisher Z trial"):
            summary.analyze(old, wrong)
