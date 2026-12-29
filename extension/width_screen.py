"""Transfer the earlier training choice for marginal HSIC to the new prediction graphs."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from extension import fixed_alpha, hsic_lower, width_prediction_summary as prediction
from extension.monotone_screen import compare, interval, write
from extension.summarize_networks import digest, require
from extension.width_prediction_summary import BASELINE, METHODS, OMEGA, archive, study

ROOT = hsic_lower.ROOT
NEW = ROOT/"width-prediction"
OLD = ROOT/"baseline/lower"


def table(folder, name):
    path = folder/name
    receipt = json.loads((folder/"summary.json").read_bytes())
    require(digest(path) == receipt["tables"][name], "changed input")
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def threshold(rows):
    candidates = [row for row in rows if float(row["omega"]) == OMEGA and row["method"] == BASELINE]
    require(tuple(float(r["alpha"]) for r in candidates) == hsic_lower.grid(BASELINE),
            "different historical grid")
    choice = max(candidates, key=lambda r: float(r["training_adj_f1"]))
    require(choice["selected"] == "1" and float(choice["alpha"]) == .0001,
            "different historical choice")
    return float(choice["alpha"])


def transfer_scores(raw, alpha):
    require(digest(raw) == json.loads((NEW/"summary.json").read_bytes())["archive_sha256"],
            "different prediction archive")
    published = {(int(r["graph_id"]), r["method"]): r for r in table(NEW, "trials.csv")}
    rows = []

    def transfer(read, emit, **kwargs):
        for g, task in enumerate(study.schedule()):
            block = archive.graph_payload(read(f"width-prediction/{g:04d}.json.gz"), g)
            arcs, data = prediction.regenerate(task)
            require(block["arcs"] == arcs and block["data_sha256"] == study.ng.data_digest(data),
                    "wrong prediction sample")
            edges = {tuple(sorted((i, j))) for i, j, _ in arcs}
            answers = {}
            for m, entry in zip(study.order(g), block["settings"], strict=True):
                require(entry["method"] == m, "wrong setting")
                hsic_lower.screen(answers, entry["search"], task["nodes"])
            original = hsic_lower.score(answers, edges, study.ALPHA)
            old = published.pop((g, BASELINE))
            require(all(float(old[k]) == v for k, v in original.items()), "wrong initial screen")
            row = dict(graph_id=g, density=task["density"], hsic_alpha=alpha,
                       **hsic_lower.score(answers, edges, alpha))
            for m in METHODS:
                record = published.pop((g, m))
                require(float(record["alpha"]) == study.ALPHA and record["status"] == "ok", "changed test")
                row[m] = float(record["adj_f1"])
            rows.append(row)

    archive.verify_archive(raw, transfer)
    require(not published and len(rows) == 48, "incomplete comparison")
    return rows


def summarize(raw, output, verify_dir=None):
    alpha = threshold(table(OLD, "thresholds.csv"))
    rows = transfer_scores(raw, alpha)
    draws = prediction.resamples()
    screen = np.array([r["adj_f1"] for r in rows])
    changes = np.array([[r[m] for r in rows] for m in METHODS])-screen
    point, lo, hi = fixed_alpha.bands(changes, draws)
    comparisons = []
    for i, method in enumerate(METHODS):
        estimates = interval("difference", point[i], changes[i, draws].mean(axis=1))
        comparisons.append(dict(method=method, alpha=study.ALPHA, hsic_alpha=alpha, hsic_f1=screen.mean(),
                                **estimates, simultaneous_lo=lo[i], simultaneous_hi=hi[i]))
    output.mkdir(parents=True)
    write(output/"graphs.csv", rows)
    write(output/"contrasts.csv", comparisons)
    report = dict(archive_sha256=digest(raw), analysis=digest(Path(__file__)), bootstrap=len(draws),
                  transferred=alpha, new_calls=0, **hsic_lower.aggregate(rows),
                  inputs={str(p.relative_to(ROOT)): digest(p) for p in
                          (OLD/"summary.json", NEW/"summary.json", OLD/"thresholds.csv", NEW/"trials.csv")},
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 3, "wrong number of files")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
