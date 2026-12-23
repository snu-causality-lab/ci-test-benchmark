"""Check held-out source costs and incomplete resource counters."""

from extension.network_selection_cost import selection_costs


def test_selection_cost_excludes_target_and_counts_failed_work():
    cases = [dict(id=s, panel="mixed") for s in ("a", "b", "c")]
    plan = dict(cases=cases, panels={"mixed": ["test"]}, n=[100], replicates=4)
    groups = {}
    for i, case in enumerate(cases, start=1):
        groups[case["id"], 100, "test"] = [
            dict(failure_rate=0, fixed_wall_s=i, fixed_cpu_s=i, fixed_peak_mib=10 + i,
                 fixed_warm=bool(rep), search_scheduled=True, search_success=bool(rep),
                 search_wall_s=2 * i, search_cpu_s=2 * i if rep else None,
                 search_peak_mib=20 + i if rep else None, search_warm=True)
            for rep in range(4)
        ]
    rows = list(selection_costs(plan, groups))
    primary = {r["rule"]: r for r in rows if r["case"] == "a" and r["split"] == "even_to_odd"}
    fixed = primary["fixed"]
    pilot = primary["pilot"]
    assert fixed["sources"] == "b|c"
    assert fixed["scheduled_phases"] == fixed["complete_phases"] == 4
    assert fixed["summed_worker_wall_s"] == fixed["summed_observed_cpu_s"] == 10
    assert fixed["warm_phases"] == 2
    assert pilot["scheduled_phases"] == 4
    assert pilot["complete_phases"] == 2
    assert pilot["summed_worker_wall_s"] == 20
    assert pilot["summed_observed_cpu_s"] == 10
    assert pilot["missing_cpu_phases"] == pilot["missing_rss_phases"] == 2
    assert pilot["max_observed_rss_mib"] == 23
