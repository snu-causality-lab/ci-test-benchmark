"""Tiny threshold, pairing and query checks for the marginal-only control."""
import numpy as np
import pytest

from extension import hsic_baseline as h


def test_screen_must_match_all_six_cutoffs_and_pair_order():
    r = dict(status="ok", trace=[[0, 1, [], .01], [0, 2, [], .2], [1, 2, [], .06]])
    values = {}
    h.screen(values, r, 3)
    r["trace"][0][3] += 1e-14
    with pytest.raises(ValueError, match="threshold"):
        h.screen(values, r, 3)
    r["trace"].reverse()
    with pytest.raises(ValueError, match="HSIC"):
        h.screen({}, r, 3)
    r["trace"].pop()
    with pytest.raises(ValueError, match="HSIC"):
        h.screen({}, r, 3)


def test_equality_counts_as_rejection_and_fixed_questions_exclude_other_pairs():
    bank = [(0, 2, (1,), True), (0, 1, (2,), False)]
    s = h.score({(0, 1): .05, (0, 2): .2, (1, 2): .03}, bank, .05)
    assert (s["retained"], s["fp"], s["adj_f1"]) == (1, 1, 2/3)
    assert s["null_rejected"] == 0 and s["edge_rejected"] == 1
    assert h.queries.score(s)["balanced"] == 1.


def test_threshold_chosen_from_training_alone_and_reselected_for_each_draw():
    train = np.array([[1., 0.], [0., 1.]])
    test = np.array([[.2, .4], [.9, .9]])
    draws = np.array([[0, 0], [1, 1], [1, 0]])
    picks, values = h.select(train, test, draws, draws)
    np.testing.assert_array_equal(picks, [0, 0, 1, 0])
    np.testing.assert_allclose(values[0], [.3, .2, .4, .3])
    np.testing.assert_allclose(h.reselect(values, picks), [.3, .2, .9, .3])
    np.testing.assert_array_equal(h.select(train, 1-test, draws, draws)[0], picks)


def test_fixed_settings_need_no_training_searches():
    # The eight additional settings have evaluation searches only.
    splits = [([g], np.array([[0], [0]])) for g in (0, 1)]
    index, published, counts = {}, {}, {}
    for w in h.OMEGAS:
        for m in (h.HSIC, *h.METHODS):
            for a in h.ALPHAS:
                for g in (0, 1):
                    index[w, m, a, g] = .6
                if m != h.HSIC:
                    counts[w, m, a] = 2 if a == h.ALPHAS[0] else 0
            if m != h.HSIC:
                published[w, m] = dict(alpha=h.ALPHAS[0], adj_f1=.6)
        if w in h.marginal.OMEGA:
            for m in set(h.selector.METHODS)-set(h.METHODS):
                for a in h.marginal.ALPHA:
                    index[w, m, a, 1] = .7
    thresholds, rows = h.search_scores(index, splits, published, counts)
    assert {r["method"] for r in thresholds} == {h.HSIC, *h.METHODS}
    fixed = [r for r in rows if r["method"] not in h.METHODS]
    assert len(fixed) == 64 and {r["rule"] for r in fixed} == {"shared", "hsic_selected"}
    assert all(r["difference"] == pytest.approx(.1) for r in fixed)


def test_paired_difference_has_no_interval_for_constant_draws():
    left = np.array([.5, .25, .75, .5])
    reports, jobs = [], []
    for right in (left, np.full(4, .25)):
        row = {}
        reports.append(row)
        h.difference(row, "gain", left-right, jobs)
    h.bands(jobs)
    assert reports[0]["gain"] == 0
    assert reports[0]["gain_simultaneous_lo"] is reports[0]["gain_simultaneous_hi"] is None
    assert reports[1]["gain"] == .25
    assert reports[1]["gain_simultaneous_lo"] == pytest.approx(0.)
    assert reports[1]["gain_simultaneous_hi"] == pytest.approx(.5)


def test_wrong_archive_cannot_be_scored(tmp_path):
    raw = tmp_path/"frequency-v2.9.0.tar.gz"
    raw.write_bytes(b"different input")
    with pytest.raises(ValueError, match="archive"):
        h.main(raw, tmp_path/"unused")


def test_reported_marginal_baselines():
    import csv

    with (h.ROOT/"baseline/search.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    chosen = [r for r in rows if r["rule"] == "both_selected"]
    assert len(chosen) == 6
    assert {r["hsic_alpha"] for r in chosen} == {"0.01"}
    high = [r for r in rows if r["omega"] == "1.6"]
    shared = {r["method"]: r for r in high if r["rule"] == "shared" and r["alpha"] == "0.05"}
    assert len(shared) == 10
    assert {m for m, v in shared.items() if float(v["difference"]) < 0} == {
        "gcm_krr", "gcm_krr_0.0001", "gcm_cv", "rcit_25", "rcit_100", "rcot_25", "rcot_100"}
    median = [r for r in high if r["method"] == "kci_causal_learn_median" and r["rule"] == "hsic_selected"]
    assert len(median) == 2 and all(float(r["difference_simultaneous_lo"]) < 0 for r in median)
    empirical, = (r for r in chosen if r["omega"] == "1.6" and r["method"] == "kci_causal_learn")
    assert float(empirical["difference_simultaneous_lo"]) > .01
    assert round(float(empirical["hsic_adj_f1"]), 3) == .855

    with (h.ROOT/"monotone/screen/comparison.csv").open(newline="") as f:
        tanh = {r["method"]: r for r in csv.DictReader(f) if r["method"] != h.HSIC}
    assert tanh.keys() == shared.keys()
    assert all(float(r["simultaneous_lo"]) > .13 for r in tanh.values())

    page = (h.ROOT.parents[1]/"EVIDENCE.md").read_text()
    assert f"HSIC selected .01 and reached {float(empirical['hsic_adj_f1']):.3f}".replace("0.", ".") in page
    high_rows = [r for r in chosen if r["omega"] == "1.6"] + median
    for r in high_rows:
        f1, diff, low, high = (float(r[k]) for k in (
            "adj_f1", "difference", "difference_simultaneous_lo", "difference_simultaneous_hi"))
        row = f"| {f1:.3f} | {diff:+.3f} [{low:+.3f}, {high:+.3f}] |"
        assert row.replace("0.", ".").replace("-", "−") in page
