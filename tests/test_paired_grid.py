import csv
import io

import pytest

from extension import paired_grid as study, paired_grid_summary as scores


def test_grid_preserves_training_selection_and_distinguishes_transfer():
    assert len(study.schedule()) == 150
    choices = scores.read_choices()
    assert len(choices) == 36
    for m in ("gcm_krr_0.01", "rcot_25"):
        assert choices[20, m]["chosen"] == "True"
    assert choices[50, "gcm_krr_0.01"]["chosen"] == "False"
    assert choices[50, "rcot_25"]["chosen"] == "True"
    assert choices[100, "rcot_100"]["fallback"] == "True"


def test_checked_shard_rejects_seed_change_and_missing_calls(monkeypatch):
    monkeypatch.setitem(study.PLAN, "block", 1)
    monkeypatch.setitem(study.PLAN, "methods", ["rcot_25"])
    full = {(i, 0): f"full-{i}" for i in (0, 1)}
    digests = {20: {(i, "null", 0): f"data-{i}" for i in (0, 1)}}
    seed = study.draws.prior.signs.method_seed("rcot_causal_learn", "null", 0)

    def read(signs, offset):
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(study.draws.HEADER)
        for i in signs:
            w.writerow([i, "rcot_25", "null", 0, f"data-{i}", .5, "ok", .01, .01, 110., 0, 0,
                        seed + offset, 20, full[i, 0]])
        return list(scores.read_block(out.getvalue().encode(), (20, 0), full, digests))

    assert len(read([0, 1], 0)) == 2
    for signs, offset in (([0], 0), ([0, 1], 1), ([0, 0], 0)):
        with pytest.raises(ValueError):
            read(signs, offset)


def test_simultaneous_limits_and_failed_calls():
    assert scores.simultaneous(dict(failures=1)) == (None, None)
    low, high = scores.simultaneous(dict(failures=0, rejections=100))
    assert 0 < low < .041 < .05 < .060 < high < .075
