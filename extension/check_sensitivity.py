"""Cross-check summary counts and repeat selected native calls independently of aggregation."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.methods import run
from ci_benchmark.runner import data_digest, seed_for
from extension.sensitivity import PLAN, dataset, manual_kci


def verify(raw, summary):
    def read(file):
        with (summary / file).open() as stream:
            return list(csv.DictReader(stream))

    # Re-key by dataset hash. Do not use the aggregation schedule, ranks or bootstrap.
    pvalues = defaultdict(dict)
    for path in sorted(raw.glob("*.json")):
        block = json.loads(path.read_bytes())
        case, split, alt, *_ = block["task"]
        for row in block["rows"]:
            for result in row["results"]:
                assert result["status"] == "ok"
                group = case, result["method"], str(result["setting"]), split, alt
                values = pvalues[group]
                assert row["data_sha256"] not in values
                values[row["data_sha256"]] = result["p"]

    decisions = {}
    for rate in read("rates.csv"):
        case, method, setting, alt, mode = (rate[k] for k in ("case", "method", "setting", "outcome", "mode"))
        ref = pvalues[case, method, setting, "reference", "null"]
        obs = pvalues[case, method, setting, "null" if alt == "null" else "alternative", alt]
        assert len(ref) == 400 and len(obs) == (400 if alt == "null" else 200)
        assert ref.keys().isdisjoint(obs.keys())
        if mode == "matched":
            vals = np.array(list(ref.values()))
            reject = {key for key, v in obs.items() if 1 + np.count_nonzero(vals <= v) <= 20}
        else:
            reject = {key for key, v in obs.items() if v <= .05}
        assert len(reject) == int(rate["rejected"]) and len(obs) == int(rate["completed"])
        assert abs(len(reject) / len(obs) - float(rate["rate"])) < 1e-9
        decisions[case, method, setting, alt, mode] = set(obs), reject
    pairs = 0
    for name in ("paired.csv", "kci-rcot.csv"):
        for r in read(name):
            a, b = ([(r["method"], r[e]) for e in ("setting", "reference")] if name == "paired.csv"
                    else [(method, r[method]) for method in ("kci", "rcot")])
            (x, left), (y, right) = [decisions[r["case"], *setting, r["outcome"], r["mode"]]
                                    for setting in (a, b)]
            assert x == y and len(x) == int(r["paired"])
            assert len(left - right) == int(r["left_only"]) and len(right - left) == int(r["right_only"])
            assert abs((len(left) - len(right)) / len(x) - float(r["difference"])) < 1e-9
            pairs += 1
    adapters = {("kci", "empirical"): "kci_causal_learn", ("kci", "median"): "kci_causal_learn_median",
                ("kci", "gp"): "kci_causal_learn_gp", ("rcit", 100): "rcit_causal_learn",
                ("rcot", 25): "rcot_causal_learn_rff25", ("rcot", 100): "rcot_causal_learn",
                ("gcm_krr", .001): "gcm_krr", ("gcm_krr", .0001): "gcm_krr_low_ridge"}
    replay, manual, hashes = [], [], {}
    for case in PLAN["cases"]:
        for split, alt, strength in [("null", "null", 0.), ("alternative", *PLAN["sources"][case["source"]]["alternatives"][1])]:
            data, keys = dataset(case, split, alt, strength, 0)
            for (method, value), adapter in adapters.items():
                recorded = pvalues[case["id"], method, str(value), split, alt][data_digest(*data)]
                direct = run(adapter, *data, np.random.default_rng(seed_for("test", method, *keys)))
                replay.append(abs(recorded - direct))
                assert (recorded <= .05) == (direct <= .05)
                if method == "kci" and value != "gp":
                    manual.append(abs(recorded - manual_kci(*data, value)))
    assert max(replay) < 1e-6 and max(manual) < 1e-6
    for name in ("rates.csv", "paired.csv", "boundary.csv", "kci-rcot.csv", "resources.csv"):
        hashes[name] = sha256((summary / name).read_bytes()).hexdigest()
    assert hashes == json.loads((summary / "verification.json").read_bytes())["tables"]
    return dict(rate_cells=len(decisions), paired_contrasts=pairs, fresh_registered_calls=len(replay),
                max_abs_registered_difference=max(replay), manual_width_calls=len(manual),
                max_abs_manual_difference=max(manual))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("run checks without -O")
    result = verify(args.raw, args.summary)
    with (args.summary / "checks.json").open("x") as out:
        print(json.dumps(result, indent=2), file=out)
    print(result)
