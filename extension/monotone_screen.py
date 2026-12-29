"""Compare full PC-Stable searches with their common order-zero graph from the same traces."""
import argparse
import csv
from itertools import combinations
import json
from pathlib import Path

import numpy as np

from extension import cv_graph_summary as replay, fixed_alpha, monotone_graph as study
from extension import nonlinear_graphs_summary as bootstrap, paired_archive as archive
from extension.graph_queries_summary import interval
from extension.kci_dimension_summary import write
from extension.monotone_graph import ALPHA, METHODS, PLAN
from extension.replay_selection import compare
from extension.summarize_networks import digest, require


ROOT = study.ng.layers.ROOT/"results/frequency/monotone"
BASELINE = "hsic_only"


def screen(pvalues, nodes):
    """PC-Stable deletes an edge at the first p > alpha."""
    require(set(pvalues) == set(combinations(range(nodes), 2))
            and all(0 <= p <= 1 for p in pvalues.values()), "incomplete marginal screen")
    return {pair for pair, p in pvalues.items() if p <= ALPHA}


def counts(truth, hsic, found):
    require(found <= hsic, "search added an edge after order zero")
    lost = hsic-found
    tp = len(truth & found)
    return dict(true_edges=len(truth), tp=tp, fp=len(found-truth),
                lost_true=len(lost & truth), removed_false=len(lost-truth),
                recall=tp/len(truth), adj_f1=2*tp/(len(truth)+len(found)))


def training_counts(calls, truth):
    hits = {}
    for r in calls:
        pair = r["a"], r["b"]
        require(r["z"] and r["status"] == "ok" and 0 <= r["p"] <= 1
                and r["null"] == (pair not in truth) and pair not in hits, "invalid training query")
        if not r["null"]:
            hits[pair] = r["p"] <= ALPHA
    require(set(hits) == truth, "missing training edge")
    return sum(hits.values()), len(hits)


def load(raw, pin):
    def published(name, size):
        path = ROOT/name
        require(digest(path) == pin["tables"][name], "changed source table")
        with path.open(newline="") as f:
            rows = list(csv.DictReader(f))
        table = {(int(r["graph_id"]), r["method"]): r for r in rows}
        require(len(table) == len(rows) == size, "incomplete prior results")
        return table

    fixed, held = published("training.csv", 240), published("trials.csv", 480)
    training, evaluation = {}, {}

    def transfer(read, emit, *, results=None):
        for i, task in enumerate(study.schedule()):
            record = archive.graph_payload(read(f"monotone-graph/{i:04d}.json.gz"), i)
            require(record["shard"] == i and all(record[k] == v for k, v in task.items())
                    and all(record[k] == pin[k] for k in ("source", "design", "script")), "wrong trial")
            arcs, sample = record["arcs"], record["data_sha256"]
            truth = replay.original.independent.targets(task["nodes"], arcs)[0]
            marginal, graphs = {}, {}
            for method, entry in zip(study.order(i), record["settings"], strict=True):
                require(entry["method"] == method, "wrong method order")
                if task["split"] == "training":
                    row = fixed.pop((i, method))
                    pair = training_counts(entry["calls"], truth)
                    require(row["data_sha256"] == sample and pair == (int(row["edge_rejected"]), int(row["edge"]))
                            and pair[1] == int(row["edge_completed"]), "changed training counts")
                    training[i, method] = pair
                    continue
                search = entry["search"]
                require(search["status"] == "ok" and search["alpha"] == ALPHA, "wrong search or threshold")
                result = replay.score(dict(task, method=method), search, arcs, sample, marginal, {})
                expected = held.pop((i, method))
                require(all(str(result[k]) == v for k, v in expected.items()), "changed search results")
                graphs[method] = set(map(tuple, search["edges"]))
            if task["split"] == "evaluation":
                hsic = screen(marginal, task["nodes"])
                for m, edges in [(BASELINE, hsic), *graphs.items()]:
                    evaluation[i, m] = dict(**task, method=m, alpha=ALPHA, **counts(truth, hsic, edges))

    archive.verify_archive(raw, transfer)
    require(not fixed and not held and len(evaluation) == 528, "missing paired comparison")
    return training, evaluation


def aggregate(group, draws):
    totals = {k: sum(r[k] for r in group) for k in ("true_edges", "tp", "fp", "lost_true", "removed_false")}
    totals["pooled_recall"] = totals["tp"]/totals["true_edges"]
    for k in ("adj_f1", "recall"):
        v = np.array([r[k] for r in group])
        totals.update(interval(k, v.mean(), v[draws].mean(axis=1)))
    return totals


def differences(f1, draws):
    changes = f1[1:]-f1[0]
    point, lower, upper = fixed_alpha.bands(changes, draws)
    return [dict(**interval("difference", point[i], v[draws].mean(axis=1)),
                 simultaneous_lo=lower[i], simultaneous_hi=upper[i])
            for i, v in enumerate(changes)]


def analyze(training, evaluation):
    def split(name, stream):
        tasks = [t for t in study.schedule() if t["split"] == name]
        n = PLAN[name+"_per_density"]
        require([t["density"] for t in tasks] == [d for d in PLAN["density"] for _ in range(n)],
                "wrong graph order")
        return [t["graph_id"] for t in tasks], bootstrap.resamples(n, stream)

    train, a = split("training", 1)
    test, b = split("evaluation", 2)
    methods = (BASELINE, *METHODS)
    f1 = np.array([[evaluation[g, m]["adj_f1"] for g in test] for m in methods])
    paired = differences(f1, b)
    rows = []
    for j, m in enumerate(methods):
        row = dict(method=m, alpha=ALPHA, **aggregate([evaluation[g, m] for g in test], b))
        if m != BASELINE:
            hits, edges = np.array([training[g, m] for g in train]).T
            rate = hits/edges
            row.update(**paired[j-1], training_hits=int(hits.sum()), training_edges=int(edges.sum()),
                       training_pooled_recall=hits.sum()/edges.sum(),
                       **interval("training_recall", rate.mean(), rate[a].mean(axis=1)))
        rows.append(row)
    # No marginal calls were collected on the training graphs.
    rows[0].update(dict.fromkeys(k for k in rows[1] if k not in rows[0]))
    return dict(comparison=rows, graphs=[evaluation[g, m] for g in test for m in methods])


def summarize(raw, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output")
    receipt = ROOT/"summary.json"
    pin = json.loads(receipt.read_bytes())
    require(digest(raw) == pin["archive_sha256"], "wrong monotone archive")
    require(study.source() == pin["source"] and digest(study.DESIGN) == pin["design"]
            and digest(Path(study.__file__)) == pin["script"] and ALPHA == .05, "changed study")
    tables = analyze(*load(raw, pin))
    output.mkdir(parents=True)
    for k, rows in tables.items():
        write(output/f"{k}.csv", rows)
    dependencies = (archive, replay, replay.original, replay.original.independent, replay.size,
                    replay.previous, bootstrap, fixed_alpha)
    report = dict(archive_sha256=pin["archive_sha256"], inputs=digest(receipt), analysis=digest(Path(__file__)),
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in dependencies},
                  bootstrap=PLAN["paired_resamples"], tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 3, "missing tables")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
