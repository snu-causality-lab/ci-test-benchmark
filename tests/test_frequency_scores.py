"""Paired graph comparisons on a synthetic search log. No CI calls."""

import numpy as np
import pytest

from extension import frequency_scores as fs


def trials():
    rows = []
    for gid, task in enumerate(fs.base.layers.schedule(fs.base.PLAN)):
        for w in fs.OMEGAS:
            for method in fs.METHODS:
                for a in fs.ALPHAS:
                    kci = method == "kci_causal_learn"
                    if task["split"] == "training":
                        # KCI: all three original alphas tie. Only .10 wins on
                        # the first graph, and .50 wins on the full training set.
                        f1 = (float(task["rep"] < 6) if a == .10 else .75 if a == .50 else .5) if kci else .5
                    else:
                        f1 = ({.05: .50, .10: .25, .50: .75}.get(a, 1.) if kci else .25)
                    rows.append(dict(graph_id=gid, **task, omega=w, method=method, alpha=a, status="ok",
                                     queries=20, adj_f1=f1, collider_f1=1-f1, retained=7, fp=2,
                                     wall_s=2., cpu_s=1., rss_mib=40.))
    return rows


def test_paired_reselection(monkeypatch):
    # Two resamples, each repeating a single DAG within each density.
    def paired(count, key):
        return np.array([[i] * count + [i + count] * count for i in (0, count-1)])

    monkeypatch.setattr(fs.base, "resamples", paired)
    outputs = fs.analyze(reversed(trials()))
    assert {k: len(v) for k, v in outputs.items()} == {
        "fixed": 36, "selection": 12, "frequencies": 54, "contrasts": 48, "changes": 6}
    kci = [r for r in outputs["selection"] if r["method"] == "kci_causal_learn" and r["omega"] == .4]
    assert [r["alpha"] for r in kci] == [.05, .50]
    assert (kci[0]["tp"], kci[0]["fp"], kci[0]["scheduled"]) == (336, 96, 48)
    freq = [r for r in outputs["frequencies"] if r["method"] == "kci_causal_learn"
            and r["omega"] == .4 and r["rule"] == "original"]
    assert [r["frequency"] for r in freq] == [.5, 0, .5]
    adj = next(r for r in outputs["changes"] if r["metric"] == "adj_f1")
    assert adj["difference"] == adj["conditional_lo"] == adj["conditional_hi"] == .25
    # Both grids pick .10 in the first resample. Their change is exactly zero.
    assert adj["reselected_lo"] == pytest.approx(.00625)
    assert adj["reselected_hi"] == pytest.approx(.24375)
    assert next(r for r in outputs["changes"] if r["metric"] == "collider_f1")["difference"] == -.25


def test_failed_search_and_incomplete_or_misaligned_pairs(monkeypatch):
    monkeypatch.setattr(fs.base, "resamples", lambda n, key: np.arange(2*n)[None, :])
    rows = trials()
    r = next(r for r in rows if r["split"] == "evaluation")
    r.update(status="QueryLimit", retained=None, fp=None, adj_f1=None, collider_f1=None)
    first = fs.analyze(rows)["fixed"][0]
    assert (first["completed"], first["tp"], first["fp"]) == (47, 329, 94)
    assert first["adj_f1"] == pytest.approx(.5*47/48)
    for bad in (rows[:-1], rows + [rows[0]], [dict(rows[0], density="dense")] + rows[1:]):
        with pytest.raises(ValueError):
            fs.analyze(bad)
