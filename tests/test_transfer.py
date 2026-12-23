"""Small deterministic checks of transfer, selection and resampling."""

from copy import deepcopy

import numpy as np
import pytest

from extension import transfer as t


def test_splits_exclude_all_related_views_and_match_learner():
    groups = t.partitions(t.DESIGN, t.PLAN)
    assert len(groups) == 10
    assert groups["random_monotone"][1] == ["preferential_attachment"]
    assert groups["preferential_attachment"][1] == ["random_order", "random_monotone"]
    assert groups["latent_monotone"][1] == ["latent_noncollider_chain"]
    assert groups["ordinal_collider"][1] == ["binary_fork"]
    bad = deepcopy(t.DESIGN)
    bad["groups"]["PC-continuous"] = [["random_monotone"], ["random_order", "preferential_attachment"]]
    with pytest.raises(ValueError):
        t.partitions(bad, t.PLAN)


def test_tied_choices():
    scores = np.array([[.6, .6 + 5e-13, .5], [.7, .7 + 2e-12, .4]])
    weights = t.winner_weights(scores)
    np.testing.assert_array_equal(weights, [[.5, .5, 0], [0, 1, 0]])
    assert t.expected(weights, np.array([[.2, .6, .95], [.2, .6, .95]])).tolist() == [.4, .6]
    with pytest.raises(ValueError):
        t.winner_weights(np.array([[.5, np.nan]]))


def test_source_choice_excludes_target_labels_and_averages_views():
    def scores(x, y):
        return dict(balanced=np.array([x]), adj_f1=np.array([y]))
    source = [scores([.2, .8], [.1, .9]), scores([1., .4], [.4, .6])]
    local = scores([.9, .1], [.8, .2])
    target = scores([.8, .2], [.2, .6])
    w = t.policies(source, local, target)
    np.testing.assert_array_equal(w["fixed"], [[.5, .5]])
    np.testing.assert_array_equal(w["pilot"], [[0, 1]])
    np.testing.assert_array_equal(w["local_fixed"], [[1, 0]])
    np.testing.assert_array_equal(w["oracle"], [[0, 1]])
    swapped = t.policies(source, target, local)
    for rule in ("fixed", "pilot", "uniform"):
        np.testing.assert_array_equal(w[rule], swapped[rule])
    assert not np.array_equal(w["oracle"], swapped["oracle"])


def test_bootstrap_preserves_dags_and_reuses_only_shared_streams():
    seeds = np.tile(np.arange(6), 4)
    idx = t.sample_indices(seeds, 4, 100, 0, 20)
    assert idx.shape == (20, 24)
    assert (seeds[idx] == seeds).all()
    np.testing.assert_array_equal(idx, t.sample_indices(seeds, 4, 100, 0, 20))
    for key in [(5, 100, 0), (4, 250, 0), (4, 100, 1)]:
        assert not np.array_equal(idx, t.sample_indices(seeds, *key, 20))


def test_conditional_contrast_and_reselection_differ():
    f1 = np.array([[.8, .5], [.75, .45], [.8, .5]])
    w = np.array([[1., 0], [0, 1.], [1., 0]])
    cond, again = t.evaluate(w, f1)
    np.testing.assert_allclose(cond, [.8, .75, .8])
    np.testing.assert_allclose(again, [.8, .45, .8])


def test_fail_closed_on_missing_calls_and_duplicate_draws():
    rows = [dict(rep=i, seed=0, fixed_ok=True, live_ok=True) for i in range(48)]
    t.check_rows([rows, rows])
    for change in (dict(rep=5), dict(seed=44), dict(fixed_ok=False), dict(live_ok=False)):
        other = deepcopy(rows)
        other[0].update(change)
        with pytest.raises(ValueError):
            t.check_rows([rows, other])


def test_reference_is_common_and_uses_target_evaluation_only():
    common = set.intersection(*(set(panel) for panel in t.PLAN["panels"].values()))
    assert common == {t.DESIGN["fixed_reference"]}
    panel = ["other", t.DESIGN["fixed_reference"]]
    scores = dict(balanced=np.array([[.9, .6]]), adj_f1=np.array([[.3, .7]]))
    f1 = np.array([[.2, .6]])
    contrasts = t.compare(t.policies([scores], scores, scores), f1, panel)
    assert contrasts["fixed_minus_reference"][0, 0] == pytest.approx(-.4)
    assert contrasts["pilot_minus_reference"][0, 0] == 0.
    assert contrasts["fixed_minus_uniform"][0, 0] == pytest.approx(-.2)


def test_warm_cost_excludes_block_starts_and_keeps_maximum(monkeypatch):
    monkeypatch.setitem(t.DESIGN, "resamples", 5)
    rows = [dict(seed=0, rep=i, wall_s=1 if i % 12 else 100, cpu_s=.6, peak_mib=i + 1,
                 live_ok=True, fixed_ok=True, collider_recall=None,
                 **dict.fromkeys(t.METRICS, .5)) for i in range(48)]
    for parity in (0, 1):
        _, stats = t.split_data([rows], {"stream": 1}, 100, parity)
        assert stats["warm_wall_s"][0] == 1
        assert stats["peak_mib"][0] == 47 + parity
        assert stats["live_ok"][0] == 24
        assert "collider_recall" not in stats


def test_tied_choice_regret_averages_winners_and_reports_largest_peak():
    target = dict(adj_f1=np.array([[.6, .7, .9]] * 3),
                  type_i=np.array([[.04, .05, .05]] * 3),
                  power=np.array([[.5, .8, .8]] * 3))
    means = {k: v[0] for k, v in target.items()}
    means["peak_mib"] = np.array([12., 10., 40.])
    w = t.winner_weights(np.array([[.8, .8, .6]] * 3))
    r = t.choice(dict(case="t", sources="s"), "fixed", w, ["a", "b", "c"], target, means)
    assert r["winners"] == "a|b" and r["tied"] and r["sources"] == "s"
    assert r["peak_mib"] == 12. and r["regret"] == pytest.approx(.25)
    assert r["type_i"] == pytest.approx(.045)
    assert r["adj_f1_lo"] == pytest.approx(.65)
