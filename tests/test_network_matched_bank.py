"""Check the matched population queries and the two distinct comparisons."""

import json

import numpy as np

from extension.network_matched_bank import matched_bank, paired_choices, population_trace
from extension.network_truth import Network, make_truth


def test_bank_uses_only_truth_checked_queries_on_the_oracle_trace(tmp_path):
    model = tmp_path / "example"
    model.mkdir()
    for i, fields in enumerate([
        ("U", "continuous", "0", "", "1", "0"),
        ("X", "continuous", "0", "0", "1", "0 2"),
        ("Y", "continuous", "0", "0", "1", "0 3"),
        ("W", "continuous", "0", "", "1", "0"),
    ]):
        (model / f"{i:03d}.txt").write_text("\n".join(fields) + "\n")
    make_truth(model, tmp_path)
    truth = json.loads((tmp_path / "example.json").read_text())
    network = Network(model)
    trace = population_trace(network, truth, .05, 2)
    bank, _ = matched_bank(network, truth, 4, .05, 2, 17, 1e-7)
    assert bank == matched_bank(network, truth, 4, .05, 2, 17, 1e-7)[0]
    queries = {(row["i"], row["j"], tuple(row["z"])): row["is_null"] for row in bank}
    assert len(queries) == 4
    assert sum(queries.values()) == 2
    assert all(trace[query] == label for query, label in queries.items())
    assert any(not q["z"] and not q["is_null"] and q["effect"] > 0 for q in bank)


def test_equal_draw_selection_and_same_cost_selection_can_differ():
    plan = {"replicates": 4}
    manifest = dict(n=100, training_parity=0, sources={"a": 4, "b": 4}, matched_draw_prefixes=[1, 2])
    panel = ["gfcm_author", "mxm_mm"]
    original, matched = {}, {}
    for source in manifest["sources"]:
        for index, method in enumerate(panel):
            original[source, 100, method] = [dict(balanced=1 - index, fixed_wall_s=1, adj_f1=index,
                                                    search_wall_s=2, search_success=True, failure_rate=0)] * 4
            matched[source, method, 0] = dict(balanced=index, fixed_wall_s=2, failure_rate=0)
            matched[source, method, 2] = dict(balanced=1 - index, fixed_wall_s=2, failure_rate=0)
    ceiling, choices = paired_choices(plan, manifest, panel, original, matched)
    assert ceiling == 8
    assert choices["recorded_ceiling"]["matched_fixed"].rounds == 1
    np.testing.assert_equal(choices["recorded_ceiling"]["matched_fixed"].weights, [0, 1])
    assert choices["same_2_draws"]["matched_fixed"].rounds == 2
    np.testing.assert_equal(choices["same_2_draws"]["matched_fixed"].weights, [.5, .5])
    np.testing.assert_equal(choices["same_2_draws"]["original_fixed"].weights, [1, 0])
