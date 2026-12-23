"""Regression checks for the paired discovery workload."""

from itertools import combinations

import numpy as np
import pytest

from ci_benchmark.graph import _colliders
from extension import discovery as d
from extension.diagnose_mixed_colliders import PAIRS, classify
from extension.discovery_models import model


@pytest.mark.parametrize("name", ["random_order", "preferential_attachment", "binary_fork",
                                  "mixed_sinks", "ordinal_collider", "mixed_collider"])
def test_labels_symmetry_and_sampling(name):
    graph = model(name, 1901)
    a = graph.sample(18, np.random.default_rng(731))
    b = graph.sample(18, np.random.default_rng(731))
    assert a.shape == (18, graph.p) and np.isfinite(a).all()
    np.testing.assert_array_equal(a, b)
    skeleton = {tuple(sorted(e)) for e in graph.edges}
    assert _colliders(skeleton, edges=set(graph.edges))
    for i, j in combinations(range(graph.p), 2):
        others = sorted(set(range(graph.p)) - {i, j})
        for z in combinations(others, 2):
            assert graph.null(i, j, z) == graph.null(j, i, z[::-1])
    if name in ("random_order", "preferential_attachment"):
        assert graph.edges != model(name, 1902).edges
        assert max(sum(j == k for i, j in graph.edges) for k in range(graph.p)) == 2


def test_mixed_and_ordinal_share_ternary_core():
    ordinal, mixed = (model(name, 19) for name in ("ordinal_collider", "mixed_collider"))
    assert ordinal.labels == mixed.labels
    assert mixed.null(0, 1, ()) and not mixed.null(0, 1, (2,))
    assert mixed.null(2, 4, ()) and not mixed.null(2, 4, (3,))
    x = mixed.sample(40, np.random.default_rng(19))
    y = ordinal.sample(40, np.random.default_rng(19))
    np.testing.assert_array_equal(np.rint(x), y)
    assert np.max(np.abs(x - y)) <= .35


def test_balanced_blocks_and_independent_splits():
    tasks = d.schedule()
    assert len(tasks) == 880
    keys = set()
    for case, n, method, begin in tasks:
        for rep in range(begin, begin + d.PLAN["block"]):
            key = (case["id"], n, method, rep)
            assert key not in keys
            keys.add(key)
            assert d.graph_seed(case, rep) == d.graph_seed(case, rep ^ 1)
    assert len(keys) == 10560
    case = next(c for c in d.PLAN["cases"] if c["id"] == "random_order")
    a, b = [d.draw(case, 100, r) for r in (0, 1)]
    assert not np.array_equal(a[3], b[3])
    assert d.bank(a[1], 1901) == d.bank(b[1], 1901)


def test_label_free_search_then_single_answer_change(monkeypatch):
    case = next(c for c in d.PLAN["cases"] if c["id"] == "mixed_sinks")
    assert not model("mixed_sinks", 0).labels[d.TARGET]
    seen = []

    def constant(method, x, y, z, rng, **kwargs):
        assert set(kwargs) == {"column_types"}
        seen.append(len(z.T))
        return .9

    monkeypatch.setattr(d, "run", constant)
    row = d.trial(case, 100, "dg_lrt_tetrad", 1)
    assert row["live"]["edges"] == []
    assert row["first"]["changed"] == (0, 2, ())
    assert row["first"]["edges"] == [(0, 2)]
    assert "target_replay" not in row
    assert len(seen) == len(row["answers"])
    assert d.wrong(.05, True) and not d.wrong(.05, False)


def test_failed_query_stays_in_schedule(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("deliberate failure")

    monkeypatch.setattr(d, "run", fail)
    row = d.trial(d.PLAN["cases"][0], 100, "gfcm_author", 0)
    assert row["live"]["status"] == row["fixed"]["status"] == row["target"]["status"] == "error"
    assert row["trace"] == [(0, 1, ())]
    assert "first" not in row


def test_archive_diagnoses_detection_and_orientation_separately():
    skeleton = {(0, 2), (1, 2)}
    row = dict(status="ok", edges=sorted(skeleton), colliders=[],
               separating_sets=[(i, j, [2] if (i, j) == (0, 1) else []) for i, j in PAIRS - skeleton],
               unshielded_colliders=dict(tp=0, fn=1, fp=0))
    assert classify(row)[0] == "sepset_includes_2"
    row["edges"].remove((1, 2))
    row["separating_sets"].append((1, 2, [3]))
    assert classify(row)[0] == "missing_1_2_only"
    row["separating_sets"].pop()
    with pytest.raises(ValueError, match="incomplete skeleton"):
        classify(row)
