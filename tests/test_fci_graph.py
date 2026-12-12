"""Bounded tests for latent FCI truth, adapter and paired summaries."""

import json
from importlib.metadata import PackageNotFoundError, version

import numpy as np
import pytest

from ci_benchmark.fci_graph import (
    _pag_metrics,
    _summarize,
    latent_model,
    main,
    run_fci,
    verify_fci_oracle,
)


@pytest.fixture
def pinned_fci():
    try:
        installed = version("causal-learn")
    except PackageNotFoundError:
        pytest.skip("the optional FCI integration requires causal-learn==0.1.4.8")
    if installed != "0.1.4.8":
        pytest.skip("the optional FCI integration requires causal-learn==0.1.4.8")


def test_latent_population_truth_and_pag_marks():
    model = latent_model("latent_double_collider")
    labels = {(q.i, q.j, q.z): q.is_null for q in model.query_bank}
    assert len(labels) == 24
    assert labels[0, 2, ()]
    assert not labels[0, 2, (1,)]
    assert labels[0, 3, ()]
    assert not labels[0, 3, (1, 2)]
    assert model.pag_edges == (
        (0, 1, "circle", "arrow"),
        (1, 2, "arrow", "arrow"),
        (2, 3, "arrow", "circle"),
    )
    chain = latent_model("latent_noncollider_chain")
    assert chain.pag_edges == tuple((i, i + 1, "circle", "circle") for i in range(3))


@pytest.mark.parametrize("name", ["latent_double_collider", "latent_noncollider_chain"])
def test_pinned_fci_recovers_independent_pag_with_oracle(name, pinned_fci):
    model = latent_model(name)
    result = verify_fci_oracle(model, 0.05)
    assert result["pag_edges"] == model.pag_edges
    assert result["unique_attempts"] == result["unique_completed"] > 0
    assert result["query_count"] >= result["unique_completed"]
    assert sum(result["requests_by_order"].values()) == result["query_count"]


def test_global_order_limit_records_requested_query_without_a_pvalue(pinned_fci):
    model = latent_model("latent_noncollider_chain")
    truth = {(q.i, q.j, q.z): q.is_null for q in model.query_bank}
    tested = []

    def oracle(i, j, z):
        tested.append(z)
        return float(truth[i, j, z])

    result = run_fci(
        model.sample(12, np.random.default_rng(31)), oracle, 0.05, max_order=0
    )
    assert result["status"] == "order_limit"
    assert result["max_order_requested"] == 1
    assert tested and all(given == () for given in tested)
    assert "pag_edges" not in result


def test_endpoint_scoring_separates_mark_changes_and_missing_edges():
    model = latent_model("latent_double_collider")
    score = _pag_metrics(
        model.pag_edges, ((0, 1, "tail", "arrow"), (1, 2, "arrow", "arrow"))
    )
    assert score["adjacency"]["tp"] == 2
    assert score["adjacency"]["fn"] == 1
    assert score["endpoints"]["tp"] == 3
    assert score["endpoints"]["fp"] == 1
    assert score["endpoints"]["fn"] == 3
    assert score["shared_endpoints"] == 4
    assert score["wrong_endpoints_on_shared_adjacencies"] == 1
    assert not score["exact_pag"]


def test_cli_writes_paired_results_and_checks_digests(tmp_path, pinned_fci):
    output, summary = tmp_path / "raw.json", tmp_path / "summary"
    assert (
        main(
            [
                "--models",
                "latent_double_collider",
                "--methods",
                "fisher_z",
                "gcm_krr",
                "--n",
                "18",
                "--replicates",
                "1",
                "--per-class",
                "1",
                "--output",
                str(output),
                "--summary",
                str(summary),
            ]
        )
        == 0
    )
    result = json.loads(output.read_text())
    assert result["backend"] == "causal-learn==0.1.4.8"
    assert len({row["data_sha256"] for row in result["rows"]}) == 1
    assert (summary / "fci-metrics.csv").is_file()
    assert (summary / "fci-paired-differences.csv").is_file()
    result["rows"][1]["data_sha256"] = "different"
    with pytest.raises(ValueError, match="unpaired"):
        _summarize(result)
