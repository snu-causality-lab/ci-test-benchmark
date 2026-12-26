"""Checks for the paired sawtooth design and the frozen-map intervention."""

import os
from pathlib import Path

import numpy as np
import pytest

from ci_benchmark.ffci_adapter import _backend
from extension.ffci_factors import cache, capture_native_features, frozen_x
from extension.ffci_sawtooth import outcomes, paired_contrasts, plan
from extension.replay_data import SAWTOOTH_SD, draw


MANIFEST = Path(__file__).resolve().parents[1] / "suites/ffci-sawtooth.json"


def test_sawtooth_pair_changes_only_nominal_shift():
    config, _, cases, schedule = plan(MANIFEST)
    assert len(schedule) == 400
    a = draw(config, cases["unshifted"], "null", 0)
    b = draw(config, cases["shifted"], "null", 0)
    np.testing.assert_array_equal(a.z, b.z)
    shift = .3 * (a.z[:, 1] % 2)
    for before, after in ((a.x, b.x), (a.y, b.y), (a.x_mean, b.x_mean)):
        np.testing.assert_allclose(after - before, shift, atol=1e-14)


def test_four_arm_difference_preserves_pairing_and_missing_bounds():
    rejection = {
        ("null", "shifted", "default"): np.ones(3),
        ("null", "unshifted", "default"): np.array([0, 1, 0]),
        ("null", "shifted", "known_x"): np.array([0, 1, np.nan]),
        ("null", "unshifted", "known_x"): np.array([0, 1, 0]),
        ("alternative", "shifted", "default"): np.array([1, 1]),
        ("alternative", "shifted", "known_x"): np.array([1, 0]),
    }
    result = {r["contrast"]: r for r in paired_contrasts(rejection, dict(bootstrap_seed=1, bootstrap_draws=30))}
    correction = result["removed_shift_excess"]
    assert correction["complete"] == 2
    assert correction["difference"] == .5
    assert correction["all_attempt_low"] == pytest.approx(1 / 3)
    assert correction["all_attempt_high"] == pytest.approx(2 / 3)
    assert result["known_x_minus_default_alternative_shifted"]["difference"] == -.5


@pytest.mark.skipif(not os.environ.get("CI_BENCHMARK_FFCI_JAR"), reason="pinned Tetrad runtime absent")
def test_known_x_sawtooth_matches_tetrad_cosines_integrated_by_quadrature():
    config, _, cases, _ = plan(MANIFEST)
    case = dict(cases["shifted"], n=128)
    query = draw(config, case, "null", 0)
    _, _, x, _, _, test, key = capture_native_features(query, levels=8)
    control, observed_error = frozen_x(test, query, key, x, query.x_mean, noise_sd=SAWTOOTH_SD)
    assert observed_error < 1e-8
    jpype, _, _ = _backend()
    seed = int(key.split("|seed=")[1].split("|")[0])
    bandwidth, = [v for k, v in cache(test, "bw2Cache").items() if k.startswith("X|")]
    method, = [m for m in test.getClass().getDeclaredMethods() if m.getName() == "rffFeatures"]
    method.setAccessible(True)
    nodes, weights = np.polynomial.hermite.hermgauss(48)
    idx = np.unique(query.z[:, 1], return_index=True)[1]
    points = query.x_mean[idx, None] + np.sqrt(2) * SAWTOOTH_SD * nodes
    values = np.r_[query.x, points.ravel()]
    scaled = (values - query.x.mean()) / query.x.std(ddof=1)
    inputs = jpype.JArray(jpype.JDouble, 2)(scaled[:, None])
    raw = np.array(method.invoke(test, inputs, jpype.JInt(10), jpype.JDouble(bandwidth), jpype.JLong(seed)))
    seen, grid = raw[:len(x)], raw[len(x):].reshape(len(idx), len(nodes), 10)
    integrated = np.einsum("ijk,j->ik", grid, weights) / np.sqrt(np.pi)
    np.testing.assert_allclose(control[idx], (seen[idx] - integrated) / seen.std(0, ddof=1), atol=1e-9)
    result = outcomes(query, config["eigenvalue_cutoff"])
    assert not result["default_error"] and not result["known_x_error"], result
