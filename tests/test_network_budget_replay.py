"""Check the budget replay on tiny archived-trial fixtures."""

import numpy as np
import pytest

from extension.network_budget_replay import affordable_prefix, get_choices, replay


METHODS = ["fisher_z", "gfcm_author"]


def trial(balanced, f1, *, fixed=.5, search=.75, failed=False):
    return dict(balanced=balanced, adj_f1=0 if failed else f1,
                oracle_f1=0 if failed else f1 / 2, failure_rate=0,
                search_success=not failed, search_scheduled=True,
                fixed_wall_s=fixed, search_wall_s=search)


def test_prefix_keeps_whole_rounds_and_never_skips_a_slow_round():
    assert affordable_prefix([2., 5., .5], 3.) == (1, 2., 5.)
    assert affordable_prefix([2., 5., .5], 7.) == (2, 7., .5)
    assert affordable_prefix([8., 1.], 2.) == (0, 0., 8.)


def test_failed_attempts_cost_time_and_infeasible_pilot_falls_back():
    peer = [trial(.3, .9, search=5, failed=True), trial(.8, .7, search=5)]
    budget, choices = get_choices([[peer, peer]], METHODS, "fisher_z")
    assert budget == 2
    assert choices["pilot"].status == "fallback_no_round"
    assert choices["pilot"].next_round_s == 20
    assert choices["pilot"].spent_s == 0
    assert choices["full_pilot"].failed_phases == 2
    assert choices["full_pilot"].spent_s == 20
    np.testing.assert_array_equal(choices["pilot"].weights, [1, 0])
    np.testing.assert_array_equal(choices["full_pilot"].weights, [0, 1])


def test_replay_uses_other_networks_and_separate_evaluation_draws():
    plan = dict(n=[100], replicates=4, seed=1, bootstrap=10,
                panels={"continuous": METHODS},
                cases=[dict(id=name, panel="continuous") for name in ("a", "b", "c")])
    groups = {}
    for peer in ("b", "c"):
        groups[peer, 100, "fisher_z"] = [
            trial(.1, .9), trial(.9, .3), trial(.1, .9, failed=True), trial(.9, .3)]
        groups[peer, 100, "gfcm_author"] = [
            trial(.8, .1), trial(.1, .4), trial(.8, 1), trial(.1, .4)]
    groups["a", 100, "fisher_z"] = [trial(.9, 1), trial(.1, .25), trial(.9, 1), trial(.1, .25)]
    groups["a", 100, "gfcm_author"] = [
        trial(.1, 0), trial(.1, .7), trial(.1, 0), trial(.1, .8, failed=True)]
    designs = {name: {"graph": {(0, 1)}, "oracle": {(0, 1)}} for name in ("a", "b", "c")}
    designs["b"]["oracle"] = {(1, 2)}  # Equal edge count does not imply exact recovery.

    tables = replay(plan, designs, groups)
    a = {r["rule"]: r for r in tables["choices"] if r["case"] == "a" and r["split"] == "even_to_odd"}
    assert a["fixed"]["methods"] == "gfcm_author"
    assert a["fixed"]["rounds_per_peer"] == 2
    assert a["pilot"]["methods"] == "fisher_z"
    assert a["pilot"]["rounds_per_peer"] == 1
    assert a["pilot"]["spent_worker_s"] == 3
    assert a["pilot"]["budget_worker_s"] == 4
    assert a["full_pilot"]["methods"] == "gfcm_author"
    assert a["full_pilot"]["adj_f1"] == .35
    assert a["full_pilot"]["search_success"] == .5
    assert a["pilot"]["adj_f1"] == .25
    assert a["pilot"]["oracle_f1"] == .125
    primary = [r for r in tables["contrasts"] if r["case"] == "a"
               and r["contrast"] == "pilot_minus_fixed" and r["split"] == "even_to_odd"]
    assert len(primary) == 1 and primary[0]["adj_f1"] == pytest.approx(-.10)
    groups_by_oracle = {r["pool"]: r["networks"] for r in tables["overview"]
                        if r["contrast"] == "pilot_minus_fixed" and r["split"] == "even_to_odd"}
    assert groups_by_oracle["oracle_exact"] == 2
    assert groups_by_oracle["oracle_inexact"] == 1
