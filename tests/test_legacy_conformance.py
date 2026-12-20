"""Numerical references and direct backend comparisons for legacy CI tests."""

from importlib.metadata import version
from math import atanh, erfc, exp, log, sqrt

import numpy as np
import pytest
from scipy.stats import gamma

from ci_benchmark.methods import run
from ci_benchmark.typed import g2_diagnostics


def test_fisher_z_and_gcm_against_orthogonal_design():
    z = np.repeat([1.0, -1.0], 4)
    u = np.tile(np.repeat([1.0, -1.0], 2), 2)
    v = np.tile([1.0, -1.0], 4)
    x, y = z + u, 2 * z + 3 * u + 4 * v
    rng = np.random.default_rng(0)
    assert run("fisher_z", x, y, z[:, None], rng) == pytest.approx(
        erfc(2 * atanh(0.6) / sqrt(2)),
        abs=1e-14,
    )
    assert run("gcm_linear", x, y, z[:, None], rng) == pytest.approx(
        erfc(3 * sqrt(8) / (4 * sqrt(2))),
        abs=1e-14,
    )
    # The centered Gram has one nonzero eigenvalue, along z.
    for method, ridge in (("gcm_krr", 0.001), ("gcm_krr_low_ridge", 0.0001)):
        retained = 2 * ridge / (1 - exp(-0.5) + 2 * ridge)
        statistic = sqrt(8) * (3 + 2 * retained**2) / sqrt(16 + 41 * retained**2)
        assert run(method, x, y, z[:, None], rng) == pytest.approx(
            erfc(statistic / sqrt(2)),
            abs=1e-14,
        )


def test_stratified_g2_against_fixed_margin_tables():
    x = np.tile([0, 0, 1, 1], 2) + 2**53
    y = x.copy()
    z = (np.repeat([0, 1], 4) + 2**53)[:, None]
    result = g2_diagnostics(x, y, z)
    assert result.statistic == pytest.approx(16 * log(2))
    assert result.degrees_of_freedom == 2
    rng = np.random.default_rng(83)
    assert run("g2_stratified_asymptotic", x, y, z, rng) == pytest.approx(1 / 256)
    # Only a perfectly associated table in both strata reaches the observed statistic.
    draws = np.random.default_rng(83)
    labels = [0, 0, 1, 1]
    count = 0
    for _ in range(199):
        first, second = (draws.permutation(labels) for _ in range(2))
        count += first[0] == first[1] and second[0] == second[1]
    assert run("g2_stratified_perm", x, y, z, rng) == (1 + count) / 200


@pytest.fixture
def continuous():
    rng = np.random.default_rng(181)
    z = rng.normal(size=(40, 2))
    x = 0.8 * z[:, 0] + rng.normal(size=40)
    y = 0.3 * z[:, 1] + 0.2 * x + rng.normal(size=40)
    return x, y, z


@pytest.mark.parametrize("conditional", [True, False])
def test_dense_kci_against_gamma_moments(continuous, conditional):
    x, y, conditions = continuous
    z = conditions if conditional else conditions[:, :0]
    n = len(x)
    center = np.eye(n) - np.ones((n, n)) / n

    def rbf(values):
        values = (values - values.mean(axis=0)) / values.std(axis=0)
        squared = np.sum((values[:, None, :] - values[None, :, :]) ** 2, axis=-1)
        return center @ np.exp(-squared / (2 * np.median(squared[squared > 0]))) @ center

    joint, response = rbf(np.column_stack((x, z))), rbf(y[:, None])
    if conditional:
        projector = np.linalg.solve(rbf(z) + 0.001 * np.eye(n), 0.001 * np.eye(n))
        product = (projector @ joint @ projector) * (projector @ response @ projector)
        mean, variance = np.trace(product), 2 * np.linalg.norm(product) ** 2
    else:
        product = joint * response
        mean = np.trace(joint) * np.trace(response) / n
        variance = 2 * (np.linalg.norm(joint) * np.linalg.norm(response) / n) ** 2
    expected = gamma.sf(product.sum(), mean**2 / variance, scale=variance / mean)
    actual = run("kci_rbf_median", x, y, z, np.random.default_rng(8))
    assert actual == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("method", ["crt_oracle", "crt_gaussian"])
def test_holdout_crt_against_independent_scalar_ranks(continuous, method):
    x, y, z = continuous
    rng = np.random.default_rng(85)
    train, test = np.split(rng.permutation(len(x)), [len(x) // 2])
    design = np.column_stack((np.ones(len(x)), z))
    fitted = design @ np.linalg.lstsq(design[train], np.column_stack((x, y))[train], rcond=None)[0]
    weights = [
        np.ones(len(test)),
        *np.tanh((z[test] - z[train].mean(axis=0)) / z[train].std(axis=0)).T,
    ]

    def features(values):
        raw = (values - values.mean()) / values.std()
        square = raw**2 - np.mean(raw**2)
        return [t / sqrt(np.dot(t, t)) for t in (raw, square)]

    y_features = features(y[test] - fitted[test, 1])

    def score(values):
        return max(
            abs(np.dot(a * w, b))
            for a in features(values - fitted[test, 0])
            for w in weights
            for b in y_features
        )

    def sampler(generator, query_z):
        np.testing.assert_array_equal(query_z, z[test])
        return 0.8 * query_z[:, 0] + generator.standard_normal(len(query_z))

    observed = score(x[test])
    if method == "crt_oracle":
        truth = {"sample_x_given_z": sampler}
        scores = [score(sampler(rng, z[test])) for _ in range(199)]
    else:
        truth = None
        sigma = np.linalg.norm(x[train] - fitted[train, 0]) / sqrt(len(train) - design.shape[1])
        scores = [
            score(fitted[test, 0] + sigma * rng.standard_normal(len(test))) for _ in range(199)
        ]
    result = run(method, x, y, z, np.random.default_rng(85), truth=truth)
    assert result == (1 + sum(value >= observed for value in scores)) / 200


@pytest.mark.parametrize(
    "method,pin,width,use_gp",
    [
        ("kci_causal_learn", "0.1.4.8", "empirical", False),
        ("kci_causal_learn_0138", "0.1.3.8", "empirical", False),
        ("kci_causal_learn_median", "0.1.4.8", "median", False),
        ("kci_causal_learn_gp", "0.1.4.8", "empirical", True),
    ],
)
@pytest.mark.parametrize("conditional", [True, False])
def test_pinned_kci_matches_direct_backend(continuous, method, pin, width, use_gp, conditional):
    pytest.importorskip("causallearn")
    if version("causal-learn") != pin:
        pytest.skip(f"requires causal-learn=={pin}")
    from causallearn.utils.KCI.KCI import KCI_CInd, KCI_UInd

    x, y, z = continuous
    x, y, z = x[:20], y[:20], z[:20]
    if conditional:
        expected = KCI_CInd(est_width=width, use_gp=use_gp, approx=True).compute_pvalue(
            x[:, None],
            y[:, None],
            z,
        )[0]
    else:
        z = z[:, :0]
        expected = KCI_UInd(est_width=width, approx=True).compute_pvalue(x[:, None], y[:, None])[0]
    assert run(method, x, y, z, np.random.default_rng(8)) == pytest.approx(expected, abs=1e-14)


@pytest.mark.parametrize(
    "method,rcit,features",
    [
        ("rcit_causal_learn", True, 100),
        ("rcot_causal_learn", False, 100),
        ("rcot_causal_learn_rff25", False, 25),
    ],
)
@pytest.mark.parametrize("conditional", [True, False])
def test_pinned_random_feature_ports_match_direct_backend(
    continuous, method, rcit, features, conditional
):
    pytest.importorskip("causallearn")
    pytest.importorskip("momentchi2")
    if version("causal-learn") != "0.1.4.8" or version("momentchi2") != "0.1.8":
        pytest.skip("requires causal-learn==0.1.4.8 and momentchi2==0.1.8")
    from causallearn.utils.RCIT.RCIT import RCIT, RIT

    x, y, z = continuous
    if not conditional:
        z = z[:, :0]
    before = np.random.get_state()
    actual = run(method, x, y, z, np.random.default_rng(133))
    after = np.random.get_state()
    assert before[0] == after[0] and before[2:] == after[2:]
    np.testing.assert_array_equal(before[1], after[1])
    try:
        np.random.seed(int(np.random.default_rng(133).integers(0, 2**32, dtype=np.uint32)))
        if conditional:
            expected = RCIT(approx="lpd4", num_f=features, num_f2=5, rcit=rcit).compute_pvalue(
                x[:, None],
                y[:, None],
                z,
            )[0]
        else:
            expected = RIT(approx="lpd4").compute_pvalue(x[:, None], y[:, None])[0]
    finally:
        np.random.set_state(before)
    assert actual == pytest.approx(expected, abs=1e-14)


@pytest.mark.parametrize("conditional", [True, False])
def test_pinned_cmiknn_matches_direct_backend(continuous, conditional):
    pytest.importorskip("tigramite")
    if version("tigramite") != "5.2.10.1" or version("numba") != "0.63.1":
        pytest.skip("requires the pinned Tigramite runtime")
    from tigramite.independence_tests.cmiknn import CMIknn

    x, y, z = continuous
    if not conditional:
        z = z[:, :0]
    seed = int(np.random.default_rng(30).integers(0, 2**32, dtype=np.uint64))
    test = CMIknn(
        knn=0.2,
        shuffle_neighbors=5,
        significance="shuffle_test",
        transform="ranks",
        workers=1,
        null_fit=None,
        permute="X",
        sig_samples=199,
        sig_blocklength=1,
        seed=seed,
    )
    _, expected = test.run_test_raw(x[:, None], y[:, None], z=z if conditional else None)
    assert run("cmiknn_tigramite", x, y, z, np.random.default_rng(30)) == expected


@pytest.mark.parametrize("conditional", [True, False])
def test_pinned_cmiknn_mixed_matches_explicit_types(continuous, conditional):
    pytest.importorskip("tigramite")
    if version("tigramite") != "5.2.10.1" or version("scikit-learn") != "1.8.0":
        pytest.skip("requires the pinned mixed Tigramite runtime")
    from tigramite.independence_tests.cmiknn_mixed import CMIknnMixed

    x, _, z = continuous
    y = np.resize([21, 13, 10, 13], len(x))
    z = np.column_stack((z[:, 0], z[:, 1] > 0)) if conditional else z[:, :0]
    types = (
        ("continuous", "ordinal", "continuous", "nominal")
        if conditional
        else ("continuous", "ordinal")
    )
    expected_y = np.resize([2, 1, 0, 1], len(x))
    array = np.vstack((x, expected_y, z.T))
    xyz = np.array([0, 1] + [2] * z.shape[1])
    mask = np.broadcast_to(
        np.array([int(c != "continuous") for c in types])[:, None], array.shape
    ).copy()
    seed = int(np.random.default_rng(90).integers(0, 2**32, dtype=np.uint64))
    test = CMIknnMixed(
        knn=0.2,
        knn_type="global",
        estimator="MSinf",
        shuffle_neighbors=5,
        significance="shuffle_test",
        transform="ranks",
        max_with_0=False,
        workers=1,
        sig_samples=199,
        sig_blocklength=1,
        seed=seed,
    )
    statistic = test.get_dependence_measure(array, xyz, data_type=mask)
    expected = test.get_shuffle_significance(array, xyz, statistic, data_type=mask)
    assert run("cmiknn_mixed", x, y, z, np.random.default_rng(90), column_types=types) == expected
