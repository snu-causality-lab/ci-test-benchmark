"""Numerical conformance of the fixed-holdout SplitKCI implementation."""

from math import fsum

import numpy as np
import pytest

from ci_benchmark.methods import run
from ci_benchmark.splitkci import _statistic_kernel, run_splitkci
from ci_benchmark.runner import method_seed_for, seed_for


def test_splitkci_matches_the_author_statistic_for_fixed_splits_and_signs():
    # Independently computed with authors' commit 401b413d, torch 2.7.1, and
    # matched float64 arithmetic and float32-epsilon ridge grids. The author's
    # strict, uncorrected p-value is replaced with the paper's inclusive rule.
    rng = np.random.default_rng(51)
    x = rng.normal(size=28)
    y = np.sin(x) + rng.normal(size=28)
    z = rng.normal(size=(28, 3))
    x, y, z = [values.astype(np.float32).astype(float) for values in (x, y, z)]
    rng = np.random.default_rng(84)
    test, first, second = np.split(rng.permutation(len(x)), [14, 21])
    kernel = _statistic_kernel(x, y, z, test, first, second)
    expected_statistics = [
        0.05430040566188671,
        -0.011366602303283837,
        -0.006557013287747142,
        -0.0045385518164945985,
        -0.015081331582456827,
        -0.00801947842118807,
    ]
    signs = np.vstack((np.ones(len(test)), 2 * rng.integers(2, size=(5, len(test))) - 1))
    observed_statistics = np.einsum("ij,ij->i", signs @ kernel, signs)
    np.testing.assert_allclose(observed_statistics, expected_statistics, atol=3e-9)
    assert run_splitkci(x, y, z, np.random.default_rng(84)) == 0.015


@pytest.mark.parametrize("method, draws", [("splitkci_fixed", 199), ("splitkci_fixed_1999", 1999)])
def test_splitkci_configuration_matches_scalar_rank(method, draws):
    rng = np.random.default_rng(51)
    x = rng.normal(size=28)
    y = np.sin(x) + rng.normal(size=28)
    z = rng.normal(size=(28, 3))
    rng = np.random.default_rng(84)
    test, first, second = np.split(rng.permutation(len(x)), [14, 21])
    kernel = _statistic_kernel(x, y, z, test, first, second)
    observed = fsum(kernel.flat)
    tolerance = 8 * np.finfo(float).eps * fsum(abs(k) for k in kernel.flat)
    exceedances = 0
    for _ in range(draws):
        signs = 2 * rng.integers(2, size=len(test)) - 1
        score = fsum(k * sign for k, sign in zip(kernel.flat, np.outer(signs, signs).flat))
        exceedances += score >= observed - tolerance
    assert run(method, x, y, z, np.random.default_rng(84)) == (1 + exceedances) / (1 + draws)


def test_splitkci_scope():
    x = np.arange(9, dtype=float)
    z = x[:, None]
    assert run_splitkci(x, np.ones_like(x), z, np.random.default_rng(1)) == 1.0
    with pytest.raises(ValueError, match="nonempty conditioning set"):
        run_splitkci(x, x, np.empty((len(x), 0)), np.random.default_rng(1))
    with pytest.raises(ValueError, match="two rows per fit and four holdout rows"):
        run_splitkci(x[:7], x[:7], z[:7], np.random.default_rng(1))


def test_bootstrap_budget_keeps_the_default_rng_stream():
    rng = np.random.default_rng(32)
    x, y, z = rng.normal(size=(3, 24))
    p = run_splitkci(x, y, z[:, None], np.random.default_rng(9), bootstrap_count=9)
    assert p >= 0.1 and p * 10 == pytest.approx(round(p * 10))
    keys = ("resolution", "null", 0)
    assert method_seed_for("splitkci_fixed_1999", *keys) == seed_for(
        "method", "splitkci_fixed", *keys
    )
