"""Synthetic CI populations with exact labels and known conditional marginals.

All coordinates of Z are independent uniforms on [-1, 1]. Continuous
endpoints are increasing affine transforms, given Z, of unit-interval ranks.
Their conditional locations and scales vary with nonlinear summaries of Z.
The zero-strength setting makes the endpoints independent given Z. In both
families the alternative keeps the full conditional marginals fixed.
"""

from operator import index

import numpy as np


FAMILIES = {
    "tail_checkerboard": {
        "track": "continuous",
        "alternatives": ("tail_association",),
        "description": "Continuous endpoints with copula dependence confined to pairs of tail ranks.",
    },
    "binary_dispersion": {
        "track": "mixed",
        "alternatives": ("conditional_dispersion",),
        "description": "A binary endpoint changes the dispersion of a continuous endpoint given Z.",
    },
}


def _z_features(z):
    z = np.asarray(z)
    scale = np.sqrt(max(1, z.shape[1]))
    location_score = np.tanh(z.sum(axis=1) / scale)
    dispersion_score = np.tanh((z**2 - 1 / 3).sum(axis=1) / scale)
    return location_score, dispersion_score


def _band_ranks(rng, lower_probability, upper_probability, width):
    choice = rng.random(lower_probability.size)
    within = rng.random(lower_probability.size)
    lower = choice < lower_probability
    upper = choice >= 1 - upper_probability
    return np.where(
        lower,
        width * within,
        np.where(upper, 1 - width + width * within, width + (1 - 2 * width) * within),
    )


def _tail_x_quantile(u, location_score, dispersion_score):
    location = 1.4 * location_score + 0.25 * dispersion_score
    half_width = 1 + 0.35 * dispersion_score
    return location + half_width * (2 * u - 1)


def _sample_tail_x(rng, z):
    location_score, dispersion_score = _z_features(z)
    return _tail_x_quantile(
        rng.random(location_score.size), location_score, dispersion_score
    )


def _tail_y_quantile(v, location_score, dispersion_score):
    location = 0.8 * np.sin(np.pi * location_score) - 0.4 * dispersion_score
    return location + (0.8 + 0.35 * dispersion_score) * (2 * v - 1)


def _sample_tail_y(rng, z):
    location_score, dispersion_score = _z_features(z)
    return _tail_y_quantile(
        rng.random(location_score.size), location_score, dispersion_score
    )


def _tail_checkerboard(rng, z, strength):
    """Use copula density 1 + strength*h(u)*h(v) conditional on Z.

    The function h is -1 in the bottom band of width q, +1 in the top
    band of width q, and 0 elsewhere. It integrates to zero, so integrating
    the joint density over either rank gives a uniform marginal. The
    joint upper-band probability is q**2 * (1 + strength), compared with
    q**2 under independence. This proves dependence at every strength > 0.
    """
    q = 0.15
    location_score, dispersion_score = _z_features(z)
    u = rng.random(z.shape[0])
    h_u = (u >= 1 - q).astype(float) - (u < q)
    v = _band_ranks(rng, q * (1 - strength * h_u), q * (1 + strength * h_u), q)
    x = _tail_x_quantile(u, location_score, dispersion_score)
    y = _tail_y_quantile(v, location_score, dispersion_score)
    return x, y


def _binary_probability(location_score):
    return 0.5 + 0.3 * location_score


def _sample_binary_x(rng, z):
    location_score, _ = _z_features(z)
    return rng.binomial(1, _binary_probability(location_score))


def _dispersion_y_quantile(v, location_score, dispersion_score):
    location = np.sin(np.pi * location_score) + dispersion_score
    return location + (1 + 0.35 * dispersion_score) * (2 * v - 1)


def _sample_dispersion_y(rng, z):
    location_score, dispersion_score = _z_features(z)
    return _dispersion_y_quantile(
        rng.random(location_score.size), location_score, dispersion_score
    )


def _binary_dispersion(rng, z, strength):
    """Give rank V density 1 + strength*(X-p(Z))*g(v) given X and Z.

    The function g is +1 on the outer quartiles and -1 on the middle half.
    It integrates to zero, and averaging the density over X ~ Bernoulli(p)
    gives a uniform V. By symmetry the conditional mean of V is always 1/2.
    The probability of either outer quartile, taken together, is higher by
    strength/2 for X=1 than for X=0 at every Z. This proves dependence at
    every strength > 0 even though the conditional covariance is zero.
    """
    location_score, dispersion_score = _z_features(z)
    p = _binary_probability(location_score)
    x = rng.binomial(1, p)
    tail_probability = 0.25 * (1 + strength * (x - p))
    v = _band_ranks(rng, tail_probability, tail_probability, 0.25)
    y = _dispersion_y_quantile(v, location_score, dispersion_score)
    return x, y


def generate(spec, rng):
    """Return x, y, z and exact truth for a population set by spec.

    The spec gives family, n, dz, strength, and alternative. Use alternative
    'null' at strength 0, or a listed family alternative with 0 < strength <= 1.
    Returned endpoints are vectors, and Z has shape (n, dz). The two
    conditional samplers in truth each accept a NumPy generator and a matrix
    of conditioning rows.
    """
    family = spec["family"]
    metadata = FAMILIES[family]
    n = index(spec["n"])
    dz = index(spec["dz"])
    strength = float(spec["strength"])
    alternative = spec["alternative"]
    is_null = alternative == "null"
    if n < 1 or dz < 0:
        raise ValueError("n must be positive and dz must be nonnegative")
    if is_null and strength != 0:
        raise ValueError("null strength must be 0")
    if not is_null and (
        alternative not in metadata["alternatives"] or not 0 < strength <= 1
    ):
        raise ValueError("choose a listed family alternative and a strength in (0, 1]")

    z = rng.uniform(-1, 1, size=(n, dz))
    if family == "tail_checkerboard":
        x, y = _tail_checkerboard(rng, z, strength)
        sample_x_given_z = _sample_tail_x
        sample_y_given_z = _sample_tail_y
    else:
        x, y = _binary_dispersion(rng, z, strength)
        sample_x_given_z = _sample_binary_x
        sample_y_given_z = _sample_dispersion_y
    truth = {
        "is_null": is_null,
        "sample_x_given_z": sample_x_given_z,
        "sample_y_given_z": sample_y_given_z,
    }
    return x, y, z, truth
