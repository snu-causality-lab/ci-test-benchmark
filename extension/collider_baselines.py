"""Separate skeleton coverage from collider decisions on the v2.3.0 graph trials."""

import argparse
from collections import defaultdict
import csv
import gzip
from itertools import combinations
import json
from math import isclose
from pathlib import Path

import numpy as np

from extension import check_nonlinear_graphs as independent, nonlinear_graphs_summary as old
from extension.kci_dimension_summary import write
from extension.summarize_networks import digest, require


PLAN = old.PLAN
RESULTS = old.layers.ROOT / "results"
ORIGINAL = RESULTS / "nonlinear-graphs"
KCI = "kci_causal_learn"
KRR = "gcm_krr"


def triples(edges):
    neighbors = defaultdict(set)
    for a, b in edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    return {(a, v, b) for v, adjacent in neighbors.items() for a, b in combinations(sorted(adjacent), 2)
            if b not in neighbors[a]}


def marginal_edges(trace, alpha, nodes):
    pairs = [(a, b) for a, b, z, _ in trace if not z]
    require(pairs == list(combinations(range(nodes), 2)), "missing or out-of-order marginal query")
    return {(a, b) for a, b, z, p in trace if not z and p <= alpha}


def common_counts(true, colliders, methods):
    """Return TP, FP, TN and FN on exactly the same true unshielded triples."""
    common = true.intersection(*(u for u, _ in methods.values()))
    positive, negative = common & colliders, common - colliders
    labels = {m: calls for m, (_, calls) in methods.items()}
    labels.update(all=common, none=set())
    return {m: (len(positive & calls), len(negative & calls), len(negative - calls), len(positive - calls))
            for m, calls in labels.items()}


def divide(a, b):
    return np.divide(a, b, where=b > 0, out=np.full_like(a, np.nan, dtype=float))


def confusion(rows, ix):
    tp, fp, tn, fn = np.asarray(rows)[ix].sum(axis=1).T
    pos, neg = tp + fn, tn + fp
    recall, specificity = divide(tp, pos), divide(tn, neg)
    return dict(accuracy=divide(tp + tn, pos + neg), recall=recall, specificity=specificity,
                balanced_accuracy=(recall + specificity)/2, precision=divide(tp, tp + fp))


def limits(key, values):
    valid = values[1:][np.isfinite(values[1:])]
    lo, hi = np.quantile(valid, [.025, .975]) if len(valid) else (None, None)
    return {key: values[0] if np.isfinite(values[0]) else None, key + "_lo": lo, key + "_hi": hi}


def compare(actual, baseline, ix):
    """First index row is the observed DAGs. All remaining rows resample whole DAGs."""
    out, scores = {}, []
    for prefix, rows in (("", actual), ("baseline_", baseline)):
        pos, declared, tp = np.asarray(rows).T
        require(np.all(pos > 0) and np.all((0 <= tp) & (tp <= pos) & (tp <= declared)), "bad counts")
        mean = (2 * tp / (pos + declared))[ix].mean(axis=1)
        pooled = 2 * tp[ix].sum(axis=1) / (pos + declared)[ix].sum(axis=1)
        scores.append((mean, pooled))
        results = dict(true=pos.sum(), declared=declared.sum(), tp=tp.sum(), fp=(declared-tp).sum(),
                       precision=tp.sum() / declared.sum() if declared.sum() else None,
                       recall=tp.sum() / pos.sum(), mean_f1=mean[0], pooled_f1=pooled[0])
        out.update({prefix + k: v for k, v in results.items()})
    for j, key in enumerate(("mean_diff", "pooled_diff")):
        out.update(limits(key, scores[0][j] - scores[1][j]))
    return out


def records(path, pin=None):
    if pin is not None:
        require(digest(path) == pin, f"changed {path.name}")
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def read_graphs(raw, receipt):
    """Check each shard, replay first separators, and recover the marginal HSIC graph."""
    pins = records(ORIGINAL / "shards.csv", receipt["tables"]["shards.csv"])
    require(len(list(raw.glob("*.json.gz"))) == len(pins) == 864, "wrong shard count")
    truth, fits, marginal, training = {}, {}, {}, defaultdict(list)
    for j, (pin, task) in enumerate(zip(pins, old.ng.schedule(), strict=True)):
        path = raw / f"{j:04d}.json.gz"
        require(int(pin["shard"]) == j and digest(path) == pin["sha256"], "wrong input shard")
        with gzip.open(path) as f:
            item = json.load(f)
        require(item["data_sha256"] == pin["data_sha256"] and item["source"] == receipt["source"]
                and all(item[k] == v for k, v in task.items()), "different graph or sample")
        edges, colliders = target = independent.targets(item["nodes"], item["arcs"])
        gid, model, method = task["graph_id"], task["model"], task["method"]
        actual = (edges, triples(edges), colliders)
        require(truth.setdefault(gid, actual) == actual, "different DAG across methods or models")
        shared = {}
        for s, alpha in zip(item["searches"], PLAN["alphas"], strict=True):
            require(s["status"] == "ok" and s["alpha"] == alpha, "failed or unexpected search")
            outcome = independent.replay(s, item["nodes"], PLAN["depth"], PLAN["queries_per_search"], target, shared)
            if task["split"] == "training":
                training[model, method, alpha].append(outcome["adj_f1"])
                continue
            unshielded = triples(s["edges"])
            called = set(map(tuple, s["colliders"]))
            require(called <= unshielded, "invalid collider")
            fits[gid, model, method, alpha] = (unshielded, called)
            if method == KCI:
                stage = marginal_edges(s["trace"], alpha, item["nodes"])
                require(set(map(tuple, s["edges"])) <= stage, "new edge after order zero")
                marginal[gid, model, alpha] = stage, set(map(tuple, s["edges"]))
    chosen = {}
    for r in records(ORIGINAL / "selection.csv", receipt["tables"]["selection.csv"]):
        key = r["model"], r["method"]
        selected = max(PLAN["alphas"], key=lambda a: np.mean(training[(*key, a)]))
        require(selected == float(r["alpha"]), "different training choice")
        chosen[key] = selected
    return truth, fits, marginal, chosen


def collider_scores(ids, ix, truth, fits, chosen):
    previous = records(RESULTS / "collider-rules/checks/decomposition.csv")
    checks = {(r["model"], r["threshold"], float(r["alpha"]), r["method"]): r
              for r in previous if r["rule"] == "first"}
    baselines, common = [], []
    total = sum(len(truth[g][1]) for g in ids)
    positives = sum(len(truth[g][2]) for g in ids)
    for model in PLAN["models"]:
        for cutoff in [*PLAN["alphas"], None]:
            threshold = "fixed" if cutoff is not None else "selected"
            alpha = {m: cutoff if cutoff is not None else chosen[model, m] for m in PLAN["methods"]}
            first, all_calls, errors, restricted = (defaultdict(list) for _ in range(4))
            for g in ids:
                _, true, colliders = truth[g]
                methods = {m: fits[g, model, m, a] for m, a in alpha.items()}
                for m, (u, declared) in methods.items():
                    first[m].append((len(colliders), len(declared), len(declared & colliders)))
                    all_calls[m].append((len(colliders), len(u), len(u & colliders)))
                    errors[m].append((len(declared - true), len((declared & true) - colliders),
                                      len(colliders - u), len((colliders & u) - declared)))
                for m, counts in common_counts(true, colliders, methods).items():
                    restricted[m].append(counts)
            for m, a in alpha.items():
                row = dict(model=model, threshold=threshold, alpha=a, method=m, dags=len(ids),
                           true_unshielded=total, **compare(first[m], all_calls[m], ix))
                fields = ("fp_skeleton", "fp_orientation", "fn_skeleton", "fn_orientation")
                row.update(zip(fields, np.sum(errors[m], axis=0), strict=True))
                prior = checks.pop((model, threshold, a, m))
                require(all(row[k] == int(prior[k]) for k in ("true", "declared", "tp", "fp", *fields))
                        and isclose(row["mean_f1"], float(prior["mean_collider_f1"]), abs_tol=1e-12, rel_tol=0),
                        "historical collider counts changed")
                baselines.append(row)
            reference = confusion(restricted[KCI], ix)
            for m, rows in restricted.items():
                tp, fp, tn, fn = np.sum(rows, axis=0)
                n = tp + fp + tn + fn
                row = dict(model=model, threshold=threshold, alpha=alpha.get(m, cutoff), method=m, dags=len(ids),
                           nonempty=sum(sum(v) > 0 for v in rows), true_unshielded=total, true_colliders=positives,
                           common=n, positive=tp + fn, coverage=n/total, collider_coverage=(tp + fn)/positives,
                           tp=tp, fp=fp, tn=tn, fn=fn)
                scores = confusion(rows, ix)
                for key, values in scores.items():
                    row.update(limits(key, values))
                    if key in ("accuracy", "balanced_accuracy"):
                        row.update(limits("kci_minus_" + key, reference[key] - values))
                row["undefined_accuracy_draws"] = np.isnan(scores["accuracy"][1:]).sum()
                row["undefined_balanced_draws"] = np.isnan(scores["balanced_accuracy"][1:]).sum()
                common.append(row)
    require(not checks and len(baselines) == 48 and len(common) == 64, "missing comparisons")
    return baselines, common


def recover_count(true, tp, f1):
    """Recover the number of selected edges from positive, full-precision F1 and TP."""
    require(tp > 0 and f1 > 0, "no unique count")
    found = round(2 * tp / f1 - true)
    require(0 < tp <= min(found, true) and 2 * tp / (true + found) == f1, "inconsistent F1")
    return found


def hsic_scores(ids, ix, truth, marginal):
    records_hsic = records(RESULTS / "common-hsic/trials.csv",
                           "b5c6c7f6f5f248044cf6cc7f09ed71a3d41900430e190d87ab1a66c8afdde933")
    checks = {(int(r["graph_id"]), r["model"], float(r["alpha"]), r["method"]): r
              for r in records_hsic if r["split"] == "evaluation" and r["method"] in (KCI, KRR)}
    results = []
    for model in PLAN["models"]:
        for a in PLAN["alphas"]:
            baseline, final = [], defaultdict(list)
            for g in ids:
                edges = truth[g][0]
                stage, kci = marginal[g, model, a]
                size, initial_tp = len(edges), len(edges & stage)
                baseline.append((size, len(stage), initial_tp))
                for method in (KCI, KRR):
                    r = checks.pop((g, model, a, method))
                    tp = int(r["retained"])
                    found = recover_count(size, tp, float(r["adj_f1"]))
                    require(r["status"] == "ok" and size == int(r["true_edges"])
                            and initial_tp == size - int(r["lost_at_0"]) and tp <= initial_tp
                            and found - tp <= len(stage) - initial_tp, "inconsistent HSIC stage")
                    if method == KCI:
                        require((found, tp) == (len(kci), len(edges & kci)), "different KCI outputs")
                    final[method].append((size, found, tp))
            for method, rows in final.items():
                results.append(dict(model=model, alpha=a, method=method, baseline="hsic_only", dags=len(ids),
                                    **compare(rows, baseline, ix)))
    require(not checks and len(results) == 12, "missing HSIC comparisons")
    return results


def run(raw, output):
    require(not output.exists(), "use a fresh directory")
    receipt = json.loads((ORIGINAL / "summary.json").read_bytes())
    truth, fits, marginal, chosen = read_graphs(raw, receipt)
    ids = [g for g, task in enumerate(independent.graph_grid(PLAN)) if task["split"] == "evaluation"]
    resamples = old.resamples(PLAN["evaluation_per_density"], 2)
    require(len(ids) == 48 and resamples.shape == (4000, len(ids)), "wrong resampling plan")
    ix = np.vstack([np.arange(len(ids)), resamples])
    baselines, common = collider_scores(ids, ix, truth, fits, chosen)
    hsic = hsic_scores(ids, ix, truth, marginal)
    output.mkdir(parents=True)
    tables = {}
    for name, rows in (("baselines.csv", baselines), ("common.csv", common), ("hsic.csv", hsic)):
        write(output / name, rows)
        tables[name] = digest(output / name)
    report = dict(code_sha256=digest(Path(__file__)), manifest_sha256=digest(old.ng.MANIFEST),
                  prior_summary_sha256=digest(ORIGINAL / "summary.json"), shards_sha256=receipt["tables"]["shards.csv"],
                  decomposition_sha256=digest(RESULTS / "collider-rules/checks/decomposition.csv"),
                  hsic_sha256=digest(RESULTS / "common-hsic/trials.csv"), evaluation_graphs=len(ids),
                  searches_replayed=receipt["searches"], first_counts_checked=len(baselines),
                  hsic_scores_checked=len(hsic)*len(ids), resamples=len(resamples), new_ci_calls=0, tables=tables)
    (output / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Extracted v2.3.0 graph-raw directory")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.raw, args.output)
