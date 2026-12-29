"""Small graphs for checking collider, common-support and marginal controls."""

import numpy as np
import pytest

from extension import collider_baselines as cb


def test_a_shielded_triple_is_never_a_candidate():
    star = {(0, 1), (1, 2), (1, 3)}
    assert cb.triples(star) == {(0, 1, 2), (0, 1, 3), (2, 1, 3)}
    assert cb.triples(star | {(0, 2)}) == {(0, 1, 3), (2, 1, 3)}


def test_common_support_needs_each_local_skeleton_and_the_ground_truth():
    true = {1, 2, 3}
    methods = {"a": ({1, 2, 3, 4}, {1, 3, 4}), "b": ({1, 2, 4}, {2})}
    counts = cb.common_counts(true, {1, 3}, methods)
    assert counts["a"] == (1, 0, 1, 0)
    assert counts["b"] == (0, 1, 0, 1)
    assert counts["all"] == (1, 1, 0, 0)
    assert counts["none"] == (0, 0, 1, 1)


def test_average_per_graph_before_comparison_and_keep_joint_bootstrap_indices():
    # (true, declared, TP). The all-triples baseline is worse on the first
    # graph and better on the second. The two means differ from pooled F1.
    actual = [(1, 1, 1), (3, 0, 0)]
    baseline = [(1, 3, 1), (3, 3, 2)]
    ix = np.array([[0, 1], [0, 0], [1, 1]])
    row = cb.compare(actual, baseline, ix)
    assert row["mean_f1"] == .5 and row["pooled_f1"] == .4
    assert row["mean_diff"] == pytest.approx(.5 - (.5 + 2/3)/2)
    assert row["pooled_diff"] == pytest.approx(.4 - .6)
    assert row["mean_diff_lo"] < -.5 and row["mean_diff_hi"] > .4
    assert row["precision"] == 1. and row["recall"] == .25


def test_no_triples_on_one_graph_do_not_create_a_perfect_prediction():
    ix = np.array([[0, 1], [0, 0], [1, 1]])
    pooled = cb.confusion([(0, 0, 0, 0), (1, 1, 2, 0)], ix)
    assert pooled["accuracy"][0] == .75
    assert np.isnan(pooled["accuracy"][1])
    assert pooled["specificity"][0] == pytest.approx(2/3)
    assert pooled["recall"][0] == 1.


def test_order_zero_keeps_ties_at_alpha_and_counts_false_edges():
    trace = [(0, 1, [], .05), (0, 2, [], .01), (1, 2, [], .5), (0, 1, [2], .7)]
    assert cb.marginal_edges(trace, .05, 3) == {(0, 1), (0, 2)}
    with pytest.raises(ValueError):
        cb.marginal_edges(trace[1:], .05, 3)


def test_invert_positive_f1_only_when_unique_and_consistent():
    assert cb.recover_count(10, 6, 12/19) == 9
    with pytest.raises(ValueError):
        cb.recover_count(10, 6, .613)
    with pytest.raises(ValueError):
        cb.recover_count(10, 0, 0.)
