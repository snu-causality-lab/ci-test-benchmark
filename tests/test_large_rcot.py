"""Paired evaluation graphs and query seeds for the RCoT extension."""
from itertools import product

from extension import large_rcot as study


def test_same_graphs_and_complete_crossing():
    tasks = study.schedule()
    assert [r["graph_id"] for r in tasks] == [*range(12, 36), *range(48, 72)]
    assert {r["density"] for r in tasks} == {"sparse", "dense"}
    for task in tasks:
        assert task["n"] == 1024 and task["omega"] == 1.6 and task["split"] == "evaluation"
        jobs = study.order(task["graph_id"])
        assert len(jobs) == 4 and set(jobs) == set(product(("rcot_25", "rcot_100"), (.05, .10)))
        assert jobs == study.order(task["graph_id"])
    assert {study.settings.adapter(m) for m in study.METHODS} == {"rcot_causal_learn"}
    assert len(study.source()) == 64


def test_input_fingerprints_include_prefix():
    task = study.schedule()[0]
    _, data = study.size.population(task)
    assert data.shape == (1024, 20)
    assert study.sample(task, data) == (study.ng.data_digest(data), study.ng.data_digest(data[:256]))
