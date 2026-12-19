"""Check typed DGPs and the new benchmark method entry points."""

import os

import numpy as np
import pytest

from ci_benchmark.column_types import encoded_columns
from ci_benchmark.methods import run
from ci_benchmark.mixcit import _neighborhood_scores
from ci_benchmark.mixed_backends import _mrcit, _mxm
from ci_benchmark.mixed_dgps import FAMILIES, generate
from ci_benchmark.runner import column_arguments, draw, eligible_methods


@pytest.mark.parametrize("family", FAMILIES)
def test_typed_generator_and_sampler(family):
    spec = dict(family=family, n=80, dz=2, alternative="null", strength=0)
    null = draw(spec, 82, False, True)
    name = FAMILIES[family]["alternatives"][0]
    alternative = generate(dict(spec, alternative=name, strength=0.8), np.random.default_rng(82))
    for index in (0, 2):
        np.testing.assert_array_equal(null[index], alternative[index])
    assert np.any(null[1] != alternative[1])
    kinds = FAMILIES[family]["column_types"]
    assert column_arguments("ffci_tetrad", spec, True)["column_types"] == (kinds[1], kinds[0], *kinds[2:])
    assert eligible_methods(dict(methods=["ffci_tetrad", "cg_lrt_micd"]), spec) == ["ffci_tetrad"]
    for observed, sampler in zip(null[:2], ("sample_x_given_z", "sample_y_given_z"), strict=True):
        sampled = null[3][sampler](np.random.default_rng(5), null[2])
        assert sampled.shape == observed.shape


def test_type_recoding_and_dense_kernel_conformance():
    rng = np.random.default_rng(72)
    sample = rng.normal(size=(40, 4))
    x, y, z = sample[:, 0], sample[:, 1], sample[:, 2:]
    dense = run("kci_rbf_median", x, y, z, rng)
    typed = run("kci_rbf_delta", x, y, z, rng, column_types=("continuous",) * 4)
    assert typed == pytest.approx(dense, abs=1e-13)

    labels = 2**53 + np.arange(len(x)) % 3
    recoded, levels = next(encoded_columns(labels, y, z, ("nominal", "continuous", "continuous", "continuous")))
    assert levels == 3
    np.testing.assert_array_equal(recoded, np.arange(len(x)) % 3)
    types = ("nominal", "continuous", "continuous", "continuous")
    orig = run("kci_rbf_delta", labels, y, z, rng, column_types=types)
    permuted = run("kci_rbf_delta", np.array([4, -20, 11])[recoded], y, z, rng, column_types=types)
    assert orig == permuted


def test_mixcit_local_polynomial_respects_strata():
    x = np.arange(12, dtype=float)[:, None]
    stratum = x.astype(int) % 2
    signal = x[:, 0] * 0.5 + 100 * stratum[:, 0]
    neighborhood_response = np.broadcast_to(signal, (len(x), len(x)))
    intercept, overlap = _neighborhood_scores(x, stratum, neighborhood_response, 3, 1)
    np.testing.assert_allclose(intercept, signal, atol=1e-12)
    assert np.all(~overlap[stratum[:, 0] == 0][:, stratum[:, 0] == 1])


@pytest.mark.skipif(not os.environ.get("CI_BENCHMARK_MIXED_SOURCE"), reason="mixed source runtime absent")
def test_pinned_r_and_hcm_on_multilevel_query():
    rng = np.random.default_rng(22)
    x, y, z, _ = generate(dict(family="mixed_cont_ordinal", n=140, dz=2, alternative="dispersion", strength=.6), rng)
    kinds = ("continuous", "ordinal", "continuous", "nominal")
    ro, direct_mxm = _mxm()
    columns = ro.DataFrame({
        "a": ro.FloatVector(x), "b": ro.r["ordered"](ro.IntVector(y)),
        "c": ro.FloatVector(z[:, 0]), "d": ro.r["factor"](ro.IntVector(z[:, 1].astype(int))),
    })
    direct = np.exp(direct_mxm(1, 2, ro.IntVector([3, 4]), columns)[1])
    expected = run("mxm_mm", x, y, z, rng, column_types=kinds)
    assert expected == pytest.approx(direct, abs=1e-12)

    import pandas as pd

    utils, direct_mrcit = _mrcit()
    input_data = pd.DataFrame({
        0: utils.normalize_biweight(x).astype(np.float32), 1: y.astype(object),
        2: utils.normalize_biweight(z[:, 0]).astype(np.float32), 3: z[:, 1].astype(object),
    })
    state = np.random.get_state()
    try:
        reference_seed = int(np.random.default_rng(33).integers(2**32))
        np.random.seed(reference_seed)
        direct = direct_mrcit(utils.data_preprocess(input_data)).fit(0, 1, [2, 3])
    finally:
        np.random.set_state(state)
    trial = run("mrcit_author", x, y, z, np.random.default_rng(33), column_types=kinds)
    assert trial == direct
    np.testing.assert_array_equal(np.random.get_state()[1], state[1])
