"""Run the pinned BLITZ and FastKCI packages inside benchmark workers."""

from importlib.metadata import PackageNotFoundError, version
from threading import Lock

import numpy as np


BLITZ_COMMIT = "cc72285b1cc8d5581ae9e5faacf8cbcf1edc626c"
BLITZ_VERSION = "0.1.0"
BLITZ_R_PINS = {
    "BLITZ": BLITZ_VERSION,
    "Rcpp": "1.1.2",
    "RcppArmadillo": "14.6.3-1",
    "momentchi2": "0.1.5",
}
_R_BRIDGE = {"rpy2-rinterface": "3.6.7", "rpy2-robjects": "3.6.6"}
BLITZ_BACKEND = f"embedded R BLITZ=={BLITZ_VERSION} at {BLITZ_COMMIT}"
BLITZ_SETTINGS = (
    "author defaults: degree-two ridge polynomial with interactions, asinh and Swish "
    "features, depth cap 100 and one tree per transformed residual, OOB node-size "
    "grid (5, 10, 15, 20, 40, 80), supplied seed, LPB4 null with author HBE fallback. "
    "Unconditional centering with empty Z or after all constant Z columns are dropped."
)

FASTKCI_DEPENDENCIES = {"causal-learn": "0.1.4.8", "joblib": "1.3.2"}
FASTKCI_BACKEND = " + ".join(
    f"{package}=={pin}" for package, pin in FASTKCI_DEPENDENCIES.items()
)
FASTKCI_SETTINGS = (
    "author package defaults: 10 mixture components, 8 partition draws, Dirichlet "
    "concentration 500 per component, empirical Gaussian widths, conditioning ridge "
    "0.001, 5000 spectral null draws with a strict upper-tail count, no GP width "
    "tuning, and GP likelihoods for partition weights. Conditional blocks below "
    "six rows are skipped by the package. Empty Z uses FastKCI_UInd. "
    "The adapter sequences joblib tasks on one thread and supplies a legacy NumPy seed."
)
_LEGACY_RNG_LOCK = Lock()


def _require_python(packages):
    for package, pin in packages.items():
        try:
            observed = version(package)
        except PackageNotFoundError as exc:
            raise ImportError(f"install {package}=={pin} for this adapter") from exc
        if observed != pin:
            raise ImportError(f"expected {package}=={pin}, found {observed}")


def _pvalue(value, method):
    result = float(value)
    if not 0.0 <= result <= 1.0:
        raise RuntimeError(f"{method} returned an invalid p-value: {result}")
    return result


def run_blitz(x, y, z, rng, _truth=None) -> float:
    """Run the author R package with its default tuning and an explicit seed."""
    _require_python(_R_BRIDGE)
    from rpy2 import robjects
    from rpy2.robjects.packages import PackageNotInstalledError, importr

    try:
        blitz = importr("BLITZ")
    except PackageNotInstalledError as exc:
        raise ImportError(f"install {BLITZ_BACKEND}") from exc
    r = robjects.r
    for package, pin in BLITZ_R_PINS.items():
        observed = str(r["packageDescription"](package, fields="Version")[0])
        if observed != pin:
            raise ImportError(f"expected R {package}=={pin}, found {observed}")
    observed_commit = str(r["packageDescription"]("BLITZ", fields="RemoteSha")[0])
    if observed_commit != BLITZ_COMMIT:
        raise ImportError(f"install BLITZ at {BLITZ_COMMIT} with its RemoteSha recorded")

    # The R and C++ code add offsets when tuning and fitting individual trees.
    seed = int(rng.integers(0, 2**31 - 100_000))
    r["set.seed"](
        seed, kind="Mersenne-Twister", normal_kind="Inversion", sample_kind="Rejection"
    )
    conditioning = robjects.NULL
    if z.shape[1]:
        conditioning = r.matrix(
            robjects.FloatVector(z.ravel(order="F")), nrow=len(z)
        )
    result = blitz.BLITZ(
        robjects.FloatVector(x), robjects.FloatVector(y), conditioning, seed=seed
    )
    if not np.isfinite(float(result.rx2("Sta")[0])):
        raise RuntimeError("BLITZ returned a nonfinite statistic")
    return _pvalue(result.rx2("p")[0], "BLITZ")


def run_fastkci(x, y, z, rng, _truth=None) -> float:
    """Run the author port using a serial joblib backend and a scoped RNG."""
    if z.shape[1] and len(x) < 6:
        raise ValueError("conditional FastKCI requires a non-skipped block of six rows")
    _require_python(FASTKCI_DEPENDENCIES)
    from causallearn.utils.FastKCI.FastKCI import FastKCI_CInd, FastKCI_UInd
    from joblib import parallel_backend

    calculator = FastKCI_CInd() if z.shape[1] else FastKCI_UInd()
    inputs = (x[:, None], y[:, None], z) if z.shape[1] else (x[:, None], y[:, None])
    seed = int(rng.integers(0, 2**32, dtype=np.uint32))
    with _LEGACY_RNG_LOCK, parallel_backend("sequential"):
        legacy_state = np.random.get_state()
        try:
            np.random.seed(seed)
            pvalue, statistic = calculator.compute_pvalue(*inputs)
        finally:
            np.random.set_state(legacy_state)

    # The upstream tail count can be zero even when every block was skipped.
    reference = calculator.null_samples
    if not np.isfinite(statistic) or not np.isfinite(reference).all():
        raise RuntimeError("FastKCI returned a nonfinite statistic or null sample")
    if not np.any(reference > 0):
        raise RuntimeError("FastKCI produced a degenerate spectral null sample")
    return _pvalue(pvalue, "FastKCI")
