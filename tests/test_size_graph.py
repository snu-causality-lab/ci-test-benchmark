"""Nested DAG samples, paired resampling and stopping-query follow-up."""
from itertools import product

import numpy as np
import pytest

from extension import size_graph as study, size_graph_summary as summary
from extension.size_graph_summary import diagnostic, scores


def test_paired_search_schedule_and_exact_prefix():
    tasks = study.schedule()
    expected = set(product(scores.graph_ids(), (.4, 1.6), scores.METHODS, (.05, .10)))
    assert len(tasks) == len(expected) == 384
    assert {(t["graph_id"], t["omega"], t["method"], t["alpha"]) for t in tasks} == expected
    assert all(t["split"] == "evaluation" and t["n"] == 1024 for t in tasks)
    for w in (.4, 1.6):
        task = next(t for t in tasks if t["omega"] == w)
        arcs, data = study.population(task)
        separate, rebuilt = summary.regenerate(task)
        assert data.shape == (1024, 20) and separate == list(map(list, arcs))
        np.testing.assert_array_equal(data, rebuilt)
        np.testing.assert_array_equal(data[:256], study.base.population(task)[1])


def test_same_screen_requires_identical_decisions_even_with_roundoff():
    partial = {"trace": [[0, 1, [], .05], [0, 2, [], None]], "status": "method_error"}
    previous = {}
    assert summary.check_marginal(previous, partial) == 1
    with pytest.raises(ValueError, match="decision"):
        summary.check_marginal(previous, dict(partial, trace=[[0, 1, [], .05 + 1e-14]]))
    with pytest.raises(ValueError, match="incomplete"):
        summary.check_marginal(previous, dict(partial, status="ok"))


def test_fixed_query_and_new_search_answer_distinct_questions():
    rows = [dict(x=0, y=i, z=4, signal_256=s, p_1024=p, reject_1024=int(p <= .10))
            for i, s, p in ((1, -.6, .01), (2, -1., .10), (3, 1.4, .9))]
    # One changed decision is preempted by a different separator. Another edge is lost later.
    search = dict(status="ok", trace=[[0, 1, [3], .2], [0, 2, [4], .10], [0, 2, [3, 4], .16]],
                  separators=[[0, 1, [3]], [0, 2, [3, 4]]], edges=[[0, 3]])
    joined = list(diagnostic.join(rows, search))
    all_rows, weak, stronger = list(diagnostic.summarize(joined))
    assert (all_rows["reject_fixed"], all_rows["reached_and_rejected"]) == (2, 1)
    assert weak["retained"] == 0 and stronger["retained"] == 1
    assert stronger["survived_order_one"] == 2 and stronger["reached"] == 1
    assert len(diagnostic.queries()) <= 48
    with pytest.raises(ValueError, match="GCM"):
        diagnostic.compare(.10 + 1e-13, .10)
    failed = list(diagnostic.join(rows, dict(search, status="QueryLimit")))
    assert all(r["retained"] is None and r["survived_order_one"] is None for r in failed)


def test_paired_difference_change_and_half_depend_on_common_resamples():
    old = np.array([1., .5, -.5, -1.])
    new = old * .5
    draws = np.array([[0, 0, 2, 2], [1, 1, 3, 3], [1, 0, 3, 2]])
    result = scores.paired(old, new, draws)
    assert result["minus_half_lo"] == result["minus_half_hi"] == 0.
    assert result["change_lo"] < 0 < result["change_hi"]
    assert (result["wins"], result["losses"]) == (2, 2)


def test_complete_paired_panel_with_failure(monkeypatch):
    monkeypatch.setattr(scores.base, "resamples", lambda count, stream: np.array(
        [[i]*count + [i + count]*count for i in (0, count-1)]))
    rows = []
    for t in study.schedule():
        for n in scores.SIZES:
            f = 1. if t["method"] == scores.METHODS[0] else .5
            rows.append(dict(t, n=n, adj_f1=f, collider_f1=f, queries=200, cpu_s=1.,
                             wall_s=1., rss_mib=2., status="ok", true_edges=10, fp=0, retained=10,
                             lost_at_0=0, lost_at_1=0, lost_at_2=0, lost_at_3=0))
    failed = next(r for r in rows if r["rep"] == 0 and r["density"] == "sparse"
                  and r["method"] == scores.METHODS[0] and r["n"] == 1024
                  and r["omega"] == .4 and r["alpha"] == .05)
    failed.update(status="QueryLimit", adj_f1=None, collider_f1=None, retained=None)
    result = scores.analyze(rows[::-1])
    assert len(result["fixed"]) == 16 and len(result["contrasts"]) == 8
    r = result["contrasts"][0]
    assert r["difference_256"] == .5 and r["difference_1024"] == pytest.approx(.5 - 1/48)
    assert r["simultaneous_lo"] < r["difference_1024"] < r["simultaneous_hi"]
    assert result["contrasts"][1]["simultaneous_lo"] is None
    for bad in (rows[:-1], rows + [rows[0]], [dict(rows[0], split="training")] + rows[1:]):
        with pytest.raises(ValueError, match="trial"):
            scores.analyze(bad)
