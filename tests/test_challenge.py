import numpy as np
import pytest
from scipy.special import ndtri

from ci_benchmark.runner import seed_for
from extension.challenge import PLAN, SPLITS, cases, draw, panel, penguins
from extension.challenge_summary import bootstrap, rates


def test_inclusive_reference_ties_and_paired_indices():
    ref = np.array([.01, .1, .1, .2, .3, .4, .5, .6, .7])
    p = np.array([.01, .1, .2, .7])
    ix = np.array([[0, 1, 2, 3], [1, 1, 0, 2]])
    rx = np.array([np.arange(9), np.full(9, 3)])
    native, rank = bootstrap(p, ref, ix, rx, .2)
    np.testing.assert_array_equal(native, [.75, 1.])
    np.testing.assert_array_equal(rank, [.25, .75])


def test_missing_evaluations_bound_rates_and_missing_reference_blocks_rank():
    row = rates(np.array([.01, np.nan, .8]), np.array([.1, .5, .6, .7]), .2)
    for key in ("native", "rank"):
        assert row[key + "_rate"] == .5
        assert row[key + "_worst_low"] == 1 / 3
        assert row[key + "_worst_high"] == 2 / 3
    partial = rates(np.array([.01, .8]), np.array([np.nan, .2, .3, .5]), .2)
    assert partial["native_rate"] == .5
    assert partial["rank_rate"] is partial["rank_worst_high"] is None


def test_nested_covariates_and_latent_formula():
    for effect, corr in zip(SPLITS, (0., 0., 1.5 / 8, 3 / 8, None), strict=True):
        x, y, z, _ = draw(("linear", 64, 2), effect, 1, seed=421)
        x2, y2, z2, _ = draw(("linear", 64, 11), effect, 1, seed=421)
        np.testing.assert_array_equal(z, z2[:, :2])
        np.testing.assert_array_equal([x, y], [x2, y2])
        key = seed_for("innovations", 421, "linear", 64, effect, 1)
        u, v = np.random.default_rng(key).normal(size=(2, 64))
        rho = .75 * (z[:, 0] > ndtri(.9)) if corr is None else corr
        np.testing.assert_allclose(x - z @ [.6, -.3], u)
        np.testing.assert_allclose(y - z @ [.3, .5], rho * u + np.sqrt(1-rho**2) * v)


def test_public_dgp_types_and_split_integrity():
    population = penguins()
    assert population.shape == (333, 4)
    assert len(cases()) == 136
    for family, _, d in PLAN["cases"]:
        assert len(PLAN["panels"][panel(family)]) >= 4
        x, y, z, types = draw((family, 32, d), "null", 0, population, seed=42)
        assert len(types) == d+2 and z.shape == (32, d)
        assert all(np.isfinite(c).all() for c in (x, y, z))
        for a, t in zip([x, y], types[:2], strict=True):
            if t == "nominal":
                assert set(a) <= {0, 1}
        assert not np.array_equal(z, draw((family, 32, d), "reference", 0, population, seed=42)[2])
    with pytest.raises(ValueError):
        draw(("linear", 32, 2), "other", 4)
