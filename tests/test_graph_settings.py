"""Check the expanded fixed and adaptive PC-Stable comparison."""
import numpy as np
import pytest

from extension import graph_settings as study


def test_graph_schedule_matches_fixed_and_adaptive_queries():
    tasks = study.schedule()
    assert len(tasks) == 144
    assert len({(t["graph_id"], t["omega"]) for t in tasks}) == 144
    assert sum(len(study.thresholds(t)) for t in tasks) == 192
    assert len(study.CONFIGS) == 6
    assert all(sorted(study.order(t)) == sorted(study.CONFIGS) for t in tasks)


def test_marginal_decisions_and_seeds(monkeypatch):
    seen = []

    def backend(method, x, y, z, rng):
        seen.append((method, z.shape[1], rng.random()))
        return .8

    monkeypatch.setattr(study.ng, "run", backend)
    monkeypatch.setattr(study, "run_port", lambda x, y, z, rng, **kw: backend("port", x, y, z, rng))
    data = np.zeros((256, 4))
    q = 0, 1, (2,), ()
    for m in ("rcit_25", "rcit_100"):
        study.fixed(data, 12, q, m)
    assert seen[0] == seen[1]
    study.search(data, 12, .05, "rcit_25")
    assert {(m, d) for m, d, _ in seen[2:]} == {("kci_causal_learn", 0)}
    with pytest.raises(ValueError):
        study.evaluate("unknown", data[:, 0], data[:, 1], data[:, 2:], np.random.default_rng())
