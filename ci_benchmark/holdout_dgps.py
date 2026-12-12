"""Independent holdout laws with exact conditional marginals.

Rows are i.i.d. Observed covariates come from a Gaussian AR(1) across
columns with correlation 0.52 between adjacent coordinates. The mixed
law additionally thresholds the odd-numbered coordinates (zero-based).
All endpoint parameters are functions of the observed covariates.

The Gaussian copula law applies strictly increasing transformations to
two conditionally standard normal variables with correlation rho(z).
Zero correlation gives conditional independence, and a nonzero value on
a set of positive probability gives conditional dependence. The signed
alternative reverses the direction across the first covariate.

The tail law starts with two conditionally uniform residuals on [-1, 1].
Let A and B be their tail indicators encoded as -1 and +1, where a tail
is an absolute residual greater than 1/2. We draw A fairly, then draw B
with E[B | A, Z=z] = a(z) A. Thus B is also fair and
E[AB | Z=z] = a(z). Within the selected half of the magnitude range,
the second magnitude is uniform and its sign is fair and independent.
The residuals are independent when a(z) is zero. When a(z) is nonzero,
the tail indicators give dependence even though the covariance of the
residuals is zero. The endpoint transformations are invertible given Z
and preserve residual symmetry.

For the continuous-binary law, E[Y | X, Z=z] is p(z) plus a coefficient
times a bounded residual score. The standard normal residual induces a
uniform U = Phi(residual). Both 2U-1 and 2|2U-1|-1 have mean zero and
positive variance, so the perturbation preserves the entire Bernoulli
marginal. Its coefficient is strength times min(p(z), 1-p(z)), keeping
the probabilities in [0, 1]. A nonzero coefficient makes the conditional
probability depend on X. Zero strength gives conditional independence.

All laws share a nonlinear covariate index that shifts the conditional
means of both endpoints. For each law, the two conditional means are
strictly monotone functions of this nonconstant index, so their
covariance is nonzero even under the conditional null. Conditional scales
also vary with Z. The oracle samplers use the same marginal transforms as
the joint generator and take independent random draws conditional on Z.
"""

from functools import partial
from operator import index

import numpy as np
from scipy.special import expit, ndtr


FAMILIES = {
    "gaussian_copula": {
        "track": "continuous",
        "alternatives": ("directional", "sign_switch"),
        "description": "Transformed Gaussian copula with covariate-dependent correlation.",
    },
    "tail_coupling": {
        "track": "continuous",
        "alternatives": ("tail_agreement", "tail_switch"),
        "description": "Association between residual magnitudes with independent signs.",
    },
    "continuous_binary": {
        "track": "mixed",
        "alternatives": ("graded", "symmetric"),
        "description": "Bernoulli propensity driven by a centered continuous residual score.",
    },
}


def _covariates(rng, n, dz, mixed):
    z = rng.standard_normal((n, dz))
    correlation = 0.52
    innovation_scale = np.sqrt(1 - correlation**2)
    for column in range(1, dz):
        z[:, column] = correlation * z[:, column - 1] + innovation_scale * z[:, column]
    if mixed:
        z[:, 1::2] = z[:, 1::2] > -0.25
    return z


def _covariate_index(z):
    coordinates = np.arange(z.shape[1])
    weights = (-1.0) ** coordinates / np.sqrt(1 + coordinates)
    projection = z @ (weights / np.linalg.norm(weights))
    return 0.85 * z[:, 0] + 0.65 * np.sin(1.15 * projection)


def _draw_normal(transform, rng, z):
    return transform(z, rng.standard_normal(len(z)))


def _draw_uniform(transform, rng, z):
    return transform(z, rng.uniform(-1, 1, size=len(z)))


def _copula_x(z, residual):
    location = 1.25 * _covariate_index(z)
    scale = 0.50 + 0.85 * expit(z[:, -1])
    return location + scale * np.sinh(0.65 * residual)


def _copula_y(z, residual):
    location = -0.95 * _covariate_index(z)
    scale = 0.55 + 0.77 * expit(-z[:, 0])
    residual = np.expm1(0.55 * residual) - np.expm1(0.55**2 / 2)
    return location + scale * residual


def _gaussian_copula(rng, z, alternative, strength):
    x_residual = rng.standard_normal(len(z))
    innovation = rng.standard_normal(len(z))
    rho = strength * (0.60 + 0.34 * expit(z[:, 0]))
    if alternative == "sign_switch":
        rho *= np.where(z[:, 0] >= 0, 1, -1)
    y_residual = rho * x_residual + np.sqrt(1 - rho**2) * innovation
    return (
        _copula_x(z, x_residual),
        _copula_y(z, y_residual),
        partial(_draw_normal, _copula_x),
        partial(_draw_normal, _copula_y),
    )


def _tail_x(z, residual):
    location = 0.80 * _covariate_index(z)
    scale = 0.35 + 0.85 * expit(-z[:, -1])
    return location + scale * np.sin(np.pi * residual / 2)


def _tail_y(z, residual):
    location = 0.67 * np.arcsinh(_covariate_index(z))
    scale = 0.30 + expit(z[:, 0])
    return location + scale * np.sign(residual) * np.abs(residual) ** 0.65


def _tail_coupling(rng, z, alternative, strength):
    x_residual = rng.uniform(-1, 1, size=len(z))
    x_tail = np.where(np.abs(x_residual) > 0.5, 1, -1)
    association = strength * (0.68 + 0.28 * expit(z[:, -1]))
    if alternative == "tail_switch":
        association *= np.where(z[:, 0] >= 0, 1, -1)
    y_tail = rng.random(len(z)) < (1 + association * x_tail) / 2
    y_magnitude = (rng.random(len(z)) + y_tail) / 2
    y_sign = np.where(rng.random(len(z)) < 0.5, -1, 1)
    return (
        _tail_x(z, x_residual),
        _tail_y(z, y_sign * y_magnitude),
        partial(_draw_uniform, _tail_x),
        partial(_draw_uniform, _tail_y),
    )


def _mixed_x(z, residual):
    location = 1.18 * _covariate_index(z)
    scale = 0.45 + 0.80 * expit(z[:, -1])
    return location + scale * residual


def _mixed_probability(z):
    return 0.05 + 0.90 * expit(1.4 * _covariate_index(z) - 0.32)


def _sample_mixed_y(rng, z):
    return rng.binomial(1, _mixed_probability(z))


def _continuous_binary(rng, z, alternative, strength):
    x_residual = rng.standard_normal(len(z))
    score = 2 * ndtr(x_residual) - 1
    if alternative == "symmetric":
        score = 2 * np.abs(score) - 1
    probability = _mixed_probability(z)
    max_perturbation = np.minimum(probability, 1 - probability)
    conditional_probability = probability + strength * max_perturbation * score
    return (
        _mixed_x(z, x_residual),
        rng.binomial(1, conditional_probability),
        partial(_draw_normal, _mixed_x),
        _sample_mixed_y,
    )


_GENERATORS = {
    "gaussian_copula": _gaussian_copula,
    "tail_coupling": _tail_coupling,
    "continuous_binary": _continuous_binary,
}


def generate(spec, rng):
    """Generate a holdout sample and its conditional marginal samplers."""
    family = spec["family"]
    n, dz = index(spec["n"]), index(spec["dz"])
    alternative, strength = spec["alternative"], float(spec["strength"])
    is_null = alternative == "null"
    if n < 1 or dz < 1:
        raise ValueError("n and dz must be positive")
    if is_null and strength != 0:
        raise ValueError("null strength must be zero")
    if not is_null:
        if alternative not in FAMILIES[family]["alternatives"]:
            raise ValueError(f"unknown alternative {alternative!r} for {family!r}")
        if not 0 < strength <= 1:
            raise ValueError("alternative strength must be in (0, 1]")

    z = _covariates(rng, n, dz, mixed=FAMILIES[family]["track"] == "mixed")
    x, y, sample_x_given_z, sample_y_given_z = _GENERATORS[family](rng, z, alternative, strength)
    return x, y, z, {
        "is_null": is_null,
        "sample_x_given_z": sample_x_given_z,
        "sample_y_given_z": sample_y_given_z,
    }
