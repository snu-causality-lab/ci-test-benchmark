"""Small paired examples for the archived-rating bootstrap."""

import csv
import json
from types import SimpleNamespace

import numpy as np
import pytest

from ci_benchmark.metrics import reference_ranks
from extension import build_method_profiles as guide
from extension import rating_inputs as inputs
from extension import rating_stability as stability


def test_rank_threshold_matches_inclusive_ranks_with_ties_and_incomplete_stream():
    samples = np.array([[.1, .1, .5, .7], [0., .2, .3, .9], [.1, .1, np.nan, .7]])
    grid = np.array([0., .1, .2, .9])
    for alpha in (.01, .2, .4):
        boundaries = stability.cutoff(samples, alpha)
        for i in range(2):
            assert np.array_equal(grid < boundaries[i], reference_ranks(samples[i], grid) <= alpha)
        assert np.isnan(boundaries[2])


def test_network_rows_stay_in_original_half_and_use_opposite_null_bank():
    indices = stability.bootstrap_indices(np.random.default_rng(7), 10, 4, paired_halves=True)
    assert np.array_equal(indices[0], np.arange(4))
    assert (indices[:, ::2] % 2 == 0).all() and (indices[:, 1::2] % 2 == 1).all()
    values = np.array([[.1, .2], [.6, .65], [.3, .4], [.7, .9]])[indices]
    boundaries = stability.thresholds(values, None, .2)
    expected = values[:, 1::2].min(axis=(1, 2))
    assert np.all(boundaries[:, ::2, 0] == expected[:, None])
    assert boundaries[0, :, 0].tolist() == [.6, .1, .6, .1]


def test_native_flags_use_cluster_limits_and_restore_missing_thresholds():
    # Three identical query rejections on one draw do not establish overrejection.
    p = np.array([[[0., 0., 0.], [.4, .4, .4]], [[0., 0., 0.], [0., 0., 0.]]])
    inner = np.array([[0., 2.], [2., 0.]])
    assert stability.native_size(p, .05, inner).tolist() == [2, 3]
    p[0, 0, 0] = np.nan
    assert stability.native_size(p, .05, inner).tolist() == [0, 3]


def test_family_median_is_recomputed_as_methods_move_in_and_out():
    powers = {"a": [.2, .2], "a2": [.4, .4], "b": [.5, .5], "c": [.9, np.nan]}
    owners = {"a": "one", "a2": "one", "b": "two", "c": "three"}
    relative = stability.relative_power({m: np.array(v) for m, v in powers.items()}, owners)
    assert relative["a"][0] == pytest.approx(-.3)
    assert relative["c"][0] == pytest.approx(.4)
    assert all(np.isnan(value[1]) for value in relative.values())


@pytest.mark.parametrize("network", [False, True])
def test_identical_methods_share_evaluation_draws_references_and_family_eligibility(network):
    methods = ("a", "b", "c")
    suite = inputs.NETWORK if network else "Typed"
    meta = (suite, "toy", 100, "Continuous", "demo", 0 if network else None)
    strength = "" if network else "0.0"
    expected, streams = {}, {}
    for method in methods:
        if network:
            # One null p-value each side is below the minimum on the opposite side
            # only when one ordering is strictly smaller. A 1/40 pooled rate passes.
            null = [[.01], [.02]] + [[.9]] * 38
            alternative = [[.0]] * 20 + [[.9]] * 20
            count, matched = 40, .025
            streams[method] = dict(null=null, alternatives=[["fixed", strength, alternative]])
        else:
            null = [.01] + [.9] * 19
            alternative = [.01] * 10 + [.9] * 10
            count, matched = 20, .05
            streams[method] = dict(null=null, reference=[.2] * 19, alternatives=[["fixed", strength, alternative]])
        for outcome, mode, rate in (("null", "native", .05), ("null", "calibrated", matched),
                                    ("fixed", "native", .5), ("fixed", "calibrated", .5)):
            expected[suite, "toy", 100, method, outcome, strength, mode] = dict(
                attempted=count, completed=count, rejection_rate=rate, missing_answer_low=rate,
                interval_low=.01, power_minus_family_median="0.0" if outcome == "fixed" else "")
    results = list(stability.case_results(meta, streams, dict(alpha=.05, bootstrap=12),
                                          dict(replicates=40, seed=10, bootstrap=10),
                                          np.random.default_rng(1), expected, {m: m for m in methods}, set()))
    assert not expected and len(results) == 3
    for _, flags, differences in results:
        assert differences[0] == 0
        assert np.array_equal(results[0][1], flags)
        assert np.array_equal(results[0][2], differences, equal_nan=True)


def test_same_grade_fraction_includes_unrated_resamples_and_shared_design_counts_once():
    meta = dict(suite="test", case="example", n=160, design="shared")
    codes = np.array([2, 2, 1, 0])
    data = [(meta, codes, np.array([.29375, .29375, .28125, np.nan])),
            (meta, codes, np.array([-.0875, -.0875, -.0875, np.nan]))]
    row, omitted = stability.summary("ci", "Mixed", data, 3)
    assert row["native_conditions"] == row["native_designs"] == row["power_designs"] == 1
    assert row["power_comparisons"] == 2 and row["observed_power_grade"] == "Strong"
    assert row["power_same_grade"] == row["power_unrated"] == row["power_standard"] == 1 / 3
    assert len(omitted) == 1 and omitted[0]["power_grade"] == "—"
    empty, _ = stability.summary("ci", "All", [], 3)
    assert empty["power_same_grade"] is None and empty["power_unrated"] == 1


def test_compact_replay_is_deterministic_and_bound_to_manifest(tmp_path):
    plan = tmp_path / "plan"
    plan.write_text("1")
    records = [dict(method="test", null=[None, .5])]
    outputs = [tmp_path / name for name in ("first.gz", "second.gz")]
    for path in outputs:
        inputs.export(records, plan, path)
    assert outputs[0].read_bytes() == outputs[1].read_bytes()
    args = SimpleNamespace(manifest=plan, export=None, replay=outputs[0],
                           networks=None, **dict.fromkeys(inputs.ARCHIVES))
    assert inputs.streams(args, {}) == records
    plan.write_text("2")
    with pytest.raises(ValueError, match="Different stability"):
        inputs.streams(args, {})


def test_public_frequencies_and_observed_counts_match_guide():
    """Check the public tables independently of the archive and bootstrap code."""
    folder = guide.ROOT / "results/rating-stability"
    receipt = json.loads((folder / "summary.json").read_text())
    for name, fingerprint in receipt["tables"].items():
        assert stability.digest(folder / name) == fingerprint
    with (folder / "stability.csv").open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    records = guide.rank_evidence([*guide.standalone_cells(), *guide.network_cells()],
                                  guide.calibrated_network_cells(guide.NETWORK_RANKS, "inclusive_rank"))
    owners = {m: f["slug"] for f in inputs.read("docs/ci-tests/profiles.json")["families"] for m in f["ids"]}
    oracles = {r["id"] for r in guide.read_csv(inputs.CATALOG) if r["oracle"] == "True"}
    differences = guide.reference_differences(records, owners, oracles)
    assert {r["method"] for r in rows if r["input_type"] == "All"} == set(owners)
    for row in rows:
        selected = [r for r in records if r.method == row["method"] and row["input_type"] in ("All", r.panel)]
        _, _, nulls, ranked = guide.scope(selected, differences)
        assert (len(nulls), len(ranked)) == (int(row["native_conditions"]), int(row["power_comparisons"]))
        assert row["observed_native_grade"] == guide.native_grade(nulls)
        assert row["observed_power_grade"] == guide.power_grade([differences[r.key] for r in ranked])
        for name, names in [("power", ["standard", "strong", "weak", "variable"]),
                            ("native", ["near", "intermediate", "high"])]:
            total = sum(round(receipt["bootstrap"] * float(row[name + "_" + s])) for s in [*names, "unrated"])
            assert total == receipt["bootstrap"]
            assert bool(row[name + "_same_grade"]) == (row["observed_" + name + "_grade"] != "—")
