"""Replay collider calls on held-out graphs and partition errors by the local skeleton."""

import argparse
from collections import defaultdict
import csv
import gzip
from hashlib import sha256
from itertools import combinations
import json
from math import isfinite
from pathlib import Path
from statistics import mean, median

from extension import check_nonlinear_graphs as pc
from extension.check_nonlinear_graphs import require


ROOT = pc.MANIFEST.parent.parent
MANIFEST = ROOT / "suites/collider-rules.json"
PRIOR = ROOT / "results/nonlinear-graphs"
FIELDS = ("true", "declared", "tp", "fp", "fn", "fp_skeleton", "fp_orientation",
          "fn_skeleton", "fn_orientation", "fn_ambiguous", "ambiguous")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def neighbors(edges):
    groups = defaultdict(set)
    for i, j in edges:
        groups[i].add(j)
        groups[j].add(i)
    return groups


def triples(edges):
    """Find endpoint pairs with a common neighbor and no direct edge."""
    adj = neighbors(edges)
    return {(i, v, j) for i, j in combinations(sorted(adj), 2) if j not in adj[i]
            for v in adj[i] & adj[j]}


def queries(edges, depth):
    adj = neighbors(edges)
    for i, j in sorted({(i, j) for i, _, j in triples(edges)}):
        pool = sorted(adj[i] | adj[j])
        for order in range(depth + 1):
            for z in combinations(pool, order):
                if adj[i].issuperset(z) or adj[j].issuperset(z):
                    yield i, j, z


def majority(prior, record, depth):
    """Rebuild all votes, including ties when neither endpoint yields any separator."""
    edges = set(map(tuple, prior["edges"]))
    cache = {(i, j, tuple(z)): p for i, j, z, p in prior["trace"]}
    margins = defaultdict(int)
    adj = neighbors(edges)
    extra, failed = 0, False
    for key, answer in zip(queries(edges, depth), record["trace"], strict=True):
        i, j, z, p = answer
        require((i, j, tuple(z)) == key, "unexpected majority query")
        if key in cache:
            require(p == cache[key], "cached p-value changed")
        else:
            extra += 1
        if p is None:
            failed = True
            continue
        require(type(p) in (float, int) and 0 <= p <= 1, "invalid majority p-value")
        if p > prior["alpha"]:
            for v in adj[i] & adj[j]:
                margins[i, v, j] += -1 if v in z else 1
    require(record["extra"] == extra, "wrong number of additional calls")
    require(record["status"] == ("method_error" if failed else "ok"), "wrong orientation status")
    if failed:
        require(record["colliders"] == record["ambiguous"] == [], "scores after failed orientation")
        return None, None
    unshielded = triples(edges)
    declared = {t for t in unshielded if margins[t] > 0}
    ambiguous = {t for t in unshielded if margins[t] == 0}
    for field, found in (("colliders", declared), ("ambiguous", ambiguous)):
        require(list(map(tuple, record[field])) == sorted(found), f"incorrect majority {field}")
    return declared, ambiguous


def decompose(target, fitted, declared, ambiguous):
    """A shared unshielded triple has both incident edges and no endpoint edge in both graphs."""
    if declared is None:
        return dict.fromkeys(FIELDS) | dict(collider_f1=0.)
    edges, truth = target
    actual, estimated = triples(edges), triples(fitted)
    require(truth <= actual and declared | ambiguous <= estimated and not declared & ambiguous,
            "invalid triple classification")
    fp, fn = declared - truth, truth - declared
    return dict(true=len(truth), declared=len(declared), tp=len(truth & declared),
                fp=len(fp), fn=len(fn), fp_skeleton=len(fp - actual), fp_orientation=len(fp & actual),
                fn_skeleton=len(fn - estimated), fn_orientation=len((fn & estimated) - ambiguous),
                fn_ambiguous=len(fn & ambiguous), ambiguous=len(ambiguous),
                collider_f1=pc.f1(declared, truth))


def pool(rows):
    """Pool counts over completed graphs and keep failures at zero in mean F1."""
    completed = [r for r in rows if r["status"] == "ok"]
    counts = {k: sum(r[k] for r in completed) for k in FIELDS}
    tp = counts["tp"]
    require(counts["declared"] - tp == counts["fp"] == counts["fp_skeleton"] + counts["fp_orientation"]
            and counts["true"] - tp == counts["fn"] ==
            counts["fn_skeleton"] + counts["fn_orientation"] + counts["fn_ambiguous"], "unbalanced counts")
    return dict(scheduled=len(rows), completed=len(completed), **counts,
                pooled_precision=tp / counts["declared"] if counts["declared"] else None,
                pooled_recall=tp / counts["true"] if counts["true"] else None,
                mean_collider_f1=mean(r["collider_f1"] for r in rows))


def aggregate(rows, pairs):
    groups = defaultdict(list)
    for row in rows:
        key = row["model"], row["method"], row["alpha"], row["rule"]
        if row["rule"] == "first":
            groups[(*key, "fixed")].append(row)
        if row["selected"]:
            groups[(*key, "selected")].append(row)
    for (model, method, alpha, rule, threshold), group in groups.items():
        require(len(group) == len({r["graph_id"] for r in group}) == pairs, "incomplete evaluation")
        yield dict(model=model, method=method, alpha=alpha, rule=rule, threshold=threshold, **pool(group))


def score_fields(prior, new, truth, declared, ambiguous):
    """Choose the minimum (order, subset) among all final-neighborhood separators."""
    unshielded = triples(set(map(tuple, prior["edges"])))
    fields = dict(status=new["status"], true=len(truth), triples=len(unshielded),
                  queries=len(new["trace"]), extra=new["extra"], warnings=new["warning_count"],
                  cpu_s=new["cpu_s"], wall_s=new["wall_s"], rss_mib=new["rss_mib"],
                  ambiguous="", no_separator="")
    first = set()
    if declared is not None:
        separators = defaultdict(set)
        for i, j, z, value in new["trace"]:
            if value > prior["alpha"]:
                separators[i, j].add((len(z), tuple(z)))
        minima = {pair: min(bank)[1] for pair, bank in separators.items()}
        first = {(i, v, j) for i, v, j in unshielded
                 if (i, j) in minima and v not in minima[i, j]}
        fields.update(ambiguous=len(ambiguous),
                      no_separator=sum((i, j) not in minima for i, _, j in unshielded))
    for name, calls in (("original", set(map(tuple, prior["colliders"]))),
                        ("final_first", first), ("majority", declared or set())):
        fields[name + "_tp"] = len(calls & truth)
        fields[name + "_declared"] = len(calls)
        fields[name + "_f1"] = pc.f1(calls, truth)
    return fields


def verify_tables(directory, checks, design):
    """Recompute every per-graph field and both density-stratified paired intervals."""
    import numpy as np

    pc.compare(directory / "trials.csv", ("graph_id", "model", "method"), checks)
    groups = defaultdict(list)
    for (gid, model, method), fields in sorted(checks.items()):
        groups[model, method].append(fields)
    rng = np.random.default_rng(design["seed"])
    n = design["pairs"] // 2
    draws = {d: rng.integers(n, size=(design["bootstrap"], n)) for d in ("sparse", "dense")}
    expected = {}
    for key, rows in groups.items():
        complete = [r for r in rows if r["status"] == "ok"]
        item = dict(alpha=rows[0]["alpha"], graphs=len(rows), complete=len(complete),
                    extra=sum(r["extra"] for r in rows), median_extra_s=median(r["wall_s"] for r in rows))
        for name in ("triples", "ambiguous", "no_separator"):
            item[name] = sum(r[name] for r in complete)
        for rule in ("original", "final_first", "majority"):
            tp = sum(r[rule + "_tp"] for r in rows)
            calls = sum(r[rule + "_declared"] for r in rows)
            item[rule + "_precision"] = tp / calls if calls else ""
            item[rule + "_recall"] = tp / sum(r["true"] for r in rows)
            item[rule + "_f1"] = mean(r[rule + "_f1"] for r in rows)
            if rule == "majority":
                continue
            name = "majority_minus_" + rule
            item[name] = mean(r["majority_f1"] - r[rule + "_f1"] for r in rows)
            paired = np.zeros(design["bootstrap"])
            for density, indices in draws.items():
                values = [r["majority_f1"] - r[rule + "_f1"] for r in rows if r["density"] == density]
                require(len(values) == n, "unbalanced density strata")
                paired += np.asarray(values)[indices].mean(axis=1) / 2
            item[name + "_lo"], item[name + "_hi"] = map(float, np.percentile(paired, [2.5, 97.5]))
        expected[key] = item
    pc.compare(directory / "scores.csv", ("model", "method"), expected)
    return {file: digest(directory / file) for file in ("trials.csv", "scores.csv")}


def verify(original, orientations, destination, scores=None):
    require(not destination.exists(), "choose a fresh output directory")
    plan, design = json.loads(pc.MANIFEST.read_bytes()), json.loads(MANIFEST.read_bytes())
    for name in ("shards", "selection"):
        require(digest(PRIOR / f"{name}.csv") == design[name + "_sha256"], "original table changed")
    with (PRIOR / "shards.csv").open(newline="") as f:
        checksums = {int(r["shard"]): r["sha256"] for r in csv.DictReader(f)}
    graphs = list(pc.graph_grid(plan))
    trials = pc.read_trials(original, plan, digest(pc.MANIFEST), graphs)
    choices = pc.choices(plan, graphs, trials)
    pc.compare(PRIOR / "selection.csv", ("model", "method"), choices)
    source, manifest = digest(ROOT / "extension/collider_rules.py"), digest(MANIFEST)
    rows, seen, checks = [], set(), {}
    n_queries, n_extra = 0, 0
    for shard, checksum in checksums.items():
        name = f"{shard:04d}.json.gz"
        require(digest(original / name) == checksum, f"original shard changed {name}")
        with gzip.open(original / name, "rt") as f:
            record = json.load(f)
        gid, model, method = record["graph_id"], record["model"], record["method"]
        if graphs[gid]["split"] != "evaluation":
            continue
        target = pc.targets(record["nodes"], record["arcs"])
        for search in record["searches"]:
            alpha = search["alpha"]
            selected = alpha == choices[model, method]["alpha"]
            meta = dict(graph_id=gid, density=graphs[gid]["density"], model=model, method=method,
                        alpha=alpha, selected=selected)
            fitted = set(map(tuple, search.get("edges", [])))
            called = set(map(tuple, search["colliders"])) if search["status"] == "ok" else None
            first = decompose(target, fitted, called, set())
            rows.append(dict(meta, rule="first", status=search["status"], **first))
            trial = trials[gid, model, method, alpha]
            if called is not None:
                trial.update(collider_true=first["true"], collider_found=first["declared"],
                             collider_correct=first["tp"], adj_true=len(target[0]), adj_found=len(fitted),
                             adj_correct=len(target[0] & fitted))
            if not selected:
                continue
            require(called is not None, "majority requires a complete selected skeleton")
            seen.add(name)
            with gzip.open(orientations / name, "rt") as f:
                new = json.load(f)
            expected = dict(shard=shard, graph_id=gid, method=method, model=model, alpha=alpha,
                            original=checksum, manifest=manifest, source=source)
            require(all(new[k] == v for k, v in expected.items()), f"invalid majority input {name}")
            require(all(isfinite(new[k]) and new[k] >= 0 for k in
                        ("cpu_s", "wall_s", "rss_mib", "warning_count")), "invalid resources")
            declared, ambiguous = majority(search, new, design["depth"])
            if scores is not None:
                fields = score_fields(search, new, target[1], declared, ambiguous)
                checks[gid, model, method] = dict(fields, alpha=alpha, density=graphs[gid]["density"])
            rows.append(dict(meta, rule="majority", status=new["status"],
                             **decompose(target, fitted, declared, ambiguous)))
            n_queries += len(new["trace"])
            n_extra += new["extra"]
    require(len(seen) == design["pairs"] * len(choices) and
            seen == {p.name for p in orientations.glob("*.json.gz")}, "incorrect majority shard set")
    pc.compare(PRIOR / "trials.csv", ("graph_id", "model", "method", "alpha"), trials)
    table = list(aggregate(rows, design["pairs"]))
    curved = [r for r in rows if r["model"] == "curved" and r["method"] == "kci_causal_learn"
              and r["rule"] == "first" and r["alpha"] == .1]
    example, = [r for r in curved if r["graph_id"] == 12]
    report = dict(manifest=manifest, verifier=digest(Path(__file__)), source=source,
                  original_searches=len(trials), majority_searches=len(seen), majority_queries=n_queries,
                  additional_calls=n_extra, curved_kci_first_alpha_010=pool(curved), graph_12=example)
    if scores is not None:
        report["verified_tables"] = verify_tables(scores, checks, design)
    destination.mkdir(parents=True)
    for filename, data in (("by-graph.csv", rows), ("decomposition.csv", table)):
        with (destination / filename).open("x", newline="") as f:
            writer = csv.DictWriter(f, list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
    text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    (destination / "summary.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("majority", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--scores", type=Path, help="Directory with majority trials.csv and scores.csv")
    args = parser.parse_args()
    verify(args.original, args.majority, args.destination, args.scores)
