"""Check the common draws, direct effect and randomized method order."""
import numpy as np

from extension import direct_parent as study


def test_paired_innovations_and_direct_means():
    assert len(study.schedule()) == 100
    for split, beta in (("negative", -.55), ("positive", .55)):
        x, y, z = study.draw(split, 3)
        x0, y0, z0 = study.parent.draw(split, 3, 1.6, 3)
        assert np.array_equal(x, x0) and np.array_equal(z, z0)
        mu = .85*study.g(z[:, 0])
        v = (y0-mu-np.sign(beta)*.2*(x-mu))/np.sqrt(.96)
        expected = mu+beta*(np.sin(1.6*x)+.7*(np.cos(x)-np.exp(-.5)))+v
        np.testing.assert_allclose(y, expected, rtol=0, atol=2e-15)
        assert set(study.order(split, 3)) == set(study.parent.SETTINGS) | {("kci", "gp")}
        assert study.order(split, 3) != study.order(split, 4)
