"""Labels, reach, failures and paired reselection for graph-defined CI questions."""
import numpy as np
import pytest

from extension import graph_queries as study, graph_queries_summary as summary
from extension.graph_queries import PLAN


def test_dag_only_labels_and_depth_three_motif():
    tasks = study.schedule()
    assert len({summary.key(t) for t in tasks}) == len(tasks) == 648
    # Three paths with different interior vertices, and an isolated vertex.
    edges = [(0, k, 1.) for k in (1, 2, 3)] + [(k, 4, 1.) for k in (1, 2, 3)]
    questions = study.questions(6, edges, 1)
    assert (0, 4, (1, 2, 3), True) in questions
    assert all(5 not in (a, b) and z and set(z).isdisjoint((a, b)) for a, b, z, _ in questions)
    assert [(a, b) for a, b, _, null in questions if not null] == [(a, b) for a, b, _ in edges]
    assert study.questions(6, list(reversed(edges)), 1) == questions


def test_same_bank_for_every_frequency_and_method():
    tasks = [task for task in study.schedule() if task["graph_id"] == 12]
    bank = None
    for task in tasks:
        arcs, _ = study.base.population(task)
        queries = study.questions(task["nodes"], arcs, task["graph_id"])
        if bank is None:
            bank = queries
        assert bank == queries


def test_failures_are_scored_as_wrong_and_reached_queries_match():
    q = (0, 2, (1,), True)
    row = dict(a=0, b=2, z=[1], null=True, status="ok", p=.05, wall_s=1., cpu_s=1., warnings=0, peak_mib=25.)
    assert summary.validate(row, q, {(0, 2, (1,)): .05}) == (True, True, True)
    with pytest.raises(ValueError, match="answer"):
        summary.validate(row, q, {(0, 2, (1,)): .0500000000001})
    with pytest.raises(ValueError, match="query"):
        summary.validate(dict(row, null=False), q, {})
    assert summary.validate(dict(row, p=None, status="RuntimeError"), q, {}) == (False, False, False)
    counts = dict(null=4, null_completed=3, null_rejected=1, edge=2, edge_completed=1, edge_rejected=1)
    stats = summary.score(counts)
    assert stats["balanced"] == .5
    assert stats["null_rate"] == 1/3 and stats["edge_recall"] == 1.


def test_train_only_choice_and_evaluation_max_repeated_per_resample():
    training = np.array([[1., .2], [.1, .9], [0., .1]])
    f1 = np.array([[.1, .2], [.4, .8], [.7, .4]])
    draw = np.array([[0, 0], [1, 1]])
    result, rivals = summary.choose(training, f1, draw, draw)
    assert result["chosen"] == PLAN["methods"][0]
    assert result["best_observed"] == PLAN["methods"][1]
    assert result["shortfall"] == pytest.approx(.45)
    assert result["shortfall_lo"] == pytest.approx(.015)
    assert result["shortfall_hi"] == pytest.approx(.585)
    assert [row["pick_probability"] for row in rivals] == [.5, .5, 0.]
    assert rivals[0]["difference_hi"] > 0
    # Tie resolution follows manifest order even when the other method scores better on evaluation.
    result, _ = summary.choose(np.ones_like(training), f1, draw, draw)
    assert result["chosen"] == PLAN["methods"][0]


def test_reject_wrong_reference_archive(tmp_path):
    path = tmp_path/"unrelated"
    path.write_bytes(b"wrong input")
    with pytest.raises(ValueError, match="archive"):
        summary.references(path, path)
