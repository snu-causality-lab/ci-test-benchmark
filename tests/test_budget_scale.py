"""Small, artificial examples for the budget and throughput protocol."""

import csv
from hashlib import sha256
import json
from statistics import median

import numpy as np
import pytest

from extension import budget_scale as bench
from extension import budget_scale_summary as report


def test_manifest_separates_development_from_evaluation():
    grid = bench.tasks()
    assert len(grid) == 84
    assert len(bench.scale_tasks()) == 6
    assert all(len(values) == len(set(values)) == 4 for values in bench.PLAN["grid"].values())
    assert len({c["family"] for c, *_ in grid}) == 6
    assert bench.PLAN["paper_features"] == {"rcit": 25, "rcot": 25}


def test_each_grid_stream_can_generate_its_registered_design():
    for case, split, alt, strength, start in bench.tasks():
        if not start:
            (x, y, z), _ = bench.dataset(case, split, alt, strength, 0)
            assert z.shape == (bench.PLAN["n"], case["dz"])
            assert x.shape == y.shape == (len(z),)
            assert all(np.isfinite(a).all() for a in (x, y, z))


def test_post_nonlinear_sign_switch_changes_only_the_latent_correlation():
    case = next(c for c in bench.PLAN["development"] if c["family"] == "post_nonlinear")
    (x, y, z), keys = bench.dataset(case, "alternative", "sign_flip", .6, 0)
    rng = np.random.default_rng(bench.seed_for("data", *keys))
    np.testing.assert_array_equal(z, rng.standard_normal(z.shape))
    u, v = rng.standard_normal((2, len(z)))
    a = 1.8 * np.sin(z).sum(axis=1) / np.sqrt(z.shape[1]) + u
    b = (1.4 * np.tanh(z) + .55 * (np.cos(2*z) - 1)).sum(axis=1) / np.sqrt(z.shape[1])
    b += np.where(z[:, 0] < 0, -.6, .6) * u + .8 * v
    np.testing.assert_allclose(x, a + .4*np.tanh(a))
    np.testing.assert_allclose(y, b + .25*np.tanh(.7*b))


def test_charging_complete_rounds_and_an_ineligible_winner():
    blocks = {}
    for value, size, power in [("default", .05, .5), ("high", .1, 1.), ("best", .05, .75)]:
        for alt, rate in [("null", size), ("signal", power)]:
            # Every round costs 120 CPU seconds across these artificial calls.
            p = np.full((12, 20), .9)
            p[:, :int(20 * rate)] = .01
            blocks["case", value, alt] = (p, np.ones_like(p))
    values = ["default", "high", "best"]
    choice, table = report.select(blocks, values, 1199)
    assert choice == "default" and table[0]["fallback"]
    assert table[0]["rounds"] == 9 and table[0]["cpu_used"] == 1080
    choice, table = report.select(blocks, values, 1200)
    assert choice == "best" and table[0]["rounds"] == 10
    assert not table[1]["eligible"] and not table[2]["fallback"]
    # Failure in an unaffordable round only affects the full-grid decision.
    blocks["case", "best", "signal"][0][-1, 0] = np.nan
    assert report.select(blocks, values, 1200)[0] == "best"
    choice, table = report.select(blocks, values, None)
    assert choice == "default" and not table[0]["fallback"]
    assert table[0]["cpu_used"] == 1440 and not table[-1]["complete"]


def test_hindsight_uses_native_size_and_target_alternative_only():
    estimates = {}
    for v, size, power in [(0, .01, .9), (1, .05, .4), (2, .075, .4)]:
        for alt, rate in [("null", size), ("target", power)]:
            estimates["case", "method", v, alt, "native"] = (dict(rate=rate), None, [rate])
    assert report.hindsight(estimates, "case", "method", "target", [0, 1, 2]) == 1
    assert report.hindsight(estimates, "case", "method", "target", [0]) is None


def test_integer_rejection_ties_favor_the_first_setting():
    blocks = {}
    for setting, counts in [("left", (1, 3)), ("right", (2, 2))]:
        for alt, count in zip(("null", "a", "b"), (1, *counts), strict=True):
            x = np.full((10, 2), .9)
            x.ravel()[:count] = .01
            blocks["case", setting, alt] = (x, np.ones_like(x))
    choice, table = report.select(blocks, ["left", "right"], None)
    assert choice == "left" and table[0]["power"] == table[1]["power"]


def test_speedup_requires_matching_decisions_even_with_roundoff():
    base = [dict(status="ok", p=.05)]
    report.compare_batches(base, [dict(status="ok", p=.05 - 1e-14)])
    with pytest.raises(ValueError, match="decision"):
        report.compare_batches(base, [dict(status="ok", p=.05 + 1e-14)])
    with pytest.raises(ValueError, match="completion"):
        report.compare_batches(base, [dict(status="error", error="failed")])


def test_crt_neighborhood_default_matches_registered_implementation():
    rng = np.random.default_rng(33)
    x, y, z = rng.normal(size=(3, 16))
    keys = ("fixture", 5)
    name = "crt_local_kde"
    registered_rng = np.random.default_rng(bench.seed_for("test", name, *keys))
    registered = bench.run(name, x, y, z[:, None], registered_rng)
    assert bench.grid_value(name, .5, (x, y, z[:, None]), keys) == registered


def test_public_budget_tables_reproduce_selection_and_throughput():
    root = bench.ROOT / "results/budget-scale"
    receipt = json.loads((root / "summary.json").read_bytes())
    tables = {}
    for name, expected in receipt["tables"].items():
        path = root / name
        assert sha256(path.read_bytes()).hexdigest() == expected
        with path.open() as stream:
            tables[name] = list(csv.DictReader(stream))
    dev = tables["selection.csv"]
    decisions = {}
    for method, candidates in bench.PLAN["grid"].items():
        for policy in ("full", "cpu_3s", "cpu_15s", "cpu_60s"):
            rows = [r for r in dev if r["method"] == method and r["policy"] == policy]
            assert [r["setting"] for r in rows] == list(map(str, candidates))
            if rows[0]["seconds"]:
                assert float(rows[0]["cpu_used"]) <= float(rows[0]["seconds"])
            else:
                assert int(rows[0]["rounds"]) == 40
            eligible = [r for r in rows if r["complete"] == "True" and int(r["rounds"]) >= 10
                        and float(r["min_size"]) >= .025 and float(r["max_size"]) <= .075]
            winner = max(eligible, key=lambda r: float(r["power"])) if eligible else rows[0]
            assert [r for r in rows if r["selected"] == "True"] == [winner]
            assert winner["fallback"] == str(not eligible)
            decisions[method, policy] = winner["setting"]
    rates = {(r["case"], r["method"], r["setting"], r["alternative"], r["mode"]): r["rate"]
             for r in tables["rates.csv"] if r["stage"] == "evaluation" and r["split"] != "reference"}
    for row in tables["comparison.csv"]:
        key = row["method"], row["policy"]
        if key in decisions:
            assert row["setting"] == decisions[key]
        if row["status"] == "ok":
            current = row["case"], row["method"], row["setting"]
            assert row["size"] == rates[*current, "null", row["mode"]]
            assert row["power"] == rates[*current, row["alternative"], row["mode"]]
            baseline = str(bench.PLAN["grid"][row["method"]][0])
            default = rates[row["case"], row["method"], baseline, row["alternative"], row["mode"]]
            assert float(row["difference"]) == pytest.approx(float(row["power"]) - float(default), abs=2e-9)
    for summary in tables["throughput.csv"]:
        def times(count):
            return {r["repeat"]: float(r["batch_seconds"]) for r in tables["batches.csv"]
                    if r["n"] == summary["n"] and r["method"] == summary["method"] and r["workers"] == count}

        one, many = times("1"), times(summary["workers"])
        assert len(one) == len(many) == bench.SCALE["repeats"]
        assert float(summary["median_speedup"]) == pytest.approx(median(one[i] / many[i] for i in one))
