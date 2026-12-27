"""Small deterministic fixtures for third-party CI test comparisons."""

import csv

import numpy as np
import pytest

from extension import participate as app


ENTRY = "examples.normal_scores:test"


def test_plugin_contract_and_roster():
    f, checksum = app.load(ENTRY)
    assert callable(f) and len(checksum) == 64
    for value in (True, None, "0.5", np.nan, np.inf, -1., 1.1, np.array([.1])):
        with pytest.raises(ValueError, match="finite real"):
            app.invoke(lambda *a, **kw: value, None, None, None, None, None)
    with pytest.raises(ValueError, match="case index"):
        app.design(ENTRY, [-1], None, True)
    with pytest.raises(ValueError, match="baselines"):
        app.design(ENTRY, [0], ["ffci_tetrad"], True)
    demo = app.design(ENTRY, [0], None, False)
    full = app.design(ENTRY, [0], None, True)
    assert demo["seed"] != full["seed"] == app.PLAN["seed"]
    assert demo["schedule"]["0"] == ["fisher_z", ENTRY]


def test_input_mutation_rejected_in_validation(monkeypatch):
    def mutate(x, *args, **kw):
        x[0] = 42
        return .01

    monkeypatch.setattr(app, "load", lambda _: (mutate, ""))
    monkeypatch.setattr(app, "draw", lambda *a, **kw: (np.zeros(2), np.ones(2), np.ones((2, 2)), ()))
    with pytest.raises(ValueError, match="mutated"):
        app.validate(ENTRY, [0])


def test_bootstrap_ties_pairing_and_failures():
    ref = np.tile([.01, .01, .01], (19, 1))
    values = np.array([[.009, .009, np.nan], [.01, .01, .5]])
    ref[0, 2] = np.nan
    first, second, incomplete = app.paired_rates(ref, values, .05, np.random.default_rng(71), 20)
    assert first["native"] == 1. and first["calibrated"] == .5
    assert first["native_diff"] is None
    for name in ("native", "calibrated"):
        assert second[name + "_diff"] == second[name + "_lo"] == second[name + "_hi"] == 0
        assert incomplete[name + "_diff"] is None
    assert incomplete["calibrated"] is None
    assert incomplete["native"] == 0 and incomplete["native_max"] == .5


def test_paired_trial_schedule_checks(tmp_path):
    spec = dict(app.design(ENTRY, [0], None, False), reference=1, evaluation=1, bootstrap=5)
    source = tmp_path / "trials.csv"
    rows = [[0, "linear", 256, 2, "continuous", split, 0, method, split, "ok", .5, .1, .1, 10, 0]
            for split in app.SPLITS for method in spec["schedule"]["0"]]

    def read(records):
        with source.open("w", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(app.FIELDS)
            writer.writerows(records)
        return app.read_trials(source, spec)

    comparisons = list(app.compare(read(rows), spec))
    assert len(comparisons) == 8
    assert "Demonstration only" in app.markdown(comparisons, spec)
    with pytest.raises(ValueError, match="Missing"):
        read(rows[:-1])
    with pytest.raises(ValueError, match="Duplicate"):
        read(rows + rows[:1])
    rows[0][8] = "changed"
    with pytest.raises(ValueError, match="Mismatched"):
        read(rows)
