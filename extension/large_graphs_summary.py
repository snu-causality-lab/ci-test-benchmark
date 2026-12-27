"""Verify PC-Stable traces and summarize held-out performance by paired graph."""

import argparse
from collections import defaultdict
import csv
from functools import lru_cache
import gzip
from hashlib import sha256
from itertools import combinations
import json
import math
from pathlib import Path
from statistics import mean, median

import numpy as np
from scipy.stats import chi2_contingency, chi2, norm, rankdata

from ci_benchmark.methods import run
from ci_benchmark.runner import data_digest
from extension.large_graphs import d_separation, oracles, population, requested, schedule, source_hash
from extension.summarize_networks import digest, graph_scores, require


SCORES = ("adj_f1", "collider_f1")
STATUSES = {"ok", "QueryLimit", "ArithmeticError", "LinAlgError", "ZeroDivisionError", "FloatingPointError"}


def reference(data, method, i, j, z):
    """Use the original adapters and SciPy's general contingency implementation."""
    if method == "pearson_stratified":
        parts = defaultdict(list)
        for x, y, given in zip(data[:, i], data[:, j], data[:, z], strict=True):
            parts[tuple(given)].append((x, y))
        stat, df = 0., 0
        for rows in parts.values():
            table = np.zeros((2, 2), dtype=int)
            for pair in rows:
                table[pair] += 1
            if min(*table.sum(axis=0), *table.sum(axis=1)) > 0:
                test = chi2_contingency(table, correction=False)
                stat += test.statistic
                df += test.dof
        return float(chi2.sf(stat, df)) if df else 1.
    if method == "normal_score_fisher_z":
        columns = [norm.ppf((rankdata(data[:, k]) - .5) / len(data)) for k in (i, j, *z)]
        values = np.column_stack(columns)
        return run("fisher_z", values[:, 0], values[:, 1], values[:, 2:], None)
    return run(method, data[:, i], data[:, j], data[:, z], None)


def replay(plan, data, row):
    """Reconstruct every complete graph without using the original search or collider routines."""
    p = data.shape[1]
    edges = set(combinations(range(p), 2))
    sep = {}
    checked, cursor = 0, 0
    values = row["pvalues"]
    require(len(row["queries_by_order"]) == row["depth"] + 1, "wrong number of search orders")
    for k, count in enumerate(row["queries_by_order"]):
        start = cursor
        remaining = set()
        adjacency = {v: set() for v in range(p)}
        for a, b in edges:
            adjacency[a].add(b)
            adjacency[b].add(a)
        for i, j in sorted(edges):
            choices = {s for v, other in [(j, i), (i, j)]
                       for s in combinations(sorted(adjacency[v] - {other}), k)}
            for z in sorted(choices):
                require(cursor < len(values), "truncated PC trace")
                value = values[cursor]
                if cursor in (start, start + count - 1):
                    expected = reference(data, row["method"], i, j, z)
                    require(math.isclose(expected, value, abs_tol=1e-9, rel_tol=1e-9)
                            and (expected > plan["alpha"]) == (value > plan["alpha"]),
                            f"reference disagreement at {(row['method'], i, j, z)}")
                    checked += 1
                cursor += 1
                if value > plan["alpha"]:
                    sep[i, j] = z
                    break
            else:
                remaining.add((i, j))
        edges = remaining
        require(cursor - start == count, "incorrect query count")
    require(cursor == len(values) and sorted(edges) == list(map(tuple, row["edges"])), "wrong skeleton")
    require(len(sep) == len(row["separators"])
            and sep == {(i, j): tuple(z) for i, j, z in row["separators"]}, "incorrect separating sets")
    adjacent = defaultdict(set)
    for i, j in edges:
        adjacent[i].add(j)
        adjacent[j].add(i)
    colliders = {(i, v, j) for (i, j), z in sep.items()
                 for v in (adjacent[i] & adjacent[j]) - set(z)}
    require(sorted(colliders) == list(map(tuple, row["colliders"])), "wrong collider set")
    return edges, colliders, sep, checked


def score(plan, row, data, skeleton, colliders, separate):
    require(row["status"] in STATUSES, "unrecognized search status")
    require(all(0 <= value <= 1 for value in row["pvalues"]), "invalid p-value")
    require(all(math.isfinite(row[k]) and row[k] >= 0 for k in ("wall_s", "cpu_s", "rss_mib")),
            "invalid resource measurement")
    queries = len(row["pvalues"])
    require(queries <= plan["queries_per_search"]
            and (row["status"] != "QueryLimit" or queries == plan["queries_per_search"]),
            "inconsistent query budget")
    out = {key: row[key] for key in ("model", "depth", "method", "status", "wall_s", "cpu_s", "rss_mib")}
    out.update(queries=queries, reference_checks=0, adj_f1=0., collider_f1=0.)
    if row["status"] != "ok":
        return out
    found, predicted, sep, checks = replay(plan, data, row)
    for name, estimated, target in (("adj", found, skeleton), ("collider", predicted, colliders)):
        f1, precision, recall, _ = graph_scores(estimated, target)
        out.update({name + "_f1": f1, name + "_precision": precision, name + "_recall": recall,
                    name + "_tp": len(estimated & target), name + "_fp": len(estimated - target),
                    name + "_fn": len(target - estimated)})
    out.update(reference_checks=checks, separators=len(sep), separators_on_true_edges=len(skeleton - found),
               invalid_separators_on_nonedges=sum(not separate(i, j, z) for (i, j), z in sep.items()
                                                  if (i, j) not in skeleton))
    return out


def verify_shard(task):
    plan, shard, meta, path, source, checksum = task
    rows, graphs = [], []
    weights, samples, motif = population(plan, shard, meta)
    directed = {(i, j) for i, j, _ in weights}
    skeleton, colliders, oracle = oracles(plan, meta["nodes"], directed, motif)
    separate = lru_cache(maxsize=100000)(d_separation(meta["nodes"], directed))
    hashes = {model: data_digest(data) for model, data in samples.items()}
    with gzip.open(path, "rt") as fh:
        header = json.loads(next(fh))
        require(header["meta"] == meta and header["shard"] == shard
                and header["manifest_sha256"] == checksum and header["source_sha256"] == source,
                "inconsistent graph trial input")
        require(header["data"] == hashes and list(map(tuple, header["weights"])) == weights
                and header["oracle"] == oracle, "unreproducible graph, draw or oracle result")
        for result in oracle:
            graphs.append(dict(meta, shard=shard, edges=len(skeleton), colliders=len(colliders), **result))
        for expected, line in zip(requested(plan), fh, strict=True):
            row = json.loads(line)
            require(expected == (row["model"], row["method"], row["depth"]), "wrong search order")
            model = row["model"]
            results = score(plan, row, samples[model], skeleton, colliders, separate)
            rows.append(dict(meta, shard=shard, host=header["host"], data_sha256=hashes[model], **results))
    separate.cache_clear()
    return rows, graphs


def verify_archive(manifest, plan, raw):
    from concurrent.futures import ProcessPoolExecutor
    import os

    rows, graphs = [], []
    grid = list(schedule(plan))
    paths = [raw / f"{i:03d}.json.gz" for i in range(len(grid))]
    require(set(raw.glob("*.json.gz")) == set(paths), "missing or unexpected graph shards")
    source, checksum = source_hash(), digest(manifest)
    tasks = [(plan, i, grid[i], path, source, checksum) for i, path in enumerate(paths)]
    workers = int(os.environ.get("CI_GRAPH_VERIFY_WORKERS", "1"))
    require(1 <= workers <= len(tasks), "invalid number of verification workers")
    if workers == 1:
        results = map(verify_shard, tasks)
    else:
        # Start the largest graphs first and restore manifest order before summarizing.
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = reversed(list(pool.map(verify_shard, reversed(tasks))))
    for samples, controls in results:
        rows.extend(samples)
        graphs.extend(controls)
    return rows, graphs, paths


def indices(plan, evaluation, p):
    """Sample the same graph IDs within each density for all comparisons."""
    rng = np.random.default_rng([plan["seed"], p, 501])
    draw = []
    for density in plan["density"]:
        group = [i for i, row in enumerate(evaluation) if row["density"] == density]
        require(len(group) == plan["evaluation_per_density"], "incomplete density stratum")
        draw.append(rng.choice(group, size=(plan["paired_resamples"], len(group))))
    return np.hstack(draw)


def paired(out, name, values, draws):
    out[name] = float(np.mean(values))
    lo, hi = np.quantile(np.asarray(values)[draws].mean(axis=1), [.025, .975])
    out[name + "_lo"], out[name + "_hi"] = float(lo), float(hi)


def describe(group):
    complete = [r for r in group if r["status"] == "ok"]
    out = dict(scheduled=len(group), completed=len(complete))
    for field in SCORES:
        out[field] = mean(r[field] for r in group)
    for field in ("adj_precision", "adj_recall", "collider_precision", "collider_recall",
                  "separators_on_true_edges", "invalid_separators_on_nonedges"):
        observed = [r[field] for r in complete if r.get(field) is not None]
        out[field] = mean(observed) if observed else None
        out[field + "_defined"] = len(observed)
    for field in ("wall_s", "cpu_s", "queries"):
        out["median_" + field] = median(r[field] for r in group)
    out["max_rss_mib"] = max(r["rss_mib"] for r in group)
    return out


def panels(plan, rows):
    lookup = {(r["shard"], r["model"], r["depth"], r["method"]): r for r in rows}
    grid = list(schedule(plan))
    require(len(lookup) == len(rows) == len(grid) * len(list(requested(plan))), "wrong trial grid")
    tables = {k: [] for k in ("recovery", "selection", "depth", "density")}
    for p in plan["nodes"]:
        train, target = ([i for i, r in enumerate(grid) if r["nodes"] == p and r["split"] == split]
                         for split in ("training", "evaluation"))
        draws = indices(plan, [grid[i] for i in target], p)
        for model, methods in plan["models"].items():
            default = methods[0]
            for depth in plan["max_orders"]:
                cell = dict(nodes=p, model=model, depth=depth)
                testing = {m: [lookup[i, model, depth, m] for i in target] for m in methods}
                training = {m: [lookup[i, model, depth, m] for i in train] for m in methods}
                values = {f: {m: np.array([r[f] for r in testing[m]]) for m in methods} for f in SCORES}
                for m in methods:
                    item = dict(cell, method=m, **describe(testing[m]))
                    for density in plan["density"]:
                        stratum = [r for r in testing[m] if r["density"] == density]
                        tables["density"].append(dict(cell, method=m, density=density, **describe(stratum)))
                    for f in SCORES:
                        paired(item, f + "_minus_default", values[f][m] - values[f][default], draws)
                    tables["recovery"].append(item)
                for rule in ("default", *SCORES):
                    chosen = default if rule == "default" else max(
                        methods, key=lambda m: mean(r[rule] for r in training[m]))
                    item = dict(cell, rule=rule, chosen=chosen, default=default, training_graphs=len(train),
                                test_graphs=len(target), completed=sum(r["status"] == "ok" for r in testing[chosen]))
                    for f in SCORES:
                        selected = values[f][chosen]
                        item[f] = float(selected.mean())
                        paired(item, f + "_minus_default", selected - values[f][default], draws)
                        paired(item, f + "_regret", np.max(list(values[f].values()), axis=0) - selected, draws)
                    tables["selection"].append(item)
            base, deep = plan["max_orders"]
            for m in methods:
                item = dict(nodes=p, model=model, method=m, lower_depth=base, higher_depth=deep)
                for f in SCORES:
                    change = [lookup[i, model, deep, m][f] - lookup[i, model, base, m][f] for i in target]
                    paired(item, f + "_change", change, draws)
                tables["depth"].append(item)
    return tables


def table_bytes(rows):
    from io import StringIO
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def summarize(manifest, raw, destination):
    require(not destination.exists(), "use a fresh destination")
    plan = json.loads(manifest.read_text())
    rows, graphs, paths = verify_archive(manifest, plan, raw)
    tables = dict(trials=rows, oracles=graphs, **panels(plan, rows))
    destination.mkdir(parents=True)
    outputs = {}
    for key, content in tables.items():
        path = destination / (key + ".csv")
        path.write_bytes(table_bytes(content))
        outputs[path.name] = digest(path)
    receipt = dict(manifest_sha256=digest(manifest), source_sha256=source_hash(),
                   summary_sha256=digest(Path(__file__)), outputs=outputs,
                   shards_sha256={p.name: digest(p) for p in paths}, trials=len(rows),
                   completed=sum(r["status"] == "ok" for r in rows),
                   reference_checks=sum(r["reference_checks"] for r in rows),
                   calls=sum(r["queries"] for r in rows))
    (destination / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(receipt["completed"], "completed out of", len(rows), "searches,", receipt["calls"], "CI queries")


def public_replay(manifest, directory):
    plan = json.loads(manifest.read_text())
    receipt = json.loads((directory / "receipt.json").read_text())
    require(digest(manifest) == receipt["manifest_sha256"], "manifest changed")
    for name, checksum in receipt["outputs"].items():
        require(digest(directory / name) == checksum, f"changed table {name}")
    with (directory / "trials.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        for k in ("nodes", "depth", "rep", "shard", "queries", "separators_on_true_edges",
                  "invalid_separators_on_nonedges"):
            row[k] = int(row[k]) if row.get(k) else None
        for k in (*SCORES, "adj_precision", "adj_recall", "collider_precision",
                  "collider_recall", "wall_s", "cpu_s", "rss_mib"):
            row[k] = float(row[k]) if row.get(k) else None
    for key, results in panels(plan, rows).items():
        expected = receipt["outputs"][key + ".csv"]
        require(sha256(table_bytes(results)).hexdigest() == expected, f"replay disagreement for {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    public_replay(args.manifest, args.directory)
    print("Reproduced all four held-out graph comparisons from trials.csv")
