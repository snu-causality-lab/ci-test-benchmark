"""Seeded, single-core access to the CIml author's symmetric test."""

from functools import lru_cache
import hashlib
from importlib import import_module
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path

import numpy as np


CIML_COMMIT = "ba122c170cad21b097e1f8695dc4231beea04cc7"
CIML_BACKEND = f"CIml author source at {CIML_COMMIT} + xgboost-cpu==3.1.3"
CIML_SETTINGS = (
    "Author CIml_sym, default model and preprocessing grid and 1,000 prediction swaps. "
    "Ten folds through n=1,000 and five thereafter, native categorical type inference, "
    "both endpoint directions with the authors' p-value combination. "
    "One joblib worker, one XGBoost thread, and seeded NumPy legacy RNG."
)
_SOURCE_DIGESTS = {
    "CIml": "36feaa230f0d31a39859e7e4348a645c5c1e03b0ae3d9d9904cb37773666dd1e",
    "utils_variables": "0e2a49a470c941f9e61e21084204eb5e5c079c7ebf6cd787fa4e58cd49370d46",
}


@lru_cache(maxsize=1)
def _backend():
    if version("xgboost-cpu") != "3.1.3":
        raise ImportError("CIml requires xgboost-cpu==3.1.3")
    for name, expected in _SOURCE_DIGESTS.items():
        spec = find_spec(name)
        if spec is None or spec.origin is None:
            raise ImportError(f"Install the pinned CIml source module {name}")
        if hashlib.sha256(Path(spec.origin).read_bytes()).hexdigest() != expected:
            raise ImportError(f"CIml source does not match the pinned revision: {spec.origin}")
    return import_module("CIml").CIml_sym


def run_ciml(x, y, z, rng, truth=None):
    from joblib import parallel_backend
    from threadpoolctl import threadpool_limits
    import xgboost

    call = _backend()
    folds = 10 if len(x) <= 1000 else 5
    if len(x) < folds:
        raise ValueError(f"CIml requires at least {folds} complete observations")
    for endpoint in (x, y):
        labels, counts = np.unique(endpoint, return_counts=True)
        if len(labels) < 10 and (
            not np.array_equal(labels, np.arange(len(labels))) or counts.min() < folds
        ):
            raise ValueError(
                "Categorical CIml endpoints require consecutive integer codes from zero "
                "and at least one observation from each class per fold"
            )

    state = np.random.get_state()
    try:
        np.random.seed(int(rng.integers(0, 2**32, dtype=np.uint64)))
        with parallel_backend("sequential"), threadpool_limits(limits=1):
            with xgboost.config_context(nthread=1):
                return float(call(x[:, None], y[:, None], z))
    finally:
        np.random.set_state(state)
