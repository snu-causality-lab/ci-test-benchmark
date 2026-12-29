import numpy as np
import pytest

from extension import nonlinear_graphs as ng


def test_training_and_evaluation_cases_are_disjoint_and_matched():
    tasks = list(ng.schedule())
    assert len(tasks) == 864
    assert len({t["graph_id"] for t in tasks if t["split"] == "training"}) == 24
    assert len({t["graph_id"] for t in tasks if t["split"] == "evaluation"}) == 48
    _, linear, _ = ng.population(tasks[0])
    _, curved, _ = ng.population(tasks[6])
    assert linear.shape == curved.shape == (256, 20)
    assert 4 <= np.all(linear == curved, axis=0).sum() < 20


def test_query_failure_remains_in_trace_and_limit_is_visible():
    def invalid(*args):
        return np.nan
    x = np.ones((12, 4))
    r = ng.search(x, 'demo', 2, .05, test=invalid)
    assert r['trace'] == [[0, 1, [], None]] and r['status'] == 'method_error'
    r = ng.search(x, 'demo', 2, .05, test=lambda *args: .05, limit=1)
    assert r['status'] == 'QueryLimit' and r['trace'] == [[0, 1, [], .05], [0, 2, [], None]]


def test_order_statistic_and_graph_input_validation():
    with pytest.raises(ValueError):
        ng.population(dict(next(ng.schedule()), model="other"))
