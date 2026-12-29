"""Small checks for the retrospective lower HSIC threshold grid."""
import numpy as np
import pytest

from extension import hsic_lower as h


def test_added_cutoffs_only_apply_to_hsic():
    assert h.grid(h.HSIC) == h.ALPHAS + (.005, .002, .001, .0005, .0002, .0001, 1e-5, 1e-6, 1e-8, 1e-10, 0.)
    for method in h.METHODS:
        assert h.grid(method) == h.ALPHAS


def test_screen_checks_lower_boundary_equality_across_searches():
    record = dict(status="ok", trace=[[0, 1, [], .0001], [0, 2, [], .0002], [1, 2, [], 0.]])
    values = {}
    h.screen(values, record, 3)
    assert h.score(values, {(0, 1), (0, 2)}, .0001) == dict(true_edges=2, retained=1, fp=1, adj_f1=.5)
    assert h.score(values, {(0, 1), (0, 2)}, 0.) == dict(true_edges=2, retained=0, fp=1, adj_f1=0.)
    record["trace"][0][3] += 1e-14
    with pytest.raises(ValueError, match="lower"):
        h.screen(values, record, 3)


def test_pool_precision_and_recall_but_average_f1_by_graph():
    cell = [dict(true_edges=1, retained=1, fp=0, adj_f1=1.),
            dict(true_edges=3, retained=1, fp=2, adj_f1=1/3)]
    totals = h.aggregate(cell)
    assert totals["precision"] == totals["recall"] == .5
    assert totals["adj_f1"] == pytest.approx(2/3)
    assert totals["tp"] == totals["fp"] == totals["fn"] == 2
    assert h.aggregate([dict(true_edges=3, retained=0, fp=0, adj_f1=0.)])["precision"] is None


def test_training_ties_prefer_old_threshold_and_draws_reselect():
    train = np.array([[1., 0.], [0., 1.], [0., 1.]])
    test = np.array([[.1, .1], [.4, .4], [.9, .9]])
    draws = np.array([[0, 0], [1, 1], [1, 0]])
    picks, ties, fixed, repeated = h.choose(train, test, draws, draws)
    np.testing.assert_array_equal(picks, [0, 0, 1, 0])
    np.testing.assert_array_equal(ties, [3, 1, 2, 3])
    np.testing.assert_allclose(fixed, [.1]*4)
    np.testing.assert_allclose(repeated, [.1, .1, .4, .1])
    assert np.array_equal(h.choose(train, 1-test, draws, draws)[0], picks)


def test_replay_rejects_an_unverified_archive(tmp_path):
    path = tmp_path/"bad.tar.gz"
    path.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="archive"):
        h.main(path, tmp_path/"scores")


def test_lower_grid_selection_and_inference_are_reported():
    import csv

    directory = h.ROOT/"baseline/lower"
    with (directory/"thresholds.csv").open(newline="") as f:
        thresholds = list(csv.DictReader(f))
    with (directory/"search.csv").open(newline="") as f:
        results = list(csv.DictReader(f))
    assert len(results) == 6 and len(thresholds) == 87
    for w in h.OMEGAS:
        for m in (h.HSIC, *h.METHODS):
            series = [r for r in thresholds if float(r["omega"]) == w and r["method"] == m]
            assert len(series) == len(h.grid(m)) and sum(int(r["count"]) for r in series) == 4000
            best, = [r for r in series if r["selected"] == "1"]
            assert best == max(series, key=lambda r: float(r["training_adj_f1"]))
    empirical, = [r for r in results if r["method"] == "kci_causal_learn" and r["omega"] == "1.6"]
    assert float(empirical["difference_simultaneous_lo"]) < 0 < float(empirical["difference_simultaneous_hi"])
    assert float(empirical["hsic_alpha"]) == .0001
    assert all(float(r["difference_simultaneous_lo"]) > 0 for r in results if r["omega"] != "1.6")
    page = (h.ROOT.parents[1]/"EVIDENCE.md").read_text()
    lo, hi = (float(empirical["difference_simultaneous_"+s]) for s in ("lo", "hi"))
    line = f"+{float(empirical['difference']):.3f} [simultaneous 95% interval {lo:.3f}, +{hi:.3f}]"
    assert line.replace("0.", ".").replace("-", "−") in page
