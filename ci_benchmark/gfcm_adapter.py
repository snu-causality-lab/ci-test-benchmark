"""Run the GFCM authors' typed conditional-independence test."""

from functools import lru_cache
from hashlib import sha256
from importlib.machinery import PathFinder
from pathlib import Path

import numpy as np

from .column_types import encoded_columns


GFCM_REVISION = "87ef91def09b683b52ab04ddf505f2b407f41e53"
GFCM_BACKEND = f"GFCM author Python source at {GFCM_REVISION}"
GFCM_SETTINGS = (
    "Published unified_test defaults: five-fold spline nuisance fit, rank-transformed Z, "
    "absolute scale residuals, quantiles .1/.5/.9, chi-square block calibration and p3 combination; "
    "declared column types and per-query seed"
)
_SOURCE_HASHES = {
    "__init__.py": "737f109848fdba99714cc960f238c54ea24bd2342576adb7bf78c9834ba0e59a",
    "core.py": "1a3aaebe4fafcfcd4acc5f412a4737e78b1971767dc77943ed31469a40b19612",
}


@lru_cache(maxsize=1)
def _backend():
    spec = PathFinder.find_spec("gfcm")
    if spec is None or spec.origin is None:
        raise ImportError("Install the pinned GFCM author source")
    for name, expected in _SOURCE_HASHES.items():
        source = Path(spec.origin).with_name(name)
        if not source.is_file() or sha256(source.read_bytes()).hexdigest() != expected:
            raise ImportError(f"GFCM source does not match the pinned revision: {name}")
    from gfcm import GFCMConfig, unified_test

    return GFCMConfig(), unified_test


def run_gfcm(x, y, z, rng, _truth, *, binary=None, column_types=None):
    if len(x) < 5:
        raise ValueError("GFCM requires at least five observations for cross-fitting")
    if column_types is not None:
        columns = tuple(encoded_columns(x, y, z, column_types))
        x_cat, y_cat, *z_cat = (levels is not None for _, levels in columns)
        x, y, *conditions = (values for values, _ in columns)
        z = np.column_stack(conditions) if conditions else z
    else:
        x_cat, y_cat, *z_cat = (False,) * (z.shape[1] + 2) if binary is None else binary
    config, test = _backend()
    return test(
        x, y, z,
        config=config,
        seed=int(rng.integers(2**32)),
        x_cat=x_cat,
        y_cat=y_cat,
        z_cat=z_cat,
    )
