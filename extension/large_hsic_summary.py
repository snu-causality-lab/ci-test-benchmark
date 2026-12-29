"""Select a marginal threshold without using evaluation graph labels."""
import argparse
import csv
from itertools import product
import json
from pathlib import Path

import numpy as np

from extension import large_hsic as study, hsic_reselect, large_rcot_summary as large
from extension.large_hsic import GRID, PAIRS, hsic_lower, ng
from extension.large_rcot_summary import archive, prior, original, compare, write
from extension.summarize_networks import digest, require

FOLDER = large.PRIOR.parent/"large-rcot"


def training(read, emit, **kwargs):
    records, cost = {}, []
    for index, task in enumerate(study.schedule()):
        name = f"large-hsic/{index:04d}.json"
        payload = read(name)
        row = json.loads(payload)
        g = task["graph_id"]
        arcs, data = prior.regenerate(task)
        p = row.pop("values")
        resources = {k: row.pop(k) for k in ("cpu_s", "wall_s", "rss_mib", "warnings")}
        require(row == study.metadata(task, data) and all(np.isfinite(v) and v >= 0 for v in resources.values()),
                "invalid training sample or measurement")
        require(len(p) == 190 and all(type(v) is float and 0 <= v <= 1 for v in p), "invalid HSIC values")
        j = (37*index) % len(PAIRS)
        again = study.marginal(data, g, PAIRS[j])
        require(abs(again-p[j]) < 1e-12 and all((again <= a) == (p[j] <= a) for a in GRID), "changed HSIC")
        records[g] = dict(truth=original.independent.targets(20, arcs), marginal=dict(zip(PAIRS, p, strict=True)),
                          sample=row["data"], prefix=row["prefix"])
        cost.append(dict(graph_id=g, density=task["density"], queries=len(p), **resources))
        emit(name, payload)
    return records, cost


def evaluation(path):
    refs, _, checks = large.references(path)
    require(checks["reference_searches"] == 192, "incomplete reference replay")

    def collect(read, emit, **kwargs):
        # Check the lower cutoffs too, beyond the two used in the original searches.
        ordered = sorted(enumerate(study.size.schedule()), key=lambda it: tuple(
            it[1][k] for k in ("graph_id", "omega", "method", "alpha")))
        for i, t in ordered:
            data = read(f"size-graph/{i:04d}.json.gz")
            if t["omega"] != large.OMEGA:
                continue
            record = archive.graph_payload(data, i)
            marginal = refs[t["graph_id"]]["marginal"]
            for a, b, z, p in record["search"]["trace"][:190]:
                require(not z and all((p <= c) == (marginal[a, b] <= c) for c in GRID), "unstable cutoff")
    archive.verify_archive(path, collect)
    return refs


def matrix(tasks, refs, split, graphs):
    ids = [t["graph_id"] for t in tasks]
    require(set(ids) == set(refs) and ids == sorted(ids) and
            [t["density"] for t in tasks] == [d for d in ng.PLAN["density"] for _ in range(len(tasks)//2)],
            "invalid density order")
    values = []
    for t in tasks:
        g = t["graph_id"]
        ref = refs[g]
        require(t["split"] == split and set(ref["marginal"]) == set(PAIRS), "wrong split or comparison")
        scores = []
        for a in GRID:
            row = hsic_lower.score(ref["marginal"], ref["truth"][0], a)
            scores.append(row["adj_f1"])
            graphs.append(dict(graph_id=g, split=split, density=t["density"], alpha=a, **row))
        values.append(scores)
    return np.array(values).T


def methods(refs, evaluation_scores):
    path = FOLDER/"trials.csv"
    require(digest(path) == json.loads((FOLDER/"summary.json").read_bytes())["tables"]["trials.csv"],
            "changed comparison table")
    rows = {}
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            g, m, a = int(r["graph_id"]), r["method"], float(r["alpha"])
            require((m, a, g) not in rows and r["status"] == "ok" and r["data_sha256"] == refs[g]["sample"]
                    and r["prefix_sha256"] == refs[g]["prefix"], "mismatched evaluation")
            rows[m, a, g] = float(r["adj_f1"])
    require(len(rows) == 480, "missing scores")
    result = {}
    for m, a in product(large.ALL, large.ALPHAS):
        v = np.array([rows[m, a, g] for g in sorted(refs)])
        if m == large.HSIC:
            require(np.allclose(v, evaluation_scores[GRID.index(a)], rtol=0, atol=1e-14), "different HSIC F1")
        else:
            result[m, a] = v
    return result


def summarize(raw, reference, output, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "use fresh output")
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == 24, "wrong training files")
        train, cost = archive.pack_archive({"large-hsic": raw}, pack, training)
    else:
        pack = raw
        train, cost = archive.verify_archive(pack, training)
    test = evaluation(reference)
    require(not set(train).intersection(test) and len({r["sample"] for r in [*train.values(), *test.values()]}) == 72,
            "overlapping training and evaluation")
    graphs = []
    x = matrix(study.schedule(), train, "training", graphs)
    y = matrix(large.study.schedule(), test, "evaluation", graphs)
    procedures = methods(test, y)
    thresholds, contrasts = hsic_reselect.analyze(x, y, procedures)
    positive, deltas = hsic_reselect.analyze(x, y, procedures, positive_only=True)
    output.mkdir(parents=True)
    for name, rows in (("thresholds", thresholds), ("contrasts", contrasts), ("graphs", graphs),
                       ("positive", positive), ("positive-contrasts", deltas), ("costs", cost)):
        write(output/f"{name}.csv", rows)
    chosen, = [r["alpha"] for r in thresholds if r["selected"]]
    total = hsic_lower.aggregate([r for r in graphs if r["split"] == "evaluation" and r["alpha"] == chosen])
    record = dict(source=study.size.source(), plan=digest(study.PLAN), worker=digest(Path(study.__file__)),
                  analysis=digest(Path(__file__)), training_sha256=digest(pack), reference=digest(reference),
                  trials=digest(FOLDER/"trials.csv"), training_calls=4560, repeated=24, bootstrap=4000,
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in
                                (hsic_reselect, large, prior, hsic_lower, hsic_lower.earlier)},
                  alpha=chosen, evaluation=total, tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(record, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 7, "missing tables")
    print(record)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
