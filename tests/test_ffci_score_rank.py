"""Verify rank direction and conservative ties for the score replay."""

import numpy as np

from extension.ffci_score_rank import compare_ranks


def test_score_rank_recovers_order_despite_native_pvalue_ties():
    reference = [(0, 1), (0, 2), (0, 3)]
    evaluation = [(0, 0), (0, 2), (0, 4)]
    ranks = compare_ranks(reference, evaluation)
    np.testing.assert_array_equal(ranks["native_pvalue_rank"], [1, 1, 1])
    np.testing.assert_array_equal(ranks["raw_statistic_rank"], [1, .75, .25])
