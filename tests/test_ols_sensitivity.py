"""Checks for the retrospective OLS scaling comparison."""

from math import erfc, sqrt

import numpy as np
import pytest

from extension import ols_sensitivity as analysis


def test_rescale_two_sided_z_and_tail_limits():
    p = erfc(2 / sqrt(2))
    assert p < .05 < analysis.rescale(p, 256, 101)
    assert analysis.rescale(p, 256, 101) == pytest.approx(erfc(sqrt(2 * 155 / 256)))
    assert analysis.rescale(0., 256, 101) == 0.
    assert analysis.rescale(1., 256, 101) == 1.
    for bad in ((-.1, 256, 101), (float("nan"), 256, 101), (.5, 256, 256)):
        with pytest.raises(ValueError):
            analysis.rescale(*bad)


def test_direct_residual_check_rejects_wrong_p_or_rank():
    data = analysis.observations(dict(n=12, dz=2, seed=1234), "cancellation", "null", 0)
    x, y, z = data
    basis, _ = np.linalg.qr(np.column_stack((np.ones(12), z)))
    targets = np.column_stack((x, y))
    products = (targets - basis @ (basis.T @ targets)).prod(axis=1)
    p = erfc(sqrt(6) * abs(products.mean()) / products.std())
    assert analysis.checked_scale(data, p, 3) == pytest.approx(analysis.rescale(p, 12, 3))
    with pytest.raises(ValueError, match="disagree"):
        analysis.checked_scale(data, 1 - p if abs(p - .5) > .1 else 0., 3)
    with pytest.raises(ValueError, match="rank"):
        analysis.checked_scale(data, p, 2)
    with pytest.raises(ValueError, match="rank"):
        analysis.checked_scale((x, y, z[:, [0, 0]]), p, 3)


def test_signed_contrast_keeps_the_original_pairs():
    p = np.array([[.01, .01, .02], [.02, .01, .18], [.1, .01, .25], [.5, .9, .8]])
    ix = np.array([[0, 1, 2, 3], [3, 2, 1, 0]])
    row = analysis.summarize(p, ix)
    assert (row["krr"], row["rescaled_ols"], row["original_ols"]) == (3, 1, 2)
    assert row["diff"] == row["diff_lo"] == row["diff_hi"] == .5
    assert (row["left_only"], row["right_only"]) == (2, 0)
