"""Small fixtures for the independent sign-change and conditioning checks."""

import json
from hashlib import sha256
from importlib.metadata import version
from math import atanh, erfc, sqrt

import numpy as np
import pytest

from extension import check_kci_controls as check


def test_sign_change_and_shared_innovations():
    plan = dict(seed=2026122803, n=256, dz=100)
    for split in ("null", "local_3"):
        x, y, z = check.observations(plan, "cancellation", split, 0)
        x2, y2, z2 = check.observations(plan, "reinforcement", split, 0)
        np.testing.assert_array_equal(z, z2)
        np.testing.assert_array_equal(x, x2)
        np.testing.assert_allclose(y - y2, z[:, 1], atol=2e-15, rtol=0)
        assert check.matrix_digest((x, y, z)) != check.matrix_digest((x2, y2, z2))


def test_precision_matrix_detects_unadjusted_dependence():
    a, b, c = np.indices((2, 2, 2)).reshape(3, -1)
    # Independent a, b and c. Correlation is 1/2 marginally and zero given c.
    data = a + c, b + c, c[:, None]
    assert check.fisher(data, 0) == pytest.approx(erfc(atanh(.5) * sqrt(5 / 2)))
    assert check.fisher(data, 1) == pytest.approx(1.)


def test_old_records_check_both_data_and_sidecar_digests(tmp_path):
    def ordered(path):
        return sha256(sha256(path.read_bytes()).digest()).hexdigest()

    shard = tmp_path / "0000.csv"
    shard.write_text("data_sha256\n" + "a" * 64 + "\n")
    sidecar = shard.with_suffix(".json")
    sidecar.write_text(json.dumps(dict(sha256=check.digest(shard))))
    record = dict(shards=1, ordered_sha256=ordered(shard), metadata_sha256=ordered(sidecar))
    assert check.prior_hashes(tmp_path, record) == {"a" * 64}
    sidecar.write_text(sidecar.read_text() + "\n")
    with pytest.raises(ValueError, match="metadata_sha256"):
        check.prior_hashes(tmp_path, record)
    shard.write_text(shard.read_text() + "\n")
    with pytest.raises(ValueError, match="ordered_sha256"):
        check.prior_hashes(tmp_path, record)


def test_summary_counts_include_failures_and_threshold_ties():
    stats = check.counts([.05, .2, None], .05)
    assert (stats["scheduled"], stats["completed"], stats["rejections"]) == (3, 2, 1)
    assert stats["rate"] == .5
    assert stats["rate_lo"] < .5 < stats["rate_hi"]
    empty = check.counts([None], .05)
    assert empty["rate"] is empty["rate_lo"] is empty["rate_hi"] is None


def test_discordances_pair_by_replicate_and_retain_direction():
    left = {0: .05, 1: .01, 2: .9, 3: .01}
    right = {3: .9, 2: .05, 1: .8, 0: .02}
    assert check.contrast(left, right, .05) == dict(left_only=2, right_only=1, diff=.25)
    assert check.contrast(left, {**right, 2: None}, .05)["diff"] is None
    del right[2]
    with pytest.raises(ValueError, match="misaligned"):
        check.contrast(left, right, .05)


def test_mixed_native_kernels_match_manual_width_adapter():
    pytest.importorskip("causallearn")
    if version("causal-learn") != "0.1.4.8":
        pytest.skip("requires causal-learn 0.1.4.8")
    from extension.sensitivity import manual_kci

    data = check.observations(dict(seed=7, n=64, dz=4), "reinforcement", "null", 0)
    assert check.native_mixture(data) == pytest.approx(manual_kci(*data, "median_xy"), abs=1e-6)
