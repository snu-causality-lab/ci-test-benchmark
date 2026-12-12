"""Distribution-level reproductions of documented conditional independence simulations."""

from collections.abc import Mapping
from numbers import Integral, Real

import numpy as np


_STROBL = "strobl2019_post_nonlinear"
_RUNGE = "runge2018_oscillatory"
_ALTERNATIVES = ("null", "shared_noise")

FAMILIES = {
    _STROBL: {
        "track": "continuous",
        "min_dz": 1,
        "max_dz": 10,
        "alternatives": _ALTERNATIVES,
        "description": "Gaussian post-nonlinear size and power designs from Strobl, Zhang and Visweswaran.",
        "source": "https://doi.org/10.1515/jci-2018-0017",
        "source_version": "Journal of Causal Inference 7(1), 20180017 (2019), Sections 7.2 and 7.3",
        "published_strength": 0.25,
        "published_n": 1000,
        "convention": (
            "Draw two independent uniform map choices per dataset and use the final publication's negative "
            "exponential map. The size design uses the mean of all conditioning variables. The power design "
            "uses independent, irrelevant conditioning variables and treats 1/16 as the shared noise variance. "
            "Recreate the laws with fresh NumPy streams. The published conditioning dimension sweep uses n=1000."
        ),
    },
    _RUNGE: {
        "track": "continuous",
        "min_dz": 1,
        "max_dz": 1,
        "alternatives": _ALTERNATIVES,
        "description": "Strongly oscillatory conditional mean from Runge's numerical comparison.",
        "source": "https://proceedings.mlr.press/v84/runge18a/runge18a.pdf",
        "source_version": "AISTATS 2018, PMLR 84:938–947, Section 3.2 and Figure 6 (lambda=30 panels)",
        "published_strength": 0.5,
        "published_n": 1000,
        "convention": (
            "Use independent standard-normal Z as in the preceding experiment's Equation 6. The Figure 6 "
            "paragraph explicitly gives the noise law and sinusoidal mean. Use fresh NumPy streams."
        ),
    },
}


_STROBL_TRANSFORMS = ("identity", "square", "cube", "tanh", "exp_negative_square")


def _integer(spec, key, minimum):
    value = spec.get(key)
    if (
        isinstance(value, (bool, np.bool_))
        or not isinstance(value, Integral)
        or value < minimum
    ):
        raise ValueError(f"{key} must be an integer >= {minimum}")
    return int(value)


def _transform(values, name):
    if name == "identity":
        return values
    if name == "square":
        return values**2
    if name == "cube":
        return values**3
    if name == "tanh":
        return np.tanh(values)
    if name == "exp_negative_square":
        return np.exp(-(values**2))
    raise ValueError(f"unknown paper transform {name!r}")


def generate(spec, rng):
    """Draw x, y and z for a paper design, with a population label and sampler.

    ``strength`` is the standard deviation of the shared Gaussian error.
    Strictly positive ``shared_noise`` values below 1 give CD, and zero gives CI.
    The conditioning variables entering either conditional marginal are fixed
    by each source, so callers should omit ``relevant_dz`` for these designs.
    """
    if not isinstance(spec, Mapping):
        raise TypeError("spec must be a mapping")
    if not isinstance(rng, np.random.Generator):
        raise TypeError("rng must be a numpy.random.Generator")
    family = spec.get("family")
    if not isinstance(family, str) or family not in FAMILIES:
        raise ValueError(f"unknown paper DGP family {family!r}")
    metadata = FAMILIES[family]
    n = _integer(spec, "n", 1)
    dz = _integer(spec, "dz", metadata["min_dz"])
    if dz > metadata["max_dz"]:
        raise ValueError(f"dz cannot exceed {metadata['max_dz']} for {family}")
    if "relevant_dz" in spec:
        raise ValueError(
            f"the source fixes which conditioning variables matter for {family}"
        )
    alternative = spec.get("alternative")
    if not isinstance(alternative, str) or alternative not in metadata["alternatives"]:
        raise ValueError(f"unsupported alternative for {family} {alternative!r}")
    strength = spec.get("strength")
    if (
        isinstance(strength, (bool, np.bool_))
        or not isinstance(strength, Real)
        or not 0 <= strength < 1
    ):
        raise ValueError("strength must be a real number in [0, 1)")
    if alternative == "null" and strength != 0:
        raise ValueError("the null alternative requires strength = 0")

    is_null = strength == 0
    if family == _STROBL:
        transform_x, transform_y = rng.choice(_STROBL_TRANSFORMS, size=2)
    else:
        transform_x = transform_y = "identity"

    def location(conditions):
        if family == _RUNGE:
            return np.sin(30.0 * conditions[:, 0])
        if is_null:
            return conditions.mean(axis=1)
        return np.zeros(len(conditions))

    z = rng.standard_normal((n, dz))
    private_x, private_y, shared = rng.standard_normal((3, n))
    common = location(z) + strength * shared
    x = _transform(common + private_x, transform_x)
    y = _transform(common + private_y, transform_y)

    def sample_x_given_z(sample_rng, conditions):
        conditions = np.asarray(conditions)
        if conditions.ndim != 2 or conditions.shape[1] != dz:
            raise ValueError(f"conditions must have shape (n, {dz})")
        noise = np.hypot(1.0, strength) * sample_rng.standard_normal(len(conditions))
        return _transform(location(conditions) + noise, transform_x)

    # Under H0, only the independent private noises remain once Z is given.
    # In Runge's alternative the observed conditional covariance is strength**2.
    # In Strobl's centered alternative every map exposes the squared latent
    # value as a measurable function of its output. The Gaussian squared pair
    # then has covariance 2 * strength**4, so every map pair is CD.
    truth = {
        "is_null": is_null,
        "sample_x_given_z": sample_x_given_z,
        "discrete_z_columns": (),
        "transforms": (str(transform_x), str(transform_y)),
        "relevant_dz": dz if family == _RUNGE or is_null else 0,
    }
    return x, y, z, truth
