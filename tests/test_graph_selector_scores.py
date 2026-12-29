"""Training-only selection and paired evaluation on the ten configurations."""
import numpy as np
import pytest

from extension import graph_selector_scores as scores


def fake_graphs():
    for g, task in enumerate(scores.ng.layers.schedule(scores.ng.PLAN)):
        for w in scores.OMEGAS:
            for j, method in enumerate(scores.METHODS):
                high = j == int(w == 1.6)
                row = dict(graph_id=g, omega=w, method=method, split=task["split"],
                           density=task["density"], rep=task["rep"], null=10, null_completed=10,
                           null_rejected=int(not high), edge=10, edge_completed=10,
                           edge_rejected=10 if high else 8, adj_f1=None)
                if task["split"] == "evaluation":
                    row.update(adj_f1=.81 if j == 4 else .8 if j == 0 else .7,
                               null_rejected=2 if j == 4 else 1, edge_rejected=10 if j == 4 else 9)
                yield row


def test_selection_uses_training_and_transfer_switches_frequency():
    tables = scores.analyze(list(reversed(list(fake_graphs()))))
    assert [len(tables[k]) for k in ("selection", "candidates", "contrasts", "transfer")] == [2, 20, 10, 2]
    first, second = tables["selection"]
    assert first["chosen"] == scores.METHODS[0] and second["chosen"] == scores.METHODS[1]
    assert first["best_observed"] == second["best_observed"] == scores.METHODS[4]
    assert first["shortfall"] == pytest.approx(.01) and first["within_margin"] and first["stable"]
    assert not second["within_margin"]
    assert tables["transfer"][0]["chosen"] == second["chosen"]
    assert tables["transfer"][0]["selected_f1"] == pytest.approx(.7)
    assert tables["candidates"][4]["difference"] == pytest.approx(-.01)
    contrast = tables["contrasts"][0]
    assert contrast["left"] == scores.METHODS[4] and contrast["right"] == scores.METHODS[2]
    assert contrast["null_rate_lo"] == pytest.approx(.1)
    assert contrast["edge_recall_hi"] == pytest.approx(.1)


def test_reselect_and_recompute_maximum_with_paired_draws():
    training = np.array([[.8, .2], [.2, .8]] + [[0., 0.]]*8)
    f1 = np.array([[.1, .2], [.4, .8], [.7, .4]] + [[0., 0.]]*7)
    draw = np.array([[0, 0], [1, 1]])
    result, rivals = scores.choose(training, f1, draw, draw)
    assert result["chosen"] == scores.METHODS[0]
    assert result["best_observed"] == scores.METHODS[1]
    assert result["pick_probability"] == .5 and not result["stable"]
    assert result["shortfall_lo"] == pytest.approx(.015)
    assert result["shortfall_hi"] == pytest.approx(.585)
    assert rivals[0]["difference_hi"] > 0


def test_failures_are_wrong_and_graphs_weighted_equally():
    rows = list(fake_graphs())
    rows[0].update(null_completed=0, edge_completed=4, edge_rejected=4)
    for r in rows:
        if r["graph_id"] == 0:
            r["null"] = 100
    first = scores.analyze(rows)["candidates"][0]
    assert first["training_null_rate"] is None
    assert first["training_balanced"] == pytest.approx((23+.2)/24)


def test_reject_unpaired_graphs_or_training_f1():
    rows = list(fake_graphs())
    for bad in (dict(adj_f1=.7), dict(method="fisher_z"), dict(null_rejected=11), dict(null=12)):
        with pytest.raises(ValueError):
            scores.analyze([dict(rows[0], **bad), *rows[1:]])
    for bad in (rows[:-1], rows+[rows[0]]):
        with pytest.raises(ValueError):
            scores.analyze(bad)
