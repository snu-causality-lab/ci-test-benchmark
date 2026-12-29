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


def test_prediction_resampling_keeps_pairs_and_requires_a_positive_lower_limit():
    from extension import width_prediction_summary as summary

    ids = summary.resamples()
    assert ids.shape == (4000, 48)
    assert np.all((0 <= ids[:, :24]) & (ids[:, :24] < 24))
    assert np.all((24 <= ids[:, 24:]) & (ids[:, 24:] < 48))
    draw = np.array([[0, 0], [1, 1]])
    scores = {"median_z": np.array([.8, .5]), "empirical": np.array([.7, .4]),
              "hsic_only": np.array([.7, .2])}
    primary, *secondary = summary.contrasts(scores, draw)
    assert primary["difference_lo"] == pytest.approx(.1)
    assert primary["direction_supported"] and all(r["direction_supported"] is None for r in secondary)
    scores["empirical"] = np.array([.6, .6])
    primary = summary.contrasts(scores, draw)[0]
    assert primary["difference"] > 0 and not primary["direction_supported"]
    scores["empirical"] = scores["median_z"]
    assert not summary.contrasts(scores, draw)[0]["direction_supported"]


def test_prediction_independent_population_and_hsic_boundary():
    from extension import width_prediction_summary as summary

    task = trial.schedule()[1]
    edges, data = trial.population(task)
    graph, rebuilt = summary.regenerate(task)
    assert graph == list(map(list, edges)) and np.array_equal(data, rebuilt)
    p = {(0, 1): .05, (0, 2): .4, (1, 2): .01}
    assert summary.screen(p, 3) == {(0, 1), (1, 2)}
    p.pop((0, 1))
    with pytest.raises(ValueError):
        summary.screen(p, 3)


def test_published_prediction_is_a_paired_comparison():
    import csv
    from extension import width_prediction_summary as summary

    root = trial.ng.layers.ROOT
    folder = root/"results/frequency/width-prediction"
    with (folder/"contrasts.csv").open(newline="") as f:
        primary, = [r for r in csv.DictReader(f) if r["primary"] == "True"]
    with (folder/"trials.csv").open(newline="") as f:
        calls = {(r["graph_id"], r["method"]): r for r in csv.DictReader(f)}
    assert len(calls) == 144
    methods = ("median_z", "empirical")
    by_method = [[calls[str(i), method] for i in range(48)] for method in methods]
    assert all(r["status"] == "ok" for group in by_method for r in group)
    delta = np.subtract(*[[float(row["adj_f1"]) for row in group] for group in by_method])
    assert (primary["left"], primary["right"]) == methods
    assert float(primary["difference"]) == pytest.approx(delta.mean())
    lo, hi = np.percentile(delta[summary.resamples()].mean(axis=1), [2.5, 97.5])
    assert lo > 0 and primary["direction_supported"] == "True"
    assert [float(primary[k]) for k in ("difference_lo", "difference_hi")] == pytest.approx([lo, hi])
    for col, expected in (("retained", 51), ("fp", 14)):
        a, b = [sum(int(row[col]) for row in group) for group in by_method]
        assert a-b == expected
    line = f"+{delta.mean():.4f} [95% interval +{lo:.4f}, +{hi:.4f}]"
    assert line.replace("0.", ".") in (root/"EVIDENCE.md").read_text()


def test_threshold_transfer_uses_only_past_training_means():
    from extension import width_screen as transfer

    rows = transfer.table(transfer.OLD, "thresholds.csv")
    assert transfer.threshold(rows) == .0001
    assert transfer.threshold([dict(r, evaluation_adj_f1="unused") for r in rows]) == .0001
    with pytest.raises(ValueError):
        transfer.threshold([dict(r, training_adj_f1=0.) for r in rows])
