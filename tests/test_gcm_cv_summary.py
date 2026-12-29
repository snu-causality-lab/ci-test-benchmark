import numpy as np
import pytest
from scipy.stats import binomtest

from extension import gcm_cv as study, gcm_cv_summary as scores


def test_simultaneous_limits_cover_the_six_rates_and_omit_failures():
    assert scores.simultaneous(dict(failures=1)) == (None, None)
    cell = dict(failures=0, scheduled=2000, rejections=100)
    lo, hi = scores.simultaneous(cell)
    assert (lo, hi) == pytest.approx(binomtest(100, 2000).proportion_ci(confidence_level=1-.05/6))
    assert lo < .05 < hi < .075


@pytest.mark.parametrize("d,case,rep", [(20, 1, 0), (50, 0, 3), (100, 1, 5)])
def test_augmented_linear_system_matches_fold_predictions_and_refit(d, case, rep):
    expected, q = scores.independent(d, case, rep)
    sample = study.prior.draws.draw(case, rep, d)[0]
    p, choices, losses = study.evaluate(*sample, rep)
    np.testing.assert_allclose(losses, expected, rtol=0, atol=1e-10)
    assert choices == study.choose(expected)
    assert p == pytest.approx(q, abs=1e-10)


def test_trial_checks_fail_on_changed_assignment_selection_or_prior():
    key = 20, 0, 1
    row = dict(zip(study.HEADER, map(str, study.trial(*key)), strict=True))
    original = {(*key, f"gcm_krr_{p}"): float(row[f"fixed_{p}"]) for p in study.PENALTIES}
    h = row["data_sha256"]
    assert scores.parse(row, key, original, h)[-1] == "ok"
    for changed in (dict(row, fold_seed="0"), dict(row, penalty_y="0.0"), dict(row, data_sha256="wrong")):
        with pytest.raises(ValueError):
            scores.parse(changed, key, original, h)
    original[(*key, "gcm_krr_0.1")] = -1.
    with pytest.raises(ValueError):
        scores.parse(row, key, original, h)
