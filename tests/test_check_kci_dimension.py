"""Separate analytic and tamper checks for the KCI numerical replay."""

from math import erfc, exp, sqrt
import json

import numpy as np
import pytest

from extension import check_kci_dimension as check


def test_rank_one_gamma_and_conditioning_bandwidth():
    signs = np.tile([1., -1.], 4)
    data = signs, -signs, np.column_stack((signs, -signs))
    stat, product = check.reference_product(data, .1, 1 / sqrt(2), 2)
    # Every centered Gram is a multiple of the outer product of the signs.
    b = (1 - exp(-.5)) / 2
    bz = (1 - exp(-.125)) / 2
    n = len(signs)
    expected = b**2 * (.1 / (.1 + n * bz))**4
    np.testing.assert_allclose(product, expected, atol=1e-14, rtol=0)
    assert stat == pytest.approx(n**2 * expected, rel=1e-10)
    assert check.gamma_tail(stat, product) == pytest.approx(erfc(sqrt(n / 2)), abs=1e-12)


def test_weighted_null_uses_ascending_order_inclusive_ranks_and_add_one():
    # Sorted weights 1 and 3 give simulated values 1, 3, 5. The tie must count.
    squares = np.array([[1., 0.], [0., 1.], [2., 1.]])
    product = np.diag([3., 1.])
    assert check.spectral_tail(3., product, squares) == .75
    assert check.spectral_tail(6., product, squares) == .25
    with pytest.raises(ValueError, match="decision changed"):
        check.compare(.05, .05000001, .05, 1e-6, "probe")


def test_duplicate_dense_probe_fails(tmp_path):
    plan = dict(cases=[0], grid={"test": dict(mode="gamma")})
    (tmp_path / "one.csv").write_text("method,case,split,rep,data_sha256,p,status\n" +
                                      "test,0,null,0,id,0.3,ok\n" * 2)
    with pytest.raises(ValueError, match="unexpected probe"):
        check.read_probes(tmp_path, plan)


def test_v2_baseline_checks_data_p_values_and_archive_hash(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    dest = tmp_path / "results/challenge-v2"
    dest.mkdir(parents=True)
    plan = dict(cases=[["linear", 8, 2]], effects=["local_3"], block=1, reference=1, evaluation=1, alpha=.05)
    baseline = {(0, split, 0): (split, .2) for split in ("reference", "null", "local_3")}
    path = tmp_path / "0000.csv"
    path.write_text("case,method,split,rep,data_sha256,p,status\n" + "".join(
        f"0,kci_rbf_median,{split},0,{split},0.2,ok\n" for _, split, _ in baseline))
    (dest / "summary.json").write_text(json.dumps({"shards": {path.name: check.digest(path)}}))
    assert check.compare_baseline(baseline, tmp_path, plan, [0])["draws"] == 3
    for changed, error in [(("other", .2), "data changed"), (("null", .3), "p-value changed")]:
        with pytest.raises(ValueError, match=error):
            check.compare_baseline({**baseline, (0, "null", 0): changed}, tmp_path, plan, [0])
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="v2 input changed"):
        check.compare_baseline(baseline, tmp_path, plan, [0])
