"""Baselines for finite categorical and mixed continuous-binary inputs."""

from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version

import numpy as np
from scipy.special import xlogy
from scipy.stats import chi2, contingency

from .column_types import encoded_columns
from .knn import TIGRAMITE_VERSION


G2_ASYMPTOTIC_SETTINGS = (
    "summed conditional likelihood-ratio G² and degrees of freedom over observed Z strata, "
    "chi-square reference without correction, p=1 if no stratum has variation in both endpoints"
)
SKLEARN_VERSION = "1.8.0"
CMIKNN_MIXED_BACKEND = (
    f"tigramite=={TIGRAMITE_VERSION}, scikit-learn=={SKLEARN_VERSION}"
)
_MIXED_SHUFFLES = 199
_MIXED_NEIGHBORS = 5
CMIKNN_MIXED_CORE_SETTINGS = (
    "MSinf estimator, global k=max(1,floor(0.2*n)), ranks, "
    f"{_MIXED_NEIGHBORS} local X-shuffle neighbors, {_MIXED_SHUFFLES} empirical surrogates, "
    "global i.i.d. X shuffle if Z is empty, one worker, seeded by the caller's generator"
)
CMIKNN_MIXED_SETTINGS = (
    "Uses declared observed types for multitype suites; legacy standalone schema is continuous X, binary Y, "
    "and continuous/binary alternating Z starting continuous. "
    + CMIKNN_MIXED_CORE_SETTINGS
)


@dataclass(frozen=True)
class G2Diagnostics:
    statistic: float
    degrees_of_freedom: int
    pvalue: float
    observed_strata: int
    testable_strata: int
    expected_cells: int
    expected_below_five: int
    minimum_expected: float | None


def _arrays(x, y, z):
    x, y, z = (np.asarray(values) for values in (x, y, z))
    if x.ndim != 1 or y.shape != x.shape or z.ndim != 2 or len(z) != len(x):
        raise ValueError(
            "X and Y must be vectors and Z must have the same number of rows"
        )
    if not len(x) or any(not np.isfinite(values).all() for values in (x, y, z)):
        raise ValueError("CI tests require complete finite observations")
    return x, y, z


def g2_diagnostics(x, y, z):
    """Compute categorical conditional G² and observed-table sparsity diagnostics."""
    x, y, z = _arrays(x, y, z)
    if z.shape[1]:
        _, strata, sizes = np.unique(z, axis=0, return_inverse=True, return_counts=True)
        groups = np.split(np.argsort(strata, kind="stable"), np.cumsum(sizes)[:-1])
    else:
        groups = [np.arange(len(x))]

    statistic = 0.0
    degrees = testable = cells = below_five = 0
    minimum = None
    for rows in groups:
        observed = contingency.crosstab(x[rows], y[rows]).count
        row_levels, column_levels = observed.shape
        if min(row_levels, column_levels) <= 1:
            continue
        expected = contingency.expected_freq(observed)
        statistic += float(2 * xlogy(observed, observed / expected).sum())
        degrees += (row_levels - 1) * (column_levels - 1)
        testable += 1
        cells += expected.size
        below_five += int(np.count_nonzero(expected < 5))
        stratum_minimum = float(expected.min())
        minimum = stratum_minimum if minimum is None else min(minimum, stratum_minimum)

    statistic = max(0.0, statistic)
    pvalue = float(chi2.sf(statistic, degrees)) if degrees else 1.0
    return G2Diagnostics(
        statistic, degrees, pvalue, len(groups), testable, cells, below_five, minimum
    )


def run_g2_asymptotic(x, y, z, rng=None, truth=None):
    """Return the categorical G² chi-square p-value without randomization."""
    return g2_diagnostics(x, y, z).pvalue


def run_cmiknn_mixed(x, y, z, rng, truth=None, *, column_types=None):
    """Apply Tigramite CMIknnMixed with the benchmark's declared mixed schema."""
    return run_cmiknn_typed(x, y, z, rng, column_types=column_types)


def run_cmiknn_typed(x, y, z, rng, *, binary=None, column_types=None):
    """Apply the pinned CMIknnMixed settings with declared column types."""
    x, y, z = _arrays(x, y, z)
    if len(x) < 4 or np.ptp(x) == 0 or np.ptp(y) == 0:
        raise ValueError(
            "CMIknnMixed needs at least four rows and variation in X and Y"
        )
    if z.shape[1] and len(x) <= _MIXED_NEIGHBORS:
        raise ValueError(
            f"mixed local permutation requires more than {_MIXED_NEIGHBORS} rows"
        )
    if column_types is not None:
        columns = tuple(encoded_columns(x, y, z, column_types))
        array = np.vstack(tuple(values for values, _ in columns)).astype(float, copy=False)
        categorical = np.array([levels is not None for _, levels in columns])
    else:
        array = np.vstack((x, y, z.T)).astype(float, copy=False)
        if binary is None:
            binary = np.arange(array.shape[0]) % 2 == 1
        categorical = np.asarray(binary, dtype=bool)
        if categorical.shape != (array.shape[0],) or not np.isin(array[categorical], (0, 1)).all():
            raise ValueError("the declared binary columns must contain only zero or one")

    for package, expected in (
        ("tigramite", TIGRAMITE_VERSION),
        ("scikit-learn", SKLEARN_VERSION),
    ):
        try:
            observed = version(package)
        except PackageNotFoundError as exc:
            raise ImportError(f"CMIknnMixed requires {package}=={expected}") from exc
        if observed != expected:
            raise ImportError(
                f"CMIknnMixed requires {package}=={expected} and found {observed}"
            )
    from tigramite.independence_tests.cmiknn_mixed import CMIknnMixed

    tester = CMIknnMixed(
        knn=0.2,
        knn_type="global",
        estimator="MSinf",
        shuffle_neighbors=_MIXED_NEIGHBORS,
        significance="shuffle_test",
        transform="ranks",
        max_with_0=False,
        workers=1,
        sig_samples=_MIXED_SHUFFLES,
        sig_blocklength=1,
        seed=int(rng.integers(0, 2**32, dtype=np.uint64)),
    )
    xyz = np.array([0, 1] + [2] * z.shape[1], dtype=int)
    variable_types = np.broadcast_to(categorical[:, None], array.shape).astype(int)
    statistic = tester.get_dependence_measure(array, xyz, data_type=variable_types)
    if not np.isfinite(statistic):
        raise RuntimeError("CMIknnMixed produced a nonfinite observed statistic")
    pvalue, null = tester.get_shuffle_significance(
        array, xyz, statistic, return_null_dist=True, data_type=variable_types
    )
    if len(null) != _MIXED_SHUFFLES or not np.isfinite(null).all():
        raise RuntimeError(
            "CMIknnMixed produced an incomplete or nonfinite resampling distribution"
        )
    return float(pvalue)
