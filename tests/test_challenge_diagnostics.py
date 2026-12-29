import numpy as np
import pytest
from scipy.stats import norm, pearsonr

from extension import challenge, challenge_diagnostics as diag


def test_twelfth_reference_ties_and_distinct_null_pool():
    reference = np.arange(1, 241) / 500
    null = reference + .001
    evaluation = np.full(240, .5)
    evaluation[:5] = [.023, .024, .024, .05, .051]
    row = diag.cell(reference, null, evaluation)
    # The native rule includes .05. The inclusive rank rule excludes .024.
    assert (row["native_rate"], row["rank_rate"]) == (4 / 240, 1 / 240)
    assert (row["reference_at_cutoff"], row["at_cutoff"]) == (1, 2)
    assert row["pooled_null_tie"] == 0
    null[-1] = reference[-1]
    assert diag.cell(reference, null, evaluation)["pooled_null_tie"] == 1
    null[-1] += .001
    reference[10] = reference[11]
    row = diag.cell(reference, null, null)
    assert (row["reference_at_cutoff"], row["at_cutoff"], row["pooled_null_tie"]) == (2, 0, 1)


@pytest.mark.parametrize("position", (0, 1, 2))
def test_incomplete_or_failed_stream_is_never_filtered_away(position):
    streams = [np.full(240, .4) for _ in range(3)]
    streams[position][4] = np.nan
    with pytest.raises(ValueError, match="incomplete"):
        diag.cell(*streams)
    streams[position] = streams[position][:4]
    with pytest.raises(ValueError, match="incomplete"):
        diag.cell(*streams)


@pytest.mark.parametrize("family", ("linear", "binary"))
def test_control_ignores_covariates_but_checks_full_matrix_digest(family):
    case = (family, 32, 2)
    x, y, z, _ = challenge.draw(case, "null", 0)
    checksum = challenge.data_digest(x, y, z)
    p = diag.marginal_p(case, "null", 0, checksum)
    r = pearsonr(x, y).statistic
    assert p == pytest.approx(2 * norm.sf(abs(np.arctanh(r)) * np.sqrt(len(x) - 3)))
    z[0, 0] += 1
    with pytest.raises(ValueError, match="digest"):
        diag.marginal_p(case, "null", 0, challenge.data_digest(x, y, z))


def test_paired_intervals_use_shared_indices_and_signed_differences():
    m = np.array([True, False, True, True])
    a = np.array([False, True, True, False])
    ix = np.array([[0, 1, 2, 3], [1, 1, 2, 2], [0, 0, 3, 3]])
    result = diag.compare(m, a, ix)
    assert (result["marginal_only"], result["adjusted_only"]) == (2, 1)
    assert (result["marginal_rejections"], result["adjusted_rejections"]) == (3, 2)
    assert result["diff"] == .25
    np.testing.assert_allclose([result["diff_lo"], result["diff_hi"]], [-.4625, .9625])
    binary = diag.compare(m, None, None)
    assert binary["marginal_rate"] == .75 and binary["marginal_lo"] < .75 < binary["marginal_hi"]
    for name in ("diff", "diff_lo", "diff_hi", "adjusted_rate", "marginal_only", "adjusted_only"):
        assert binary[name] is None


def test_output_must_be_fresh(tmp_path):
    with pytest.raises(ValueError, match="fresh"):
        diag.run(tmp_path / "missing", tmp_path)


def test_reselect_reports_empty_resamples_and_preserves_pairing():
    differences = np.array([[.1, -.3, .4, .3], [.2, -.1, .2, .7]])
    selected = np.array([[True, False, True, False], [False, False, True, True]])
    result = diag.panel_difference(differences, selected)
    assert result["retained"] == 1 and result["empty"] == 1
    assert result["diff"] == pytest.approx(.1)
    assert result["diff_lo"] == pytest.approx(.31)
    assert result["diff_hi"] == pytest.approx(.69)
    assert diag.panel_difference(differences, np.zeros_like(selected))["diff_lo"] is None
