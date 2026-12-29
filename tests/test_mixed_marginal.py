"""Check the mixed marginal controls on small explicit examples."""

from itertools import permutations

import numpy as np
import pytest
from scipy.stats import spearmanr

from extension import challenge, mixed_marginal as mm


class AllOthers:
    """Use every permutation once except the observed ordering."""

    def permuted(self, matrix, axis):
        assert axis == 1
        return np.array(list(permutations(matrix[0]))[1:])


def test_spearman_two_sided_permutation_with_ties():
    x, y = [1., 1., 3., 4.], [4., 2., 3., 1.]
    stats = [abs(spearmanr(x, yy).statistic) for yy in permutations(y)]
    expected = sum(s >= stats[0] - 1e-12 for s in stats) / 24
    assert mm.control("spearman_permutation", x, y, AllOthers(), 23) == expected


def test_rank_sum_uses_group_labels_and_both_tails():
    x, y = [4., 1., 3., 2.], [1, 0, 1, 0]
    # Both extreme labelings among six equally likely pairs.
    assert mm.control("rank_sum_permutation", x, y, AllOthers(), 23) == 2 / 6
    assert mm.control("rank_sum_permutation", x, 1 - np.array(y), AllOthers(), 23) == 2 / 6


def test_fisher_exact_and_constant_endpoints():
    x = [1, 1, 1, 0, 0, 0]
    assert mm.control("fisher_exact", x, x, None, 0) == pytest.approx(2 / 20)
    assert mm.control("fisher_exact", x, [0]*6, None, 0) == 1.
    assert mm.control("rank_sum_permutation", x, [1]*6, AllOthers(), 719) == 1.
    with pytest.raises(ValueError, match="binary"):
        mm.control("fisher_exact", x, [2]*6, None, 0)


def test_monte_carlo_seed_resolution_and_finite_inputs():
    x = np.arange(30.)
    def trial():
        return mm.control("spearman_permutation", x, -x, np.random.default_rng(4), 19)
    assert trial() == trial() == .05
    with pytest.raises(ValueError):
        mm.control("rank_sum_permutation", [1, 2, np.nan], [1, 0, 0], AllOthers(), 5)


@pytest.mark.parametrize("case", [14, 15, 16])
def test_original_draw_and_digest_including_covariates(case):
    pool = challenge.penguins()
    x, y, z, _ = challenge.draw(challenge.PLAN["cases"][case], "null", 7, pool)
    xx, yy = mm.endpoints(case, 7, pool, challenge.data_digest(x, y, z))
    np.testing.assert_array_equal(xx, x)
    np.testing.assert_array_equal(yy, y)
    z[0, 1] += 1.
    with pytest.raises(ValueError, match="digest"):
        mm.endpoints(case, 7, pool, challenge.data_digest(x, y, z))
