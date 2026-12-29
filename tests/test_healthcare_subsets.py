"""Small selection and sampling examples independent of the HEALTHCARE trials."""

from collections import Counter

import numpy as np
import pytest

from extension import healthcare_subsets as hs


def population():
    labels = [(1, 1)] * 6 + [(1, 2)] * 6 + [(0, 0)] * 10 + [(0, 1)] * 6 + [(0, 2)] * 6
    return [dict(query=i, is_null=label, order=order, retained=int(i != len(labels) - 1))
            for i, (label, order) in enumerate(labels)]


def test_sample_counts_uniqueness_witnesses_and_determinism():
    bank = population()
    for mode in ("by_order", "by_class"):
        draw = hs.sample(bank, mode, 9)
        assert draw.shape == (9, 16)
        np.testing.assert_array_equal(draw, hs.sample(bank, mode, 9))
        for row in draw:
            assert len(set(row)) == 16 and all(bank[k]["retained"] for k in row)
            counts = Counter((bank[k]["is_null"], bank[k]["order"]) for k in row)
            assert counts[1, 1] + counts[1, 2] == 8
            if mode == "by_order":
                assert counts == {(1, 1): 4, (1, 2): 4, (0, 1): 4, (0, 2): 4}
    assert any(bank[k]["order"] == 0 for k in draw.ravel())
    with pytest.raises(ValueError):
        hs.sample(bank[:25], "by_order", 1)


def test_subset_selection_uses_only_training_draws_and_keeps_ties():
    # The first method wins on the even half of the first bank. The second
    # wins the reverse split. The other bank contains a tie on both halves.
    correct = np.zeros((2, 4, 4))
    correct[0, ::2, :2] = 1
    correct[1, 1::2, :2] = 1
    targets = np.array([[.9, .1, .9, .1], [.2, .8, .2, .8]])
    banks = np.array([[0, 1], [2, 3]])
    for train, expected in ((0, [.1, .45]), (1, [.2, .55])):
        weights, scores = hs.choose(correct, targets, train, banks)
        np.testing.assert_allclose(scores, expected)
        np.testing.assert_array_equal(weights[1], [.5, .5])


def test_average_over_sizes_before_taking_percentiles():
    effects = np.array([[1., 0., .5], [0., 1., .5]])
    row = hs.describe(effects, [.5, .5])
    assert row["difference"] == row["p025"] == row["p975"] == 0.
    assert row["tied"] == row["banks"] == 3
    assert row["higher"] == row["lower"] == 0
