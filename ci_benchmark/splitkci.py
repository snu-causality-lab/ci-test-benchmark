"""Fixed-holdout SplitKCI using the unbiased statistic and a wild bootstrap.

Pogodin et al., Practical Kernel Tests of Conditional Independence, v2:
https://arxiv.org/html/2402.13196v2#S6.SS2
Author implementation used for conformance at commit
401b413dbbef131d689b732bad499cf0e2746a29:
https://github.com/romanpogodin/kernel-ci-testing/tree/401b413dbbef131d689b732bad499cf0e2746a29
"""

import numpy as np
from scipy.linalg import eigh
from scipy.spatial.distance import cdist


SPLITKCI_BACKEND = (
    "NumPy/SciPy fixed-holdout implementation of Pogodin et al. (arXiv:2402.13196v2)"
)
DEFAULT_BOOTSTRAPS = 199
EXTENDED_BOOTSTRAPS = 1999
SPLITKCI_SETTINGS = (
    "Random fixed half holdout with two equal training folds, both endpoint CMEs split, "
    "author Gaussian precision grid and LOO ridge search in each fold, unbiased "
    "statistic, inclusive add-one Rademacher wild bootstrap with {draws} draws, no "
    "auxiliary data. The conditioning statistic uses the precision of the first Y fit."
)

_PRECISIONS = (0.1, 0.2, 0.5, 1.0, 1.5, 2.0)
_RIDGE_MULTIPLIERS = 10.0 ** np.arange(1, 8)


def _squared_distances(values):
    return cdist(values, values, metric="sqeuclidean") / values.shape[1]


def _fit_weights(z_distances, endpoints, train, test):
    """Fit both endpoint CMEs on one training fold and return held-out weights."""
    fold_distances = z_distances[np.ix_(train, train)]
    to_test_distances = z_distances[np.ix_(train, test)]
    endpoint_grams = tuple(gram[np.ix_(train, train)] for gram in endpoints)
    best = [(np.inf, None)] * len(endpoint_grams)
    for precision in _PRECISIONS:
        fold_gram = np.exp(-(precision**2) * fold_distances)
        eigenvalues, eigenvectors = eigh(fold_gram, check_finite=False)
        eigenvalues = eigenvalues.clip(min=0)
        # The author implementation sets this grid using float32 SVD tolerance.
        ridge_grid = eigenvalues[-1] * np.finfo(np.float32).eps * _RIDGE_MULTIPLIERS
        rotated_grams = tuple(
            eigenvectors.T @ gram @ eigenvectors for gram in endpoint_grams
        )
        for ridge in ridge_grid:
            inverse_spectrum = 1 / (eigenvalues + len(train) * ridge)
            scaled = eigenvectors * inverse_spectrum
            inverse_diagonal = np.einsum("ij,ij->i", scaled, eigenvectors)
            for i, gram in enumerate(rotated_grams):
                # diag(A Ky A) / diag(A)^2 is the squared RKHS LOO residual,
                # where A is the inverse regularized conditioning Gram matrix.
                numerator = np.einsum("ij,ij->i", scaled @ gram, scaled)
                error = np.mean(numerator / inverse_diagonal**2)
                if error < best[i][0]:
                    best[i] = (error, (precision, inverse_spectrum, eigenvectors))

    fitted = []
    for _, solution in best:
        precision, inverse_spectrum, eigenvectors = solution
        cross_gram = np.exp(-(precision**2) * to_test_distances)
        coefficients = eigenvectors @ (
            (eigenvectors.T @ cross_gram) * inverse_spectrum[:, None]
        )
        fitted.append((coefficients, precision))
    return fitted


def _cross_residual_gram(gram, test, first, second, first_weights, second_weights):
    # Inner products between residuals from two independent CME fits, symmetrized.
    terms = (
        first_weights.T @ gram[np.ix_(first, second)] @ second_weights
        - gram[np.ix_(test, first)] @ first_weights
        - gram[np.ix_(test, second)] @ second_weights
    )
    return gram[np.ix_(test, test)] + (terms + terms.T) / 2


def _u_center(gram):
    n = len(gram)
    off_diagonal = gram.copy()
    np.fill_diagonal(off_diagonal, 0)
    totals = off_diagonal.sum(axis=1)
    centered = (
        off_diagonal
        - (totals[:, None] + totals[None, :]) / (n - 2)
        + totals.sum() / ((n - 1) * (n - 2))
    )
    np.fill_diagonal(centered, 0)
    return centered


def _statistic_kernel(x, y, z, test, first, second):
    endpoint_grams = tuple(
        np.exp(-_squared_distances(values[:, None])) for values in (x, y)
    )
    z_distances = _squared_distances(z)
    first_fits = _fit_weights(z_distances, endpoint_grams, first, test)
    second_fits = _fit_weights(z_distances, endpoint_grams, second, test)
    x_residual, y_residual = (
        _cross_residual_gram(gram, test, first, second, first_fit[0], second_fit[0])
        for gram, first_fit, second_fit in zip(endpoint_grams, first_fits, second_fits)
    )
    precision = first_fits[1][1]
    z_test = np.exp(-(precision**2) * z_distances[np.ix_(test, test)])
    # U-centering the second argument converts the author's unbiased HSIC
    # calculation for Q K_x Q and K_y times K_z into a quadratic form in Q.
    return x_residual * _u_center(y_residual * z_test) / (len(test) * (len(test) - 3))


def run_splitkci(
    x, y, z, rng, _truth=None, *, test_fraction=0.5, bootstrap_count=DEFAULT_BOOTSTRAPS
):
    """Test scalar X and Y with a nonempty continuous conditioning set."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    z = np.asarray(z, dtype=float)
    if x.ndim != 1 or y.shape != x.shape or z.ndim != 2 or len(z) != len(x):
        raise ValueError(
            "SplitKCI requires scalar endpoints and a row-matched Z matrix"
        )
    if z.shape[1] == 0:
        raise ValueError("SplitKCI requires a nonempty conditioning set")
    if not all(np.isfinite(values).all() for values in (x, y, z)):
        raise ValueError("SplitKCI requires finite data")
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must lie strictly between zero and one")
    if type(bootstrap_count) is not int or bootstrap_count < 1:
        raise ValueError("bootstrap_count must be a positive integer")
    # Give any odd training remainder to the holdout so both fits are equal-sized.
    fold_size = (len(x) - int(test_fraction * len(x))) // 2
    test_size = len(x) - 2 * fold_size
    if fold_size < 2 or test_size < 4:
        raise ValueError(
            "SplitKCI requires at least two rows per fit and four holdout rows"
        )
    if np.ptp(x) == 0 or np.ptp(y) == 0:
        return 1.0
    test, first, second = np.split(
        rng.permutation(len(x)), [test_size, test_size + fold_size]
    )
    kernel = _statistic_kernel(x, y, z, test, first, second)
    signs = np.ones((bootstrap_count + 1, test_size))
    signs[1:] = 2 * rng.integers(2, size=(bootstrap_count, test_size)) - 1
    statistics = np.einsum("ij,ij->i", signs @ kernel, signs)
    # The all-ones draw is the observation. Retain ties at floating-point precision.
    tolerance = 8 * np.finfo(float).eps * np.abs(kernel).sum()
    return np.count_nonzero(statistics >= statistics[0] - tolerance) / len(statistics)
