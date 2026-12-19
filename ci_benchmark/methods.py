"""Test adapters with explicit assumptions, settings and randomization."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from importlib.metadata import PackageNotFoundError, version
from math import fsum

import numpy as np
from scipy import linalg, stats
from scipy.spatial.distance import pdist, squareform

from . import knn
from .ciml_adapter import CIML_BACKEND, CIML_SETTINGS, run_ciml
from .column_types import encoded_columns, validate_types
from .ffci_adapter import FFCI_BACKEND, FFCI_SETTINGS, run_ffci
from .flexible_crt import (
    LOCAL_BINARY_SETTINGS,
    LOCAL_KDE_SETTINGS,
    fit_local_binary,
    fit_local_kde,
)
from .gfcm_adapter import GFCM_BACKEND, GFCM_SETTINGS, run_gfcm
from .kernel_extensions import (
    BLITZ_BACKEND,
    BLITZ_SETTINGS,
    FASTKCI_BACKEND,
    FASTKCI_SETTINGS,
    run_blitz,
    run_fastkci,
)
from .mixed_backends import (
    BF_BACKEND, BF_SETTINGS, DG_BACKEND, DG_SETTINGS, MRCIT_BACKEND, MRCIT_SETTINGS,
    MXM_BACKEND, MXM_SETTINGS, run_bf, run_dg, run_mrcit, run_mxm,
)
from .mixcit import MIXCIT_BACKEND, MIXCIT_SETTINGS, run_mixcit
from .r_extensions import (
    CDCSIS_BACKEND,
    CDCSIS_SETTINGS,
    CG_LRT_BACKEND,
    CG_LRT_SETTINGS,
    WUCI_BACKEND,
    WUCI_SETTINGS,
    run_cdcsis,
    run_cg_lrt,
    run_wuci,
)
from .rcit import PORT_BACKEND, PORT_SETTINGS, run_port
from .sdcit_adapter import SDCIT_BACKEND, SDCIT_SETTINGS, run_sdcit
from .splitkci import (
    DEFAULT_BOOTSTRAPS,
    EXTENDED_BOOTSTRAPS,
    SPLITKCI_BACKEND,
    SPLITKCI_SETTINGS,
    run_splitkci,
)
from .typed import (
    CMIKNN_MIXED_BACKEND,
    CMIKNN_MIXED_SETTINGS,
    G2_ASYMPTOTIC_SETTINGS,
    run_cmiknn_mixed,
    run_g2_asymptotic,
)
from .wgcm import WGCM_BACKEND, WGCM_SETTINGS, run_wgcm


_CONTINUOUS = frozenset({"continuous"})
_DISCRETE = frozenset({"discrete"})
_MIXED = frozenset({"continuous", "mixed"})
_ALL_TRACKS = _MIXED | _DISCRETE
_N_RESAMPLES = 199
_GCM_RIDGE = 0.001
_KCI_RIDGE = 0.001
_CAUSAL_LEARN_VERSION = "0.1.4.8"
_CAUSAL_LEARN_OLDER_VERSION = "0.1.3.8"
_CAUSAL_LEARN_SETTINGS = (
    "Gaussian empirical bandwidths, gamma null, no GP, HSIC for empty Z"
)


@dataclass(frozen=True)
class MethodSpec:
    method_id: str
    label: str
    tracks: frozenset[str]
    backend: str
    settings: str
    oracle: bool = False
    optional: bool = False
    min_dz: int = 0
    typed: bool = False
    multitype: bool = False


def _standardize_columns(values):
    scale = values.std(axis=0)
    return (values - values.mean(axis=0)) / np.where(scale > 0, scale, 1.0)


def _design(z):
    return np.column_stack((np.ones(len(z)), _standardize_columns(z)))


def _linear_residuals(x, y, z):
    design = _design(z)
    targets = np.column_stack((x, y))
    coefficients, _, rank, _ = np.linalg.lstsq(design, targets, rcond=None)
    if rank != design.shape[1]:
        raise ValueError("the linear conditioning design is rank deficient")
    residuals = targets - design @ coefficients
    residual_norms = np.linalg.norm(residuals, axis=0)
    scale = np.linalg.norm(targets - targets.mean(axis=0), axis=0)
    if np.any(residual_norms <= np.finfo(float).eps * len(z) * scale):
        raise ValueError("X or Y has no variation after linear conditioning")
    return residuals, rank


def _fisher_z(x, y, z, _rng, _truth):
    residuals, rank = _linear_residuals(x, y, z)
    degrees = len(x) - rank - 2
    if degrees <= 0:
        raise ValueError("Fisher Z requires n > |Z| + 3")
    unit_residuals = residuals / np.linalg.norm(residuals, axis=0)
    correlation = abs(float(unit_residuals[:, 0] @ unit_residuals[:, 1]))
    if correlation >= 1.0:
        return 0.0
    return 2.0 * stats.norm.sf(np.sqrt(degrees) * np.arctanh(correlation))


def _gcm_pvalue(residuals):
    products = residuals[:, 0] * residuals[:, 1]
    deviation = products.std()
    if deviation <= 0:
        raise ValueError("the residual cross-products have zero variance")
    statistic = np.sqrt(len(products)) * products.mean() / deviation
    return 2.0 * stats.norm.sf(abs(statistic))


def _gcm_linear(x, y, z, _rng, _truth):
    residuals, _ = _linear_residuals(x, y, z)
    return _gcm_pvalue(residuals)


def _rbf_kernel(values):
    differences = pdist(values, metric="sqeuclidean")
    positive_differences = differences[differences > 0]
    if positive_differences.size == 0:
        return np.ones((len(values), len(values)))
    squared_width = np.median(positive_differences)
    kernel = squareform(np.exp(-0.5 * differences / squared_width))
    np.fill_diagonal(kernel, 1.0)
    return kernel


def _center_kernel(kernel):
    means = kernel.mean(axis=0)
    return kernel - means[None, :] - means[:, None] + means.mean()


def _gcm_krr(x, y, z, _rng, _truth, *, ridge=_GCM_RIDGE):
    centered_targets = _standardize_columns(np.column_stack((x, y)))
    if z.shape[1] == 0:
        return _gcm_pvalue(centered_targets)
    kernel = _center_kernel(_rbf_kernel(_standardize_columns(z)))
    penalty = len(z) * ridge
    kernel.flat[:: len(z) + 1] += penalty
    factor = linalg.cho_factor(kernel, check_finite=False)
    residuals = penalty * linalg.cho_solve(factor, centered_targets, check_finite=False)
    return _gcm_pvalue(residuals)


def _gamma_tail(statistic, mean, variance):
    if mean <= 0 or variance <= 0:
        raise ValueError("the gamma approximation has nonpositive moments")
    return stats.gamma.sf(statistic, a=mean**2 / variance, scale=variance / mean)


def _kci_rbf_median(x, y, z, _rng, _truth):
    # Zhang et al. (2011), Proposition 6. The Gram matrix of the tensor-product
    # features is the elementwise product of the two residualized Gram matrices.
    scaled_z = _standardize_columns(z)
    joint_xz = _standardize_columns(np.column_stack((x, z)))
    return _kci_gamma(
        _rbf_kernel(joint_xz), _rbf_kernel(_standardize_columns(y[:, None])),
        _rbf_kernel(scaled_z) if z.shape[1] else None,
    )


def _kci_gamma(gram_xz, gram_y, gram_z):
    kernel_xz, kernel_y = _center_kernel(gram_xz), _center_kernel(gram_y)
    n = len(kernel_y)
    if gram_z is None:
        statistic = np.einsum("ij,ij->", kernel_xz, kernel_y)
        mean = kernel_xz.trace() * kernel_y.trace() / n
        variance = (
            2.0
            * np.einsum("ij,ij->", kernel_xz, kernel_xz)
            * np.einsum("ij,ij->", kernel_y, kernel_y)
            / n**2
        )
        return _gamma_tail(statistic, mean, variance)

    kernel_z = _center_kernel(gram_z)
    kernel_z.flat[:: n + 1] += _KCI_RIDGE
    factor = linalg.cho_factor(kernel_z, check_finite=False)
    residualizer = _KCI_RIDGE * linalg.cho_solve(
        factor, np.eye(n), check_finite=False
    )
    residual_kernel_xz = residualizer @ kernel_xz @ residualizer
    residual_kernel_y = residualizer @ kernel_y @ residualizer
    product = residual_kernel_xz * residual_kernel_y
    return _gamma_tail(
        product.sum(), product.trace(), 2.0 * np.einsum("ij,ij->", product, product)
    )


def _mixed_gram(columns, n):
    continuous = [values for values, levels in columns if levels is None]
    kernel = _rbf_kernel(_standardize_columns(np.column_stack(continuous))) if continuous else np.ones((n, n))
    for values, levels in columns:
        if levels is not None:
            kernel *= values[:, None] == values
    return kernel


def _kci_rbf_delta(x, y, z, _rng, _truth, *, column_types):
    columns = tuple(encoded_columns(x, y, z, column_types))
    n = len(y)
    return _kci_gamma(
        _mixed_gram(columns[:1] + columns[2:], n), _mixed_gram(columns[1:2], n),
        _mixed_gram(columns[2:], n) if z.shape[1] else None,
    )


def _kci_causal_learn(
    x, y, z, _rng, _truth, *, required_version, width="empirical", use_gp=False
):
    try:
        installed = version("causal-learn")
    except PackageNotFoundError as exc:
        raise ImportError(
            f"install causal-learn=={required_version} for this adapter"
        ) from exc
    if installed != required_version:
        raise ImportError(
            f"expected causal-learn=={required_version}, found {installed}"
        )

    from causallearn.utils.KCI.KCI import KCI_CInd, KCI_UInd

    if z.shape[1] == 0:
        calculator = KCI_UInd(est_width=width, approx=True)
        return calculator.compute_pvalue(x[:, None], y[:, None])[0]
    calculator = KCI_CInd(est_width=width, use_gp=use_gp, approx=True)
    return calculator.compute_pvalue(x[:, None], y[:, None], z)[0]


def _cmiknn(x, y, z, rng, _truth):
    return knn.run(x, y, z, rng)


def _moment_features(values):
    centered = values - values.mean()
    scale = np.linalg.norm(centered)
    if scale == 0:
        return np.zeros((len(values), 2))
    standardized = centered * (np.sqrt(len(values)) / scale)
    features = np.column_stack((standardized, standardized**2))
    features -= features.mean(axis=0)
    norms = np.linalg.norm(features, axis=0)
    return features / np.where(norms > 0, norms, 1.0)


def _crt(x, y, z, rng, truth, *, fit_sampler=None):
    # All score fits use the training subset. The held-out X values stay
    # exchangeable with the oracle draws when the null holds.
    train, test = np.split(rng.permutation(len(x)), [len(x) // 2])
    train_z = z[train]
    z_center = train_z.mean(axis=0)
    z_scale = train_z.std(axis=0)
    z_scale = np.where(z_scale > 0, z_scale, 1.0)
    scaled_z = (z - z_center) / z_scale
    design = np.column_stack((np.ones(len(z)), scaled_z))
    targets = np.column_stack((x, y))
    coefficients, _, rank, _ = np.linalg.lstsq(
        design[train], targets[train], rcond=None
    )
    fitted = design @ coefficients
    if truth is not None:

        def sample(generator):
            return truth["sample_x_given_z"](generator, z[test])
    elif fit_sampler is not None:
        sample = fit_sampler(x[train], scaled_z[train], scaled_z[test])
    else:
        degrees = len(train) - rank
        if degrees <= 0 or rank != design.shape[1]:
            raise ValueError(
                "the conditional Gaussian fit requires a full-rank training design with residual degrees of freedom"
            )
        noise_scale = np.linalg.norm(x[train] - fitted[train, 0]) / np.sqrt(degrees)
        if noise_scale <= 0:
            raise ValueError(
                "the fitted conditional Gaussian has zero residual variance"
            )

        def sample(generator):
            return fitted[test, 0] + noise_scale * generator.standard_normal(len(test))

    y_features = _moment_features(y[test] - fitted[test, 1])
    weights = np.column_stack((np.ones(len(test)), np.tanh(scaled_z[test])))
    weighted_y = (weights[:, :, None] * y_features[:, None, :]).reshape(len(test), -1)

    def statistic(values):
        x_features = _moment_features(values - fitted[test, 0])
        return float(np.max(np.abs(x_features.T @ weighted_y)))

    observed = statistic(x[test])
    count = 0
    for _ in range(_N_RESAMPLES):
        sampled = np.asarray(sample(rng), dtype=float)
        if sampled.shape != (len(test),) or not np.isfinite(sampled).all():
            raise ValueError("conditional sampler returned invalid held-out X values")
        count += statistic(sampled) >= observed
    return (1 + count) / (_N_RESAMPLES + 1)


@dataclass(frozen=True)
class _Contingency:
    x_offsets: np.ndarray
    y_codes: np.ndarray

    def score(self, y_codes, count_terms):
        counts = np.bincount(self.x_offsets + y_codes)
        return fsum(count_terms[counts])


def _g2_stratified_perm(x, y, z, rng, _truth):
    if z.shape[1] == 0:
        groups = [np.arange(len(x))]
    else:
        _, strata, sizes = np.unique(z, axis=0, return_inverse=True, return_counts=True)
        groups = np.split(np.argsort(strata, kind="stable"), np.cumsum(sizes)[:-1])

    tables = []
    for group in groups:
        x_levels, x_codes = np.unique(x[group], return_inverse=True)
        y_levels, y_codes = np.unique(y[group], return_inverse=True)
        if min(len(x_levels), len(y_levels)) > 1:
            tables.append(_Contingency(x_codes * len(y_levels), y_codes))

    # Fixed margins leave only sum(n_ij * log(n_ij)) varying across permutations.
    counts = np.arange(1, len(x) + 1, dtype=float)
    count_terms = np.concatenate(([0.0], counts * np.log(counts)))
    observed = fsum(table.score(table.y_codes, count_terms) for table in tables)
    # https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.permutation_test.html
    cutoff = observed - 100 * np.finfo(float).eps * observed
    count = 0
    for _ in range(_N_RESAMPLES):
        null_statistic = fsum(
            table.score(rng.permutation(table.y_codes), count_terms) for table in tables
        )
        count += null_statistic >= cutoff
    return (1 + count) / (_N_RESAMPLES + 1)


_PROCEDURES = (
    (
        MethodSpec(
            "fisher_z",
            "Fisher Z partial correlation",
            _CONTINUOUS,
            "NumPy/SciPy",
            "OLS on Z with intercept, normal-reference Fisher transform under joint Gaussianity",
        ),
        _fisher_z,
    ),
    (
        MethodSpec(
            "gcm_linear",
            "GCM with OLS",
            _CONTINUOUS,
            "NumPy/SciPy",
            "in-sample conditional means using OLS, studentized residual covariance, normal reference",
        ),
        _gcm_linear,
    ),
    (
        MethodSpec(
            "gcm_krr",
            "GCM with Gaussian kernel ridge",
            _CONTINUOUS,
            "NumPy/SciPy",
            "in-sample conditional means, centered RBF on standardized Z, nonzero median distance width, "
            f"ridge {_GCM_RIDGE:g} in the average-loss objective, normal reference",
        ),
        _gcm_krr,
    ),
    (
        MethodSpec(
            "gcm_krr_low_ridge",
            "GCM with Gaussian kernel ridge, lower penalty",
            _CONTINUOUS,
            "NumPy/SciPy",
            "GCM-KRR with average-loss ridge 0.0001; otherwise identical to gcm_krr",
        ),
        partial(_gcm_krr, ridge=0.0001),
    ),
    (
        MethodSpec(
            "kci_rbf_median",
            "KCI with median-bandwidth RBF and gamma null",
            _CONTINUOUS,
            "NumPy/SciPy",
            "standardized (X,Z), Y, Z, separate nonzero median distance widths, "
            f"unnormalized Gram ridge {_KCI_RIDGE:g}, full dense gamma moments, HSIC for empty Z",
        ),
        _kci_rbf_median,
    ),
    (
        MethodSpec(
            "kci_causal_learn",
            f"KCI with causal-learn {_CAUSAL_LEARN_VERSION}",
            _CONTINUOUS,
            f"causal-learn=={_CAUSAL_LEARN_VERSION}",
            _CAUSAL_LEARN_SETTINGS,
            optional=True,
        ),
        partial(_kci_causal_learn, required_version=_CAUSAL_LEARN_VERSION),
    ),
    (
        MethodSpec(
            "kci_causal_learn_0138",
            f"KCI with causal-learn {_CAUSAL_LEARN_OLDER_VERSION}",
            _CONTINUOUS,
            f"causal-learn=={_CAUSAL_LEARN_OLDER_VERSION}",
            _CAUSAL_LEARN_SETTINGS,
            optional=True,
        ),
        partial(_kci_causal_learn, required_version=_CAUSAL_LEARN_OLDER_VERSION),
    ),
    (
        MethodSpec(
            "kci_causal_learn_median",
            "KCI with causal-learn median width",
            _CONTINUOUS,
            f"causal-learn=={_CAUSAL_LEARN_VERSION}",
            "Gaussian median bandwidths, gamma null, no GP, HSIC for empty Z",
            optional=True,
        ),
        partial(
            _kci_causal_learn, required_version=_CAUSAL_LEARN_VERSION, width="median"
        ),
    ),
    (
        MethodSpec(
            "kci_causal_learn_gp",
            "KCI with causal-learn GP-tuned Z nuisance fits",
            _CONTINUOUS,
            f"causal-learn=={_CAUSAL_LEARN_VERSION}",
            "Gaussian empirical endpoint bandwidths, GP-tuned conditioning kernels and "
            "ridge penalties, gamma null, default KCI unconditional fallback",
            optional=True,
        ),
        partial(_kci_causal_learn, required_version=_CAUSAL_LEARN_VERSION, use_gp=True),
    ),
    (
        MethodSpec(
            "splitkci_fixed",
            "SplitKCI fixed holdout",
            _CONTINUOUS,
            SPLITKCI_BACKEND,
            SPLITKCI_SETTINGS.format(draws=DEFAULT_BOOTSTRAPS),
            min_dz=1,
        ),
        run_splitkci,
    ),
    (
        MethodSpec(
            "splitkci_fixed_1999",
            "SplitKCI fixed holdout with 1999 wild draws",
            _CONTINUOUS,
            SPLITKCI_BACKEND,
            SPLITKCI_SETTINGS.format(draws=EXTENDED_BOOTSTRAPS),
            min_dz=1,
        ),
        partial(run_splitkci, bootstrap_count=EXTENDED_BOOTSTRAPS),
    ),
    (
        MethodSpec(
            "rcit_causal_learn",
            "RCIT (causal-learn Python port)",
            _CONTINUOUS,
            PORT_BACKEND,
            PORT_SETTINGS,
            optional=True,
        ),
        partial(run_port, rcit=True),
    ),
    (
        MethodSpec(
            "rcot_causal_learn",
            "RCoT (causal-learn Python port)",
            _CONTINUOUS,
            PORT_BACKEND,
            PORT_SETTINGS,
            optional=True,
        ),
        partial(run_port, rcit=False),
    ),
    (
        MethodSpec(
            "rcot_causal_learn_rff25",
            "RCoT with 25 conditioning features (causal-learn Python port)",
            _CONTINUOUS,
            PORT_BACKEND,
            PORT_SETTINGS.replace("100 for Z", "25 for Z"),
            optional=True,
        ),
        partial(run_port, rcit=False, conditioning_features=25),
    ),
    (
        MethodSpec(
            "cmiknn_tigramite",
            "CMIknn with local permutation",
            _CONTINUOUS,
            f"tigramite=={knn.TIGRAMITE_VERSION} + numba=={knn.NUMBA_VERSION}",
            knn.SETTINGS,
            optional=True,
        ),
        _cmiknn,
    ),
    (
        MethodSpec(
            "wgcm_gam_author",
            "WGCM fixed weights with GAM nuisance fits",
            _CONTINUOUS,
            WGCM_BACKEND,
            WGCM_SETTINGS,
            optional=True,
            min_dz=1,
        ),
        run_wgcm,
    ),
    (
        MethodSpec(
            "sdcit_author",
            "SDCIT author implementation (2026 correction revision)",
            _CONTINUOUS,
            SDCIT_BACKEND,
            SDCIT_SETTINGS,
            optional=True,
            min_dz=1,
        ),
        run_sdcit,
    ),
    (
        MethodSpec(
            "g2_stratified_asymptotic",
            "Stratified G² with chi-square reference",
            _DISCRETE,
            "NumPy/SciPy",
            G2_ASYMPTOTIC_SETTINGS,
        ),
        run_g2_asymptotic,
    ),
    (
        MethodSpec(
            "cmiknn_mixed",
            "CMIknnMixed with local permutation",
            frozenset({"mixed"}),
            CMIKNN_MIXED_BACKEND,
            CMIKNN_MIXED_SETTINGS,
            optional=True, multitype=True,
        ),
        run_cmiknn_mixed,
    ),
    (
        MethodSpec(
            "crt_gaussian",
            "CRT with fitted linear Gaussian X|Z",
            _MIXED,
            "NumPy",
            f"{_N_RESAMPLES} resamples, half-split fit, homoskedastic Gaussian X|Z, "
            "maximum weighted cross-moment of linear score residuals and their squares. Requires continuous "
            "X and numeric Z design",
        ),
        _crt,
    ),
    (
        MethodSpec(
            "crt_local_kde",
            "CRT with locally estimated continuous conditional density",
            _MIXED,
            "NumPy/SciPy",
            f"{_N_RESAMPLES} resamples; same half split and statistic as Gaussian CRT. "
            + LOCAL_KDE_SETTINGS,
        ),
        partial(_crt, fit_sampler=fit_local_kde),
    ),
    (
        MethodSpec(
            "crt_local_binary",
            "CRT with locally estimated binary conditional law",
            _DISCRETE,
            "NumPy/SciPy",
            f"{_N_RESAMPLES} resamples; same half split and statistic as Gaussian CRT. "
            + LOCAL_BINARY_SETTINGS,
        ),
        partial(_crt, fit_sampler=fit_local_binary),
    ),
    (
        MethodSpec(
            "crt_oracle",
            "CRT with known X|Z",
            _ALL_TRACKS,
            "NumPy / DGP sampler",
            f"{_N_RESAMPLES} resamples, known X|Z, same split and score as fitted CRT",
            oracle=True,
        ),
        _crt,
    ),
    (
        MethodSpec(
            "g2_stratified_perm",
            "Stratified G² permutation",
            _DISCRETE,
            "NumPy",
            f"{_N_RESAMPLES} Y permutations within identical Z, summed conditional likelihood-ratio statistic",
        ),
        _g2_stratified_perm,
    ),
    (
        MethodSpec(
            "blitz_author",
            "BLITZ (author)",
            _CONTINUOUS,
            BLITZ_BACKEND,
            BLITZ_SETTINGS,
            optional=True,
        ),
        run_blitz,
    ),
    (
        MethodSpec(
            "fastkci_author",
            "FastKCI (author)",
            _CONTINUOUS,
            FASTKCI_BACKEND,
            FASTKCI_SETTINGS,
            optional=True,
        ),
        run_fastkci,
    ),
    (
        MethodSpec(
            "ciml_author",
            "CIml symmetric (author)",
            _ALL_TRACKS,
            CIML_BACKEND,
            CIML_SETTINGS,
            optional=True,
        ),
        run_ciml,
    ),
    (
        MethodSpec(
            "cdcsis_author",
            "Conditional distance covariance",
            _CONTINUOUS,
            CDCSIS_BACKEND,
            CDCSIS_SETTINGS,
            optional=True,
            min_dz=1,
        ),
        run_cdcsis,
    ),
    (
        MethodSpec(
            "wuci_author",
            "Weighted U-statistic CI (wUCI)",
            _DISCRETE,
            WUCI_BACKEND,
            WUCI_SETTINGS,
            optional=True,
        ),
        run_wuci,
    ),
    (
        MethodSpec(
            "cg_lrt_micd",
            "Conditional Gaussian LRT (micd)",
            frozenset({"mixed"}),
            CG_LRT_BACKEND,
            CG_LRT_SETTINGS,
            optional=True,
        ),
        run_cg_lrt,
    ),
    (
        MethodSpec(
            "gfcm_author", "GFCM (author)", _ALL_TRACKS, GFCM_BACKEND, GFCM_SETTINGS,
            optional=True, typed=True, multitype=True,
        ),
        run_gfcm,
    ),
    (
        MethodSpec(
            "ffci_tetrad", "FFCI (Tetrad)", _ALL_TRACKS, FFCI_BACKEND, FFCI_SETTINGS,
            optional=True, typed=True, multitype=True,
        ),
        run_ffci,
    ),
    (
        MethodSpec("mxm_mm", "MXM symmetric mixed regressions", _ALL_TRACKS, MXM_BACKEND, MXM_SETTINGS,
                   optional=True, multitype=True),
        run_mxm,
    ),
    (
        MethodSpec("dg_lrt_tetrad", "Degenerate Gaussian LRT (Tetrad)", _ALL_TRACKS, DG_BACKEND, DG_SETTINGS,
                   optional=True, multitype=True),
        run_dg,
    ),
    (
        MethodSpec("bf_lrt_tetrad", "Basis function LRT, order 2 (Tetrad)", _ALL_TRACKS, BF_BACKEND, BF_SETTINGS,
                   optional=True, multitype=True),
        run_bf,
    ),
    (
        MethodSpec("mrcit_author", "MRCIT (author)", _ALL_TRACKS, MRCIT_BACKEND, MRCIT_SETTINGS,
                   optional=True, multitype=True),
        run_mrcit,
    ),
    (
        MethodSpec("mixcit_analytic", "MixCIT analytic (Section 4.2 reference)", _MIXED, MIXCIT_BACKEND, MIXCIT_SETTINGS,
                   multitype=True),
        run_mixcit,
    ),
    (
        MethodSpec("kci_rbf_delta", "Dense KCI with RBF × equality kernels", _ALL_TRACKS, "NumPy/SciPy",
                   "Same ridge, statistic and gamma reference as median RBF KCI; nominal and ordinal columns use equality.",
                   multitype=True),
        _kci_rbf_delta,
    ),
)

METHODS = {spec.method_id: spec for spec, _ in _PROCEDURES}
_EXECUTE = {spec.method_id: procedure for spec, procedure in _PROCEDURES}


def run(method_id, x, y, z, rng, *, truth=None, binary=None, column_types=None) -> float:
    """Run a test on scalar X/Y, two-dimensional Z and a NumPy generator.

    Discrete categories use finite numeric codes. The oracle CRT also takes
    a mapping with ``sample_x_given_z(rng, z)`` for sampling a vector of X.
    Typed procedures accept ``binary`` flags or declared ``column_types`` in
    X, Y, Z order, according to their configuration.
    """
    spec = METHODS[method_id]
    discrete_codes = method_id.startswith("g2_stratified_") or method_id == "wuci_author"
    dtype = None if discrete_codes or column_types is not None else float
    x, y, z = (np.asarray(value, dtype=dtype) for value in (x, y, z))
    if x.ndim != 1 or y.shape != x.shape or z.ndim != 2 or len(z) != len(x):
        raise ValueError("X and Y must be one-dimensional and Z must have shape (n, d)")
    if len(x) < 4 or any(not np.isfinite(value).all() for value in (x, y, z)):
        raise ValueError("CI tests require at least four complete finite rows")
    if spec.oracle:
        if truth is None or not callable(truth.get("sample_x_given_z")):
            raise ValueError("oracle CRT requires the DGP's conditional X sampler")
    elif truth is not None:
        raise ValueError("only oracle methods accept DGP truth")
    if method_id not in {"g2_stratified_perm", "crt_oracle"} and (
        np.ptp(x) == 0 or np.ptp(y) == 0
    ):
        raise ValueError("the test requires variation in X and Y")

    kwargs = {}
    if column_types is not None:
        if not spec.multitype or binary is not None:
            raise ValueError(f"{method_id} cannot use the supplied column type declarations")
        kwargs["column_types"] = validate_types(column_types, z.shape[1] + 2)
    elif spec.multitype and not spec.typed and method_id != "cmiknn_mixed":
        kwargs["column_types"] = ("continuous",) * (z.shape[1] + 2)
    if binary is not None:
        if not spec.typed:
            raise ValueError(f"{method_id} does not accept column type flags")
        binary = np.asarray(binary)
        if binary.dtype.kind != "b" or binary.shape != (z.shape[1] + 2,):
            raise ValueError("expected a boolean type flag per column in X, Y, Z order")
        if not np.isin(np.column_stack((x, y, z))[:, binary], (0, 1)).all():
            raise ValueError("the declared binary columns must contain only zero or one")
        kwargs["binary"] = binary.tolist()
    pvalue = float(_EXECUTE[method_id](x, y, z, rng, truth, **kwargs))
    if not 0.0 <= pvalue <= 1.0:
        raise RuntimeError(f"{method_id} returned an invalid p-value: {pvalue}")
    return pvalue
