"""Compare conditional tests at each shared PC-Stable threshold on the same graphs."""

import csv
import json
import sys

import numpy as np

from extension import frequency_scores as fs
from extension.frequency import ROOT
from extension.summarize_networks import digest, require


def bands(differences, draws):
    """Max absolute standardized deviation over all fixed contrasts in each resample."""
    point = differences.mean(axis=1)
    boot = differences[:, draws].mean(axis=2)
    se = boot.std(axis=1, ddof=1)
    active = np.ptp(differences, axis=1) > 0
    require(np.all(se[active] > 0), "degenerate draws")
    deviations = np.zeros_like(boot)
    deviations[active] = (boot[active] - point[active, None]) / se[active, None]
    half = np.quantile(np.abs(deviations).max(axis=0), .95) * np.where(active, se, 0.)
    return point, point - half, point + half


def report():
    directory = ROOT / "results/frequency"
    hashes = json.loads((directory / "summary.json").read_text())["tables"]

    def read(name):
        path = directory / name
        require(digest(path) == hashes[name], "input changed")
        with path.open(newline="") as f:
            return list(csv.DictReader(f))

    rows = read("trials.csv")
    for r in rows:
        require(r["status"] == "ok", "this comparison requires complete searches")
        for k in ("omega", "alpha", "adj_f1", "collider_f1"):
            r[k] = float(r[k])
        for k in ("graph_id", "lost_at_0", "retained", "fp"):
            r[k] = int(r[k])
    tasks = list(fs.base.layers.schedule(fs.base.PLAN))
    index = fs.index_trials(rows, tasks)
    graphs = [i for i, task in enumerate(tasks) if task["split"] == "evaluation"]
    reference = {(float(r["omega"]), float(r["alpha_kci"])): float(r["difference"])
                 for r in read("contrasts.csv") if r["rule"] == "fixed" and r["metric"] == "adj_f1"}
    out, pairs = [], []
    for a in sorted(fs.ALPHAS):
        for w in fs.OMEGAS:
            k, g = ([index[w, m, a, i] for i in graphs] for m in fs.METHODS)
            require(all(x["lost_at_0"] == y["lost_at_0"] for x, y in zip(k, g)), "different first step")
            delta = np.array([x["adj_f1"] - y["adj_f1"] for x, y in zip(k, g)])
            require(abs(delta.mean() - reference[w, a]) < 1e-12, "changed contrast")
            out.append(dict(alpha=a, omega=w, marginal_misses=sum(x["lost_at_0"] for x in k),
                            wins=sum(delta > 0), ties=sum(delta == 0), losses=sum(delta < 0)))
            pairs.append(delta)
    draws = fs.base.resamples(fs.base.PLAN["evaluation_per_density"], 2)
    for row, (diff, lo, hi) in zip(out, zip(*bands(np.array(pairs), draws))):
        row.update(difference=diff, simultaneous_lo=lo, simultaneous_hi=hi)
    return out


if __name__ == "__main__":
    table = report()
    writer = csv.DictWriter(sys.stdout, fieldnames=list(table[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
