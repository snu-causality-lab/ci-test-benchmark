"""Validate rank calibration, trial pairing and replay for the two linear signs."""

import numpy as np
import pytest

from extension import kci_rank_transfer as study


def test_refitted_order_statistic_matches_explicit_inclusive_ranks():
    ref = np.r_[.01, .02, .02, np.full(36, .45)]
    p = np.array([0., .01, .02, .021, .45])
    reference_ix = np.array([np.arange(39), np.zeros(39, int), np.full(39, 9)])
    evaluation_ix = np.array([[0, 1, 2, 3, 4], [0, 0, 1, 1, 2], [0, 2, 3, 4, 4]])
    bounds = study.thresholds(ref, reference_ix)
    np.testing.assert_array_equal(bounds, [.02, .01, .45])
    obs, counts = study.decisions(p, p[evaluation_ix], ref, bounds)
    expected = []
    for rx, ix in zip(reference_ix, evaluation_ix, strict=True):
        expected.append([(1 + sum(r <= v for r in ref[rx])) / 40 <= .05 for v in p[ix]])
    np.testing.assert_array_equal(obs, expected[0])
    np.testing.assert_array_equal(counts, np.sum(expected, axis=1))


def test_matching_and_transfer_use_identical_held_out_draws_and_keep_ties():
    methods = ("example", study.CONTROL)
    data = {}
    for m in methods:
        for i, cutoff in enumerate((.05, .15)):
            data[i, "null", m] = np.r_[np.full(1000, cutoff), np.full(1000, .05)]
            data[i, "local_3", m] = np.tile([.025, .075], 1000)
    rates, pairs = study.analyze(data, methods=methods, draws=12)
    results = {(r["design"], r["split"], r["rule"]): r for r in rates if r["method"] == "example"}
    assert results["cancellation", "null", "native"]["rejections"] == 1000
    assert results["cancellation", "null", "matched"]["rejections"] == 0
    assert results["cancellation", "null", "matched"]["evaluation_at_cutoff"] == 1000
    assert results["cancellation", "null", "transferred"]["rejections"] == 1000
    assert results["reinforcement", "null", "transferred"]["rejections"] == 0
    assert results["reinforcement", "null", "transferred"]["reference_design"] == "cancellation"
    assert results["reinforcement", "local_3", "transferred"]["rejections"] == 1000
    assert results["reinforcement", "local_3", "matched"]["rejections"] == 2000
    assert all(r["diff"] == r["lo"] == r["hi"] == 0 for r in pairs if r["left_method"] != r["right_method"])
    diff = next(r for r in pairs if r["design"] == "reinforcement" and r["split"] == "local_3"
                and r["left_rule"] == "transferred" and r["right_rule"] == "matched")
    assert (diff["n"], diff["left_only"], diff["right_only"], diff["diff"]) == (2000, 0, 1000, -.5)


def test_paired_indices_preserve_bootstrap_origin_and_distinguish_streams():
    a = study.indices(20, "reference", 5)
    np.testing.assert_array_equal(a[0], np.arange(20))
    np.testing.assert_array_equal(a, study.indices(20, "reference", 5))
    assert not np.array_equal(a, study.indices(20, "null", 5))
    with pytest.raises(ValueError, match="too small"):
        study.thresholds(np.ones(18), study.indices(18, "reference", 5))


def test_changed_asset_is_rejected_before_reading_any_archive(tmp_path):
    (tmp_path / study.ARCHIVES[study.ORIGINAL]).write_bytes(b"untrusted")
    with pytest.raises(ValueError, match="wrong release asset"):
        study.run(tmp_path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_changed_counts_or_missing_native_streams_fail(tmp_path):
    path = tmp_path / "rates.csv"
    path.write_text("design,split,method,scheduled,completed,rejections\ncancellation,null,m,2,2,1\n")
    records = {(0, "null", "m"): np.array([.05, .8])}
    study.check_native(records, path, study.digest(path))
    with pytest.raises(ValueError, match="native counts"):
        study.check_native({(0, "null", "m"): np.array([.051, .8])}, path, study.digest(path))
    records[1, "null", "m"] = np.array([.05, .8])
    with pytest.raises(ValueError, match="missing native"):
        study.check_native(records, path, study.digest(path))
