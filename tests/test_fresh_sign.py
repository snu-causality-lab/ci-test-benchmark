import json

import numpy as np
import pytest

from extension import fresh_sign as study, fresh_sign_summary as replay


def test_fresh_streams_and_exact_sign_change():
    assert list(study.schedule()) == list(range(0, 2000, 25))
    rep = 19
    x, y, z = study.draw(0, rep)
    other_x, other_y, other_z = study.draw(1, rep)
    assert z.shape == (256, 50)
    np.testing.assert_array_equal(x, other_x)
    np.testing.assert_array_equal(z, other_z)
    np.testing.assert_allclose(y - other_y, z[:, 1], rtol=0, atol=1e-14)
    expected = replay.controls.observations(replay.PLAN, "reinforcement", "null", rep)
    assert study.data_digest(other_x, other_y, other_z) == replay.check_challenge.matrix_digest(expected)
    assert study.DATA != study.cv.PLAN["seed"]
    assert study.cv.fold_seed(study.fold_key(rep)) != study.cv.fold_seed(rep)
    assert study.fold_key(rep) != study.fold_key(rep + 1)


def test_fresh_answers_match_independent_fits_and_reject_invalid_choices():
    for c in (0, 1):
        trial = study.trial(c, 0)
        values = study.draw(c, 0)
        gcm, fisher = trial["calls"]
        replay.validate(gcm, "gcm_cv")
        replay.validate(fisher, "fisher_z")
        assert gcm["p"] == pytest.approx(replay.probes.cv_probe(*values, study.fold_key(0)), abs=1e-9)
        assert fisher["p"] == pytest.approx(replay.controls.fisher(values, 50), abs=1e-9)
        for wrong in (dict(gcm, choices=[.7, .8]), dict(gcm, losses=[[0, 0]]),
                      dict(gcm, p=float("nan")), dict(gcm, warnings={"Unknown": -1})):
            with pytest.raises(ValueError):
                replay.validate(wrong, "gcm_cv")


def test_replay_checks_pairs_and_folds_before_aggregation(monkeypatch):
    monkeypatch.setattr(study, "schedule", lambda: [0])
    monkeypatch.setattr(study, "BLOCK", 1)
    monkeypatch.setattr(replay, "PAIRS", 1)
    record = study.metadata(0, 0, study.source())
    record["trials"] = [study.trial(i, 0) for i in (0, 1)]

    def read(name):
        return json.dumps(record, separators=(",", ":")).encode()

    rows, checks = replay.transfer(read, lambda *_: None)
    assert len(rows) == 4 and checks == {"gcm_cv": 2, "fisher_z": 2}
    record["trials"][0]["fold_seed"] += 1
    with pytest.raises(ValueError, match="sample"):
        replay.transfer(read, lambda *_: None)


def test_paired_changes_and_missing_outcomes(monkeypatch):
    monkeypatch.setattr(replay, "PAIRS", 4)
    rows = {}
    for i in range(4):
        for c in (0, 1):
            for m in study.METHODS:
                p = .05 if i == 0 or (m == "gcm_cv" and c and i == 1) else .8
                rows[i, c, m] = dict(p=p, choices=[.001, .01] if m == "gcm_cv" else None,
                                     cpu_s=.02, wall_s=.03, peak_mib=10., warnings={})
    table = replay.analyze(rows)
    gcm, fisher = table["contrasts"]
    assert (gcm["left_only"], gcm["right_only"], gcm["diff"]) == (1, 0, .25)
    assert fisher["diff"] == 0 and fisher["discordance_upper"] > 0
    assert table["rates"][0]["simultaneous_lo"] < .25 < table["rates"][0]["simultaneous_hi"]
    rows[1, 1, "gcm_cv"].update(p=None, choices=None)
    missing = replay.analyze(rows)
    rate = missing["rates"][1]
    assert (rate["worst_low"], rate["worst_high"], rate["simultaneous_hi"]) == (.25, .5, None)
    assert missing["contrasts"][0]["diff"] is None
