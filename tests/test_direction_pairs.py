import numpy as np
import pytest

from extension import direction_pairs as pairs


def test_direction_pairs_use_shared_indices_and_count_ties_conservatively():
    # At m=19, the inclusive rank rejects only below the smallest reference.
    ref = np.array([.05] + [.8] * 18)
    p = np.array([.05, .01, .6, .3])
    q = np.array([.7, .6, .04, .9])
    rx = np.stack([np.arange(19), np.zeros(19, dtype=int), np.ones(19, dtype=int)])
    ix = np.array([[0, 1, 2, 3], [0, 0, 1, 1], [2, 2, 2, 3]])
    left = pairs.evaluate(ref, p, ix, rx)
    right = pairs.evaluate(ref, q, ix, rx)
    native = pairs.compare(left, right, "native")
    rank = pairs.compare(left, right, "rank")
    assert (native["native_left_only"], native["native_right_only"]) == (2, 1)
    assert (rank["rank_left_only"], rank["rank_right_only"]) == (1, 1)
    assert native["native_diff"] == .25 and rank["rank_diff"] == 0
    # Bootstrap draws have native differences 1 and −.75, rank differences .5 and .25.
    np.testing.assert_allclose([native["native_diff_lo"], native["native_diff_hi"]], [-.70625, .95625])
    np.testing.assert_allclose([rank["rank_diff_lo"], rank["rank_diff_hi"]], [.25625, .49375])
    assert pairs.compare(left, left, "rank")["rank_diff_hi"] == 0


def test_direction_pairs_reject_incomplete_archive():
    indices = np.tile(np.arange(19), (3, 1))
    p = np.full(19, .3)
    bad = p.copy()
    bad[0] = np.nan
    for ref, values in ((p, bad), (bad, p)):
        with pytest.raises(ValueError, match="incomplete"):
            pairs.evaluate(ref, values, indices, indices)


def test_direction_pairs_verify_power_and_null_rates_against_published_rows():
    previous = dict(native_rate="0.5", rank_rate="0.25", completed="4", valid_reference="19",
                    native_rejected="2", rank_rejected="1", scheduled="4")
    ref = np.full(19, .05)
    x = np.array([.03, .05, .5, .8])
    pairs.verify_rates(previous, ref, x)
    for key in ("rank_rate", "native_rejected", "completed", "valid_reference"):
        with pytest.raises(ValueError, match="different"):
            pairs.verify_rates(dict(previous, **{key: "0"}), ref, x)


def test_direction_pairs_refuse_existing_output(tmp_path):
    with pytest.raises(ValueError, match="fresh"):
        pairs.run(tmp_path / "unused", tmp_path)
