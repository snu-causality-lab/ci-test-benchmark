import numpy as np
import pytest

from extension import challenge, direction, direction_summary as summary
from extension.direction_check import rank_counts


def test_frozen_workload():
    tasks = direction.schedule()
    assert len(tasks) == len(set(tasks)) == 128
    assert tasks[0] == (0, 0) and tasks[-1] == (7, 225)
    assert direction.PLAN["methods"][:-1] == challenge.PLAN["panels"]["continuous"]


@pytest.mark.parametrize("i", (0, 3, 4, 7))
def test_sign_preserves_inputs_and_method_randomness(i):
    case = challenge.PLAN["cases"][i]
    x, y, z, _ = challenge.draw(case, "local_3", 1)
    paired = direction.draw(i, "negative_3", 1)
    np.testing.assert_array_equal(x, paired[0])
    np.testing.assert_array_equal(z, paired[2])
    a, b = z[:, :2].T
    mean = .6 * a - .3 * b if i < 4 else np.sin(2 * a) + .4 * a * b
    np.testing.assert_allclose(y - paired[1], 2 * (3 / 16) * (x - mean), atol=2e-15, rtol=0)
    for split in ("reference", "null", "local_3", "negative_3"):
        observed = direction.draw(i, split, 1)
        for original, replay in zip(observed, summary.reconstruct(i, split, 1), strict=True):
            np.testing.assert_array_equal(original, replay)
    for m in direction.PLAN["methods"]:
        seed = direction.method_seed(i, m, "local_3", 1)
        assert direction.method_seed(i, m, "negative_3", 1) == seed
        assert direction.method_seed(i, m, "null", 1) != seed


def test_paired_bootstrap_shares_reference_and_evaluation_indices(monkeypatch):
    monkeypatch.setitem(direction.PLAN, "bootstrap", 10)
    n = direction.BASE["reference"]
    ref = np.arange(1, n + 1) / n
    p = np.array([.05] * 12 + [.9] * (n - 12))
    streams = {(0, m, s): ref.copy() if s == "reference" else p.copy()
               for s in direction.PLAN["splits"] for m in direction.PLAN["methods"]}
    rates, contrasts = summary.analyze(0, streams)
    assert len(rates) == 18 and len(contrasts) == 16
    assert all(r["native_rate"] == .05 and r["rank_rate"] == 0 for r in rates)
    for r in contrasts:
        for mode in ("native", "rank"):
            assert all(r[mode + "_diff" + suffix] == 0 for suffix in ("", "_lo", "_hi"))
    streams[0, "fisher_z", "reference"][1] = np.nan
    rates, contrasts = summary.analyze(0, streams)
    assert all(r["rank_rate"] is None for r in rates if r["method"] == "fisher_z")
    assert all(r["native_diff"] == 0 for r in contrasts)
    assert all(r["rank_diff"] is None for r in contrasts if r["right_method"] == "fisher_z")
    streams[0, "gcm_krr", "negative_3"][0] = np.nan
    rates, contrasts = summary.analyze(0, streams)
    change = next(r for r in contrasts if r["contrast"] == "direction" and r["left_method"] == "gcm_krr")
    assert change["native_diff"] is None and change["rank_diff"] is None


def test_requires_fresh_output(tmp_path):
    with pytest.raises(ValueError, match="fresh"):
        summary.summarize(tmp_path / "unused", tmp_path)


def test_resampled_reference_multiplicities_count_all_ties():
    ref = np.array([.9] * 17 + [.05, .05])
    rx = np.array([np.arange(19), np.zeros(19, dtype=int), np.full(19, 18)])
    ix = np.array([[0, 1, 2], [1, 1, 2], [0, 1, 0]])
    # With 19 reference values the observation must be strictly smallest.
    counts = rank_counts(ref, rx, np.array([.01, .05, .9]), ix)
    np.testing.assert_array_equal(counts, [1, 2, 2])
