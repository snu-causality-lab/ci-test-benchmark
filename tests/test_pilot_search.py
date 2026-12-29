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


def test_pilot_bootstrap_reselects_both_rules_on_the_same_draws():
    from extension import pilot_summary as summary

    pilot_f1 = np.zeros((10, 2))
    fixed = np.zeros_like(pilot_f1)
    held = np.zeros_like(pilot_f1)
    pilot_f1[:2] = [[.9, .2], [.5, .5]]
    fixed[:2] = [[.2, .6], [.9, .5]]
    held[:2] = [[.7, .9], [.5, .6]]
    train = np.array([[0, 0], [1, 1]])
    test = np.array([[1, 1], [0, 0]])
    delta = summary.paired_difference(pilot_f1, fixed, held, train, test)
    assert delta["pilot_minus_fixed"] == pytest.approx(.25)
    assert delta["pilot_minus_fixed_lo"] == pytest.approx(-.1875)
    assert delta["pilot_minus_fixed_hi"] == pytest.approx(.2875)
    fixed[:] = pilot_f1
    assert set(summary.paired_difference(pilot_f1, fixed, held, train, test).values()) == {0.}


def test_pilot_checks_comparable_original_training_searches():
    from extension import pilot_summary as summary

    fixed, evaluation, choices, old, pins = summary.references()
    assert len(fixed) == 720 and len(evaluation) == 1440 and len(old) == 120
    assert set(choices) == set(pilot.MECHANISMS)
    assert all(g in {*range(12), *range(36, 48)} for _, g, _ in fixed)
    assert len(pins) == 7
    original = old["sine_1.6", 0, "rcot_100"]
    replayed = {k: original[k] for k in summary.OVERLAP}
    summary.check_overlap(replayed, original)
    with pytest.raises(ValueError):
        summary.check_overlap(dict(replayed, retained=int(original["retained"])+1), original)


def test_published_pilot_choices_and_budgets():
    import csv
    from extension import pilot_summary as summary

    def load(path):
        with (summary.ROOT/"frequency"/path).open(newline="") as f:
            return list(csv.DictReader(f))

    choices = load("pilot/selection.csv")
    assert len(choices) == 6
    for row in choices:
        assert (row["within_margin"] == row["stable"] == "True") == (row["rule"] == "pilot_f1")
    fixed = [r for r in load("selector/graphs.csv") if r["split"] == "training"] + load("monotone/training.csv")
    trials = load("pilot/trials.csv")
    assert len(fixed) == len(trials) == 720
    assert sum(int(r["null"]) + int(r["edge"]) for r in fixed) == 99210
    assert sum(int(r["queries"]) for r in trials) == 444575
    assert all(r["status"] == "ok" for r in trials)
    assert all(float(r["pilot_minus_fixed_lo"]) <= 0 <= float(r["pilot_minus_fixed_hi"])
               for r in load("pilot/paired.csv"))
