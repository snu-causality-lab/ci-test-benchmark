"""Check graph and width isolation for the two-configuration prediction."""
import numpy as np
import pytest

from extension import width_prediction as trial


def test_new_graph_schedule_and_labels():
    tasks = trial.schedule()
    assert len(tasks) == 48 and all(t["split"] == "evaluation" for t in tasks)
    assert [t["density"] for t in tasks] == ["sparse"]*24 + ["dense"]*24
    assert trial.PLAN["seed"] not in (trial.ng.PLAN["seed"], 2026123008)
    assert trial.ALPHA == .05 and trial.OMEGA == 1.6
    assert all(set(trial.order(i)) == {"empirical", "median_z"} for i in range(48))
    assert len(trial.source()) == 64
    with pytest.raises(ValueError):
        trial.population(dict(tasks[0], split="training"))


def test_graph_sample_has_the_planned_sine_innovations():
    task = trial.schedule()[24]
    arcs, sample = trial.population(task)
    graph, noise = np.random.SeedSequence([2026123019, 24]).spawn(2)
    labels = np.random.default_rng(graph).permutation(20)
    residuals = sample.copy()
    for i, j, w in reversed(arcs):
        x = sample[:, i]
        residuals[:, j] -= w*(np.sin(1.6*x) + .7*(np.cos(x) - np.exp(-.5)))
    np.testing.assert_allclose(residuals[:, labels], np.random.default_rng(noise).standard_normal((256, 20)),
                               rtol=0, atol=5e-15)


def test_width_change_is_confined_to_the_conditioning_kernel(monkeypatch):
    x, y, a, b = np.random.default_rng(14).normal(size=(4, 256))
    z = np.column_stack((a, b))
    sx, sy, sz = trial.sensitivity.widths(x, y, z, "median_z")
    assert sx == sy == pytest.approx(.7*np.sqrt(2)) and sz != sx
    monkeypatch.setattr(trial.ng, "run", lambda name, *args: .2 if name == "kci_causal_learn" else None)
    monkeypatch.setattr(trial.sensitivity, "manual_kci", lambda x, y, z, rule: .3 if rule == "median_z" else None)
    for width in trial.METHODS:
        assert trial.test_query(width, x, y, z[:, :0], None) == .2
    assert trial.test_query("empirical", x, y, z, None) == .2
    assert trial.test_query("median_z", x, y, z, None) == .3
    with pytest.raises(ValueError):
        trial.test_query("median", x, y, z, None)
