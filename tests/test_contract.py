import csv
import hashlib
import json

import numpy as np
import pytest

from ci_benchmark import bootstrap, calibration, metrics, runner
from ci_benchmark.dgps import generate
from ci_benchmark.graph import graph_model
from ci_benchmark.methods import run
from verify_holdout import verify


@pytest.fixture
def suite():
    return {
        "seed": 417,
        "timeout_s": 1,
        "replicates": {"reference": 2, "null": 2, "alternative": 2},
        "methods": ["fisher_z", "crt_gaussian", "crt_oracle"],
        "cases": [
            {
                "id": "small",
                "family": "linear_gaussian",
                "n": 16,
                "dz": 2,
                "alternatives": [["correlation", 0.3]],
            },
        ],
    }


@pytest.fixture
def rows(suite, monkeypatch):
    input_digests = []

    def fake_call(method, x, y, z, seed, truth, timeout_s):
        if method == "crt_oracle":
            assert set(truth) == {"sample_x_given_z"}
        else:
            assert truth is None
        assert x.shape == y.shape == (16,)
        assert z.shape == (16, 2)
        input_digests.append(runner.data_digest(x, y, z))
        return {
            "status": "ok",
            "pvalue": np.random.default_rng(seed).random(),
            "wall_s": 0.01,
            "cpu_s": 0.01,
            "isolation_wall_s": 0.02,
            "peak_rss_mib": 2,
        }

    monkeypatch.setattr(runner, "isolated_call", fake_call)
    result = list(runner.case_rows(suite, suite["cases"][0]))
    assert [row["data_sha256"] for row in result] == input_digests
    return result


def test_pairing_and_seeds_ignore_method_list_order(suite, rows):
    def inputs_and_results(items):
        return {
            (row["split"], row["replicate"], row["method"]): (
                row["data_sha256"],
                row["pvalue"],
            )
            for row in items
        }

    reordered_suite = dict(suite, methods=list(reversed(suite["methods"])))
    reordered = runner.case_rows(reordered_suite, suite["cases"][0])
    results = inputs_and_results(rows)
    assert results == inputs_and_results(reordered)

    data_digests, method_draws = set(), set()
    for split, num_replicates in suite["replicates"].items():
        for replicate in range(num_replicates):
            digest, draw = results[split, replicate, "crt_oracle"]
            assert (digest, draw) == results[split, replicate, "crt_gaussian"]
            fisher_digest, fisher_draw = results[split, replicate, "fisher_z"]
            assert fisher_digest == digest
            assert fisher_draw != draw
            data_digests.add(digest)
            method_draws.add(draw)
    assert len(data_digests) == len(method_draws) == 6


def write_shard(path, suite, rows):
    csv_path = path / "part-000.csv"
    suite_sha = hashlib.sha256(json.dumps(suite).encode()).hexdigest()
    csv_path.with_suffix(".json").write_text(
        json.dumps(
            {
                "suite_sha256": suite_sha,
                "shard_index": 0,
                "shard_count": 1,
            }
        )
    )
    with csv_path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=runner.FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return suite_sha


@pytest.mark.parametrize("defect", ["missing replicate", "paired data mismatch"])
def test_shard_reader_rejects_incomplete_or_unpaired_rows(
    tmp_path, suite, rows, defect
):
    suite_sha = write_shard(tmp_path, suite, rows)
    assert sum(map(len, metrics.read_rows(tmp_path, suite, suite_sha).values())) == len(
        rows
    )

    if defect == "missing replicate":
        del rows[0]
        message = "missing or unexpected replicates"
    else:
        rows[0]["data_sha256"] = "0" * 64
        message = defect
    write_shard(tmp_path, suite, rows)
    with pytest.raises(ValueError, match=message):
        metrics.read_rows(tmp_path, suite, suite_sha)


def test_reference_rank_counts_every_tie_against_rejection():
    ranks = metrics.reference_ranks(
        [0.25, 0.25, 0.75], np.array([0.0, 0.25, 0.5, 0.75, 1.0])
    )
    np.testing.assert_array_equal(ranks, [0.25, 0.75, 0.75, 1.0, 1.0])


@pytest.mark.parametrize("reverse_labels", [False, True])
def test_g2_permutation_counts_every_tied_table(reverse_labels):
    # Fix one occurrence of X=0 and three of Y=0 within each stratum.
    # The only two possible tables are column reversals with identical G².
    x = np.tile([0, 1, 1, 1, 1, 1], 2)
    y = np.tile([1, 0, 0, 0, 1, 1], 2)
    if reverse_labels:
        y = 1 - y
    z = np.repeat([0, 1], 6)[:, None]
    assert run("g2_stratified_perm", x, y, z, np.random.default_rng(42)) == 1.0


def test_failures_bound_nominal_rejection_and_disable_reference_matching(
    tmp_path, suite, rows
):
    for row in rows:
        if row["method"] != "fisher_z" or row["split"] == "alternative":
            continue
        if row["replicate"] == 0:
            row["pvalue"] = 0.03
        else:
            row.update(status="timeout", pvalue=None, detail="deadline 1 s")
    suite_sha = write_shard(tmp_path, suite, rows)
    groups = metrics.read_rows(tmp_path, suite, suite_sha)
    summaries, _ = metrics.summarize(groups)
    relevant = [
        r for r in summaries if r["method"] == "fisher_z" and r["alpha"] == 0.05
    ]
    assert {r["calibration"] for r in relevant} == {"nominal"}
    result = next(r for r in relevant if r["split"] == "null")
    assert (
        result["attempted"],
        result["completed"],
        result["reference_completed"],
    ) == (2, 1, 1)
    assert result["rejection_rate"] == 1
    assert (result["all_attempts_low"], result["all_attempts_high"]) == (0.5, 1.0)
    assert json.loads(result["statuses"]) == {"ok": 1, "timeout": 1}


def test_holdout_verifier_rejects_different_bootstrap_endpoints(tmp_path, suite, rows):
    suite["replicates"]["reference"] = 19
    rows = list(runner.case_rows(suite, suite["cases"][0]))
    suite_file = tmp_path / "suite.json"
    suite_file.write_text(json.dumps(suite))
    digest = write_shard(tmp_path, suite, rows)
    sidecar = tmp_path / "part-000.json"
    metadata = json.loads(sidecar.read_text())
    sidecar.write_text(json.dumps(dict(metadata, host="test", platform="test")))
    groups = metrics.read_rows(tmp_path, suite, digest)
    summaries, decisions = metrics.summarize(groups)
    metrics.write_table(tmp_path / "metrics.csv", summaries)
    metrics.write_table(tmp_path / "calibration.csv", list(calibration.summarize(groups)))
    metrics.write_table(
        tmp_path / "paired-differences.csv", list(metrics.paired_differences(decisions))
    )
    (tmp_path / "provenance.json").write_text(
        json.dumps({"suite_sha256": digest, "selected_shards": None})
    )
    output = tmp_path / "paired-bootstrap.csv"
    intervals = list(bootstrap.paired_intervals(groups, suite, 19))
    metrics.write_table(output, intervals)
    verify(suite_file, tmp_path, tmp_path, None)

    output.unlink()
    intervals[0].update(bootstrap_p025=-1.0, bootstrap_p975=1.0)
    metrics.write_table(output, intervals)
    with pytest.raises(ValueError, match="bootstrap_p025"):
        verify(suite_file, tmp_path, tmp_path, None)


def test_zero_covariance_alternative_retains_fourth_order_dependence():
    strength = 0.75
    base = {"family": "linear_gaussian", "n": 4096, "dz": 3, "relevant_dz": 0}
    for label, rho, expected in [
        ("null", 0.0, 0.0),
        ("zero_covariance", strength, 2 * strength**2),
    ]:
        x, y, _, truth = generate(
            dict(base, alternative=label, strength=rho),
            np.random.default_rng(953),
        )
        # With no active covariates the endpoint means are zero and variances are one.
        # Mixing equally over Gaussian correlations +/-rho cancels E[XY],
        # while the Gaussian fourth moment gives E[X²Y²] = 1 + 2*rho².
        assert truth["is_null"] == (label == "null")
        assert truth["conditionally_uncorrelated"]
        assert np.mean(x * y) == pytest.approx(0.0, abs=0.08)
        fourth_order_covariance = np.mean(x**2 * y**2) - np.mean(x**2) * np.mean(y**2)
        assert fourth_order_covariance == pytest.approx(expected, abs=0.25)


def test_graph_queries_distinguish_fork_and_conditioned_collider():
    model = graph_model("fork_diamond")
    queries = {(q.i, q.j, q.z): q for q in model.query_bank}
    # 1 <- 0 -> 2 is blocked by conditioning on 0. Conditioning on 3
    # or its descendant 5 opens the separate collider path 1 -> 3 <- 2.
    assert not queries[1, 2, ()].is_null
    assert queries[1, 2, (0,)].is_null
    assert queries[1, 2, (0,)].population_rho == 0
    assert not queries[1, 2, (0, 3)].is_null
    assert not queries[1, 2, (0, 5)].is_null


def test_shard_reader_rejects_mixed_execution_modes(tmp_path, suite, rows):
    suite["cases"].append(dict(suite["cases"][0], id="second"))
    suite_sha = write_shard(tmp_path, suite, rows)
    for shard, mode in enumerate(("cold_worker", "reusable_worker")):
        path = tmp_path / f"part-{shard:03d}.csv"
        if shard:
            path.write_text(
                (tmp_path / "part-000.csv").read_text().replace("small,", "second,")
            )
        path.with_suffix(".json").write_text(
            json.dumps(
                {
                    "suite_sha256": suite_sha,
                    "shard_index": shard,
                    "shard_count": 2,
                    "execution_mode": mode,
                }
            )
        )
    assert sum(
        map(
            len,
            metrics.read_rows(tmp_path, suite, suite_sha, selected_shards=[0]).values(),
        )
    ) == len(rows)
    with pytest.raises(ValueError, match="mixed execution modes"):
        metrics.read_rows(tmp_path, suite, suite_sha)


def test_graph_metrics_require_expected_graphs_and_replicate_ids():
    from ci_benchmark.graph_metrics import rows_by_metric

    row = {
        "graph": "first",
        "method": "fisher_z",
        "replicate": 0,
        "data_sha256": "abc",
        "fixed": {"status": "error"},
        "pc_stable": {"status": "error"},
    }
    source = {
        "schema_version": 2,
        "weighted_edges_hundredths": {"first": [], "second": []},
        "methods": ["fisher_z"],
        "replicates": 1,
        "rows": [row],
    }
    with pytest.raises(ValueError, match="incomplete graph"):
        rows_by_metric(source)
    source["weighted_edges_hundredths"].pop("second")
    rows_by_metric(source)
    row["replicate"] = 99
    with pytest.raises(ValueError, match="incomplete graph"):
        rows_by_metric(source)
