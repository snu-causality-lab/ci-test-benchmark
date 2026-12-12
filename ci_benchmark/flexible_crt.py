"""Conditional laws for fitted model-X conditional randomization tests.

The continuous mixture uses shifted responses as in Hyndman, Bashtannyk,
and Grunwald (1996, §5.1) with uniform nearest-neighbor weights and Gaussian
response kernels. Both CRT variants resample from an estimated law.
"""

from math import ceil

import numpy as np
from scipy.spatial import cKDTree


LOCAL_KDE_SETTINGS = (
    "training-half OLS shift with uniform nearest-neighbor residual weights, "
    "k=max(2,ceil(n_train**0.5)) on training-standardized Z, Gaussian response "
    "bandwidth k**(-1/5)*max(local residual sample SD, 0.05*global residual "
    "sample SD), unconditional KDE for empty or constant Z, "
    "same held-out statistic and 199 resamples as Gaussian CRT; continuous X"
)
LOCAL_BINARY_SETTINGS = (
    "training-half nearest-neighbor Bernoulli probabilities with 0.5 pseudocount "
    "per label, k=max(2,ceil(n_train**0.5)) on training-standardized Z, pooled "
    "Bernoulli for empty or constant Z, same held-out statistic and 199 resamples as "
    "Gaussian CRT; binary X coded 0/1"
)


def _checked_inputs(train_x, scaled_train_z, scaled_test_z, k_exponent):
    x = np.asarray(train_x, dtype=float)
    train_z = np.asarray(scaled_train_z, dtype=float)
    test_z = np.asarray(scaled_test_z, dtype=float)
    if (
        x.ndim != 1
        or train_z.ndim != 2
        or test_z.ndim != 2
        or len(train_z) != len(x)
        or train_z.shape[1] != test_z.shape[1]
        or len(x) < 2
    ):
        raise ValueError("conditional law needs compatible training and test data")
    if not all(np.isfinite(array).all() for array in (x, train_z, test_z)):
        raise ValueError("conditional law needs finite training and test data")
    if not 0 < k_exponent <= 1:
        raise ValueError("conditional law neighbor exponent must be in (0, 1]")
    usable = np.ptp(train_z, axis=0) > 0
    return x, train_z[:, usable], test_z[:, usable]


def _local_values(values, train_z, test_z, k_exponent):
    if train_z.shape[1] == 0:
        return np.broadcast_to(values, (len(test_z), len(values)))
    k = max(2, ceil(len(values) ** k_exponent))
    _, nearest = cKDTree(train_z).query(test_z, k=k, workers=1)
    return values[nearest]


def fit_local_kde(train_x, scaled_train_z, scaled_test_z, *, k_exponent=0.5):
    """Return a sampler of independent draws for the supplied test rows.

    Z is already scaled using training rows. Each density is an equal-weight
    mixture with centers at an OLS prediction plus local training residuals.
    Local residuals can vary in location, dispersion and shape.
    """
    x, train_z, test_z = _checked_inputs(
        train_x, scaled_train_z, scaled_test_z, k_exponent
    )
    train_design = np.column_stack((np.ones(len(x)), train_z))
    coefficients = np.linalg.lstsq(train_design, x, rcond=None)[0]
    residuals = x - train_design @ coefficients
    global_scale = residuals.std(ddof=1)
    if not np.isfinite(global_scale) or global_scale <= 0:
        raise ValueError("conditional KDE needs positive training residual variance")

    local = _local_values(residuals, train_z, test_z, k_exponent)
    k = local.shape[1]
    local_scale = np.maximum(local.std(axis=1, ddof=1), 0.05 * global_scale)
    bandwidth = local_scale * k ** (-0.2)
    locations = coefficients[0] + test_z @ coefficients[1:]
    test_rows = np.arange(len(test_z))

    def sample(rng):
        components = rng.integers(0, k, size=len(test_rows))
        return (
            locations
            + local[test_rows, components]
            + bandwidth * rng.standard_normal(len(test_rows))
        )

    return sample


def fit_local_binary(train_x, scaled_train_z, scaled_test_z, *, k_exponent=0.5):
    """Return a sampler with support {0, 1} for an explicitly binary X."""
    x, train_z, test_z = _checked_inputs(
        train_x, scaled_train_z, scaled_test_z, k_exponent
    )
    if not np.isin(x, [0, 1]).all():
        raise ValueError("binary conditional law requires X coded 0/1")
    local = _local_values(x, train_z, test_z, k_exponent)
    conditional_probability = (local.sum(axis=1) + 0.5) / (local.shape[1] + 1)

    def sample(rng):
        return rng.binomial(1, conditional_probability)

    return sample
