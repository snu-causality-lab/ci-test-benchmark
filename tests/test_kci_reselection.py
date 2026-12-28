"""Check the paired bootstrap against the released scalar selection rule."""

import numpy as np
import pytest

from extension import kci_inference as original, kci_reselection as replay


@pytest.fixture
def example():
    # A deliberately tiny, complete grid with ties, switching and fallback.
    counts = dict.fromkeys(original.DEVELOPMENT + replay.EVALUATION, 4)
    plan = dict(methods=["base", "other", "unused"], band=[.25, .5], alpha=.05, counts=counts)
    streams = {(m, s): np.ones(n) for m in plan["methods"] for s, n in counts.items()}
    streams["base", "dev_null"][0] = .05
    streams["other", "dev_null"][1:3] = .01
    streams["base", "dev_local_3"][0] = .05
    streams["other", "dev_localized"][1] = .05
    streams["other", "null"][:2] = .05
    streams["other", "local_3"][:] = .01
    streams["other", "localized"][:2] = .01
    return plan, streams


def test_reselect_includes_boundaries_ties_and_fallback(example):
    plan, streams = example
    # Original and first replicate are tied. Then only other qualifies. Last has no candidates.
    indices = dict.fromkeys(plan["counts"], np.array([[0, 1, 2, 3], [0, 1, 2, 3],
                                                       [1, 3, 3, 3], [3, 3, 3, 3]]))
    indices["null"] = np.array([[0, 1, 2, 3], [0, 0, 0, 0], [0, 0, 0, 0], [3, 3, 3, 3]])
    counts = replay.rejections(plan, streams, indices)
    choices, eligible, fallback = replay.choose(plan, counts)
    assert list(choices) == [0, 0, 1, 0]
    assert list(fallback) == [False, False, False, True]
    assert list(eligible[0]) == [True, True, False]
    rates, frequency, flags = replay.summarize_case(plan, 0, counts)
    assert [row["selected"] for row in frequency] == [2, 1, 0]
    assert [row["fallback"] for row in frequency] == [1, 0, 0]
    assert rates[0]["fixed_rate"] == rates[0]["evaluation_mean"] == 0
    assert rates[0]["selection_mean"] == pytest.approx(.5 / 3)
    assert rates[0]["joint_mean"] == pytest.approx(1 / 3)
    assert rates[0]["joint_with_candidate"] == pytest.approx(.5)
    assert rates[0]["joint_on_fallback"] == 0.
    assert rates[0]["joint_band"] == 0
    assert rates[0]["selection_band"] == pytest.approx(1 / 3)
    assert rates[0]["fallback_rate"] == pytest.approx(1 / 3)
    assert list(flags["selection"]) == [False, True, False]
    mix = next(row for row in rates if row["split"] == "dev_mix")
    assert mix["selection_mean"] == pytest.approx(.75 / 3)
    assert mix["joint_band"] is None


def test_empty_candidate_or_fallback_subsets(example):
    plan, streams = example
    for sample, absent in (([0, 1, 2, 3], "joint_on_fallback"), ([3] * 4, "joint_with_candidate")):
        ix = dict.fromkeys(plan["counts"], np.array([[0, 1, 2, 3], sample]))
        rows, _, _ = replay.summarize_case(plan, 0, replay.rejections(plan, streams, ix))
        assert all(row[absent] is None for row in rows)


def test_shared_draws_and_literal_replay(example):
    plan, streams = example
    spec = {"bootstrap": 25, "seed": 91}
    ix = replay.resamples(spec, plan, 0)
    for split, indices in ix.items():
        np.testing.assert_array_equal(indices, replay.resamples(spec, plan, 3)[split])
        assert not np.array_equal(indices, replay.resamples(spec, plan, 4)[split])
    assert not np.array_equal(ix["dev_null"], ix["null"])
    assert not np.array_equal(ix["dev_local_3"], ix["dev_localized"])
    counts = replay.rejections(plan, streams, ix)
    choices, eligible, fallback = replay.choose(plan, counts)
    literal = []
    for b, winner in enumerate(choices):
        sample = {(m, s): p[ix[s][b]] for (m, s), p in streams.items()}
        rows = original.select(plan, 0, sample)
        assert list(eligible[b]) == [r["eligible"] for r in rows]
        assert rows[winner]["chosen"] and rows[winner]["fallback"] == fallback[b]
        literal.append(np.mean(sample[rows[winner]["method"], "null"] <= plan["alpha"]))
    rates, frequency, flags = replay.summarize_case(plan, 0, counts)
    assert sum(row["selected"] for row in frequency) == spec["bootstrap"]
    assert rates[0]["joint_mean"] == pytest.approx(np.mean(literal[1:]))
    assert rates[0]["joint_p975"] == pytest.approx(np.quantile(literal[1:], .975))
    histogram = replay.band_counts([flags, flags])
    assert histogram[1]["joint"] == 0  # The identical cases stay paired.
    assert sum(row["joint"] for row in histogram) == spec["bootstrap"]
    streams["other", "null"][:] = .99
    changed = replay.rejections(plan, streams, ix)
    np.testing.assert_array_equal(choices, replay.choose(plan, changed)[0])


@pytest.mark.parametrize("bad", [np.nan, 1.01, -1.0])
def test_incomplete_or_changed_grid_rejected(example, bad):
    plan, streams = example
    streams["unused", "dev_null"][0] = bad
    with pytest.raises(ValueError, match="complete"):
        replay.rejections(plan, streams, replay.resamples(dict(bootstrap=5, seed=123), plan, 0))
