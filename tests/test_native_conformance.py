"""Direct calls into the optional backends used by the benchmark."""

from importlib.metadata import PackageNotFoundError, version

import numpy as np
import pytest

from ci_benchmark.methods import run


@pytest.fixture
def data():
    rng = np.random.default_rng(207)
    z = rng.normal(size=(40, 2))
    x = 0.7 * z[:, 0] + rng.normal(size=40)
    y = 0.4 * z[:, 1] + 0.3 * x + rng.normal(size=40)
    return x, y, z


@pytest.fixture
def r():
    return pytest.importorskip("rpy2.robjects")


def need_r(r, package):
    from rpy2.robjects.packages import PackageNotInstalledError, importr

    try:
        return importr(package)
    except PackageNotInstalledError:
        pytest.skip(f"requires R package {package}")


def r_seed(r, seed):
    r.r["set.seed"](seed, kind="Mersenne-Twister", normal_kind="Inversion", sample_kind="Rejection")


def matrix(r, array):
    return r.r["matrix"](r.FloatVector(array.T.flatten()), nrow=len(array))


def test_wgcm_matches_direct_backend(data, r):
    x, y, z = data
    package = need_r(r, "weightedGCM")
    seed = int(np.random.default_rng(46).integers(0, 2**31 - 1))
    r_seed(r, seed)
    p = package.wgcm_fix(
        matrix(r, x),
        matrix(r, y),
        matrix(r, z),
        regr_meth="gam",
        weight_num=7,
        weight_meth="sign",
        nsim=499,
    )[0]
    assert run("wgcm_gam_author", x, y, z, np.random.default_rng(46)) == float(p)


def test_conditional_distance_covariance_matches_direct_backend(data, r):
    x, y, z = data
    need_r(r, "cdcsis")
    seed = int(np.random.default_rng(46).integers(1, 2**31 - 1))
    reference = r.r["getExportedValue"]("cdcsis", "cdcov.test")(
        r.FloatVector(x),
        r.FloatVector(y),
        matrix(r, z),
        seed=seed,
        **{"num.bootstrap": 99, "num.threads": 1},
    )
    assert run("cdcsis_author", x, y, z, np.random.default_rng(46)) == float(
        reference.rx2("p.value")[0]
    )


def test_wuci_matches_direct_backend(r):
    need_r(r, "UCI")
    counts = np.array([[[3, 2], [5, 4]], [[4, 5], [5, 4]]])
    x, y, z = (
        np.repeat(index, counts.ravel()) for index in np.indices(counts.shape).reshape(3, -1)
    )
    seed = int(np.random.default_rng(46).integers(1, 2**31 - 1))
    r_seed(r, seed)
    observed = r.r["array"](r.IntVector(counts.ravel(order="F")), dim=r.IntVector((2, 2, 2)))
    reference = r.r["getExportedValue"]("UCI", "UCI")(observed, l1=2, l2=2, B=199, weight=True)
    assert run("wuci_author", x, y, z[:, None], np.random.default_rng(46)) == float(
        reference.rx2("pvalue")[0]
    )


def test_micd_matches_direct_backend(data, r):
    x, y, z = data
    need_r(r, "micd")
    y = (y > 0).astype(int)
    z[:, 1] = z[:, 1] > 0
    factor = r.r["factor"]
    frame = r.DataFrame(
        {
            "X": r.FloatVector(x),
            "Y": factor(r.IntVector(y)),
            "Z1": r.FloatVector(z[:, 0]),
            "Z2": factor(r.IntVector(z[:, 1].astype(int))),
        }
    )
    reference = r.r["getExportedValue"]("micd", "mixCItest")(
        1, 2, r.IntVector((3, 4)), frame, moreOutput=True
    )
    assert run("cg_lrt_micd", x, y, z, np.random.default_rng(46)) == float(reference.rx2("p")[0])


def test_sdcit_matches_direct_native_backend(data):
    sdcit = pytest.importorskip("sdcit.sdcit_mod")
    from sdcit.utils import rbf_kernel_median

    x, y, z = data
    seed = int(np.random.default_rng(46).integers(0, 2**32, dtype=np.uint32))
    state = np.random.get_state()
    try:
        _, p = sdcit.c_SDCIT(
            *rbf_kernel_median(x[:, None], y[:, None], z),
            size_of_null_sample=1000,
            seed=seed,
            n_jobs=1,
            adjust=True,
            to_shuffle=True,
        )
    finally:
        np.random.set_state(state)
    assert run("sdcit_author", x, y, z, np.random.default_rng(46)) == float(p)


@pytest.mark.parametrize("conditional", [True, False])
def test_blitz_matches_direct_backend(data, r, conditional):
    package = need_r(r, "BLITZ")
    x, y, z = data
    if not conditional:
        z = z[:, :0]
    seed = int(np.random.default_rng(46).integers(0, 2**31 - 100_000))
    r_seed(r, seed)
    reference = package.BLITZ(
        r.FloatVector(x), r.FloatVector(y), matrix(r, z) if conditional else r.NULL, seed=seed
    )
    assert run("blitz_author", x, y, z, np.random.default_rng(46)) == float(reference.rx2("p")[0])


def test_ciml_matches_direct_backend(data):
    try:
        if version("xgboost-cpu") != "3.1.3":
            pytest.skip("requires xgboost-cpu==3.1.3")
    except PackageNotFoundError:
        pytest.skip("requires xgboost-cpu==3.1.3")
    author = pytest.importorskip("CIml")
    from joblib import parallel_backend
    from threadpoolctl import threadpool_limits
    import xgboost

    x, y, z = data
    seed = int(np.random.default_rng(46).integers(0, 2**32, dtype=np.uint64))
    state = np.random.get_state()
    try:
        np.random.seed(seed)
        with parallel_backend("sequential"), threadpool_limits(limits=1), xgboost.config_context(
            nthread=1
        ):
            p = author.CIml_sym(x[:, None], y[:, None], z)
    finally:
        np.random.set_state(state)
    assert run("ciml_author", x, y, z, np.random.default_rng(46)) == float(p)


@pytest.mark.parametrize("conditional", [True, False])
def test_fastkci_matches_direct_port(data, conditional):
    pytest.importorskip("causallearn")
    if version("causal-learn") != "0.1.4.8" or version("joblib") != "1.3.2":
        pytest.skip("requires the pinned FastKCI port")
    from causallearn.utils.FastKCI.FastKCI import FastKCI_CInd, FastKCI_UInd
    from joblib import parallel_backend

    x, y, z = data
    if not conditional:
        z = z[:, :0]
    seed = int(np.random.default_rng(81).integers(0, 2**32, dtype=np.uint32))
    state = np.random.get_state()
    try:
        np.random.seed(seed)
        with parallel_backend("sequential"):
            reference = FastKCI_CInd() if conditional else FastKCI_UInd()
            inputs = (x[:, None], y[:, None], z) if conditional else (x[:, None], y[:, None])
            p, _ = reference.compute_pvalue(*inputs)
    finally:
        np.random.set_state(state)
    assert run("fastkci_author", x, y, z, np.random.default_rng(81)) == float(p)
