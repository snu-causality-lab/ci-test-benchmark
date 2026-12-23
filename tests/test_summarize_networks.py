"""Small deterministic checks of denominators, search failures and transfer."""

from collections import defaultdict
from hashlib import sha256
import json

import numpy as np
import pytest

from extension import summarize_networks as stats


def test_failed_queries_remain_in_the_intended_denominator():
    queries = [
        dict(is_null=True, status="ok", p=.02),
        dict(is_null=True, status="error", p=None),
        dict(is_null=True, status="ok", p=.2),
        dict(is_null=False, status="ok", p=.01),
        dict(is_null=False, status="wall_budget", p=None),
    ]
    rates = stats.rates(stats.fixed_counts(queries, .05))
    assert rates["type_i_success"] == .5
    assert rates["type_i_missing_low"] == pytest.approx(1 / 3)
    assert rates["type_i_missing_high"] == pytest.approx(2 / 3)
    assert rates["power_success"] == 1
    assert rates["power_missing_low"] == .5
    assert rates["power_missing_high"] == 1
    assert rates["balanced"] == pytest.approx((1 / 3 + .5) / 2)


def test_failed_search_gets_zero_utility_and_all_queries_are_checked():
    queries = [
        dict(i=0, j=1, z=[], is_null=True, status="ok", p=.1),
        dict(i=0, j=1, z=[2], is_null=False, status="worker_exit", p=None),
    ]
    design = dict(keys=list(map(stats.qkey, queries)), graph={(0, 1)}, oracle={(0, 1)},
                  nodes=3)
    killed = dict(wall_s=60., cpu_s=None, peak_mib=None)
    row = dict(live=dict(killed, status="wall_budget", requests=10),
               fixed=dict(killed, queries=queries))
    output = stats.observation(row, design, .05)
    assert output["search_scheduled"] and not output["search_success"]
    assert output["adj_f1"] == 0
    assert output["adj_shd"] is None
    assert output["balanced"] == .5
    with pytest.raises(ValueError, match="bank changed"):
        stats.observation(dict(row, fixed=dict(killed, queries=queries[:1])), design, .05)


def test_selection_uses_only_other_networks_and_keeps_ties():
    panel = ["fisher_z", "gfcm_author"]
    a, b, c = "a", "b", "c"
    plan = dict(cases=[dict(id=k, panel="continuous") for k in (a, b, c)],
                panels={"continuous": panel}, n=[100])

    def scores(balanced, f1):
        return dict(balanced=np.array([balanced, balanced]), adj_f1=np.array([f1, f1]))

    splits = {
        (a, 100, 0): scores([1., 0.], [1., 0.]),
        (b, 100, 0): scores([0., .8], [.8, 1.]),
        (c, 100, 0): scores([.4, .4], [1., .8]),
        (a, 100, 1): scores([.6, .9], [.7, .9]),
        (b, 100, 1): scores([.8, .8], [.5, .6]),
        (c, 100, 1): scores([.8, .8], [.6, .5]),
    }
    tables = defaultdict(list)
    stats.transfer(plan, splits, tables, None)
    choices = {(r["case"], r["rule"]): r for r in tables["choices"] if r["split"] == "even_to_odd"}
    assert choices[a, "fixed"]["methods"] == "gfcm_author"
    assert choices[a, "fixed"]["adj_f1"] == .9
    assert choices[a, "pilot"]["methods"] == "fisher_z|gfcm_author"
    assert choices[a, "pilot"]["adj_f1"] == .8


def test_summary_requires_every_shard_and_paired_data(tmp_path):
    from extension.networks import schedule
    from extension.calibrate_networks import run as calibrate

    plan = dict(cases=[dict(id=k, panel="continuous") for k in ("a", "b")],
                panels={"continuous": ["fisher_z", "gfcm_author"]}, n=[100], seed=42,
                replicates=4, block=2, bootstrap=4, max_order=2, alpha=.05,
                dev_methods_sha256="methods", dev_group_sha256="groups")
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(plan))
    plan_hash = stats.digest(plan_path)
    queries = [
        dict(i=0, j=1, z=[], is_null=True, status="ok", p=.5,
             constant_endpoint=False, constant_z=0, absent_levels=0),
        dict(i=0, j=1, z=[2], is_null=False, status="ok", p=.03,
             constant_endpoint=False, constant_z=0, absent_levels=0),
    ]
    truth, raw = (tmp_path / folder for folder in ("truth", "raw"))
    truth.mkdir()
    raw.mkdir()
    for s in ("a", "b"):
        (truth / f"{s}.json").write_text(json.dumps(dict(
            source=s, names=["x", "y", "z"], types=["continuous"] * 3,
            search_nodes=[0, 1, 2], search_graph=[[0, 2]], search_oracle=[[0, 2]],
            oracle_kind="graph d-separation", search_oracle_queries=3, bank=queries,
        )))
    cost = dict(wall_s=.01, cpu_s=.01, peak_mib=50., warm=True)
    for index, (case, n, method, start) in enumerate(schedule(plan)):
        name = case["id"]
        header = dict(index=index, case=name, n=n, method=method, start=start,
                      plan_sha256=plan_hash, truth_sha256=stats.digest(truth / (name + ".json")),
                      source_sha256="source", schema_sha256="schema")
        lines = [header]
        for rep in (start, start + 1):
            lines.append(dict(
                case=name, n=n, method=method, rep=rep, constant_columns=0, absent_levels=0,
                data_sha256=sha256(f"{name}-{rep}".encode()).hexdigest(),
                live=dict(cost, status="ok", edges=[[0, 2]], requests=3),
                fixed=dict(cost, queries=queries),
            ))
        path = raw / f"{index:04d}.jsonl"
        path.write_text("\n".join(map(json.dumps, lines)) + "\n")
    dev = tmp_path / "development.json"
    dev.write_text(json.dumps(dict(
        plan_sha256=plan_hash, source_methods_sha256="methods", source_groups_sha256="groups",
        choices=[dict(panel="continuous", n=100, rule=rule, winners=[method])
                 for rule, method in (("fixed", "fisher_z"), ("pilot", "gfcm_author"))],
    )))
    out = tmp_path / "out"
    stats.summarize(plan_path, truth, raw, out, dev)
    summary = json.loads((out / "summary.json").read_text())
    assert summary["datasets"] == 8
    assert summary["completed_searches"] == 16
    assert summary["completed_fixed_queries"] == 32
    assert "development" in (out / "transfer.csv").read_text()
    calibration_dir = tmp_path / "calibration"
    calibrate(plan_path, truth, raw, calibration_dir)
    cal_meta = json.loads((calibration_dir / "calibration.json").read_text())
    assert cal_meta["rows"] == 12
    assert cal_meta["ordered_shard_digests_sha256"] == summary["ordered_shard_digests_sha256"]
    wrong_lines = path.read_text().splitlines()
    row = json.loads(wrong_lines[-1])
    row["data_sha256"] = "a" * 64
    path.write_text("\n".join(wrong_lines[:-1] + [json.dumps(row)]) + "\n")
    new_out = tmp_path / "new-out"
    with pytest.raises(ValueError, match="unpaired dataset"):
        stats.summarize(plan_path, truth, raw, new_out, dev)
    assert not new_out.exists()
