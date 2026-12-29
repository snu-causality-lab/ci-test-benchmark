from itertools import product

import numpy as np
import pytest

from extension import residual_signal as study
from extension.residual_signal_summary import summarize


def test_exact_expectations_on_asymmetric_bivariate_law():
    # Exhaust the 81 equally likely iid samples from a three-point distribution.
    x, y = np.array([0., 1., 5.]), np.array([1., -2., 4.])
    i = list(product(range(3), repeat=4))
    u = (x-x.mean())*(y-y.mean())
    assert study.moments(x[i].ravel(), y[i].ravel(), 4) == pytest.approx((u.mean(), (u*u).mean()))


def test_gaussian_fork_and_direct_effect():
    assert study.gaussian([(2, 0, .8), (2, 1, .6)], 3, [(0, 1, 2)]) == pytest.approx([0.])
    arcs = [(2, 0, .8), (2, 1, .6), (0, 1, -.5)]
    assert study.gaussian(arcs, 3, [(0, 1, 2)]) == pytest.approx([-8/np.sqrt(1.5)])
    assert study.score(np.array([-.5, 1.75])) == pytest.approx(-8/np.sqrt(1.5))


def test_signed_thresholds_and_precision():
    rows = [dict(group="removed", prior_queries=i, signal_8=x, mcse_8=.02, gaussian_8=1, gaussian_exact=1)
            for i, x in enumerate((-3., -2., 1.99, .2, 4.))]
    r = summarize(rows, "removed", 8)
    assert (r["below_2"], r["from_2_to_3"], r["at_least_3"], r["near_2"], r["near_3"]) == (2, 1, 2, 2, 1)
