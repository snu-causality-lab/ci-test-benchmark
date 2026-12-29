import numpy as np
import pytest

from extension import parent_ties as ties


@pytest.mark.parametrize("below, equal", [(49, 1), (48, 2), (49, 2), (0, 158)])
def test_uniform_insertion(below, equal):
    ref = np.repeat([.01, .054, .5], [below, equal, 1000-below-equal])
    p = np.array([.05, .054, .054, .4])
    result = ties.score(ref, p)
    # Insert each new observation in every possible position among its ties.
    probabilities = []
    for value in p:
        first = np.count_nonzero(ref < value) + 1
        last = np.count_nonzero(ref <= value) + 1
        probabilities.append(np.mean(np.arange(first, last+1) <= 50))
    assert result["native_rejections"] == result["strict_rejections"] == 1
    assert result["evaluation_at_cutoff"] == 2
    assert result["expected_rate"] == pytest.approx(np.mean(probabilities))
    assert result["conditional_lo"] is None


def test_no_evaluation_tie_preserves_strict_rate():
    result = ties.score(np.linspace(.001, 1., 1000), np.array([.01, .1]))
    assert result["expected_rate"] == result["inclusive_rate"] == .5


def test_crt_minimum_and_conditional_limits():
    ref = np.repeat([.005, .2], [158, 842])
    p = np.repeat([.005, .2], [322, 178])
    result = ties.score(ref, p, crt=True)
    assert result["strict_rejections"] == 0
    assert result["tie_weight"] == pytest.approx(50/159)
    assert result["expected_rate"] == pytest.approx(322/500*50/159)
    lo, hi = ties.scores.simultaneous(322, 500, 20)
    assert result["conditional_lo"] == pytest.approx(lo*50/159)
    assert result["conditional_hi"] == pytest.approx(hi*50/159)
    with pytest.raises(ValueError):
        ties.score(ref, np.array([.004]), crt=True)


@pytest.mark.parametrize("ref, p", [(np.zeros(999), [.1]), (np.zeros(1000), [np.nan]),
                                    (np.full(1000, 1.1), [.1]), (np.zeros(1000), [])])
def test_require_complete_values(ref, p):
    with pytest.raises(ValueError):
        ties.score(ref, np.array(p))
