"""Independent fixtures for the mixed FFCI residual and null calculations."""

import os
from pathlib import Path

import numpy as np
import pytest
from scipy.linalg import lstsq
from scipy.stats import chi2

from ci_benchmark.ffci_adapter import _backend, _dataset
from extension.ffci_factors import (
    cache, design, gaussian_residual, native_features, residuals, schedule, settings, spectrum,
)
from extension.replay_data import draw
from extension.summarize_ffci_factors import summarize, variants


def test_matched_ridge_and_interaction_space():
    group = np.repeat(np.arange(3), 5)
    z = np.tile(np.arange(-2, 3), 3)
    indicators = np.eye(3)[group] - 1/3
    additive = np.column_stack([z, indicators])
    crossed = design(additive, group, "interaction")
    np.testing.assert_array_equal(crossed[:, :4], additive)
    xy = (z * (group - 1))[:, None]
    np.testing.assert_allclose(residuals(additive, xy, 1), xy, atol=1e-14)
    assert np.linalg.norm(residuals(crossed, xy, 1e-5)) < 1e-5
    np.testing.assert_allclose(residuals(additive, z[:, None], 30), z[:, None] / 2, atol=1e-14)


def test_spectrum_uses_uncentered_products_and_sample_divisor():
    x = np.array([[-1.], [0.], [1.]])
    stat, weights, p = spectrum(x, x, 1e-12)
    assert stat == pytest.approx(3)
    assert weights.tolist() == pytest.approx([1])
    assert p == pytest.approx(chi2.sf(3, 1))


def test_frozen_cosines_match_quadrature_and_reject_wrong_maps():
    x = np.linspace(-3, 3, 17)
    mean = np.sin(x)
    frequency, phase = np.array([.8, 1.7]), np.array([.1, .6])
    raw = np.cos(x[:, None] * frequency + phase)
    fx = (raw - raw.mean(0)) / raw.std(0, ddof=1)
    rx, error = gaussian_residual(x, mean, fx, frequency, phase)
    nodes, weights = np.polynomial.hermite.hermgauss(48)
    points = mean[:, None, None] + np.sqrt(2) * nodes[None, :, None]
    integrated = np.einsum("ijk,j->ik", np.cos(points * frequency + phase), weights) / np.sqrt(np.pi)
    np.testing.assert_allclose(rx, (raw - integrated) / raw.std(0, ddof=1), atol=1e-12)
    assert error < 1e-12
    with pytest.raises(ValueError, match="feature map"):
        gaussian_residual(x, mean, fx, frequency, phase + .1)


def test_schedule_keeps_evaluations_and_reference_seeds_apart():
    suite = {"replicates": {"gfcm": dict(reference=2, null=3, alternative=3)}}
    case = dict(source="gfcm", evaluation_seed=10, reference_seed=13)
    assert len(schedule(dict(fresh_evaluation_seed=15), suite, case)) == 12
    for start in (9, 13):
        with pytest.raises(ValueError, match="overlapping"):
            schedule(dict(fresh_evaluation_seed=start), suite, case)


def test_discordant_calls_are_paired_by_replicate():
    config = dict(conditional_designs=["additive", "interaction"], ridge_multipliers=[1., .0001],
                  x_control="frozen_map_gaussian", bootstrap_draws=100)
    cells = variants(config)
    group = []
    for j, (kind, ridge) in enumerate(cells):
        for i in ([0, 1, 2] if j == 0 else [2, 0, 1]):
            group.append(dict(design=kind, ridge=ridge, statistic=1., mean=1., replicate=i,
                              gamma_p=[.04, .5, .05][i], davies_p=[.4, .03, .05][i]))
    metrics, paired = summarize(group, cells, .05, config, np.random.default_rng(22))
    assert all(row["rejected"] == 2 for row in metrics)
    for row in paired:
        changes = int(row["from_reference"] != row["to_reference"])
        assert row["from_only"] == row["to_only"] == changes
        assert row["difference"] == 0


@pytest.mark.skipif(not os.environ.get("CI_BENCHMARK_REPLAY_SOURCE"), reason="author replay runtime absent")
@pytest.mark.parametrize("split", ["null", "alternative"])
def test_interactions_by_stratum_and_native_cosines_by_quadrature(split):
    path = Path(__file__).resolve().parents[1] / "suites/gfcm-cc-ffci-factors.json"
    config, suite, case, _ = settings(path)
    query = draw(suite, dict(case, evaluation_seed=config["fresh_evaluation_seed"]), split, 0)
    _, _, x, y, z, (rx, _) = native_features(query)
    group = query.z[:, 1]
    # A different basis and solver for the same penalty on stratum-specific slopes.
    within = [np.sqrt(3) * z[:, :-3] * (group == level)[:, None] for level in range(3)]
    matrix = np.column_stack([z[:, -3:], *within])
    matrix -= matrix.mean(0)
    target = np.column_stack([x, y])
    for mult in config["ridge_multipliers"]:
        penalty = np.square(z).sum() / z.shape[1] * mult
        gram_root = np.sqrt(penalty) * np.eye(matrix.shape[1])
        augmented = np.vstack([matrix, gram_root])
        response = np.pad(target, ((0, matrix.shape[1]), (0, 0)))
        expected = target - matrix @ lstsq(augmented, response, lapack_driver="gelsy")[0]
        actual = residuals(design(z, group, "interaction"), target, penalty)
        np.testing.assert_allclose(actual, expected, atol=1e-8)

    # Integrate Tetrad's own map, without regenerating its frequencies in Python.
    jpype, tetrad, _ = _backend()
    _, data, variables, given = _dataset(query.x, query.y, query.z, column_types=query.types)
    test = tetrad.search.test.FfCi(data)
    test.checkIndependence(variables.get(0), variables.get(1), given)
    key, = [k for k in cache(test, "featCache") if k.startswith("X|")]
    seed = int(key.split("|seed=")[1].split("|")[0])
    bw, = [v for k, v in cache(test, "bw2Cache").items() if k.startswith("X|")]
    method, = [m for m in test.getClass().getDeclaredMethods() if m.getName() == "rffFeatures"]
    method.setAccessible(True)
    nodes, weights = np.polynomial.hermite.hermgauss(48)
    idx = np.array([np.flatnonzero(group == k)[0] for k in range(3)])
    mu = np.array([-1., 0., 1.]) + .8 * query.z[idx, 0]
    points = mu[:, None] + np.sqrt(2) * nodes
    values = np.r_[query.x, points.ravel()]
    scaled = (values - query.x.mean()) / query.x.std(ddof=1)
    inputs = jpype.JArray(jpype.JDouble, 2)(scaled[:, None])
    raw = np.array(method.invoke(test, inputs, jpype.JInt(10), jpype.JDouble(bw), jpype.JLong(seed)))
    observed, grid = raw[:len(x)], raw[len(x):].reshape(3, len(nodes), 10)
    integrated = np.einsum("ijk,j->ik", grid, weights) / np.sqrt(np.pi)
    np.testing.assert_allclose(rx[idx], (observed[idx] - integrated) / observed.std(0, ddof=1), atol=1e-9)
