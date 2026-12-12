import numpy as np
import pytest

from ci_benchmark import challenge_dgps, endpoint_order
from ci_benchmark.methods import run
from ci_benchmark.runner import data_digest, seed_for


def test_oracle_routes_the_conditional_sampler_for_the_reversed_endpoint():
    seed = 96
    rows = list(
        endpoint_order.pairs(
            seed=seed, n=24, dz=1, null=1, alternative=1, strength=0.85
        )
    )
    null = {
        "family": "binary_dispersion",
        "n": 24,
        "dz": 1,
        "alternative": "null",
        "strength": 0.0,
    }
    x, y, z, truth = challenge_dgps.generate(
        null, np.random.default_rng(seed_for("data", seed, "endpoint-order", "null", 0))
    )
    first = {row["procedure"]: row for row in rows if row["split"] == "null"}
    assert {row["data_sha256_binary_continuous_z"] for row in first.values()} == {
        data_digest(x, y, z)
    }
    oracle = first["oracle_crt"]
    assert oracle["test_seed"] == first["fitted_local_crt"]["test_seed"]
    for label, left, right, sampler in (
        ("binary", x, y, "x"),
        ("continuous", y, x, "y"),
    ):
        p = run(
            "crt_oracle",
            left,
            right,
            z,
            np.random.default_rng(oracle["test_seed"]),
            truth={"sample_x_given_z": truth[f"sample_{sampler}_given_z"]},
        )
        assert oracle[f"{label}_x_pvalue"] == p
    control = first["gcm_krr_control"]
    assert control["binary_x_pvalue"] == pytest.approx(control["continuous_x_pvalue"])


def test_endpoint_summary_counts_discordance_only_for_completed_pairs():
    rows = [
        {
            "procedure": "oracle_crt",
            "split": "null",
            "strength": 0,
            "binary_x_pvalue": p_binary,
            "continuous_x_pvalue": p_continuous,
        }
        for p_binary, p_continuous in [(0.01, 0.03), (0.7, 0.02), (None, 0.01)]
    ]
    (summary,) = endpoint_order.summarize(rows, 0.05)
    assert summary["binary_x_nominal_rejection"] == 0.5
    assert summary["continuous_x_nominal_rejection"] == 1
    assert summary["both_completed"] == 2
    assert summary["paired_discordance_rate"] == 0.5
    assert summary["paired_continuous_minus_binary"] == 0.5
    assert summary["paired_difference_mcse"] == pytest.approx(0.5)
