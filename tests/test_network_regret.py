"""Small examples for paired fixed-query sensitivity on fitted networks."""

import numpy as np
import pytest

from extension import network_regret as nr


def test_null_cutoff_and_failed_calls():
    q = np.array([[.05, .051, np.nan], [.05, .05, .01]])
    np.testing.assert_array_equal(nr.correct(q, .05, True), [[0, 1, 0], [0, 0, 0]])
    np.testing.assert_array_equal(nr.correct(q, .05, False), [[1, 0, 0], [1, 1, 1]])
    with pytest.raises(ValueError):
        nr.correct(np.array([[1.1]]), .05, True)


def test_network_query_weights_are_shared_and_keep_class_counts():
    a = nr.query_weights(1, 0, 8, 20)
    assert a.shape == (21, 8)
    assert (a[0] == 1 / 8).all()
    np.testing.assert_allclose(a.sum(axis=1), 1)
    np.testing.assert_array_equal(a, nr.query_weights(1, 0, 8, 20))
    assert not np.array_equal(a, nr.query_weights(1, 1, 8, 20))
    assert not np.array_equal(a, nr.query_weights(0, 0, 8, 20))


def test_resampling_queries_and_draws_crosses_the_two_sets_of_weights():
    data = np.array([[1, 0], [0, 1], [1, 0]])
    draws = np.array([[1/3, 1/3, 1/3], [0, 1., 0]])
    queries = np.array([[.5, .5], [1., 0]])
    np.testing.assert_allclose(nr.accuracy(data, draws, queries, "queries"), [.5, 2/3])
    np.testing.assert_allclose(nr.accuracy(data, draws, queries, "draws"), [.5, .5])
    np.testing.assert_allclose(nr.accuracy(data, draws, queries, "joint"), [.5, 0.])


def test_hindsight_uses_the_best_mean_and_selection_sees_training_only():
    panel = ["a", "b"]
    local = np.array([[.8, .8], [.7, .6]])
    peer = np.array([[.9, .4], [.3, .4]])
    utility = np.array([[.3, .9], [.7, .1]])
    rows = nr.choose(panel, "a", utility, local, peer, peer)
    np.testing.assert_allclose(rows["local_fixed"][1], [.6, .7])
    np.testing.assert_allclose(rows["typed_default"][1], [.3, .7])
    np.testing.assert_allclose(rows["fixed"][1], [.3, .1])
    assert rows["local_fixed"][0] == "a|b"
    np.testing.assert_allclose(rows["best"][1], [.9, .7])


def test_substitution_changes_one_of_nine_targets_only():
    result = nr.substitute(-.0033, .02, {"difference": .081, "p025": 0., "p975": .09}, 9)
    assert result["new_minus_default"] == pytest.approx(.0057)
    assert result["new_regret"] == pytest.approx(.011)
    assert result["new_minus_default_p025"] == pytest.approx(-.0033)
    assert result["new_minus_default_p975"] == pytest.approx(.0067)
