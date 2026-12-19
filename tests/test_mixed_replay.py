"""Conformance for the paired population and the native-score CRT paths."""

import json
import os
from pathlib import Path

import numpy as np
import pytest

from ci_benchmark.methods import run
from extension.mixed_replay import workload
from extension.replay_data import SAWTOOTH_SD, author_source, draw
from extension.replay_statistics import ORACLE_METHODS, oracle_call, score


SUITE = json.loads((Path(__file__).resolve().parents[1] / "suites/mixed-replay.json").read_text())


def test_sawtooth_pairing_and_workload_coverage():
    cases = [case for case in SUITE["cases"] if case["source"] == "sawtooth"]
    outcomes = [draw(SUITE, case, "null", 7) for case in cases]
    base, shift, quadratic, both = outcomes
    for query in outcomes:
        np.testing.assert_array_equal(query.z, base.z)
    np.testing.assert_allclose(shift.x - base.x, .3 * (base.z[:, 1] % 2), atol=1e-14)
    np.testing.assert_array_equal(quadratic.x, base.x)
    np.testing.assert_allclose(both.y - shift.y, .5 * base.z[:, 0]**2, atol=1e-14)
    np.testing.assert_allclose((both.x - both.x_mean) / SAWTOOTH_SD, (base.x - base.x_mean) / SAWTOOTH_SD)
    target, records = workload(SUITE, "oracle", 11)
    assert target["id"] == "sawtooth-both" and records[-1] == ("alternative", 79)


@pytest.mark.skipif(not os.environ.get("CI_BENCHMARK_REPLAY_SOURCE"), reason="author replay sources absent")
def test_author_generators():
    case = dict(SUITE["cases"][4], n=60)
    outputs = []
    for split, coupling in (("null", 0), ("alternative", .5)):
        expected = draw(SUITE, case, split, 3)
        module = author_source("popescu")
        rng_state = np.random.get_state()
        try:
            np.random.seed(3)
            z, mask = module.generate_z(60, 1, 1, dict(noise_mean=0, noise_std=1), num_classes=2)
            data, _, _ = module.generate_x_and_y(z, mask, coupling=coupling)
        finally:
            np.random.set_state(rng_state)
        np.testing.assert_array_equal(data, np.column_stack((expected.x, expected.y, expected.z)))
        outputs.append(expected)
    np.testing.assert_array_equal(outputs[0].z, outputs[1].z)
    config = dict(SUITE["cases"][0], n=60)
    assert draw(SUITE, config, "null", 0).types == ("continuous", "continuous", "continuous", "nominal")
    assert draw(SUITE, config, "alternative", 0).x.shape == (60,)


@pytest.mark.skipif(not os.environ.get("CI_BENCHMARK_REPLAY_SOURCE"), reason="native replay runtime absent")
@pytest.mark.parametrize("method", ORACLE_METHODS)
def test_raw_and_native_pvalue_conformance(method):
    case = dict(SUITE["cases"][-1], n=150)
    query = draw(SUITE, case, "null", 0)
    expected = run(method, query.x, query.y, query.z, np.random.default_rng(59), column_types=query.types)
    observed, pvalue = score(method, query, 59)
    raw_only, _ = score(method, query, 59, native=False)
    assert observed == raw_only and pvalue == expected
    result = oracle_call(method, query, 59, 62, 9)
    assert result["statistic"] == observed and result["native_pvalue"] == expected
    assert result["pvalue"] == (result["exceedances"] + 1) / 10
