import numpy as np
import pytest

from extension.fixed_alpha import bands, report


def test_shared_draw_and_scale():
    # Repeating either graph gives errors of .25 and .50 respectively.
    x = np.array([[0., .5], [-.5, .5], [.2, .2]])
    draws = np.array([[0, 0], [1, 1]])
    point, lo, hi = bands(x, draws)
    np.testing.assert_allclose(point, [.25, 0., .2])
    np.testing.assert_allclose(lo, [0., -.5, .2])
    np.testing.assert_allclose(hi, [.5, .5, .2])


def test_report_reproduces_fixed_contrasts():
    rows = report()
    assert len(rows) == 18
    for w, losses, diff in ((.4, 116, -.029), (.8, 18, .009), (1.6, 9, .297)):
        r = next(r for r in rows if r["omega"] == w and r["alpha"] == .10)
        assert r["marginal_misses"] == losses
        assert r["difference"] == pytest.approx(diff, abs=.0005)
        assert r["wins"] + r["ties"] + r["losses"] == 48
