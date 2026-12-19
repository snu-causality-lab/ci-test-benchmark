"""Source-pinned R tests for continuous, categorical and mixed CI queries."""

from importlib.metadata import PackageNotFoundError, version

import numpy as np

from .typed import _arrays
from .wgcm import WGCM_DEPENDENCIES


R_EXTENSION_VERSIONS = {"cdcsis": "2.0.5", "UCI": "0.1.0", "micd": "1.1.2"}
UCI_COMMIT = "8a2d43faa36628fa93c2d31119735b41a1a13780"
CDCSIS_BACKEND = f"embedded R cdcsis=={R_EXTENSION_VERSIONS['cdcsis']}"
WUCI_BACKEND = f"embedded R UCI=={R_EXTENSION_VERSIONS['UCI']} at {UCI_COMMIT}"
CG_LRT_BACKEND = f"embedded R micd=={R_EXTENSION_VERSIONS['micd']}"

CDCSIS_SETTINGS = (
    "cdcov.test package V-statistic with 99 local bootstrap draws and a Gaussian conditioning kernel. "
    "Uses the package bandwidth (bw.nrd0 as the kernel variance for d=1, "
    "diag(ks::Hpi.diag) for d=2 or 3, coordinate-wise bw.nrd for d>=4). "
    "Euclidean distances, serial native bootstrap, "
    "inclusive add-one p-value"
)
WUCI_SETTINGS = (
    "author UCI(weight=TRUE), observed endpoint support sizes, joint categorical "
    "Z strata, 199 fixed-margin Monte Carlo tables, inclusive add-one p-value"
)
CG_LRT_SETTINGS = (
    "micd::mixCItest, conditional Gaussian likelihood ratio and native chi-square "
    "reference. For small strata, micd uses the continuous covariance across all "
    "rows, with a Gaussian contribution of zero if its factorization fails. "
    "Continuous X, binary Y and alternating continuous/binary Z starting continuous."
)


def _r_package(package, pin):
    for bridge, bridge_pin in WGCM_DEPENDENCIES.items():
        try:
            installed = version(bridge)
        except PackageNotFoundError as exc:
            raise ImportError(f"install {bridge}=={bridge_pin} for {package}") from exc
        if installed != bridge_pin:
            raise ImportError(f"expected {bridge}=={bridge_pin}, found {installed}")

    from rpy2 import robjects

    r = robjects.r
    if not r["requireNamespace"](package, quietly=True)[0]:
        raise ImportError(f"cannot load R package {package} and its dependencies")
    installed = str(r["as.character"](r["packageVersion"](package))[0])
    if installed != pin:
        raise ImportError(f"expected R {package}=={pin}, found {installed}")
    if package == "UCI":
        commit = str(r["packageDescription"](package, fields="RemoteSha")[0])
        if commit != UCI_COMMIT:
            raise ImportError(f"install UCI at {UCI_COMMIT} with its RemoteSha recorded")
    return robjects


def _r_export(package, symbol):
    robjects = _r_package(package, R_EXTENSION_VERSIONS[package])
    return robjects, robjects.r["getExportedValue"](package, symbol)


def _pvalue(statistic, pvalue, method):
    pvalue = float(pvalue)
    if not np.isfinite(float(statistic)) or not 0 <= pvalue <= 1:
        raise RuntimeError(f"{method} returned invalid statistic or p-value")
    return pvalue


def run_cdcsis(x, y, z, rng, _truth=None):
    """Use the authors' conditional distance covariance test and null bootstrap."""
    x, y, z = _arrays(x, y, z)
    if not z.shape[1]:
        raise ValueError("cdcov.test requires nonempty Z")

    ro, cdcov_test = _r_export("cdcsis", "cdcov.test")
    matrix = ro.r["matrix"](ro.FloatVector(z.ravel(order="F")), nrow=len(z))
    # The native implementation treats seed zero as a request for entropy.
    seed = int(rng.integers(1, 2**31 - 1))
    result = cdcov_test(
        ro.FloatVector(x),
        ro.FloatVector(y),
        matrix,
        seed=seed,
        **{"num.bootstrap": 99, "num.threads": 1},
    )
    return _pvalue(result.rx2("statistic")[0], result.rx2("p.value")[0], "cdcov.test")


def _categorical_table(x, y, z):
    x_levels, x_code = np.unique(x, return_inverse=True)
    y_levels, y_code = np.unique(y, return_inverse=True)
    if z.shape[1]:
        z_levels, z_code = np.unique(z, axis=0, return_inverse=True)
        strata = len(z_levels)
    else:
        z_code = np.zeros(len(x), dtype=int)
        strata = 1
    counts = np.zeros((len(x_levels), len(y_levels), strata), dtype=np.int32)
    np.add.at(counts, (x_code, y_code, z_code), 1)
    return counts


def run_wuci(x, y, z, rng, _truth=None):
    """Use the authors' weighted U-statistic with fixed-margin null tables."""
    counts = _categorical_table(*_arrays(x, y, z))
    ro, uci = _r_export("UCI", "UCI")
    ro.r["set.seed"](
        int(rng.integers(1, 2**31 - 1)),
        kind="Mersenne-Twister",
        **{"normal.kind": "Inversion", "sample.kind": "Rejection"},
    )
    table = ro.r["array"](
        ro.IntVector(counts.ravel(order="F")), dim=ro.IntVector(counts.shape)
    )
    result = uci(table, l1=counts.shape[0], l2=counts.shape[1], B=199, weight=True)
    return _pvalue(result.rx2("statistic")[0], result.rx2("pvalue")[0], "UCI")


def run_cg_lrt(x, y, z, _rng, _truth=None):
    """Use the mixed likelihood-ratio branch of micd::mixCItest."""
    x, y, z = _arrays(x, y, z)
    if not np.isin(y, (0, 1)).all() or not np.isin(z[:, 1::2], (0, 1)).all():
        raise ValueError("declared binary columns must contain only zero or one")

    ro, mix_ci = _r_export("micd", "mixCItest")
    factor = ro.r["factor"]
    columns = {"X": ro.FloatVector(x), "Y": factor(ro.IntVector(y.astype(int)))}
    for index, values in enumerate(z.T):
        columns[f"Z{index + 1}"] = (
            factor(ro.IntVector(values.astype(int)))
            if index % 2
            else ro.FloatVector(values)
        )
    result = mix_ci(
        1,
        2,
        ro.IntVector(range(3, z.shape[1] + 3)),
        ro.DataFrame(columns),
        moreOutput=True,
    )
    statistic, degrees_of_freedom, pvalue = result
    if not np.isfinite(degrees_of_freedom) or degrees_of_freedom <= 0:
        raise RuntimeError("mixCItest returned invalid degrees of freedom")
    return _pvalue(statistic, pvalue, "mixCItest")
