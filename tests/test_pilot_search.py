"""The selector pilot may use only the original training graphs."""

import numpy as np
import pytest

from extension import pilot_search as pilot


def test_pilot_uses_all_training_graphs_and_no_evaluation_graphs():
    tasks = pilot.schedule()
    assert len(tasks) == 72 and all(t["split"] == "training" for t in tasks)
    assert len(pilot.METHODS) == 10 and pilot.ALPHA == .05
    for model in ("sine_0.4", "sine_1.6", "tanh"):
        group = [t for t in tasks if t["mechanism"] == model]
        assert sorted(t["graph_id"] for t in group) == [*range(12), *range(36, 48)]
        assert sum(t["density"] == "dense" for t in group) == 12
        for t in group:
            assert pilot.stream(t) == t["graph_id"] + (1_000_000 if model == "tanh" else 0)
            assert sorted(pilot.order(t)) == sorted(pilot.METHODS)
            assert pilot.order(t) == pilot.order(t)
    assert len(pilot.source()) == 64


def test_pilot_recreates_both_sine_samples_and_the_independent_tanh_sample():
    first = {t["mechanism"]: t for t in pilot.schedule() if t["graph_id"] == 0}
    low, high, monotone = (first[name] for name in ("sine_0.4", "sine_1.6", "tanh"))
    edges, x = pilot.population(low)
    other, y = pilot.population(high)
    original, z, _ = pilot.ng.population(dict(high, model="curved"))
    assert edges == other == original
    assert np.array_equal(y, z) and not np.array_equal(x, y)
    fresh, sample = pilot.population(monotone)
    assert fresh != edges and np.array_equal(sample, pilot.mono.population(monotone)[1])
    for bad in (dict(low, graph_id=12), dict(high, split="evaluation"), dict(low, mechanism="sine_0.8")):
        with pytest.raises(ValueError):
            pilot.population(bad)


def test_pilot_refuses_a_changed_cutoff(monkeypatch):
    monkeypatch.setattr(pilot.mono, "ALPHA", .10)
    with pytest.raises(ValueError):
        pilot.schedule()
