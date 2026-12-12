"""Pinned causal-learn ports of the Strobl et al. RCIT and RCoT tests.

This adapter runs the Python implementation unchanged. In particular, it
preserves the backend's internal fallback from LPB4 to HBE. It cannot
identify which approximation was used from the returned p-value alone.
"""

from importlib.metadata import PackageNotFoundError, version
from threading import Lock

import numpy as np


PORT_DEPENDENCIES = {"causal-learn": "0.1.4.8", "momentchi2": "0.1.8"}
PORT_BACKEND = " + ".join(f"{name}=={pin}" for name, pin in PORT_DEPENDENCIES.items())
PORT_SETTINGS = (
    "causal-learn Python port, standardized Gaussian random Fourier features "
    "(100 for Z, 5 for each other map), nonzero median distance on first 500 rows, "
    "ridge 1e-10, LPB4 null (upstream HBE fallback), RIT for empty Z. "
    "With NumPy 2, momentchi2 0.1.8's LPB4 implementation falls back to HBE "
    "because it uses the removed numpy.math API. "
    "This port's random features differ from the authors' seeded R implementation."
)

_LEGACY_RNG_LOCK = Lock()


def run_port(
    x, y, z, rng, _truth=None, *, rcit: bool, conditioning_features: int = 100
) -> float:
    """Return an upstream p-value, using the runner's seed for random features.

    Call from an isolated process, as the benchmark runner does. The pinned
    backend consumes the legacy NumPy RNG. Restoring its state preserves the
    caller's RNG stream, but cannot isolate unrelated threads using that RNG.
    """
    for package, required_version in PORT_DEPENDENCIES.items():
        try:
            installed = version(package)
        except PackageNotFoundError as exc:
            raise ImportError(f"this adapter requires {PORT_BACKEND}") from exc
        if installed != required_version:
            raise ImportError(
                f"expected {package}=={required_version}, found {installed}"
            )

    from causallearn.utils.RCIT.RCIT import RCIT, RIT

    if np.any(np.ptp(z, axis=0) == 0):
        raise ValueError("the causal-learn port requires variation in every Z column")

    seed = int(rng.integers(0, 2**32, dtype=np.uint32))
    with _LEGACY_RNG_LOCK:
        legacy_state = np.random.get_state()
        try:
            np.random.seed(seed)
            if z.shape[1] == 0:
                pvalue, _ = RIT(approx="lpd4").compute_pvalue(x[:, None], y[:, None])
            else:
                pvalue, _ = RCIT(
                    approx="lpd4", num_f=conditioning_features, num_f2=5, rcit=rcit
                ).compute_pvalue(x[:, None], y[:, None], z)
        finally:
            np.random.set_state(legacy_state)
    result = float(pvalue)
    if not 0.0 <= result <= 1.0:
        raise RuntimeError(
            f"the causal-learn port returned an invalid p-value: {result}"
        )
    return result
