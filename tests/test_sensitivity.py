"""Regression tests for sensitivity settings, pairing, calibration and failures."""

from importlib.metadata import version

import numpy as np
import pytest

from ci_benchmark.methods import run
from ci_benchmark.runner import seed_for
from extension import sensitivity as s
from extension.summarize_sensitivity import contrast, critical, estimates, resampling


def test_frozen_schedule_and_prefix_draws():
    tasks = s.schedule()
    assert len(tasks) == 840
    assert len({(case["id"], split, alt, start, group)
                for case, split, alt, _, start, group in tasks}) == len(tasks)
    calls = sum(1 if group == "gp" else len(s.settings(case)) - 1
                for case, *_, group in tasks) * s.PLAN["block"]
    assert calls == 156000
    cases = {c["n"]: c for c in s.PLAN["cases"] if c["source"] == "copula7"}
    a, b = [s.dataset(cases[n], "alternative", "sign_switch", .56, 0) for n in (199, 200)]
    assert a[1] == b[1]
    for x, y in zip(a[0], b[0]):
        np.testing.assert_array_equal(x, y[:-1])
    ref = s.dataset(cases[200], "reference", "null", 0., 0)
    null = s.dataset(cases[200], "null", "null", 0., 0)
    assert ref[1] != null[1] and not np.array_equal(ref[0][0], null[0][0])
    np.testing.assert_array_equal(resampling(cases[199], "null", "null"),
                                  resampling(cases[200], "null", "null"))


@pytest.mark.parametrize("n", [144, 199, 200, 288])
def test_width_rules_reconstruct_native_kernels(n):
    pytest.importorskip("causallearn")
    if version("causal-learn") != "0.1.4.8":
        pytest.skip("requires causal-learn 0.1.4.8")
    from causallearn.utils.KCI.KCI import KCI_CInd

    rng = np.random.default_rng(n)
    x, y, z = rng.normal(size=n), rng.normal(size=n), rng.normal(size=(n, 7))
    data = x[:, None], y[:, None], z
    native = {}
    for rule in ("empirical", "median"):
        native[rule] = KCI_CInd(est_width=rule).kernel_matrix(*data)
        assert s.manual_kci(x, y, z, rule) == pytest.approx(
            s.evaluate("kci", rule, (x, y, z), (n,)), abs=1e-7)
    for rule, parts in [("median_xy", ("median", "empirical")),
                        ("median_z", ("empirical", "median"))]:
        a, b, c = s.widths(x, y, z, rule)
        actual = KCI_CInd(est_width="manual", kwidthx=a, kwidthy=b, kwidthz=c).kernel_matrix(*data)
        for i, gram in enumerate(actual):
            np.testing.assert_allclose(gram, native[parts[int(i >= 2)]][i], atol=1e-12)
    assert s.widths(x, y, z, "empirical") == s.widths(x, y, z, "fixed_12" if n < 200 else "fixed_07")


def test_gcm_ridge_against_direct_linear_solve():
    data, keys = s.dataset(s.PLAN["cases"][0], "null", "null", 0., 3)
    x, y, z = data
    z = (z - z.mean(axis=0)) / z.std(axis=0)
    d2 = ((z[:, None, :] - z[None, :, :]) ** 2).sum(axis=2)
    kernel = np.exp(-d2 / (2 * np.median(d2[d2 > 0])))
    h = np.eye(len(x)) - 1 / len(x)
    targets = h @ np.c_[x, y]
    from scipy.special import erfc
    for penalty in s.PLAN["grid"]["gcm_krr"]:
        k = h @ kernel @ h
        residual = targets - k @ np.linalg.solve(k + len(x)*penalty*np.eye(len(x)), targets)
        r = residual[:, 0] * residual[:, 1]
        expected = erfc(abs(r.mean()) * np.sqrt(len(r) / 2) / r.std())
        assert s.evaluate("gcm_krr", penalty, data, keys) == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("method,count,adapter", [
    ("rcot", 25, "rcot_causal_learn_rff25"), ("rcot", 100, "rcot_causal_learn"),
    ("rcit", 100, "rcit_causal_learn")])
def test_features_match_registered_adapter(method, count, adapter):
    pytest.importorskip("causallearn")
    pytest.importorskip("momentchi2")
    if version("causal-learn") != "0.1.4.8" or version("momentchi2") != "0.1.8":
        pytest.skip("requires the recorded port versions")
    data, keys = s.dataset(s.PLAN["cases"][0], "null", "null", 0., 4)
    expected = run(adapter, *data, np.random.default_rng(seed_for("test", method, *keys)))
    assert s.evaluate(method, count, data, keys) == expected


def test_rank_threshold_with_ties_and_repeated_indices():
    ref = np.repeat(np.arange(1, 41) / 40, 10)
    p = np.array([0., .025, .049, .05, .051, 1.])
    ref_draws = np.stack([np.arange(400), np.arange(400) // 2])
    idx = np.stack([np.arange(len(p)), np.arange(len(p))[::-1]])
    cutoff = critical(ref, ref_draws)
    _, reject, boot = estimates(p, idx, ref, cutoff)
    assert reject.tolist() == [True, True, True, False, False, False]
    for i in range(2):
        direct = [1 + np.count_nonzero(ref[ref_draws[i]] <= value) <= .05 * 401 for value in p[idx[i]]]
        assert boot[i] == np.mean(direct)


def test_failed_calls_contribute_to_bounds_and_disable_contrast():
    values = np.array([.001, np.nan, .4, .5])
    assignment = np.arange(4)[None, :]
    result = estimates(values, assignment)
    assert result[0]["completed"] == 3
    assert (result[0]["all_low"], result[0]["all_high"]) == (.25, .5)
    assert contrast(result, result) == {"status": "incomplete"}
    with pytest.raises(ValueError, match="incomplete calibration"):
        estimates(values, assignment, values, np.array([.05]))


def test_large_sample_panel_and_port_pairing():
    from extension import feature_sensitivity as large
    from extension.check_feature_port import FEATURES

    jobs = large.schedule()
    assert len(jobs) == 180
    assert {k for k in large.GRID if k[1] in FEATURES} == {
        ("rcit", 25), ("rcit", 100), ("rcot", 25), ("rcot", 100)}
    assert len(large.GRID) * len(jobs) * large.SPEC["block"] == 36000
    for case in large.SPEC["cases"]:
        null, _ = large.sample(case, "null", 0)
        alt, _ = large.sample(case, "alternative", 0)
        assert null[2].shape == alt[2].shape == (1000, case["dz"])
        assert not np.array_equal(null[2], alt[2])
        # The R script reads vectors in column-major order.
        payload = np.asarray(np.column_stack(null).T, dtype="<f8", order="C").tobytes()
        restored = np.frombuffer(payload, dtype="<f8").reshape((1000, -1), order="F")
        np.testing.assert_array_equal(restored, np.column_stack(null))
