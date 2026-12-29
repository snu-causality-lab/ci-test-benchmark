import numpy as np
import pytest

from extension import penalty_swap as swap


def test_counterfactual_table_axes_and_identity():
    d = np.array([[0, 1], [0, 1]])
    assert swap.effects(d) == (1, 0, 0, 1)
    for code in range(16):
        a = np.array([int(b) for b in f"{code:04b}"]).reshape(2, 2)
        total, at_c, at_r, tuning = swap.effects(a)
        assert total == a[1, 1] - a[0, 0]
        assert total == (at_c+at_r)/2 + tuning


def test_reproduce_data_derived_penalties_and_original_scores():
    rep = 31
    trials = {}
    for c in (0, 1):
        sample = swap.study.draw(c, rep)
        p, idx, _ = swap.cv.evaluate(*sample, swap.study.fold_key(rep))
        trials[rep, c, "gcm_cv"] = dict(p=p, status="ok", choices=[swap.cv.PENALTIES[i] for i in idx])
    rows, delta = swap.cross(rep, trials)
    assert len(rows) == 4
    assert delta[0] == int(trials[rep, 1, "gcm_cv"]["p"] <= .05)-int(trials[rep, 0, "gcm_cv"]["p"] <= .05)
    trials[rep, 1, "gcm_cv"]["p"] = .5
    with pytest.raises(ValueError, match="original"):
        swap.cross(rep, trials)
