"""Local-permutation CI using the published Tigramite CMIknn implementation."""

from importlib.metadata import PackageNotFoundError, version

import numpy as np


TIGRAMITE_VERSION = "5.2.10.1"
NUMBA_VERSION = "0.63.1"
_SHUFFLE_NEIGHBORS = 5
_SHUFFLES = 199
SETTINGS = (
    "rank transform, k=max(1,floor(0.2*n)), Chebyshev distance, "
    f"{_SHUFFLE_NEIGHBORS} neighbors for local X permutation, {_SHUFFLES} empirical surrogates, "
    "global i.i.d. X permutation when Z is empty, one cKDTree worker, "
    "a uint32-range integer seed drawn from the supplied NumPy generator"
)


def run(x, y, z, rng):
    """Return the empirical Monte Carlo p-value for one continuous CI query."""
    x, y, z = (np.asarray(value, dtype=float) for value in (x, y, z))
    if x.ndim != 1 or y.shape != x.shape or z.ndim != 2 or len(z) != len(x):
        raise ValueError(
            "X and Y must be vectors and Z must be a matrix with the same row count"
        )
    if len(x) < 4 or any(not np.isfinite(value).all() for value in (x, y, z)):
        raise ValueError("CMIknn requires at least four complete finite rows")
    if np.ptp(x) == 0 or np.ptp(y) == 0:
        raise ValueError("CMIknn requires variation in X and Y")
    if z.shape[1] and len(x) <= _SHUFFLE_NEIGHBORS:
        raise ValueError(
            f"local permutation requires more than {_SHUFFLE_NEIGHBORS} rows"
        )

    for package, expected in (
        ("tigramite", TIGRAMITE_VERSION),
        ("numba", NUMBA_VERSION),
    ):
        try:
            observed = version(package)
        except PackageNotFoundError as exc:
            raise ImportError(f"CMIknn requires {package}=={expected}") from exc
        if observed != expected:
            raise ImportError(
                f"CMIknn requires {package}=={expected} and found {observed}"
            )
    from tigramite.independence_tests.cmiknn import CMIknn

    tester = CMIknn(
        knn=0.2,
        shuffle_neighbors=_SHUFFLE_NEIGHBORS,
        significance="shuffle_test",
        transform="ranks",
        workers=1,
        null_fit=None,
        permute="X",
        sig_samples=_SHUFFLES,
        sig_blocklength=1,
        seed=int(rng.integers(0, 2**32, dtype=np.uint64)),
    )
    _, pvalue = tester.run_test_raw(x[:, None], y[:, None], z=z if z.shape[1] else None)
    return float(pvalue)
