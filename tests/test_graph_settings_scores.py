"""Check paired graph settings on a small panel with unequal query counts."""
from itertools import product

import numpy as np
import pytest

from extension import graph_settings_scores as scores


@pytest.fixture
def panel(monkeypatch):
    strata = {2: "sparse", 4: "sparse", 6: "dense", 8: "dense"}
    draws = np.array([[0, 1, 2, 3], [0, 0, 2, 2], [1, 1, 3, 3], [1, 0, 2, 2]])
    monkeypatch.setattr(scores, "design", lambda: (strata, draws))
    monkeypatch.setattr(scores, "TOTALS", {"all": 10, "common": 2})
    trials, fixed = [], []
    for w, (i, g), m in product(scores.PLAN["omega"], enumerate(strata), scores.NULL_METHODS):
        meta = dict(graph_id=g, density=strata[g], omega=w, method=m)
        hit = m == scores.study.MEDIAN and i == 2
        for subset, amount in [("all", (2, 1, 4, 3)[i]), ("common", int(i >= 2))]:
            fixed.append(dict(meta, subset=subset, scheduled=amount, completed=amount,
                              rejected=amount if hit else 0))
        if m in scores.SEARCH_METHODS:
            for alpha in scores.study.thresholds(meta):
                tp = 10 if hit else 6
                row = dict(meta, alpha=alpha, n=256, split="evaluation", status="ok",
                           adj_f1=2*tp/(10+tp), collider_f1=.35, queries=340, warning_count=1,
                           retained=tp, fp=0, true_edges=10, cpu_s=2., wall_s=3., rss_mib=65.)
                # Prior releases arrive from CSV while new trials are typed.
                trials.append(row if m in scores.study.CONFIGS else {k: str(v) for k, v in row.items()})
    return trials, fixed


def test_pooled_queries_equal_graph_weights_and_zero_variance(panel):
    trials, fixed = panel
    tables = scores.analyze(trials, fixed)
    assert scores.analyze(trials[::-1], fixed[::-1]) == tables
    assert {k: len(v) for k, v in tables.items()} == {
        "nulls": 66, "null_contrasts": 30, "search": 40, "search_contrasts": 20}
    median = scores.study.MEDIAN
    search = next(r for r in tables["search"] if r["method"] == median)
    assert search["adj_f1"] == .8125
    assert (search["tp"], search["warnings"], search["total_cpu_s"]) == (28, 4, 8.)
    diff = next(r for r in tables["search_contrasts"] if r["left"] == median)
    assert (diff["difference"], diff["wins"], diff["ties"], diff["losses"]) == (.0625, 1, 3, 0)
    assert diff["simultaneous_lo"] < diff["difference"] < diff["simultaneous_hi"]
    for r in tables["null_contrasts"]:
        if r["left"] == median:
            assert r["difference"] == (.4 if r["subset"] == "all" else .5)
            assert r["simultaneous_lo"] < r["difference"] < r["simultaneous_hi"]
        else:
            assert r["difference"] == 0
            assert r["lo"] is r["hi"] is r["se"] is r["simultaneous_lo"] is r["simultaneous_hi"] is None
    common = next(r for r in tables["nulls"] if r["subset"] == "common" and r["method"] == median)
    assert (common["scheduled"], common["rejected"], common["sparse_graphs"], common["dense_graphs"]) == (2, 1, 0, 2)


def test_failure_bounds_and_no_pairwise_deletion(panel):
    trials, fixed = panel
    median = scores.study.MEDIAN
    next(r for r in trials if r["method"] == median).update(status="method_error", fp=None, adj_f1=0.)
    next(r for r in fixed if r["method"] == median and r["subset"] == "all").update(completed=1)
    tables = scores.analyze(trials, fixed)
    for key in ("search_contrasts", "null_contrasts"):
        missing = [r for r in tables[key] if r["difference"] is None]
        assert len(missing) == 2 and all(r["left"] == median for r in missing)
        assert all(r["simultaneous_lo"] is None and r["se"] is None for r in missing)
    failed = next(r for r in tables["nulls"] if r["failures"])
    assert (failed["worst_low"], failed["worst_high"]) == (.4, .5)
    search = next(r for r in tables["search"] if r["failures"])
    assert (search["completed"], search["scheduled"], search["adj_f1"]) == (3, 4, .625)


def test_missing_or_unpaired_graphs_and_wrong_subsets_are_rejected(panel):
    trials, fixed = panel
    for invalid in (trials[:-1], trials + trials[:1], [dict(trials[0], density="dense")] + trials[1:],
                    [dict(trials[0], n=1024)] + trials[1:]):
        with pytest.raises(ValueError):
            scores.analyze(invalid, fixed)
    for invalid in (fixed[:-1], fixed + fixed[:1], [dict(fixed[0], scheduled=3)] + fixed[1:],
                    [dict(fixed[0], rejected=3)] + fixed[1:]):
        with pytest.raises(ValueError):
            scores.analyze(trials, invalid)


def test_zero_query_bootstrap_draw_leaves_point_but_suppresses_interval():
    draws = np.array([[0, 1], [0, 0], [1, 1]])
    point, reps = scores.ratio(np.array([0, 1]), np.array([0, 4]), draws)
    assert point == .25 and reps is None
