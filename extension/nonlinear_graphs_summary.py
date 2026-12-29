"""Score graph recovery and choose thresholds on separate training graphs."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
from statistics import fmean, median

import numpy as np

from ci_benchmark.runner import data_digest
from extension import large_graphs as layers
from extension import nonlinear_graphs as ng
from extension.summarize_networks import digest, require

PLAN = ng.PLAN


def scores(expected, found, success, name):
    tp = len(expected & found)
    return {name + "_f1": 2 * tp / (len(expected) + len(found)) if success else 0.,
            name + "_true": len(expected), name + "_found": len(found) if success else None,
            name + "_correct": tp if success else None}


def extract(raw):
    manifest, source = digest(ng.MANIFEST), ng.source()
    trials, oracles, inputs = [], [], []
    seen = set()
    tasks = list(ng.schedule())
    require(len(list(raw.glob("*.json.gz"))) == len(tasks), "unexpected shard count")
    for i, task in enumerate(tasks):
        path = raw / f"{i:04d}.json.gz"
        with gzip.open(path, "rt") as stream:
            row = json.load(stream)
        require(all(row[k] == v for k, v in task.items()) and row["shard"] == i
                and row["source"] == source and row["manifest"] == manifest
                and row["versions"] == ng.PINS, f"shard metadata mismatch {i}")
        if task["method"] == PLAN["methods"][0]:
            arcs, sample, motif = ng.population(task)
            fingerprint = data_digest(sample)
            require(fingerprint not in seen, "reused sample")
            seen.add(fingerprint)
            if task["model"] == PLAN["models"][0]:
                graph = {(a, b) for a, b, _ in arcs}
                oracle_plan = dict(PLAN, max_orders=[PLAN["depth"]], alpha=.05)
                edges, triples, results = layers.oracles(oracle_plan, task["nodes"], graph, motif)
                oracles.append(dict(graph_id=task["graph_id"], edges=len(edges), colliders=len(triples),
                                    **results[0]))
            require({(a, b) for a, b, _ in arcs} == graph, "DAG changed with equation")
        require(row["arcs"] == list(map(list, arcs)) and row["data_sha256"] == fingerprint,
                f"sample does not reproduce {i}")
        inputs.append(dict(shard=i, sha256=digest(path), data_sha256=fingerprint))
        require([s["alpha"] for s in row["searches"]] == PLAN["alphas"], "threshold schedule mismatch")
        for r in row["searches"]:
            ok = r["status"] == "ok"
            require(r["status"] in ("ok", "QueryLimit", "method_error"), "unknown status")
            trials.append(dict(**task, alpha=r["alpha"], status=r["status"], queries=len(r["trace"]),
                               **scores(edges, set(map(tuple, r.get("edges", []))), ok, "adj"),
                               **scores(triples, set(map(tuple, r.get("colliders", []))), ok, "collider"),
                               **{k: r[k] for k in ("cpu_s", "wall_s", "rss_mib", "warning_count")}))
    return trials, oracles, inputs


def resamples(count, key):
    """Resample whole DAGs, holding each density count fixed in each bootstrap."""
    rng = np.random.default_rng([PLAN["seed"], key])
    return np.concatenate([rng.integers(count, size=(PLAN["paired_resamples"], count)) + offset * count
                           for offset in range(len(PLAN["density"]))], axis=1)


def comparison(diff):
    low, high = np.quantile(diff, [.025, .975])
    return float(low), float(high)


def evaluate(matrix, alphas, reference, train_idx, eval_idx, *, tune):
    """Rows are in manifest order. The selection rule sees only the training split."""
    train, test = matrix
    require(train.shape[0] == len(alphas) == test.shape[0], "alpha counts")
    training_scores = train[:, :, 0].mean(axis=1)
    chosen = int(training_scores.argmax()) if tune else 0
    picks = train[:, train_idx, 0].mean(axis=2).argmax(axis=0) if tune else np.zeros(len(train_idx), int)
    conditional = test[chosen, eval_idx].mean(axis=1)
    repeated = test[picks[:, None], eval_idx].mean(axis=1)
    metrics = dict(alpha=alphas[chosen], training_adj_f1=float(training_scores[chosen]),
                   repeat=float(np.mean(picks == chosen)))
    for j, name in enumerate(("adj_f1", "collider_f1")):
        point = float(test[chosen, :, j].mean())
        metrics[name] = point
        if reference is not None:
            metrics[name + "_diff"] = point - reference[0][name]
            for key, bootstrap, base in (("fixed", conditional, reference[1]),
                                         ("reselected", repeated, reference[2])):
                lo, hi = comparison(bootstrap[:, j] - base[:, j])
                metrics[name + "_" + key + "_lo"] = lo
                metrics[name + "_" + key + "_hi"] = hi
    return metrics, conditional, repeated


def summarize(trials):
    groups = defaultdict(list)
    for r in trials:
        groups[r["model"], r["method"], r["alpha"], r["split"]].append(r)
    train_idx = resamples(PLAN["training_per_density"], 1)
    eval_idx = resamples(PLAN["evaluation_per_density"], 2)
    fixed, selection = [], []
    for model in PLAN["models"]:
        for alphas in [[a] for a in PLAN["alphas"]] + [PLAN["alphas"]]:
            tune = len(alphas) > 1
            base = None
            for method in PLAN["methods"]:
                data = []
                for split in ("training", "evaluation"):
                    samples = [groups[model, method, a, split] for a in alphas]
                    expected = [i for i, g in enumerate(layers.schedule(PLAN)) if g["split"] == split]
                    require(all([r["graph_id"] for r in group] == expected for group in samples),
                            "unpaired or incomplete group")
                    data.append(np.array([[[r["adj_f1"], r["collider_f1"]] for r in group] for group in samples]))
                if base is None:
                    base = evaluate(data, alphas, None, train_idx, eval_idx, tune=tune)
                metrics, _, _ = evaluate(data, alphas, base, train_idx, eval_idx, tune=tune)
                entries = groups[model, method, metrics["alpha"], "evaluation"]
                item = dict(model=model, method=method, **metrics, scheduled=len(entries),
                            completed=sum(r["status"] == "ok" for r in entries),
                            median_queries=median(r["queries"] for r in entries),
                            median_wall_s=median(r["wall_s"] for r in entries),
                            median_cpu_s=median(r["cpu_s"] for r in entries),
                            total_cpu_s=sum(r["cpu_s"] for r in entries),
                            max_worker_mib=max(r["rss_mib"] for r in entries))
                (selection if tune else fixed).append(item)
    return fixed, selection


def run(raw, destination):
    require(not destination.exists(), "choose a new output directory")
    trials, oracles, shards = extract(raw)
    fixed, selection = summarize(trials)
    destination.mkdir(parents=True)
    tables = {}
    for name, data in (("trials", trials), ("fixed", fixed), ("selection", selection),
                       ("shards", shards), ("oracles", oracles)):
        path = destination / f"{name}.csv"
        with path.open("x", newline="") as stream:
            writer = csv.DictWriter(stream, list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
        tables[path.name] = digest(path)
    record = dict(manifest=digest(ng.MANIFEST), source=ng.source(), summary=digest(Path(__file__)),
                  dags=len(oracles), searches=len(trials), statuses=Counter(r["status"] for r in trials),
                  queries=sum(r["queries"] for r in trials), cpu_s=fmean(r["cpu_s"] for r in trials)*len(trials),
                  warnings=sum(r["warning_count"] for r in trials), tables=tables)
    (destination / "summary.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run(args.raw, args.destination)
