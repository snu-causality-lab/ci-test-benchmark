"""Replay logged CI decisions and verify held-out PC-Stable scores without the runner."""

import argparse
from collections import Counter
import csv
from graphlib import TopologicalSorter
import gzip
from hashlib import sha256
from itertools import combinations
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import mean


MANIFEST = Path(__file__).resolve().parents[1] / "suites/nonlinear-graphs.json"
GRAPH_FIELDS = ("edges", "colliders", "separators", "queries_by_order")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def targets(nodes, arcs):
    """Recover the skeleton and unshielded colliders from the generating parent sets."""
    parents = {v: set() for v in range(nodes)}
    skeleton = set()
    for a, b, weight in arcs:
        edge = tuple(sorted((a, b)))
        require(type(a) is int and type(b) is int and 0 <= edge[0] < edge[1] < nodes
                and edge not in skeleton and isfinite(weight) and weight != 0, "invalid arc")
        parents[b].add(a)
        skeleton.add(edge)
    TopologicalSorter(parents).prepare()  # Reject directed cycles.
    colliders = {(a, v, b) for v, incoming in parents.items()
                 for a, b in combinations(sorted(incoming), 2) if (a, b) not in skeleton}
    return skeleton, colliders


def f1(actual, target):
    total = len(actual) + len(target)
    return 2 * len(actual & target) / total if total else 1.


def replay(row, nodes, depth, limit, target, shared):
    """Require the complete ordered trace or a prefix ending at the first failed request."""
    status, trace, alpha = row["status"], row["trace"], row["alpha"]
    require(status in ("ok", "QueryLimit", "method_error"), "unknown status")
    require((status == "method_error") == bool(row.get("error")), "missing or unexpected error")
    require(all((name in row) == (status == "ok") for name in GRAPH_FIELDS), "graph fields")
    out = dict(status=status, queries=len(trace), adj_f1=0., collider_f1=0.)
    adjacent = [set(range(nodes)) - {i} for i in range(nodes)]
    separators, counts, cursor = {}, [], 0
    for order in range(depth + 1):
        start = cursor
        removed = []
        for i, left in enumerate(adjacent):
            for j in sorted(v for v in left if i < v):
                right = adjacent[j]
                pool = sorted((left | right) - {i, j})
                for z in combinations(pool, order):
                    # A valid set must come entirely from one endpoint's frozen neighborhood.
                    if not (left.issuperset(z) or right.issuperset(z)):
                        continue
                    key = i, j, z
                    require(cursor < len(trace), f"truncated trace at {key}")
                    a, b, given, p = trace[cursor]
                    require((a, b, tuple(given)) == key, f"wrong query at {cursor}, expected {key}")
                    if p is None:
                        expected = "QueryLimit" if cursor == limit else "method_error"
                        require(cursor + 1 == len(trace) and status == expected, "failure mismatch")
                        return out
                    require(cursor < limit and type(p) in (int, float) and 0 <= p <= 1,
                            f"invalid response or budget exceeded at {key}")
                    previous = shared.setdefault(key, [])
                    for value, cutoff in previous:
                        require(abs(value - p) <= 1e-12 and
                                all((value > t) == (p > t) for t in (cutoff, alpha)),
                                f"inconsistent response across cutoffs at {key}")
                    previous.append((p, alpha))
                    cursor += 1
                    if p > alpha:
                        removed.append((i, j))
                        separators[i, j] = z
                        break
        counts.append(cursor - start)
        for i, j in removed:
            adjacent[i].remove(j)
            adjacent[j].remove(i)
    require(status == "ok" and cursor == len(trace), "unexpected termination or extra queries")
    require(row["queries_by_order"] == counts, "wrong calls by order")
    require(sorted(row["separators"]) == sorted([i, j, list(z)] for (i, j), z in separators.items()),
            "wrong first separating set")
    edges = {(i, j) for i, group in enumerate(adjacent) for j in group if i < j}
    colliders = {(i, v, j) for (i, j), z in separators.items()
                 for v in adjacent[i] & adjacent[j] if v not in z}
    for name, found in (("edges", edges), ("colliders", colliders)):
        require(sorted(map(tuple, row[name])) == sorted(found), f"wrong {name}")
    out.update(adj_f1=f1(edges, target[0]), collider_f1=f1(colliders, target[1]))
    return out


def graph_grid(plan):
    for nodes in plan["nodes"]:
        for density in plan["density"]:
            for split in ("training", "evaluation"):
                for rep in range(plan[split + "_per_density"]):
                    yield dict(nodes=nodes, density=density, split=split, rep=rep)


def read_trials(raw, plan, checksum, graphs):
    trials, seen_graphs, seen_data = {}, set(), set()
    shard, provenance = 0, None
    for gid, meta in enumerate(graphs):
        arcs = None
        for model in plan["models"]:
            sample = None
            for method in plan["methods"]:
                path = raw / f"{shard:04d}.json.gz"
                with gzip.open(path, "rt") as stream:
                    record = json.load(stream)
                expected = dict(meta, shard=shard, graph_id=gid, model=model, method=method,
                                manifest=checksum)
                require(all(record[k] == v for k, v in expected.items()), f"{path.name} off schedule")
                if provenance is None:
                    provenance = record["source"], record["versions"]
                require((record["source"], record["versions"]) == provenance, "source or version drift")
                if arcs is None:
                    arcs = record["arcs"]
                    target = targets(meta["nodes"], arcs)
                    identity = frozenset(map(tuple, arcs))
                    low, high = plan["edge_weight_range"]
                    require(identity and identity not in seen_graphs and
                            all(low <= abs(w) <= high for a, b, w in identity), "invalid or reused DAG")
                    seen_graphs.add(identity)
                require(arcs == record["arcs"], f"{path.name} unpaired DAG")
                if sample is None:
                    sample = record["data_sha256"]
                    require(len(sample) == 64 and set(sample) <= set("0123456789abcdef")
                            and sample not in seen_data, "invalid or reused sample")
                    seen_data.add(sample)
                require(sample == record["data_sha256"], f"{path.name} unpaired sample")
                shared = {}
                for alpha, row in zip(plan["alphas"], record["searches"], strict=True):
                    key = gid, model, method, alpha
                    require(row["alpha"] == alpha and key not in trials, f"unexpected trial {key}")
                    require(all(isfinite(row[k]) and row[k] >= 0 for k in ("wall_s", "cpu_s", "rss_mib"))
                            and row["warning_count"] >= 0, f"invalid resource data {key}")
                    try:
                        trials[key] = replay(row, meta["nodes"], plan["depth"],
                                             plan["queries_per_search"], target, shared)
                    except ValueError as err:
                        raise ValueError(f"{path.name} {key} {err}") from err
                shard += 1
    require(shard == len(list(raw.glob("*.json.gz"))), "extra trial shards")
    return trials


def choices(plan, graphs, trials):
    """Maximize training adjacency F1, preserving the listed cutoff order on ties."""
    train = [g for g, meta in enumerate(graphs) if meta["split"] == "training"]
    test = [g for g, meta in enumerate(graphs) if meta["split"] == "evaluation"]
    selected = {}
    for model in plan["models"]:
        for method in plan["methods"]:
            scores = {a: mean(trials[g, model, method, a]["adj_f1"] for g in train)
                      for a in plan["alphas"]}
            best = max(scores, key=scores.get)
            evaluated = [trials[g, model, method, best] for g in test]
            selected[model, method] = dict(alpha=best, training_adj_f1=scores[best],
                                           adj_f1=mean(t["adj_f1"] for t in evaluated),
                                           collider_f1=mean(t["collider_f1"] for t in evaluated))
    return selected


def compare(path, fields, expected):
    pending = dict(expected)
    convert = {"graph_id": int, "alpha": float}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            key = tuple(convert.get(k, str)(row[k]) for k in fields)
            require(key in pending, f"{path.name} unexpected or duplicate {key}")
            for name, value in pending.pop(key).items():
                got = row[name]
                ok = (isclose(float(got), value, abs_tol=1e-12, rel_tol=0)
                      if isinstance(value, float) else got == str(value))
                require(ok, f"{path.name} {key} {name} expected {value}, got {got}")
    require(not pending, f"{path.name} missing {len(pending)} rows")


def verify(raw, results, manifest=MANIFEST):
    contents = manifest.read_bytes()
    plan = json.loads(contents)
    graphs = list(graph_grid(plan))
    trials = read_trials(raw, plan, sha256(contents).hexdigest(), graphs)
    compare(results / "trials.csv", ("graph_id", "model", "method", "alpha"), trials)
    selected = choices(plan, graphs, trials)
    compare(results / "selection.csv", ("model", "method"), selected)
    return dict(graphs=len(graphs), searches=len(trials), choices=len(selected),
                queries=sum(t["queries"] for t in trials.values()),
                statuses=Counter(t["status"] for t in trials.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.raw, args.results), indent=2, sort_keys=True))
