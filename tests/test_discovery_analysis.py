"""Tests of estimands, pairing and error propagation on small constructed cases."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from extension import discovery as d
from extension.check_discovery import inspect, scores
from extension.summarize_discovery import bootstrap, contrast, propagation, targeted


def test_scores_distinguish_marks_and_adjacency():
    graph = SimpleNamespace(pag_edges=((0, 1, "circle", "arrow"), (1, 2, "arrow", "circle")))
    found = {"edges": [[0, 1, "circle", "arrow"], [1, 2, "circle", "circle"]]}
    metrics = scores(graph, found, True)
    assert metrics["adj_f1"] == 1 and metrics["shd"] == 0
    assert metrics["endpoint_f1"] == .75
    assert metrics["arrow_f1"] == pytest.approx(2/3)
    assert metrics["collider_recall"] == 0
    assert metrics["exact_pag"] == 0


def test_conditional_miss_replay_and_tampering(monkeypatch):
    pytest.importorskip("networkx")
    case = d.PLAN["cases"][0]
    _, labels, _, data = d.draw(case, 100, 1)
    index = {col.tobytes(): k for k, col in enumerate(data.T)}

    def oracle_with_one_miss(method, x, y, z, rng, **kwargs):
        query = index[x.tobytes()], index[y.tobytes()], tuple(index[col.tobytes()] for col in z.T)
        return float(labels[query] or query == d.TARGET)

    monkeypatch.setattr(d, "run", oracle_with_one_miss)
    row = json.loads(json.dumps(d.trial(case, 100, "gfcm_author", 1)))
    info = inspect(row, case, 100, "gfcm_author", 1)
    assert info["first_kind"] == "miss" and info["first_order"] == 1
    assert info["collider_tp"] == 0 and info["target_replay_collider_gain"] == 1
    assert info["original_separator"] == "3" and info["replay_separator"] == "retained"
    assert targeted({}, [info])["newly_recovered"] == 1
    assert propagation({}, [info])["shd_improved"] == 1
    row["live"]["edges"].append([1, 2])
    with pytest.raises(ValueError, match="replay mismatch"):
        inspect(row, case, 100, "gfcm_author", 1)


def test_pairing_and_parity_are_preserved():
    left = [dict(rep=i, seed=(i//2) % 3, balanced=.75 if i % 2 == 0 else .2,
                 adj_f1=.4 if i % 2 == 0 else .6) for i in range(24)]
    right = [dict(r, balanced=.5, adj_f1=.5) for r in left]
    draws = bootstrap(left)
    assert (draws % 2 == np.arange(24) % 2).all()
    assert ((draws // 2) % 3 == (np.arange(24) // 2) % 3).all()
    args = ("case", 100, "a", "b")
    result = contrast(*args, left, right, draws)
    assert result["prediction"] == "agree" and result["baseline"] == "disagree"
    assert result["odd_adj_f1_lo"] == pytest.approx(.1)
    assert result["even_balanced_hi"] == .25
    assert contrast(*args, left, left, draws)["prediction"] == "tie"
    del right[1]["adj_f1"]
    assert contrast(*args, left, right, draws)["prediction"] == "incomplete"
    with pytest.raises(ValueError, match="unpaired comparison"):
        contrast(*args, left, right[::-1], draws)
