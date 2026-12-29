"""Orient the archived first-separator PC-Stable results without new CI calls."""

import argparse
import csv
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from itertools import combinations, product
import json
from pathlib import Path

import numpy as np

from ci_benchmark import graph
from extension import balanced_graph as balanced, balanced_graph_scores as scores
from extension import check_nonlinear_graphs as old, cv_graph as cv, frequency, paired_archive, size_graph
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require


ROOT = frequency.ROOT / "results/frequency"
PLAN = balanced.PLAN
ISSUES = ("collider_conflict", "meek_conflict", "extra_collider", "cycle", "no_extension")
ARCHIVES = (
    ("frequency", "2.9.0", "", frequency, ("method",)),
    ("size-graph", "2.11.0", "size", size_graph, ("method", "alpha")),
    ("balanced-graph", "2.12.0", "balanced", balanced, ("n", "alpha")),
    ("cv-graph", "2.13.0", "cv", cv, ("alpha",)),
)


@dataclass
class Pattern:
    skeleton: set
    arrows: set
    conflicts: set
    issues: set

    @property
    def valid(self):
        return not self.issues


def edge(i, j):
    return (i, j) if i < j else (j, i)


def neighbors(skeleton):
    adj = {v: set() for pair in skeleton for v in pair}
    for i, j in skeleton:
        adj[i].add(j)
        adj[j].add(i)
    return adj


def extendible(skeleton, arrows, colliders):
    """Dor–Tarsi sink elimination with exactly the specified unshielded colliders."""
    if any((b, a) in arrows for a, b in arrows) or graph._colliders(skeleton, edges=arrows) != colliders:
        return False
    adj = neighbors(skeleton)
    children = {a: {b for b in adj[a] if (a, b) in arrows} for a in adj}
    lines = {a: {b for b in adj[a] if (a, b) not in arrows and (b, a) not in arrows} for a in adj}
    remaining = set(adj)
    while remaining:
        for v in sorted(remaining):
            if children[v] & remaining:
                continue
            incident = adj[v] & remaining
            if all(incident - {u} <= adj[u] for u in lines[v] & remaining):
                remaining.remove(v)
                break
        else:
            return False
    return True


def meek(adj, arrows, lines):
    """Simultaneous proposals for observational Meek rules R1–R3."""
    parents = {b: {a for a in adj[b] if (a, b) in arrows} for b in adj}

    def compelled(a, b):
        if parents[a] - adj[b]:  # c -> a -- b, c and b nonadjacent
            return True
        if any((a, c) in arrows for c in parents[b]):  # a -> c -> b
            return True
        # a -- c -> b and a -- d -> b, c and d nonadjacent
        into_b = [c for c in parents[b] if edge(a, c) in lines]
        return any(d not in adj[c] for c, d in combinations(into_b, 2))

    return {(a, b) for i, j in lines for a, b in ((i, j), (j, i)) if compelled(a, b)}


def orient(skeleton, colliders):
    """Keep conflicting requests unresolved and verify valid patterns by extension feasibility."""
    skeleton, colliders = set(skeleton), set(colliders)
    adj = neighbors(skeleton)
    require(all(i < j for i, j in skeleton) and all(
        i < j and (i, j) not in skeleton and {i, j} <= adj.get(v, set()) for i, v, j in colliders),
        "invalid unshielded triple or skeleton")
    seeds = {(u, b) for a, b, c in colliders for u in (a, c)}
    arrows, conflicts, issues = set(), set(), set()
    lines, batch, stage = skeleton.copy(), seeds, "collider_conflict"
    while batch:
        for a, b in batch:
            lines.discard(edge(a, b))
            if (b, a) in batch:
                issues.add(stage)
                conflicts.add(edge(a, b))
            else:
                arrows.add((a, b))
        batch, stage = meek(adj, arrows, lines), "meek_conflict"
    if graph._colliders(skeleton, edges=arrows) - colliders:
        issues.add("extra_collider")
    try:
        TopologicalSorter({v: {u for u in adj[v] if (u, v) in arrows} for v in adj}).prepare()
    except CycleError:
        issues.add("cycle")
    if extendible(skeleton, seeds, colliders):
        require(not issues, "Meek conflict on an extendible collider pattern")
        # Determine every compelled direction independently. Test the original
        # collider constraints plus one forced direction, without the Meek output.
        for i, j in skeleton:
            for a, b in ((i, j), (j, i)):
                possible = extendible(skeleton, seeds | {(a, b)}, colliders)
                require(possible == ((b, a) not in arrows), "Meek and extension directions disagree")
    elif not issues:
        issues.add("no_extension")
    return Pattern(skeleton, arrows, conflicts, issues)


def distance(estimate, truth):
    """One edit per unordered pair with a different state, including an edge reversal."""
    require(truth.valid, "invalid target orientation")
    shared = estimate.skeleton & truth.skeleton
    missing = len(truth.skeleton - estimate.skeleton)
    extra = len(estimate.skeleton - truth.skeleton)
    directed = {edge(*arc) for arc in estimate.arrows}
    target = {edge(*arc) for arc in truth.arrows}
    reverse = sum((b, a) in truth.arrows for a, b in estimate.arrows)
    line_arrow = len((shared & (target ^ directed)) - estimate.conflicts)
    ambiguous = len(shared & estimate.conflicts)
    adjacency = missing + extra
    marks = adjacency + reverse + line_arrow + ambiguous
    require(adjacency <= marks <= adjacency + len(shared), "invalid pair distance")
    # For invalid patterns, allow every mark on the observed skeleton in the
    # sensitivity bounds. No assignment of repaired directions is made.
    return dict(missing=missing, extra=extra, skeleton_shd=adjacency, reversed=reverse,
                line_arrow=line_arrow, shared_conflicts=ambiguous, mark_shd=marks,
                invalid=int(not estimate.valid), cpdag_shd=marks if estimate.valid else None,
                lower=marks if estimate.valid else adjacency,
                upper=marks if estimate.valid else adjacency + len(shared))


def trial(record, result, expected, target, pattern, shared):
    require(result["status"] == "ok", "missing archived search")
    metrics = old.replay(result, record["nodes"], frequency.ng.PLAN["depth"],
                         frequency.ng.PLAN["queries_per_search"], target, shared)
    require(all(str(x) == expected[k] for k, x in metrics.items()), "different archived scores")
    skeleton = set(map(tuple, result["edges"]))
    separators = {(i, j): tuple(z) for i, j, z in result["separators"]}
    colliders = graph._colliders(skeleton, sepsets=separators)
    require(colliders == set(map(tuple, result["colliders"])), "different collider decisions")
    estimate = orient(skeleton, colliders)
    return dict(graph_id=record["graph_id"], density=record["density"], method=record["method"],
                n=record.get("n", PLAN["prefix"]), omega=record["omega"], alpha=result["alpha"],
                adj_f1=metrics["adj_f1"], collider_f1=metrics["collider_f1"],
                true_arrows=len(pattern.arrows), arrows=len(estimate.arrows), conflicts=len(estimate.conflicts),
                **{name: int(name in estimate.issues) for name in ISSUES}, **distance(estimate, pattern))


def load(archives):
    """Read only pinned records. The parent studies' numerical CI probes are not called."""
    rows, targets, samples, pins = [], {}, {}, {}
    for name, version, subdir, module, order in ARCHIVES:
        path = archives / f"{name}-v{version}.tar.gz"
        receipt = json.loads((ROOT/subdir/"summary.json").read_bytes())
        pins[path.name] = digest(path)
        require(pins[path.name] == receipt["archive_sha256"], "wrong archive")
        table = ROOT/subdir/"trials.csv"
        require(digest(table) == receipt["tables"]["trials.csv"], "changed trial scores")
        with table.open(newline="") as f:
            expected = {(int(r.get("n", PLAN["prefix"])), int(r["graph_id"]), float(r["omega"]),
                         r["method"], float(r["alpha"])): r for r in csv.DictReader(f)
                        if r["split"] == PLAN["split"] and float(r["omega"]) in PLAN["omega"]
                        and float(r["alpha"]) in PLAN["alpha"]}
        tasks = sorted(enumerate(module.schedule()), key=lambda it: tuple(
            it[1][k] for k in ("graph_id", "omega", *order)))

        def extract(read, emit, *, results=None):
            current = None
            for i, t in tasks:
                payload = read(f"{name}/{i:04d}.json.gz")
                if t["split"] != PLAN["split"] or t["omega"] not in PLAN["omega"]:
                    continue
                r = paired_archive.graph_payload(payload, i)
                require(r["shard"] == i and all(t[k] == r[k] for k in t) and
                        all(r[k] == receipt[k] for k in ("source", "manifest")), "changed graph header")
                g, w, n, m = t["graph_id"], t["omega"], t.get("n", PLAN["prefix"]), t["method"]
                if g not in targets:
                    target = old.targets(t["nodes"], r["arcs"])
                    truth = orient(*target)
                    require(truth.valid and truth.arrows <= {(a, b) for a, b, _ in r["arcs"]}, "invalid DAG class")
                    targets[g] = r["arcs"], target, truth
                arcs, target, truth = targets[g]
                fingerprint = r["data_sha256"]
                require(r["arcs"] == arcs and samples.setdefault((g, w, n), fingerprint) == fingerprint
                        and r.get("prefix_sha256", fingerprint) == samples[g, w, PLAN["prefix"]],
                        "mismatched graph or observations")
                if current != (g, w, n, m):
                    current, shared = (g, w, n, m), {}
                for result in r["searches"] if "searches" in r else [r["search"]]:
                    a = result["alpha"]
                    if a in PLAN["alpha"]:
                        prior = expected.pop((n, g, w, m, a))
                        rows.append(trial(r, result, prior, target, truth, shared))

        paired_archive.verify_archive(path, extract)
        require(not expected, "missing archived scores")
    require(len(rows) == 1344 and len(targets) == 48 and len(set(samples.values())) == 192,
            "incomplete graph comparison")
    return rows, pins


def interval(values):
    if np.ptp(values) == 0:
        return None, None
    return scores.prior.base.comparison(values)


def pair(left, right, draws):
    """Keep all paired graphs for validity, mark discrepancies and sensitivity bounds."""
    a, b = (np.array([r["cpdag_shd"] for r in rows], dtype=float) for rows in (left, right))
    joint = np.isfinite(a) & np.isfinite(b)
    n = int(joint.sum())
    denom = joint[draws].sum(axis=1)
    delta = np.where(joint, a-b, 0.)
    low, high = interval(delta[draws].sum(axis=1)/denom) if denom.all() else (None, None)
    row = dict(graphs=len(left), both_valid=n, left_only_valid=int(np.isfinite(a).sum())-n,
               right_only_valid=int(np.isfinite(b).sum())-n,
               neither_valid=int(np.count_nonzero(~np.isfinite(a) & ~np.isfinite(b))),
               empty_draws=int((denom == 0).sum()), left_cpdag_shd=a[joint].mean() if n else None,
               right_cpdag_shd=b[joint].mean() if n else None, cpdag_shd=delta.sum()/n if n else None,
               cpdag_shd_lo=low, cpdag_shd_hi=high)
    for k in ("skeleton_shd", "mark_shd", "invalid", "lower", "upper"):
        other = {"lower": "upper", "upper": "lower"}.get(k, k)
        diff = np.array([x[k] - y[other] for x, y in zip(left, right, strict=True)])
        row[k] = diff.mean()
        row[k+"_lo"], row[k+"_hi"] = interval(diff[draws].mean(axis=1))
    return row


def fixed(rows):
    valid = [r["cpdag_shd"] for r in rows if not r["invalid"]]
    counts = {k: sum(r[k] for r in rows) for k in ("invalid", *ISSUES)}
    means = {k: np.mean([r[k] for r in rows]) for k in (
        "adj_f1", "collider_f1", "skeleton_shd", "missing", "extra", "reversed",
        "line_arrow", "shared_conflicts", "mark_shd", "lower", "upper")}
    return dict(graphs=len(rows), valid=len(valid), **counts, **means,
                cpdag_shd=np.mean(valid) if valid else None)


def analyze(rows):
    graphs = scores.prior.graph_ids()
    by_key = {(r["n"], r["omega"], r["alpha"], r["method"], r["graph_id"]): r for r in rows}
    require(len(by_key) == len(rows), "duplicate orientation")
    draws = scores.prior.base.resamples(frequency.ng.PLAN["evaluation_per_density"], 2)
    require(draws.shape == (PLAN["bootstrap"], len(graphs)), "wrong resampling design")
    strata = [d for d in frequency.ng.PLAN["density"] for _ in range(frequency.ng.PLAN["evaluation_per_density"])]
    summaries, contrasts, mark_differences = [], [], []
    for n, w, a in product(scores.prior.SIZES, PLAN["omega"], PLAN["alpha"]):
        meta = dict(n=n, omega=w, alpha=a)
        methods = list(scores.METHODS)
        pairs = list(scores.PAIRS)
        if n == PLAN["prefix"]:
            methods.append(cv.METHOD)
            pairs.extend((cv.METHOD, m) for m in cv.PLAN["comparators"])
        cells = {}
        for m in methods:
            cells[m] = [by_key.pop((n, w, a, m, g)) for g in graphs]
            require([r["density"] for r in cells[m]] == strata, "unpaired density")
            summaries.append(dict(meta, method=m, **fixed(cells[m])))
        for m, k in pairs:
            contrasts.append(dict(meta, left=m, right=k, **pair(cells[m], cells[k], draws)))
            mark_differences.append([x["mark_shd"] - y["mark_shd"] for x, y in zip(cells[m], cells[k])])
    require(not by_key and len(contrasts) == 36, "wrong orientation panel")
    # Every archived graph supplies a mark discrepancy. A simultaneous interval
    # for these descriptive scores makes no claim about validity of the output.
    bands = scores.prior.fixed_alpha.bands(np.asarray(mark_differences), draws)
    for row, (mu, lo, hi) in zip(contrasts, zip(*bands), strict=True):
        require(row["mark_shd"] == mu, "different mean mark discrepancy")
        row.update(mark_simultaneous_lo=lo if lo < hi else None, mark_simultaneous_hi=hi if lo < hi else None)
    return dict(trials=rows, fixed=summaries, contrasts=contrasts)


def main(archives, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh directory")
    rows, pins = load(archives)
    tables = analyze(rows)
    output.mkdir(parents=True)
    for key, table in tables.items():
        write(output/f"{key}.csv", table)
    files = (graph, old, paired_archive, scores, scores.prior, scores.prior.base, scores.prior.fixed_alpha)
    record = dict(archives=pins, analysis=digest(Path(__file__)), bootstrap=PLAN["bootstrap"],
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in files},
                  searches=len(rows), new_ci_calls=0, valid=sum(1-r["invalid"] for r in rows),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(record, indent=2, sort_keys=True)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing orientation results")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
