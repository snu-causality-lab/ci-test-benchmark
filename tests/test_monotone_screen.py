"""Shared HSIC baseline, true-edge losses and paired graph means."""
import numpy as np
import pytest

from extension import monotone_screen as study


def test_threshold_and_partition_of_edge_deletions():
    truth = {(0, 1), (1, 2)}
    hsic = study.screen({(0, 1): .05, (0, 2): .01, (1, 2): .051}, 3)
    assert hsic == {(0, 1), (0, 2)}
    row = study.counts(truth, hsic, {(0, 1)})
    assert row["adj_f1"] == 2/3 and row["recall"] == .5
    assert row["lost_true"] == 0 and row["removed_false"] == 1
    with pytest.raises(ValueError, match="added"):
        study.counts(truth, hsic, truth)
    with pytest.raises(ValueError, match="screen"):
        study.screen({(0, 1): .05}, 3)


def test_training_requires_one_conditional_call_for_every_direct_edge():
    truth = {(0, 1), (1, 2)}
    call = dict(a=0, b=1, z=[2], null=False, p=.05, status="ok")
    calls = [call, dict(call, a=1, b=2, z=[0], p=.2)]
    assert study.training_counts(calls, truth) == (1, 2)
    for bad in (calls[:1], calls+[call], [dict(call, z=[]), calls[1]]):
        with pytest.raises(ValueError, match="training"):
            study.training_counts(bad, truth)


def test_pairing_uses_whole_graphs_and_distinguishes_pooled_recall():
    group = [dict(true_edges=1, tp=1, fp=0, lost_true=0, removed_false=0, recall=1., adj_f1=1.),
             dict(true_edges=3, tp=0, fp=0, lost_true=1, removed_false=0, recall=0., adj_f1=0.)]
    draw = np.array([[0, 0], [1, 1]])
    row = study.aggregate(group, draw)
    assert row["recall"] == .5 and row["pooled_recall"] == .25
    assert row["tp"] == 1 and row["true_edges"] == 4
    # Within each draw every setting moves with its own marginal baseline.
    diffs = study.differences(np.array([[.75, .25], [1., .5], [.5, 0.]]), draw)
    assert diffs[0]["difference_lo"] == pytest.approx(.25)
    assert diffs[1]["difference_hi"] == pytest.approx(-.25)


def test_wrong_archive_rejected_before_replay(tmp_path):
    raw = tmp_path/"other"
    raw.write_bytes(b"other content")
    with pytest.raises(ValueError, match="archive"):
        study.summarize(raw, tmp_path/"summary")
