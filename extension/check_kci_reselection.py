"""Rebuild each bootstrap dataset and rerun the original scalar selection procedure."""

import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

from ci_benchmark.runner import seed_for
from extension import kci_inference
from extension.check_challenge import ROOT, digest, require
from extension.check_kci_tables import read_trials, compare


def verify(directory, tables):
    plan = json.loads((ROOT / "suites/kci-dimension.json").read_bytes())
    cases = json.loads((ROOT / "suites/challenge-v2.json").read_bytes())["cases"]
    spec = json.loads((ROOT / "suites/kci-controls.json").read_bytes())["reselection"]
    receipt = json.loads((tables / "reselection.json").read_bytes())
    trials, checksum = read_trials(directory, plan, "grid", {})
    require(receipt["inputs"]["grid"] == checksum, "different grid")
    for name, value in receipt["tables"].items():
        require(digest(tables / name) == value, f"changed table {name}")
    methods, b = plan["methods"], spec["bootstrap"]
    dev = kci_inference.DEVELOPMENT
    evaluation = ("null", "local_1.5", "local_3", "localized")
    frequencies, rates = {}, {}
    modes = ("evaluation", "selection", "joint")
    totals = {k: np.zeros(b, int) for k in modes}
    for i in plan["cases"]:
        family, n, _ = cases[i]
        data = {(m, s): np.asarray(trials[i, m, s]) for m in methods for s in (*dev, *evaluation)}
        indices = {}
        for s in dev + evaluation:
            size = plan["counts"][s]
            rng = np.random.Generator(np.random.PCG64(seed_for(spec["seed"], family, n, s)))
            indices[s] = rng.integers(0, size, (b, size))
        fixed = next(r["method"] for r in kci_inference.select(plan, i, data) if r["chosen"])
        selected, eligible, failed = Counter(), Counter(), []
        samples = {s: {mode: [] for mode in modes} for s in (*evaluation, "dev_mix")}
        for j in range(b):
            boot = {(m, s): data[m, s][indices[s][j]] for m in methods for s in dev}
            choice = kci_inference.select(plan, i, boot)
            winner = next(r for r in choice if r["chosen"])
            failed.append(winner["fallback"])
            name = winner["method"]
            selected[name] += 1
            eligible.update(r["method"] for r in choice if r["eligible"])
            for mode in modes:
                method = fixed if mode == "evaluation" else name
                for s in evaluation:
                    p = data[method, s]
                    if mode != "selection":
                        p = p[indices[s][j]]
                    samples[s][mode].append(np.mean(p <= plan["alpha"]))
                samples["dev_mix"][mode].append((samples["local_3"][mode][-1] + samples["localized"][mode][-1]) / 2)
        failed = np.asarray(failed)
        for m in methods:
            frequencies[i, m] = dict(eligible=eligible[m], selected=selected[m], frequency=selected[m] / b,
                                     fixed_choice=m == fixed, fallback=sum(failed) if m == methods[0] else 0)
        low, high = plan["band"]
        for s, draws in samples.items():
            row = dict(fixed_method=fixed, repeat_rate=selected[fixed] / b, fallback_rate=failed.mean())
            for mode in modes:
                x = np.asarray(draws[mode])
                row[mode + "_mean"] = x.mean()
                row[mode + "_p025"], row[mode + "_p975"] = np.percentile(x, [2.5, 97.5])
                if s == "null":
                    flags = (low <= x) & (x <= high)
                    totals[mode] += flags
                    row[mode + "_band"] = flags.mean()
            for k, mask in (("with_candidate", ~failed), ("on_fallback", failed)):
                row["joint_" + k] = np.mean(np.asarray(draws["joint"])[mask]) if mask.any() else None
            rates[i, s] = row
    compare(tables / "selection-frequency.csv", ("case", "method"), frequencies)
    compare(tables / "reselection.csv", ("case", "split"), rates)
    compare(tables / "band-counts.csv", ("in_band",),
            {(k,): {mode: np.count_nonzero(totals[mode] == k) for mode in modes}
             for k in range(len(plan["cases"]) + 1)})
    return dict(scalar_selections=b * len(plan["cases"]), frequency_rows=len(frequencies),
                rate_rows=len(rates), grid=checksum, checker=digest(Path(__file__)),
                receipt=digest(tables / "reselection.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("directory", "tables", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = verify(args.directory, args.tables)
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write("\n")
    print(result)
