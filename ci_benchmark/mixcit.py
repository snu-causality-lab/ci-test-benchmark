"""Reference implementation of the analytic MixCIT procedure in Section 4.2."""

from itertools import combinations_with_replacement
from math import ceil, sqrt

import numpy as np
from scipy.spatial.distance import pdist, squareform
from scipy.stats import norm

from .column_types import encoded_columns


MIXCIT_BACKEND = "NumPy/SciPy reference to Gao, Gan and Ghosal, arXiv:2607.12830v1 Eqs. 3 and 22–24"
MIXCIT_SETTINGS = (
    "Local polynomial intercepts, k=floor(n^0.4) capped by stratum size; "
    "p=ceil(D_fine/2), exact nominal matching, median RBF or equality Y Gram, "
    "overlap constant 2 and one-sided normal p-value. Requires continuous X or Z."
)


def _neighborhood_scores(continuous, categorical, kernel, k, degree):
    n, dimension = continuous.shape
    if dimension:
        scale = continuous.std(axis=0)
        standardized = continuous / np.where(scale > 0, scale, 1)
        distance = squareform(pdist(standardized))
    else:
        standardized = continuous
        distance = np.zeros((n, n))
    if categorical.shape[1]:
        _, strata = np.unique(categorical, axis=0, return_inverse=True)
        distance[strata[:, None] != strata] = np.inf

    terms = tuple(
        term for order in range(1, degree + 1)
        for term in combinations_with_replacement(range(dimension), order)
    )
    scores, radii = np.empty(n), np.zeros(n)
    for i in range(n):
        rows = np.flatnonzero(np.isfinite(distance[i]))
        rows = rows[rows != i]
        if dimension and len(rows) > k:
            rows = rows[np.argsort(distance[i, rows], kind="stable")[:k]]
        if len(rows) < 1 + len(terms):
            raise ValueError("MixCIT stratum has too few rows for the local polynomial")
        if not dimension:
            scores[i] = kernel[i, rows].mean()
            continue
        radii[i] = max(distance[i, rows])
        if radii[i] == 0:
            raise ValueError("MixCIT local polynomial has a zero neighborhood radius")
        offsets = (standardized[rows] - standardized[i]) / radii[i]
        design = np.column_stack((np.ones(len(rows)), *(offsets[:, term].prod(axis=1) for term in terms)))
        estimates, _, rank, _ = np.linalg.lstsq(design, kernel[i, rows], rcond=None)
        if rank != design.shape[1]:
            raise ValueError("MixCIT local polynomial is rank deficient")
        scores[i] = estimates[0]
    return scores, distance <= 2 * (radii[:, None] + radii)


def run_mixcit(x, y, z, _rng, _truth, *, column_types):
    columns = tuple(encoded_columns(x, y, z, column_types))
    n = len(y)
    y_values, y_levels = columns[1]
    if y_levels is None:
        distances = pdist(y_values[:, None])
        bandwidth = np.median(distances)
        if bandwidth <= 0:
            raise ValueError("MixCIT median response distance is zero")
        kernel = squareform(np.exp(-(distances / bandwidth) ** 2))
    else:
        kernel = y_values[:, None] == y_values

    active = columns[:1] + columns[2:]
    degree = ceil(sum(levels is None for _, levels in active) / 2)
    if not degree:
        raise ValueError("MixCIT analytic reference requires a continuous coordinate in X or Z")
    k = int(n**0.4)
    results = []
    for inputs in (active, active[1:]):
        design = np.column_stack((np.empty((n, 0)), *(values for values, _ in inputs)))
        numeric = np.array([levels is None for _, levels in inputs], dtype=bool)
        results.append(_neighborhood_scores(design[:, numeric], design[:, ~numeric], kernel, k, degree))
    (fine, fine_overlap), (coarse, coarse_overlap) = results
    scores = fine - coarse
    observed = scores.mean()
    centered = scores - observed
    variance = (centered @ ((fine_overlap | coarse_overlap) @ centered)) / n
    if variance <= np.finfo(float).eps * np.mean(centered**2):
        raise ValueError("MixCIT overlap variance is nonpositive or numerically zero")
    return norm.sf(sqrt(n) * observed / sqrt(variance))
