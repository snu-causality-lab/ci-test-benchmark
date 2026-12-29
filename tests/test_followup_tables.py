"""Check the frozen follow-up results without trial archives or backend imports."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean

import pytest


ROOT = Path(__file__).resolve().parents[1]
REPEAT = "shared-parent/repeat"
RARE = "rare-categories"
HSIC = "frequency/large-rcot/selected"


def rows(folder, name):
    with (ROOT/"results"/folder/name).open(newline="") as source:
        return list(csv.DictReader(source))


@pytest.mark.parametrize("folder,module,count", [
    ("paired-grid/cv/fresh/swap", "penalty_swap", 2),
    (REPEAT, "parent_repeat_summary", 3),
    ("shared-parent/ties", "parent_ties", 1),
    (RARE, "rare_categories_summary", 2),
    (HSIC, "large_hsic_summary", 6),
    ("frequency/large-rcot/tail", "hsic_tail_summary", 4),
])
def test_frozen_tables_and_analysis(folder, module, count):
    path = ROOT/"results"/folder
    record = json.loads((path/"summary.json").read_bytes())
    assert sha256((ROOT/"extension"/f"{module}.py").read_bytes()).hexdigest() == record["analysis"]
    assert len(record["tables"]) == count
    for name, digest in record["tables"].items():
        assert name.endswith(".csv") and sha256((path/name).read_bytes()).hexdigest() == digest, name


def test_repeat_calibrated_directions():
    counts = {}
    for r in rows(REPEAT, "rates.csv"):
        if r["rule"] == "matched" and r["mechanism"] != "null":
            assert int(r["scheduled"]) == int(r["completed"]) == 500
            counts[r["mechanism"], r["split"], r["method"]] = int(r["rejections"])
    observed = {}
    for r in rows(REPEAT, "contrasts.csv"):
        if r["rule"] != "matched" or r["mechanism"] == "null":
            continue
        m, s = r["mechanism"], r["split"]
        assert (r["left"], r["right"]) == ("gcm_krr_0.0001", "kci_median")
        delta = counts[m, s, "gcm_krr"] - counts[m, s, "kci"]
        assert delta == int(r["left_only"]) - int(r["right_only"])
        assert delta/500 == float(r["diff"])
        lo, hi = float(r["simultaneous_lo"]), float(r["simultaneous_hi"])
        assert lo <= delta/500 <= hi and lo*hi > 0
        observed[m, s] = delta
    assert observed == {("correlation", "positive"): 41, ("correlation", "negative"): 92,
                        ("direct", "positive"): -189, ("direct", "negative"): -227}


def test_rare_failures_and_missing_decisions():
    reasons = Counter()
    bounds = {}
    for r in rows(RARE, "rates.csv"):
        n, rejected = int(r["scheduled"]), int(r["rejected"])
        missing = n - int(r["completed"])
        failures = json.loads(r["failure_counts"])
        assert missing == int(r["failures"]) == sum(failures.values())
        assert not missing or r["method"] == "mixcit_analytic"
        reasons.update(failures)
        interval = rejected/n, (rejected + missing)/n
        assert interval == (float(r["lower"]), float(r["upper"]))
        bounds[r["method"], r["split"], r["n"], r["design"]] = interval
    assert reasons == {"small_stratum": 638, "overlap_variance": 150}
    assert bounds["mixcit_analytic", "null", "160", "rare"] == (.04, .638)
    for r in rows(RARE, "contrasts.csv"):
        key = r["method"], r["split"], r["n"]
        a, b = bounds[key + ("rare",)]
        c, d = bounds[key + ("balanced",)]
        assert (float(r["lower"]), float(r["upper"])) == pytest.approx((a-d, b-c), abs=1e-14)


def test_hsic_selection_and_graph_mean_f1():
    scores = defaultdict(list)
    for r in rows(HSIC, "graphs.csv"):
        tp = int(r["retained"])
        f1 = 2*tp/(int(r["true_edges"]) + tp + int(r["fp"]))
        scores[r["split"], float(r["alpha"])].append(f1)
    for name, cutoff, expected in (("thresholds.csv", 0., .9459), ("positive.csv", 1e-10, .9171)):
        grid = rows(HSIC, name)
        selected = max(grid, key=lambda r: fmean(scores["training", float(r["alpha"])]))
        assert [r for r in grid if r["selected"] == "1"] == [selected]
        assert float(selected["alpha"]) == cutoff
        assert len(scores["training", cutoff]) == 24 and len(scores["evaluation", cutoff]) == 48
        mean = fmean(scores["evaluation", cutoff])
        assert mean == pytest.approx(float(selected["evaluation_adj_f1"]), abs=1e-14)
        assert round(mean, 4) == expected


def test_front_page_rates_have_sources():
    overview = (ROOT/"README.md").read_text()
    gcm = {r["data"]: float(r["rate"]) for r in rows("paired-grid/cv/fresh/swap", "rates.csv")
           if r["data"] == r["penalty_source"]}
    assert f'{gcm["cancellation"]:.2%} of true nulls under near cancellation and {gcm["reinforcement"]:.2%}' in overview
    power = {(r["mechanism"], r["split"]): 100*abs(float(r["diff"])) for r in rows(REPEAT, "contrasts.csv")
             if r["rule"] == "matched"}
    for mode in ("correlation", "direct"):
        assert f'{power[mode, "positive"]:.1f} and {power[mode, "negative"]:.1f} point' in overview.replace(
            "percentage points", "points")
    failures = {r["design"]: r["failures"] for r in rows(RARE, "rates.csv")
                if r["method"] == "mixcit_analytic" and r["split"] == "null" and r["n"] == "160"}
    assert f'{failures["balanced"]} times with uniform categories and {failures["rare"]} times' in overview
    assert "EVIDENCE.md" in overview


def test_hsic_tail_selection_with_recomputed_numerators():
    folder = "frequency/large-rcot/tail"
    scores = defaultdict(list)
    for r in rows(folder, "graphs.csv"):
        tp, fp, true = (int(r[k]) for k in ("retained", "fp", "true_edges"))
        assert tp <= true and 0 <= tp+fp <= 190
        f1 = 2*tp/(true+tp+fp)
        assert f1 == float(r["adj_f1"])
        scores[r["split"], float(r["alpha"])].append(f1)
    table = rows(folder, "thresholds.csv")
    for name, n in (("positive", 16), ("extended", 45)):
        candidates = [r for r in table if r["grid"] == name]
        assert len(candidates) == n and sum(int(r["count"]) for r in candidates) == 4000
        for r in candidates:
            for split, graphs in (("training", 24), ("evaluation", 48)):
                data = scores[split, float(r["alpha"])]
                assert len(data) == graphs
                assert fmean(data) == pytest.approx(float(r[split+"_adj_f1"]), abs=1e-14)
        selected, = [r for r in candidates if int(r["selected"])]
        assert selected == max(candidates, key=lambda r: float(r["training_adj_f1"]))
        contrasts = [r for r in rows(folder, "contrasts.csv") if r["grid"] == name]
        assert len(contrasts) == 8
        for r in contrasts:
            assert selected["alpha"] == r["hsic_alpha"]
            delta = float(r["adj_f1"])-float(selected["evaluation_adj_f1"])
            assert float(r["difference"]) == pytest.approx(delta, abs=1e-14)
    report = json.loads((ROOT/"results"/folder/"summary.json").read_bytes())
    checks = rows(folder, "diagnostics.csv")
    assert len(checks)*190 == report["calls"] == 13680
    for key in ("legacy_zeros", "survival_zeros", "changed_decisions"):
        assert sum(int(r[key]) for r in checks) == report[key]


def test_power_plot_matches_both_verified_contrast_tables():
    from xml.etree import ElementTree
    from extension.plot_parent_repeat import render
    generated = render()
    assert ElementTree.fromstring(generated).attrib["role"] == "img"
    assert generated == (ROOT/"results"/REPEAT/"power.svg").read_text()


def test_tail_claims_and_intervals_match_overview():
    folder = "frequency/large-rcot/tail"
    overview = (ROOT/"README.md").read_text()
    summary = json.loads((ROOT/"results"/folder/"summary.json").read_bytes())
    assert summary["survival_zeros"] == summary["changed_decisions"] == 0
    assert f'{summary["legacy_zeros"]:,} numerical zeros' in overview
    declared = (ROOT/"results"/folder/"README.md").read_text()
    for row in rows(folder, "thresholds.csv"):
        if row["selected"] == "1":
            assert f'{float(row["evaluation_adj_f1"]):.4f}'[1:] in overview
    for row in rows(folder, "contrasts.csv"):
        if row["grid"] == "extended":
            interval = [f"{float(row[k]):+.4f}".replace("0.", ".").replace("-", "−") for k in
                        ("difference", "difference_simultaneous_lo", "difference_simultaneous_hi")]
            assert f"{interval[0]} [{interval[1]}, {interval[2]}]" in declared
