import numpy as np

from extension import large_hsic as study, size_graph_summary as previous


def test_nested_training_and_separation():
    training = study.schedule()
    ids = {t["graph_id"] for t in training}
    assert len(ids) == 24
    assert not ids.intersection(t["graph_id"] for t in study.size.schedule())
    for task in (training[0], training[-1]):
        arcs, x = study.size.population(task)
        edges, y = previous.regenerate(task)
        assert list(map(list, arcs)) == edges and np.array_equal(x, y)
        assert study.metadata(task, x)["prefix"] == study.ng.data_digest(study.base.population(task)[1])
