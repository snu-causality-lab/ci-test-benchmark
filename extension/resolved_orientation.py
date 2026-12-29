"""Resolve first-separator conflicts on the archived skeletons, without further CI calls."""
import argparse
import csv
from dataclasses import dataclass
from itertools import combinations, product
import json
from pathlib import Path

import numpy as np

from extension import frequency_orientation as strict
from extension.frequency_orientation import PLAN, ROOT, edge, graph, old, paired_archive, scores
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require


DESIGN = ROOT.parents[1]/"docs/resolved-orientation-plan.md"
ORIGINAL = ROOT/"orientation"
PRIORITIES = ("smallest", "largest")
KEY = ("n", "omega", "alpha", "method", "graph_id")
MEANS = ("adj_f1", "original_collider_f1", "collider_f1", "opposing_edges", "dropped", "added",
         "changed", "skeleton_shd", "reversed", "line_arrow", "orientation_errors", "cpdag_shd")
PRECISION = {
    "adj_precision": ("adj_tp", "adjacencies"),
    "original_collider_precision": ("original_collider_tp", "requested"),
    "collider_precision": ("collider_tp", "colliders"),
    "arrow_precision": ("arrow_tp", "arrows"),
}


@dataclass
class Resolution:
    order: tuple
    arcs: set
    colliders: set
    cost: int
    pattern: strict.Pattern


def resolve(nodes, skeleton, requested, priority):
    """Choose a sink that changes the fewest previously undecided triples."""
    require(priority in PRIORITIES, "unknown tie priority")
    remaining = set(range(nodes))
    require(all(0 <= i < j < nodes for i, j in skeleton), "invalid skeleton")
    adj = strict.neighbors(skeleton)
    active = {(i, v, j) for v, incident in adj.items() for i, j in combinations(sorted(incident), 2)
              if (i, j) not in skeleton}
    require(requested <= active, "invalid collider triple")
    order, arcs, cost = [], set(), 0
    while remaining:
        charge = dict.fromkeys(remaining, 0)
        for i, v, j in active:
            if (i, v, j) in requested:
                charge[i] += 1
                charge[j] += 1
            else:
                charge[v] += 1
        sink = min(remaining, key=lambda i: (charge[i], i if priority == "smallest" else -i))
        cost += charge[sink]
        order.append(sink)
        arcs.update((u, sink) for u in adj.get(sink, set()) & remaining)
        remaining.remove(sink)
        active = {q for q in active if sink not in q}
    # Rebuild the skeleton and triples from the acyclic extension independently
    # of the local decisions. Retain only compelled arrows in the scored CPDAG.
    rebuilt, colliders = old.targets(nodes, [(i, j, 1.) for i, j in arcs])
    require(rebuilt == skeleton and len(colliders ^ requested) == cost, "changed skeleton or incorrect cost")
    pattern = strict.orient(rebuilt, colliders)
    require(pattern.valid and pattern.arrows <= arcs, "invalid resolved CPDAG")
    return Resolution(tuple(order), arcs, colliders, cost, pattern)


def trial(meta, nodes, search, target, truth, previous, shared):
    """Check the original decisions, then score both label priorities against the same target."""
    result = old.replay(search, nodes, strict.frequency.ng.PLAN["depth"],
                        strict.frequency.ng.PLAN["queries_per_search"], target, shared)
    require(result["status"] == "ok" and previous["density"] == meta["density"]
            and all(str(result[k]) == previous[k] for k in ("adj_f1", "collider_f1")),
            "previous scores changed")
    skeleton = set(map(tuple, search["edges"]))
    separators = {(i, j): tuple(z) for i, j, z in search["separators"]}
    requested = graph._colliders(skeleton, sepsets=separators)
    require(requested == set(map(tuple, search["colliders"])), "different triple decisions")
    original = strict.orient(skeleton, requested)
    scores_before = strict.distance(original, truth)
    require(all(str(value if value is not None else "") == previous[k] for k, value in scores_before.items()),
            "previous pattern changed")
    directions = {(x, b) for a, b, c in requested for x in (a, c)}
    opposing = {edge(i, j) for i, j in directions if (j, i) in directions}
    answers = [resolve(nodes, skeleton, requested, priority) for priority in PRIORITIES]
    sensitive = int(answers[0].pattern != answers[1].pattern)
    for priority, answer in zip(PRIORITIES, answers, strict=True):
        new, pattern = answer.colliders, answer.pattern
        if original.valid:
            require(pattern == original and answer.cost == 0, "valid original CPDAG changed")
        else:
            require(answer.cost > 0, "invalid request set preserved")
        score = strict.distance(pattern, truth)
        require(score["skeleton_shd"] == scores_before["skeleton_shd"], "skeleton errors changed")
        yield dict(meta, priority=priority, order="|".join(map(str, answer.order)),
                   original_valid=int(original.valid), tie_changed=sensitive, opposing_edges=len(opposing),
                   adj_f1=result["adj_f1"], adjacencies=len(skeleton), adj_tp=len(skeleton & target[0]),
                   original_collider_f1=result["collider_f1"], requested=len(requested),
                   original_collider_tp=len(requested & target[1]), dropped=len(requested-new),
                   added=len(new-requested), changed=answer.cost, colliders=len(new),
                   collider_tp=len(new & target[1]), collider_f1=old.f1(new, target[1]),
                   arrows=len(pattern.arrows), arrow_tp=len(pattern.arrows & truth.arrows),
                   skeleton_shd=score["skeleton_shd"], reversed=score["reversed"], line_arrow=score["line_arrow"],
                   orientation_errors=score["reversed"]+score["line_arrow"], cpdag_shd=score["cpdag_shd"])


def load(archives):
    receipt = json.loads((ORIGINAL/"summary.json").read_bytes())
    path = ORIGINAL/"trials.csv"
    require(digest(path) == receipt["tables"][path.name] and digest(Path(strict.__file__)) == receipt["analysis"],
            "changed strict orientation source or scores")
    with path.open(newline="") as f:
        expected = {(int(r["n"]), float(r["omega"]), float(r["alpha"]), r["method"], int(r["graph_id"])): r
                    for r in csv.DictReader(f)}
    rows, graphs, samples = [], {}, {}
    for name, version, subdir, module, order in strict.ARCHIVES:
        path = archives / f"{name}-v{version}.tar.gz"
        parent = json.loads((ROOT/subdir/"summary.json").read_bytes())
        require(digest(path) == receipt["archives"][path.name] == parent["archive_sha256"], "wrong archive")
        tasks = sorted(enumerate(module.schedule()), key=lambda it: tuple(
            it[1][k] for k in ("graph_id", "omega", *order)))

        def extract(read, emit, *, results=None):
            current = None
            for index, task in tasks:
                payload = read(f"{name}/{index:04d}.json.gz")
                if task["split"] != PLAN["split"] or task["omega"] not in PLAN["omega"]:
                    continue
                r = paired_archive.graph_payload(payload, index)
                require(r["shard"] == index and all(r[k] == v for k, v in task.items())
                        and all(r[k] == parent[k] for k in ("source", "manifest")), "changed search metadata")
                g, w, n, m = task["graph_id"], task["omega"], task.get("n", PLAN["prefix"]), task["method"]
                if g not in graphs:
                    target = old.targets(task["nodes"], r["arcs"])
                    graphs[g] = r["arcs"], target, strict.orient(*target)
                arcs, target, truth = graphs[g]
                fingerprint = r["data_sha256"]
                require(r["arcs"] == arcs and samples.setdefault((g, w, n), fingerprint) == fingerprint
                        and r.get("prefix_sha256", fingerprint) == samples[g, w, PLAN["prefix"]],
                        "observations or graph changed")
                if current != (g, w, n, m):
                    current, shared = (g, w, n, m), {}
                for result in r["searches"] if "searches" in r else [r["search"]]:
                    if result["alpha"] in PLAN["alpha"]:
                        key = n, w, result["alpha"], m, g
                        meta = dict(zip(KEY, key, strict=True), density=task["density"])
                        rows.extend(trial(meta, task["nodes"], result, target, truth, expected.pop(key), shared))

        paired_archive.verify_archive(path, extract)
    require(not expected and len(rows) == receipt["searches"]*2 == 2688 and len(graphs) == 48
            and len(set(samples.values())) == 192, "incomplete comparison")
    for priority in PRIORITIES:
        selected = [r for r in rows if r["priority"] == priority]
        require(sum(r["original_valid"] for r in selected) == receipt["valid"] == 8
                and sum(r["opposing_edges"] for r in selected) == 24780, "changed original conflict counts")
    return rows, receipt["archives"]


def precision(rows, hits, guesses, draws):
    """Pool over declarations. Withhold bootstrap limits if any resample has none."""
    x, y = (np.array([r[k] for r in rows]) for k in (hits, guesses))
    if not y.sum():
        return None, None
    point = x.sum()/y.sum()
    if draws is None:
        return point, None
    denom = y[draws].sum(axis=1)
    return point, x[draws].sum(axis=1)/denom if denom.all() else None


def summarize(cell, draws):
    values = {k: np.asarray([r[k] for r in cell]) for k in MEANS}
    pooled = {k: precision(cell, hits, guesses, draws) for k, (hits, guesses) in PRECISION.items()}
    fixed = dict(graphs=len(cell), original_valid=sum(r["original_valid"] for r in cell),
                 tie_changed=sum(r["tie_changed"] for r in cell),
                 **{k: v.mean() for k, v in values.items()})
    for name, (hits, guesses) in PRECISION.items():
        fixed.update({hits: sum(r[hits] for r in cell), guesses: sum(r[guesses] for r in cell),
                      name: pooled[name][0]})
    return fixed, (values, pooled)


def contrast(left, right, draws):
    x, p = left
    y, q = right
    shd = x["cpdag_shd"] - y["cpdag_shd"]
    row = dict(graphs=len(shd), wins=int(sum(shd < 0)), ties=int(sum(shd == 0)), losses=int(sum(shd > 0)))
    for name in MEANS:
        delta = x[name] - y[name]
        row[name] = delta.mean()
        row[name+"_lo"], row[name+"_hi"] = strict.interval(delta[draws].mean(axis=1))
    for name in PRECISION:
        a, da = p[name]
        b, db = q[name]
        row[name] = a-b if a is not None and b is not None else None
        row[name+"_lo"], row[name+"_hi"] = (strict.interval(da-db) if da is not None and db is not None
                                           else (None, None))
    return row, shd


def analyze(rows):
    graphs = scores.prior.graph_ids()
    index = {(r["priority"], *(r[k] for k in KEY)): r for r in rows}
    require(len(index) == len(rows), "duplicate resolution")
    per_density = strict.frequency.ng.PLAN["evaluation_per_density"]
    draws = scores.prior.base.resamples(per_density, 2)
    strata = [d for d in strict.frequency.ng.PLAN["density"] for _ in range(per_density)]
    require(draws.shape == (PLAN["bootstrap"], len(graphs)), "wrong bootstrap")
    fixed, contrasts, delta = [], [], []
    for n, w, a in product(scores.prior.SIZES, PLAN["omega"], PLAN["alpha"]):
        methods = list(scores.METHODS)
        pairs = list(scores.PAIRS)
        if n == PLAN["prefix"]:
            methods.append(strict.cv.METHOD)
            pairs.extend((strict.cv.METHOD, m) for m in strict.cv.PLAN["comparators"])
        for priority in PRIORITIES:
            meta = dict(n=n, omega=w, alpha=a, priority=priority)
            panel = {}
            for m in methods:
                cell = [index.pop((priority, n, w, a, m, g)) for g in graphs]
                require([r["density"] for r in cell] == strata, "different density strata")
                summary, panel[m] = summarize(cell, draws)
                fixed.append(dict(meta, method=m, **summary))
            for m, k in pairs:
                row, changes = contrast(panel[m], panel[k], draws)
                contrasts.append(dict(meta, left=m, right=k, **row))
                delta.append(changes)
    require(not index and len(contrasts) == 72 and len(fixed) == 56, "wrong comparison panel")
    bands = scores.prior.fixed_alpha.bands(np.asarray(delta), draws)
    for r, (point, lo, hi) in zip(contrasts, zip(*bands), strict=True):
        require(point == r["cpdag_shd"], "inconsistent paired mean")
        r.update(simultaneous_lo=lo if lo < hi else None, simultaneous_hi=hi if lo < hi else None)
    return dict(trials=rows, fixed=fixed, contrasts=contrasts)


def main(archives, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a new directory")
    rows, pins = load(archives)
    tables = analyze(rows)
    output.mkdir(parents=True)
    for name, table in tables.items():
        write(output/f"{name}.csv", table)
    primary = [r for r in rows if r["priority"] == PRIORITIES[0]]
    deps = (strict, graph, old, scores, paired_archive, scores.prior, scores.prior.base, scores.prior.fixed_alpha)
    report = dict(archives=pins, design=digest(DESIGN), analysis=digest(Path(__file__)),
                  orientation=digest(ORIGINAL/"summary.json"), bootstrap=PLAN["bootstrap"],
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in deps},
                  new_ci_calls=0, searches=len(primary), cpdags_verified=len(rows),
                  original_valid_preserved=sum(r["original_valid"] for r in primary),
                  changed_with_tie_priority=sum(r["tie_changed"] for r in primary),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing resolution outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
