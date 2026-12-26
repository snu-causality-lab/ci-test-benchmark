"""Verify score export mechanics and detect changes to paired graph outcomes."""

import pytest

from extension import summarize_networks as stats
from extension.mehra_cutoffs import paired_results
from extension.mehra_paired_scores import ROOT, edge_counts, expected_keys, replay, search_scores, verify
from extension.network_matched_bank import write_csv


def test_published_mehra_scores_reproduce_from_compact_edge_counts():
    directory = ROOT / "results/networks/mehra-cutoffs"
    replay(ROOT / "suites/mehra-cutoffs.json", directory / "paired.csv", directory)


def test_edge_counts_score_both_graph_targets():
    design = {"nodes": 3, "graph": {(0, 1)}, "oracle": {(0, 1), (1, 2)}}
    live = {"status": "ok", "edges": [[0, 1], [1, 2]]}
    row = edge_counts(1, "toy", "calibrated", live, design, 0)
    pop = {"nodes": 3, "graph_edges": 1, "oracle_edges": 2}
    assert search_scores(row, pop) == dict(rep=1, search_success=True, recorded_ties=0, precision=.5,
                                           recall=1., adj_f1=2 / 3, oracle_f1=1.)
    with pytest.raises(ValueError, match="invalid recovered edge count"):
        search_scores(dict(row, true_positive=2), pop)
    failure = edge_counts(1, "toy", "calibrated", {"status": "error"}, design, None)
    assert search_scores(failure, pop)["adj_f1"] == 0


def test_replay_checks_paired_table_grid_and_scores(tmp_path):
    manifest = dict(case="demo", n=10, reference_parity=0, methods=["f", "p"])
    plan = dict(replicates=4, cases=[{"id": "demo"}], seed=5, bootstrap=20)
    population = dict(nodes=3, graph_edges=1, oracle_edges=1)
    receipt = dict(new_searches=4, completed_searches=4)
    cases = {(1, "f"): (0, 1), (1, "p"): (1, 0), (3, "f"): (0, 0), (3, "p"): (1, 1)}
    outcomes = {mode: {"f": [], "p": []} for mode in ("native", "calibrated")}
    rows = []
    for rep, method, mode in expected_keys(manifest, plan):
        correct = cases[rep, method][mode == "calibrated"]
        ties = 0 if mode == "calibrated" else None
        rows.append(dict(rep=rep, method=method, mode=mode, status="ok", predicted_edges=1, true_positive=correct,
                         oracle_true_positive=correct, recorded_ties=ties))
        outcomes[mode][method].append(dict(rep=rep, search_success=True, recorded_ties=ties, precision=correct,
                                            recall=correct, adj_f1=correct, oracle_f1=correct))
    indices = stats.sample_indices(plan, 0, 10, 1, 2)
    summary, contrasts = paired_results(dict(case="demo", n=10, split="even_to_odd"), manifest["methods"],
                                        outcomes["native"], outcomes["calibrated"], indices)
    write_csv(tmp_path / "summary.csv", summary)
    write_csv(tmp_path / "contrasts.csv", contrasts)
    verify(rows, manifest, plan, population, receipt, tmp_path)
    with pytest.raises(ValueError, match="wrong paired trial grid"):
        verify(list(reversed(rows)), manifest, plan, population, receipt, tmp_path)
    rows[0]["true_positive"] = 1
    with pytest.raises(ValueError, match="summary.csv"):
        verify(rows, manifest, plan, population, receipt, tmp_path)
