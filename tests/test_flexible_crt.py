import numpy as np
import pytest

from ci_benchmark.flexible_crt import fit_local_binary, fit_local_kde


def test_kde_sampler_matches_brute_force_conditional_mixture():
    train_z = np.arange(-4.0, 5.0)
    train_x = np.array([7.0, 0.0, 2.0, -1.0, 0.0, 4.0, 3.0, 9.0, 12.0])
    test_z = np.array([-3.6, 0.3, 2.1])
    k = 3
    neighbor_indices = np.argsort(abs(test_z[:, None] - train_z), axis=1)[:, :k]
    # Training Z has zero mean, so the univariate OLS coefficients reduce
    # to the sample response mean and the ratio of two cross-products.
    intercept = train_x.mean()
    slope = np.dot(train_z, train_x) / np.dot(train_z, train_z)
    residuals = train_x - intercept - slope * train_z
    local = residuals[neighbor_indices]
    scales = np.maximum(np.std(local, axis=1, ddof=1), 0.05 * np.std(residuals, ddof=1))
    rng = np.random.default_rng(745)
    selected = rng.integers(k, size=len(test_z))
    expected = (
        intercept
        + slope * test_z
        + local[np.arange(len(test_z)), selected]
        + k ** (-0.2) * scales * rng.standard_normal(len(test_z))
    )
    fitted = fit_local_kde(train_x, train_z[:, None], test_z[:, None])
    np.testing.assert_allclose(fitted(np.random.default_rng(745)), expected)


def test_constant_conditioning_columns_match_unconditional_kde():
    x = np.array([-2.0, -1.0, 0.0, 1.0, 4.0])
    fitted = fit_local_kde(x, np.ones((len(x), 2)), np.ones((3, 2)))
    unconditional = fit_local_kde(x, np.empty((len(x), 0)), np.empty((3, 0)))
    np.testing.assert_array_equal(
        fitted(np.random.default_rng(135)), unconditional(np.random.default_rng(135))
    )


def test_binary_sampler_has_jeffreys_smoothed_local_probabilities():
    z = np.arange(9.0)[:, None]
    x = np.array([0, 0, 0, 0, 1, 1, 1, 1, 1])
    fitted = fit_local_binary(x, z, np.array([[-0.25], [8.25]]))
    expected_rng = np.random.default_rng(137)
    observed_rng = np.random.default_rng(137)
    for _ in range(3):
        np.testing.assert_array_equal(
            fitted(observed_rng), expected_rng.binomial(1, [0.125, 0.875])
        )


def test_invalid_binary_encoding_and_degenerate_continuous_fit_fail():
    no_z = np.empty((4, 0))
    with pytest.raises(ValueError, match="coded 0/1"):
        fit_local_binary(np.array([0, 0, 1, 2]), no_z, no_z)
    with pytest.raises(ValueError, match="positive training residual variance"):
        fit_local_kde(np.ones(4), no_z, no_z)
