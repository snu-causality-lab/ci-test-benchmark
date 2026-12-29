"""Independent DAG and innovation streams, fresh query seeds and disjoint splits."""
import numpy as np

from extension import monotone_graph as trial


def test_schedule_and_settings():
    tasks = trial.schedule()
    assert [r["graph_id"] for r in tasks] == list(range(72))
    for density in ("sparse", "dense"):
        for split, n in (("training", 12), ("evaluation", 24)):
            assert sum(r["density"] == density and r["split"] == split for r in tasks) == n
    assert trial.PLAN["seed"] != trial.ng.PLAN["seed"]
    assert len(set(trial.METHODS)) == 10 and "fisher_z" not in trial.METHODS
    assert sorted(trial.order(1)) == sorted(trial.METHODS)
    assert trial.order(1) == trial.order(1) != trial.order(2)
    assert trial.stream(0) > 71
    assert len(trial.source()) == 64


def test_reconstruct_innovations_and_query_bank():
    task = trial.schedule()[0]
    arcs, sample = trial.population(task)
    old, _, _ = trial.ng.layers.population(trial.ng.PLAN, 0, task)
    assert {(a, b) for a, b, _ in arcs} != {(a, b) for a, b, _ in old}
    residual = sample.copy()
    for a, b, w in reversed(arcs):
        residual[:, b] -= w*np.tanh(sample[:, a])
    graph, noise = np.random.SeedSequence([trial.PLAN["seed"], 0]).spawn(2)
    labels = np.random.default_rng(graph).permutation(20)
    np.testing.assert_allclose(residual[:, labels], np.random.default_rng(noise).standard_normal((256, 20)),
                               rtol=0, atol=2e-15)
    bank = trial.questions(task, arcs)
    assert 0 < sum(q[-1] for q in bank) == len(bank)-len(arcs)
    assert all(1 <= len(q[2]) <= 3 for q in bank)
