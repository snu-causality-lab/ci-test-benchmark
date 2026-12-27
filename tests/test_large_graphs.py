"""Small checks independent of the reserved DAG population and evaluation seeds."""

from itertools import combinations
import json

import numpy as np
import pytest
from scipy.stats import chi2_contingency

from ci_benchmark.graph import _d_separated
from ci_benchmark.methods import run
from extension.large_graphs import ci_function, d_separation, normal_scores, oracles, schedule, search
from extension.large_graphs_summary import panels, public_replay, replay, table_bytes
from extension.summarize_networks import digest


def test_oracles_check_separators_at_multiple_depths():
    edges = {(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (3, 4), (4, 5)}
    separate = d_separation(6, edges)
    for i, j in combinations(range(6), 2):
        for z in [(), *[(k,) for k in range(6) if k not in (i, j)]]:
            assert separate(i, j, z) == _d_separated(edges, i, j, z)
    _, triples, rows = oracles(dict(alpha=.05, max_orders=[2, 3]), 6, edges, (0, 4))
    assert len(triples) == 3
    assert rows[0]["extra_edges"] > 0
    assert rows[1]["extra_edges"] == rows[1]["missing_colliders"] == rows[1]["extra_colliders"] == 0


@pytest.mark.parametrize("method", ["fisher_z", "gcm_linear", "normal_score_fisher_z", "g2_stratified_asymptotic"])
def test_cached_gram_and_binary_counts_match_original_tests(method):
    data = np.random.default_rng(10).normal(size=(60, 5))
    if method == "g2_stratified_asymptotic":
        data = (data > 0).astype(int)
    test = ci_function(data, method)
    if method == "normal_score_fisher_z":
        method, data = "fisher_z", normal_scores(data)
    for z in [(), (3,), (2, 3, 4)]:
        expected = run(method, data[:, 0], data[:, 1], data[:, z], None)
        assert test(0, 1, z) == pytest.approx(expected, abs=1e-12)


def test_pearson_drops_uninformative_strata_and_budgets_are_recorded():
    data = np.array([[0, 0, 1]] * 3 + [[0, 1, 1], [1, 0, 1]] + [[1, 1, 1]] * 4 + [[1, 0, 0]])
    expected = chi2_contingency([[3, 1], [1, 4]], correction=False).pvalue
    assert ci_function(data, "pearson_stratified")(0, 1, (2,)) == pytest.approx(expected)
    row = search(dict(alpha=.05, queries_per_search=1), data, "pearson_stratified", 2)
    assert row["status"] == "QueryLimit" and len(row["pvalues"]) == 1


@pytest.mark.parametrize("method", ["fisher_z", "gcm_linear", "normal_score_fisher_z",
                                     "g2_stratified_asymptotic", "pearson_stratified"])
def test_replay_refuses_a_tampered_graph(method):
    data = np.random.default_rng(812).normal(size=(40, 4))
    if method.endswith(("stratified", "asymptotic")):
        data = (data > 0).astype(int)
    plan = dict(alpha=.05, queries_per_search=500)
    row = search(plan, data, method, 3)
    stored = json.loads(json.dumps(row))
    _, _, _, checks = replay(plan, data, stored)
    assert checks >= 2
    stored["edges"].append([0, 1])
    with pytest.raises(ValueError, match="skeleton"):
        replay(plan, data, stored)


def test_selection_holds_training_fixed_and_replays_compact_outcomes(tmp_path):
    plan = dict(seed=10, nodes=[3], density={"toy": .5}, models={"toy": ["a", "b"]},
                max_orders=[2, 3], training_per_density=1, evaluation_per_density=2, paired_resamples=12)
    rows = []
    for i, meta in enumerate(schedule(plan)):
        for depth in plan["max_orders"]:
            for method in ("a", "b"):
                high = (method == "b") == (meta["split"] == "training")
                rows.append(dict(meta, shard=i, model="toy", depth=depth, method=method, status="ok",
                                 adj_f1=float(high), collider_f1=float(not high), queries=10,
                                 wall_s=.01, cpu_s=.01, rss_mib=60.))
    tables = panels(plan, rows)
    _, adjacency, collider = tables["selection"][:3]
    assert adjacency["chosen"] == "b" and adjacency["adj_f1_regret"] == 1
    assert collider["chosen"] == "a" and collider["collider_f1_regret"] == 1
    assert adjacency["adj_f1_minus_default_lo"] == adjacency["adj_f1_minus_default_hi"] == -1.
    manifest = tmp_path / "plan.json"
    manifest.write_text(json.dumps(plan))
    outputs = {}
    for name, table in dict(trials=rows, **tables).items():
        path = tmp_path / (name + ".csv")
        path.write_bytes(table_bytes(table))
        outputs[path.name] = digest(path)
    (tmp_path / "receipt.json").write_text(json.dumps(dict(outputs=outputs, manifest_sha256=digest(manifest))))
    public_replay(manifest, tmp_path)
