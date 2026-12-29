"""Hand-computed traces for the independent PC-Stable verifier."""

import gzip
from hashlib import sha256
import json

import pytest

from extension import check_nonlinear_graphs as check


def cycle():
    # The marginal graph is a four-cycle. Removing 01 at order one must
    # leave 1 available for 03 and 0 available for 12 until the next order.
    return dict(alpha=.05, status="ok", trace=[
        [0, 1, [], .05], [0, 2, [], 1.], [0, 3, [], 0.],
        [1, 2, [], 0.], [1, 3, [], 1.], [2, 3, [], 0.],
        [0, 1, [2], .7], [0, 3, [1], 0.], [0, 3, [2], 0.],
        [1, 2, [0], 0.], [1, 2, [3], 0.], [2, 3, [0], 0.], [2, 3, [1], 0.]],
        edges=[[0, 3], [1, 2], [2, 3]], colliders=[[0, 3, 2], [1, 2, 3]],
        separators=[[0, 2, []], [1, 3, []], [0, 1, [2]]], queries_by_order=[6, 7, 0, 0])


def score(row, limit=20, shared=None):
    target = check.targets(4, [[0, 1, .4], [1, 2, -.5], [2, 3, .6], [0, 3, .5]])
    return check.replay(row, 4, 3, limit, target, {} if shared is None else shared)


def test_frozen_neighborhoods_first_separator_and_exact_cutoff():
    # The order-two candidates for 23 cannot combine 1 and 0 from opposite endpoints.
    result = score(cycle(), limit=13)
    assert result == dict(status="ok", queries=13, adj_f1=6 / 7, collider_f1=2 / 3)


@pytest.mark.parametrize("field", ["trace", "edges", "colliders", "separators", "queries_by_order"])
def test_replay_rejects_corruption(field):
    row = cycle()
    if field == "trace":
        row["trace"][6][2] = [3]  # Also a possible singleton, but lexicographically second.
    elif field == "separators":
        row["separators"][-1][2] = [3]
    else:
        row[field].pop()
    with pytest.raises(ValueError):
        score(row)


def test_common_queries_must_match_in_value_and_decision():
    row, shared = cycle(), {}
    score(row, shared=shared)
    row["alpha"] = .1
    score(row, shared=shared)
    for p in (.05000000000001, .04, float("nan"), True):
        row["trace"][0][-1] = p
        with pytest.raises(ValueError):
            score(row, shared=shared)


@pytest.mark.parametrize("status,limit", [("QueryLimit", 6), ("method_error", 7)])
def test_failures_stop_at_the_first_unanswered_query(status, limit):
    row = dict(alpha=.05, status=status, trace=cycle()["trace"][:7])
    if status == "method_error":
        row["error"] = "ArithmeticError"
    row["trace"][-1][-1] = None
    assert score(row, limit) == dict(status=status, queries=7, adj_f1=0., collider_f1=0.)
    with pytest.raises(ValueError):
        score(row, 13 - limit)
    for bad in (dict(row, edges=[]), dict(row, trace=row["trace"][:-1]),
                dict(row, trace=row["trace"] + [[0, 3, [1], .5]])):
        with pytest.raises(ValueError):
            score(bad, limit)


def test_reject_duplicate_and_cyclic_arcs():
    for last in ([0, 1, .4], [2, 0, .6]):
        with pytest.raises(ValueError):
            check.targets(3, [[0, 1, .4], [1, 2, .6], last])


def test_failed_searches_count_in_both_selection_and_evaluation():
    plan = dict(models=["m"], methods=["t"], alphas=[.05, .01])
    graphs = [dict(split=s) for s in ("training", "training", "evaluation", "evaluation")]
    trials = {}
    for alpha, scores in [(.05, [1., None, .8, .8]), (.01, [.6, .6, .4, None])]:
        for gid, f1 in enumerate(scores):
            trials[gid, "m", "t", alpha] = dict(status="ok" if f1 else "method_error",
                                               adj_f1=f1 or 0., collider_f1=.5 if f1 else 0.)
    assert check.choices(plan, graphs, trials)["m", "t"] == dict(
        alpha=.01, training_adj_f1=.6, adj_f1=.2, collider_f1=.25)


def test_selection_uses_training_only_and_first_alpha_on_ties(tmp_path):
    plan = dict(density={"small": .5}, training_per_density=1, evaluation_per_density=1,
                nodes=[2], models=["toy"], methods=["test"], alphas=[.05, .01, .1],
                depth=0, queries_per_search=2, edge_weight_range=[.4, .9])
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(plan))
    raw = tmp_path / "raw"
    raw.mkdir()
    trials = tmp_path / "trials.csv"
    table = ["graph_id,model,method,alpha,status,adj_f1,collider_f1,queries"]
    # Training ties .05 with .1, while the evaluation graph favors .1 alone.
    for graph, split, p in [(0, "training", .04), (1, "evaluation", .07)]:
        record = dict(shard=graph, graph_id=graph, split=split, rep=0, nodes=2,
                      model="toy", method="test", density="small", arcs=[[0, 1, .5 + graph * .1]],
                      manifest=sha256(manifest.read_bytes()).hexdigest(), source="b" * 64,
                      versions={"numpy": "test"}, data_sha256=str(graph) * 64, searches=[])
        for alpha in plan["alphas"]:
            row = dict(alpha=alpha, trace=[[0, 1, [], p]], wall_s=1., cpu_s=1., rss_mib=2.,
                       warning_count=0, status="ok", edges=[[0, 1]] if p <= alpha else [],
                       separators=[] if p <= alpha else [[0, 1, []]], colliders=[], queries_by_order=[1])
            record["searches"].append(row)
            table.append(f"{graph},toy,test,{alpha},ok,{int(p <= alpha)},1,1")
        with gzip.open(raw / f"{graph:04d}.json.gz", "wt") as f:
            json.dump(record, f)
    trials.write_text("\n".join(table))
    selected = tmp_path / "selection.csv"
    header = "model,method,alpha,training_adj_f1,adj_f1,collider_f1\n"
    selected.write_text(header + "toy,test,0.05,1,0,1\n")
    report = check.verify(raw, tmp_path, manifest)
    assert report["graphs"] == 2 and report["searches"] == 6
    selected.write_text(header + "toy,test,0.1,1,1,1\n")
    with pytest.raises(ValueError, match="alpha"):
        check.verify(raw, tmp_path, manifest)
    trials.write_text("\n".join(table + [table[1]]))
    with pytest.raises(ValueError, match="trials.csv"):
        check.verify(raw, tmp_path, manifest)
