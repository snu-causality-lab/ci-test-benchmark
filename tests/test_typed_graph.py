"""Small checks for exact graph truth, mixture conditioning and raw output."""

import json

import numpy as np
import pytest
from scipy.stats import norm

from ci_benchmark.flexible_crt import fit_local_binary, fit_local_kde
from ci_benchmark.graph import _colliders, pc_stable
from ci_benchmark.graph_metrics import aggregate
from ci_benchmark.typed_graph import _test_query, main, typed_model


@pytest.mark.parametrize("name", ["binary_fork", "mixed_sinks"])
def test_population_search_recovers_skeleton_and_colliders(name):
    model = typed_model(name)
    labels = {(q.i, q.j, q.z): q.is_null for q in model.query_bank}
    assert len(labels) == 240
    assert labels[0, 1, ()]
    assert not labels[0, 1, (2,)]
    if name == "mixed_sinks":
        assert not labels[0, 1, (4,)]
        assert labels[0, 4, (2,)]
        assert not labels[4, 5, ()]
        assert labels[4, 5, (2,)]

    result = pc_stable(model.p, lambda i, j, z: float(labels[i, j, z]), 0.05, 2)
    assert result.skeleton == frozenset(model.edges)
    expected = _colliders(result.skeleton, edges=set(model.edges))
    assert expected
    assert _colliders(result.skeleton, sepsets=result.sepsets) == expected


def test_posterior_signal_agrees_with_bayes_rule_for_gaussian_leaf():
    model = typed_model("mixed_sinks")
    z = np.array([[-1.2], [0.0], [1.8]])
    p0, p1 = 0.39, 0.53
    prior = (
        (1 - p0) * (1 - p1) * 0.14
        + (1 - p0) * p1 * 0.46
        + p0 * (1 - p1) * 0.69
        + p0 * p1 * 0.87
    )
    density1 = prior * norm.pdf(z[:, 0], loc=1)
    density0 = (1 - prior) * norm.pdf(z[:, 0], loc=-1)
    assert model.posterior_signal(2, (4,), z) == pytest.approx(
        density1 / (density1 + density0)
    )

    expected = np.array([0, 1])
    assert model.posterior_signal(4, (2,), expected[:, None]) == pytest.approx(expected)


def test_binary_cli_pairs_data_and_uses_shared_metrics(tmp_path):
    output = tmp_path / "raw.json"
    assert (
        main(
            [
                "--model",
                "binary_fork",
                "--n",
                "18",
                "--replicates",
                "1",
                "--max-order",
                "0",
                "--per-class",
                "1",
                "--seed",
                "12",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    raw = json.loads(output.read_text())
    assert {row["method"] for row in raw["rows"]} == {
        "g2_stratified_asymptotic",
        "g2_stratified_perm",
        "crt_local_binary",
        "crt_oracle",
    }
    assert len({row["data_sha256"] for row in raw["rows"]}) == 1
    assert any(row["oracle"] for row in raw["rows"])
    metrics, paired = aggregate(raw)
    assert any(row["metric"] == "fixed_type_i" for row in metrics)
    assert any(row["both_included"] == 1 for row in paired)


def test_mixed_graph_passes_declarations_and_canonical_endpoints(monkeypatch):
    model = typed_model("mixed_sinks")
    data = model.sample(8, np.random.default_rng(17))

    def test(x, y, z, rng, *, binary):
        assert binary == (True, False, True, False)
        assert np.array_equal(x, data[:, 0])
        assert np.array_equal(y, data[:, 5])
        assert np.array_equal(z, data[:, (1, 4)])
        return 0.27

    monkeypatch.setattr("ci_benchmark.typed_graph.run_cmiknn_typed", test)
    assert _test_query("cmiknn_mixed_typed", model, data, [1, 12], 0, 5, (1, 4)) == 0.27


def test_mixed_crt_selects_fitted_law_by_declared_type(monkeypatch):
    model = typed_model("mixed_sinks")
    data = model.sample(8, np.random.default_rng(17))
    seen = []

    def crt(x, y, z, rng, truth, *, fit_sampler):
        assert truth is None
        seen.append(fit_sampler)
        return 0.2

    monkeypatch.setattr("ci_benchmark.typed_graph._crt", crt)
    _test_query("crt_local_typed", model, data, [1, 12], 0, 5, (1, 4))
    _test_query("crt_local_typed", model, data, [1, 12], 4, 5, (0, 1))
    assert seen == [fit_local_binary, fit_local_kde]
