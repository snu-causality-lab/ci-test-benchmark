"""Synthetic populations with conditional independence labels from construction."""

from collections.abc import Mapping
from numbers import Integral, Real

import numpy as np


_CORRELATION_ALTERNATIVES = ("null", "correlation")
_CONTINUOUS_ALTERNATIVES = (*_CORRELATION_ALTERNATIVES, "sign_flip", "zero_covariance")

FAMILIES = {
    "linear_gaussian": {
        "track": "continuous",
        "min_dz": 0,
        "max_dz": None,
        "alternatives": _CONTINUOUS_ALTERNATIVES,
        "description": "Standard normal Z and linear conditional means with normal marginals.",
    },
    "post_nonlinear": {
        "track": "continuous",
        "min_dz": 0,
        "max_dz": None,
        "alternatives": _CORRELATION_ALTERNATIVES,
        "description": "Smooth nonlinear signals and normal noise passed through monotone outer maps.",
    },
    "heteroskedastic": {
        "track": "continuous",
        "min_dz": 0,
        "max_dz": None,
        "alternatives": _CONTINUOUS_ALTERNATIVES,
        "description": "Nonlinear conditional means and even, Z-dependent conditional variances.",
    },
    "nonlinear_holdout": {
        "track": "continuous",
        "min_dz": 0,
        "max_dz": None,
        "alternatives": _CONTINUOUS_ALTERNATIVES,
        "description": "Heavy-tailed Z, a threshold, a two-coordinate interaction and varying variances.",
    },
    "categorical": {
        "track": "discrete",
        "min_dz": 0,
        "max_dz": None,
        "alternatives": _CORRELATION_ALTERNATIVES,
        "description": "Bernoulli covariates and two binary Gaussian-threshold endpoints.",
    },
    "mixed": {
        "track": "mixed",
        "min_dz": 0,
        "max_dz": None,
        "alternatives": _CORRELATION_ALTERNATIVES,
        "description": "Continuous X, binary Y, and alternating continuous and binary covariates.",
    },
}


def _integer(spec, name, minimum):
    value = spec.get(name)
    if (
        isinstance(value, (bool, np.bool_))
        or not isinstance(value, Integral)
        or value < minimum
    ):
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return int(value)


def _validate(spec):
    if not isinstance(spec, Mapping):
        raise TypeError("spec must be a mapping")
    family = spec.get("family")
    if not isinstance(family, str) or family not in FAMILIES:
        raise ValueError(f"unknown DGP family: {family!r}")
    metadata = FAMILIES[family]
    n = _integer(spec, "n", 1)
    dz = _integer(spec, "dz", metadata["min_dz"])
    if metadata["max_dz"] is not None and dz > metadata["max_dz"]:
        raise ValueError(f"dz exceeds {metadata['max_dz']} for {family}")
    relevant_dz = _integer(spec, "relevant_dz", 0) if "relevant_dz" in spec else dz
    if relevant_dz > dz:
        raise ValueError("relevant_dz cannot exceed dz")
    alternative = spec.get("alternative")
    if not isinstance(alternative, str) or alternative not in metadata["alternatives"]:
        raise ValueError(f"unsupported alternative for {family}: {alternative!r}")
    if alternative == "sign_flip" and dz == 0:
        raise ValueError("sign_flip requires dz >= 1")
    strength = spec.get("strength")
    if (
        isinstance(strength, (bool, np.bool_))
        or not isinstance(strength, Real)
        or not 0 <= strength < 1
    ):
        raise ValueError("strength must be a real number in [0, 1)")
    if alternative == "null" and strength != 0:
        raise ValueError("the null alternative requires strength = 0")
    return family, n, dz, relevant_dz, alternative, float(strength)


def _conditioning_variables(family, n, dz, rng):
    if family == "categorical":
        return rng.binomial(1, 0.5, size=(n, dz))
    if family == "nonlinear_holdout":
        return rng.standard_t(df=5, size=(n, dz))
    z = rng.standard_normal((n, dz))
    if family == "mixed":
        z[:, 1::2] = rng.binomial(1, 0.5, size=(n, dz // 2))
    return z


def _parameters(family, z, relevant_dz):
    if relevant_dz == 0:
        location = np.zeros(len(z))
        return location, location, 1.0, 1.0

    active = z[:, :relevant_dz]
    first = active[:, 0]
    last = active[:, -1]
    weight = 1.0 / np.sqrt(relevant_dz)
    if family == "linear_gaussian":
        weights = weight * np.linspace(0.6, 1.2, relevant_dz)
        return active @ weights, active @ weights[::-1], 1.0, 1.0
    if family == "post_nonlinear":
        mean_x = 1.8 * weight * np.sin(active).sum(axis=1)
        mean_y = weight * (1.4 * np.tanh(active) + 0.55 * (np.cos(2 * active) - 1)).sum(
            axis=1
        )
        return mean_x, mean_y, 1.0, 1.0
    if family == "heteroskedastic":
        mean_x = 1.2 * weight * np.sin(1.3 * active).sum(axis=1)
        mean_y = weight * (np.cos(1.1 * active) + 0.35 * active).sum(axis=1)
        scale_x = 0.65 + 0.35 * np.exp(-(first**2))
        scale_y = 0.65 + 0.35 * np.exp(-(last**2))
        return mean_x, mean_y, scale_x, scale_y
    if family == "nonlinear_holdout":
        mean_x = 0.8 * (first > 0) + weight * np.tanh(active).sum(axis=1)
        mean_y = weight * np.cos(active).sum(axis=1)
        if relevant_dz > 1:
            mean_y += np.tanh(first) * np.tanh(active[:, 1])
        scale_x = 0.6 + 0.3 * np.abs(np.tanh(first))
        scale_y = 0.7 + 0.4 * np.abs(np.tanh(last))
        return mean_x, mean_y, scale_x, scale_y

    # Center each binary coordinate at its Bernoulli mean.
    if family == "categorical":
        centered = active - 0.5
        effects = weight * np.linspace(0.8, 1.4, relevant_dz)
        return centered @ effects - 0.1, centered @ effects[::-1] + 0.2, 1.0, 1.0
    centered = active.copy()
    centered[:, 1::2] -= 0.5
    mean_x = weight * np.tanh(centered).sum(axis=1)
    mean_y = weight * (np.sin(centered) + 0.4 * centered).sum(axis=1)
    return mean_x, mean_y, 1.0, 1.0


def _observe(family, x, endpoint):
    if family == "post_nonlinear":
        if endpoint == "x":
            return x + 0.4 * np.tanh(x)
        return x + 0.25 * np.tanh(0.7 * x)
    if family == "categorical" or (family == "mixed" and endpoint == "y"):
        return (x > 0).astype(np.int64)
    return x


def generate(spec, rng):
    """Draw i.i.d. x, y, z and return their construction-based truth.

    ``spec`` requires ``family``, ``n``, ``dz``, ``alternative`` and
    ``strength``. The optional ``relevant_dz`` counts the first coordinates
    that enter endpoint marginals and defaults to ``dz``. In ``sign_flip``,
    the first coordinate also enters the copula, even if ``relevant_dz=0``.
    At ``dz=0``, z has shape ``(n, 0)``. Extra keys may carry caller metadata.

    Under any alternative, strength is the absolute latent error correlation.
    Sign-flip correlation changes with the sign of the first Z coordinate.
    The zero-covariance alternative mixes positive and negative correlations
    in equal proportions independently for each row. For positive strength
    the mixture is dependent, since squared errors have covariance equal to
    twice the squared strength. All alternatives preserve both conditional
    marginal distributions. Every zero-strength population satisfies CI.
    """
    family, n, dz, relevant_dz, alternative, strength = _validate(spec)
    if not isinstance(rng, np.random.Generator):
        raise TypeError("rng must be a numpy.random.Generator")

    z = _conditioning_variables(family, n, dz, rng)
    mean_x, mean_y, scale_x, scale_y = _parameters(family, z, relevant_dz)
    error_x, error_y = rng.standard_normal((2, n))
    correlation = strength
    if alternative == "sign_flip":
        correlation = strength * np.where(z[:, 0] < 0, -1.0, 1.0)
    elif alternative == "zero_covariance":
        correlation = strength * rng.choice((-1.0, 1.0), size=n)
    error_y = correlation * error_x + np.sqrt(1.0 - strength**2) * error_y
    x = _observe(family, mean_x + scale_x * error_x, "x")
    y = _observe(family, mean_y + scale_y * error_y, "y")

    def sample_x_given_z(sample_rng, conditions):
        conditions = np.asarray(conditions)
        if conditions.ndim != 2 or conditions.shape[1] != dz:
            raise ValueError(f"conditions must have shape (n, {dz})")
        mean, _, scale, _ = _parameters(family, conditions, relevant_dz)
        return _observe(
            family, mean + scale * sample_rng.standard_normal(len(conditions)), "x"
        )

    discrete_z = tuple(range(dz)) if family == "categorical" else ()
    if family == "mixed":
        discrete_z = tuple(range(1, dz, 2))
    is_null = strength == 0
    truth = {
        "is_null": is_null,
        "conditionally_uncorrelated": is_null or alternative == "zero_covariance",
        "average_conditional_covariance_zero": is_null
        or alternative in ("sign_flip", "zero_covariance"),
        "sample_x_given_z": sample_x_given_z,
        "discrete_z_columns": discrete_z,
    }
    return x, y, z, truth
