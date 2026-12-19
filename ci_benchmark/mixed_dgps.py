"""Typed synthetic CI populations with explicitly declared column roles."""

import numpy as np
from scipy.special import softmax


FAMILIES = {
    "mixed_cont_nominal": {
        "column_types": ("continuous", "nominal", "continuous", "nominal"),
        "alternatives": ("quadratic",),
        "description": "Three-level response with an even function of the X residual.",
    },
    "mixed_cont_nominal_rare": {
        "column_types": ("continuous", "nominal", "continuous", "nominal"),
        "alternatives": ("quadratic",),
        "description": "The three-level response with rare conditioning strata.",
    },
    "mixed_nominal_nominal": {
        "column_types": ("nominal", "nominal", "continuous", "nominal"),
        "alternatives": ("categorical",),
        "description": "Three-level endpoints with class-specific effects in the response logits.",
    },
    "mixed_cont_ordinal": {
        "column_types": ("continuous", "ordinal", "continuous", "nominal"),
        "alternatives": ("dispersion",),
        "description": "Ordered response from a thresholded normal with X-dependent scale.",
    },
    "mixcit_sawtooth": {
        "column_types": ("continuous", "continuous", "continuous", "nominal"),
        "alternatives": ("direct",),
        "description": "MixCIT Appendix K.3.5 sawtooth confounding with a quadratic response mean.",
        "source": "https://arxiv.org/html/2607.12830v1#A11.SS3.SSS5",
        "convention": "Fixed noise SD 0.2 and attenuated beta = 1.2 times suite strength.",
    },
}
for metadata in FAMILIES.values():
    metadata["track"] = "mixed"

_LEVEL_EFFECTS = np.array([-0.8, 0.15, 1.0])


def _features(z):
    return z[:, 0], _LEVEL_EFFECTS[z[:, 1].astype(int)]


def _normal_x(z):
    continuous, level = _features(z)
    return 0.7 * np.sin(continuous) + 0.6 * level, np.exp(0.25 * level + 0.15 * np.tanh(continuous))


def _categorical(rng, logits):
    probabilities = softmax(logits, axis=1)
    return (rng.random(len(logits))[:, None] > probabilities.cumsum(axis=1)[:, :-1]).sum(axis=1)


def _draw_nominal_x(rng, z):
    continuous, level = _features(z)
    logits = np.column_stack((
        np.zeros(len(z)), 0.7 * continuous + 0.5 * level, -0.5 * np.sin(continuous) - 0.65 * level,
    ))
    return _categorical(rng, logits)


def _draw_normal_x(rng, z):
    return rng.normal(*_normal_x(z))


def _sawtooth_x_location(z):
    return z[:, 0] + 0.30 * (z[:, 1] % 2)


def _draw_sawtooth_x(rng, z):
    return rng.normal(_sawtooth_x_location(z), 0.2)


def _draw_y(rng, x, z, family, strength):
    continuous = z[:, 0]
    if family == "mixcit_sawtooth":
        return rng.normal(_sawtooth_x_location(z) + 0.5 * continuous**2 + 1.2 * strength * x, 0.2)

    _, level = _features(z)
    if family == "mixed_cont_ordinal":
        location, scale = _normal_x(z)
        innovation = (x - location) / scale
        mean = 0.5 * np.sin(continuous) + 0.6 * level
        sd = np.exp(0.2 * level + 0.2 * np.tanh(continuous) + strength * np.tanh(innovation))
        return np.digitize(rng.normal(mean, sd), [-0.8, -0.1, 0.8])

    logits = np.column_stack((
        np.zeros(len(z)), 0.4 * np.sin(continuous) + 0.6 * level, -0.3 + 0.35 * continuous - 0.55 * level,
    ))
    if family == "mixed_nominal_nominal":
        logits[:, 1:] += strength * np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, -1.0]])[x]
    else:
        location, scale = _normal_x(z)
        score = 1 - 2 * np.exp(-((x - location) / scale) ** 2)
        logits[:, 1] += strength * score
        logits[:, 2] -= 0.65 * strength * score
    return _categorical(rng, logits)


def generate(spec, rng):
    family, n, dz = spec["family"], spec["n"], spec["dz"]
    alternative, strength = spec["alternative"], spec["strength"]
    if type(n) is not int or n < 4 or dz != 2:
        raise ValueError("typed mixed generators require n >= 4 and exactly two Z columns")
    if alternative == "null":
        if strength != 0:
            raise ValueError("null strength must be zero")
    elif alternative not in FAMILIES[family]["alternatives"] or not 0 < strength < 1:
        raise ValueError(f"invalid alternative for {family}: {(alternative, strength)!r}")

    continuous = rng.standard_normal(n)
    if family == "mixcit_sawtooth":
        z = np.column_stack((continuous, rng.integers(8, size=n)))
        sample_x = _draw_sawtooth_x
    else:
        probabilities = (0.90, 0.08, 0.02) if family == "mixed_cont_nominal_rare" else None
        z = np.column_stack((continuous, rng.choice(3, size=n, p=probabilities)))
        sample_x = _draw_nominal_x if family == "mixed_nominal_nominal" else _draw_normal_x
    x = sample_x(rng, z)
    y = _draw_y(rng, x, z, family, strength)

    def sample_y(sample_rng, conditions):
        marginal_x = sample_x(sample_rng, conditions)
        return _draw_y(sample_rng, marginal_x, conditions, family, strength)

    return x, y, z, {
        "is_null": alternative == "null",
        "sample_x_given_z": sample_x,
        "sample_y_given_z": sample_y,
    }
