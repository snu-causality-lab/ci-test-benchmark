"""The upper tail must retain order even when the binary64 CDF rounds to one."""

import math

import pytest

from extension.ffci_gamma_tail import decisions, gamma_tail, tail_summary, validate_moments


@pytest.mark.parametrize("statistic", [40.0, 1000.0])
def test_exponential_tail_survives_cancellation_and_underflow(statistic):
    mp = pytest.importorskip("mpmath").mp
    assert 1 - (1 - math.exp(-statistic)) == 0
    tail = gamma_tail(statistic, 1.0, 1.0, 80)
    assert tail > 0
    assert float(mp.log(tail)) == pytest.approx(-statistic)
    assert (float(tail) == 0) == (statistic == 1000)


def test_gamma_capture_requires_matching_statistic_and_scale():
    row = dict(statistic=20, mean=6, variance=12, shape=3, scale=2)
    validate_moments(row, 20)
    with pytest.raises(ValueError, match="statistic"):
        validate_moments(row, 21)
    with pytest.raises(ValueError, match="parameters"):
        validate_moments(dict(row, scale=0.5), 20)


def test_gamma_uses_scale_and_the_upper_tail():
    pytest.importorskip("mpmath")
    assert float(gamma_tail(6, 2, 3, 80)) == pytest.approx(3 * math.exp(-2))


def test_rank_preserves_order_below_binary64_and_counts_ties_against_rejection():
    mp = pytest.importorskip("mpmath").mp
    rows = []
    for split, t in (("reference", 1000), ("null", 1000), ("null", 1001), ("null", 40)):
        p = gamma_tail(t, 1, 1, 80)
        rows.append(dict(split=split, native_pvalue=0., gamma_q=float(p), high_precision=p,
                         statistic=t, mean=1, shape=1, scale=1, log10_p=float(mp.log10(p))))
    result = decisions(rows, "null", 0.5)
    assert result["gamma_q_rank"].tolist() == [False, False, False]
    assert result["high_precision_rank"].tolist() == [False, True, False]
    assert result["statistic_rank"].tolist() == [False, True, False]
    assert tail_summary(rows)["tail_rounds_to_zero"] == 3
    assert tail_summary(rows)["cdf_rounds_to_one"] == 4
