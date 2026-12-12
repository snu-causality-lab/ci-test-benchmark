"""Fixed-weight WGCM using the authors' R implementation via embedded R.

Install the pinned rpy2 bridge and R's weightedGCM package separately. The
R runtime and its package library must be visible to the runner process.
"""

from importlib.metadata import PackageNotFoundError, version


WGCM_DEPENDENCIES = {"rpy2-rinterface": "3.6.7", "rpy2-robjects": "3.6.6"}
_R_PACKAGE_VERSION = "0.1.2"
_BRIDGE_VERSIONS = " + ".join(
    f"{name}=={pin}" for name, pin in WGCM_DEPENDENCIES.items()
)
WGCM_BACKEND = f"embedded R weightedGCM=={_R_PACKAGE_VERSION} via {_BRIDGE_VERSIONS}"
WGCM_SETTINGS = (
    "authors' wgcm.fix, mgcv GAM conditional means, 7 sign weights per "
    "conditioning coordinate plus the constant weight, 499 null simulations. "
    "Requires at least one continuous conditioning variable."
)


def run_wgcm(x, y, z, rng, _truth=None) -> float:
    """Use the isolated runner so embedded R's startup and RSS are measured."""
    if not z.shape[1]:
        raise ValueError("the authors' wgcm.fix implementation requires nonempty Z")

    for package, required_version in WGCM_DEPENDENCIES.items():
        try:
            installed = version(package)
        except PackageNotFoundError as exc:
            raise ImportError(
                f"install {package}=={required_version} for WGCM"
            ) from exc
        if installed != required_version:
            raise ImportError(
                f"expected {package}=={required_version}, found {installed}"
            )

    from rpy2 import robjects
    from rpy2.robjects.packages import importr

    weighted_gcm = importr("weightedGCM")
    r = robjects.r
    installed = str(r["as.character"](r["packageVersion"]("weightedGCM"))[0])
    if installed != _R_PACKAGE_VERSION:
        raise ImportError(
            f"expected R weightedGCM=={_R_PACKAGE_VERSION}, found {installed}"
        )

    seed = int(rng.integers(0, 2**31 - 1))
    r["set.seed"](
        seed, kind="Mersenne-Twister", normal_kind="Inversion", sample_kind="Rejection"
    )

    def r_matrix(values):
        return r.matrix(robjects.FloatVector(values.ravel(order="F")), nrow=len(values))

    result = weighted_gcm.wgcm_fix(
        r_matrix(x),
        r_matrix(y),
        r_matrix(z),
        regr_meth="gam",
        weight_num=7,
        weight_meth="sign",
        nsim=499,
    )
    pvalue = float(result[0])
    if not 0.0 <= pvalue <= 1.0:
        raise RuntimeError(
            f"the R weightedGCM implementation returned an invalid p-value: {pvalue}"
        )
    return pvalue
