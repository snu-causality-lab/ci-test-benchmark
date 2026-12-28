"""KCI width, ridge and conditional null variants used in the dimension study."""

import numpy as np
from scipy import linalg
from scipy.spatial.distance import pdist, squareform

from ci_benchmark.methods import _center_kernel, _gamma_tail, _standardize_columns
from extension.sensitivity import evaluate as port


def gram(a, multiplier=1.):
    d2 = pdist(a, "sqeuclidean")
    width2 = np.median(d2[d2 > 0]) * multiplier**2
    kernel = squareform(np.exp(-.5 * d2 / width2))
    np.fill_diagonal(kernel, 1.)
    return _center_kernel(kernel)


def spectral(product, statistic, size, seed):
    weights = np.linalg.eigvalsh((product + product.T) / 2)
    if weights[0] < -1e-8 * max(weights[-1], np.finfo(float).tiny):
        raise ArithmeticError("indefinite product Gram matrix")
    squares = np.random.default_rng(seed).standard_normal((size, len(product)))**2
    return (1 + np.count_nonzero(squares @ weights.clip(min=0) >= statistic)) / (1 + size)


def evaluate(plan, method, x, y, z, seed):
    spec = plan["grid"][method]
    mode, rule = spec["mode"], spec["rule"]
    if mode == "causal-learn":
        return port("kci", rule, (x, y, z), (seed,))
    a, b = plan["rules"][rule]
    if a == "1/sqrt(d)":
        a = 1 / np.sqrt(z.shape[1])
    ridge = spec["ridge"]
    joint = _standardize_columns(np.column_stack((x, z)))
    joint[:, 1:] *= a
    left = gram(joint)
    right = gram(_standardize_columns(y[:, None]))
    k = gram(_standardize_columns(z), b)
    k.flat[:: len(x) + 1] += ridge
    r = ridge * linalg.cho_solve(linalg.cho_factor(k, check_finite=False), np.eye(len(x)), check_finite=False)
    product = (r @ left @ r) * (r @ right @ r)
    statistic = product.sum()
    if mode == "gamma":
        return _gamma_tail(statistic, product.trace(), 2. * np.einsum("ij,ij->", product, product))
    if mode == "spectral":
        return spectral(product, statistic, plan["spectral_draws"], seed)
    raise ValueError("unknown KCI setting")
