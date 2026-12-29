"""Small checks of the archived search and the paired SHD comparison."""
from itertools import product

import numpy as np
import pytest

from extension import settings_orientation as study


def test_new_setting_replays_the_trace_and_preserves_a_valid_collider():
    target = ({(0, 1), (1, 2)}, {(0, 1, 2)})
    truth = study.strict.orient(*target)
    meta = dict(n=256, omega=.4, alpha=.05, method=study.settings.MEDIAN, graph_id=12, density="sparse")
    trace = [[0, 1, [], .01], [0, 2, [], .2], [1, 2, [], .01],
             [0, 1, [2], .01], [1, 2, [0], .01]]
    search = dict(status="ok", alpha=.05, trace=trace, edges=[[0, 1], [1, 2]], colliders=[[0, 1, 2]],
                  separators=[[0, 2, []]], queries_by_order=[3, 2, 0, 0])
    earlier = dict(status="ok", queries="5", density="sparse", adj_f1="1.0", collider_f1="1.0",
                   nodes="3", data_sha256="sample")
    pair = study.replay(meta, 3, "sample", search, target, truth, earlier, {})
    assert [r["priority"] for r in pair] == list(study.prior.PRIORITIES)
    assert all(r["original_valid"] == 1 and r["cpdag_shd"] == r["tie_changed"] == 0 for r in pair)
    with pytest.raises(ValueError, match="sample"):
        study.replay(meta, 3, "different", search, target, truth, earlier, {})
    with pytest.raises(ValueError, match="scores"):
        study.replay(meta, 3, "sample", search, target, truth, dict(earlier, queries="4"), {})
    search["separators"][0][2].append(1)
    with pytest.raises(ValueError, match="separating set"):
        study.replay(meta, 3, "sample", search, target, truth, earlier, {})


def test_shared_draws_and_full_comparison_set(monkeypatch):
    strata = {12: "sparse", 13: "sparse"}
    draws = np.array([[0, 0], [0, 1], [1, 0], [1, 1]])
    monkeypatch.setattr(study.scores, "design", lambda: (strata, draws))
    counts = {k: 1 for pair in study.prior.PRECISION.values() for k in pair}
    rows = []
    for w, a, m, t, g in product(study.OMEGA, study.ALPHA, study.METHODS, study.prior.PRIORITIES, strata):
        values = dict.fromkeys(study.prior.MEANS, 0)
        if m == study.settings.MEDIAN:
            values.update(cpdag_shd=g-12, orientation_errors=g-12, reversed=g-12)
        rows.append(dict(n=256, omega=w, alpha=a, method=m, priority=t, graph_id=g, density=strata[g],
                         original_valid=0, tie_changed=0, **counts, **values))
    tables = study.analyze(rows[::-1])
    assert len(tables["fixed"]) == 80 and len(tables["contrasts"]) == 64
    assert len(tables["trials"]) == 96
    assert len(study.PAIRS) == len(set(study.PAIRS)) == 8
    for r in tables["contrasts"]:
        assert r["wins"] + r["ties"] + r["losses"] == 2
        if r["left"] == study.settings.MEDIAN:
            assert r["cpdag_shd"] == r["reversed"] == .5 and r["skeleton_shd"] == 0
            assert r["simultaneous_lo"] == pytest.approx(0.)
            assert r["simultaneous_hi"] == pytest.approx(1.)
        else:
            assert r["simultaneous_lo"] is r["simultaneous_hi"] is None
    with pytest.raises(ValueError, match="panel"):
        study.analyze(rows[:-1])
    with pytest.raises(ValueError, match="panel"):
        study.analyze(rows[:-1] + [rows[0]])
