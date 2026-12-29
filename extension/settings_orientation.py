"""Apply the published sink rule to all ten archived n = 256 PC-Stable settings."""
import argparse
from itertools import product
import json
from pathlib import Path

import numpy as np

from extension import graph_marginal as marginal, graph_settings as settings
from extension import graph_settings_scores as scores, resolved_orientation as prior
from extension.cv_graph_summary import published
from extension.graph_marginal import ALPHA, METHODS, OMEGA, ROOT
from extension.replay_selection import compare
from extension.resolved_orientation import old, strict, write
from extension.summarize_networks import digest, require


GCM = prior.scores.GCM
PAIRS = (*settings.PAIRS, (prior.scores.EMPIRICAL, GCM), (prior.scores.BALANCED, GCM),
         (settings.MEDIAN, settings.SMALL))
REFERENCES = ("orientation", "orientation/resolved", "settings", "settings/marginal")


def strings(row):
    return {k: "" if v is None else str(v) for k, v in row.items()}


def replay(meta, nodes, sample, search, target, truth, previous, shared):
    """Recover the strict scores first for settings that previously had only F1."""
    require(meta["density"] == previous["density"] and search["alpha"] == meta["alpha"], "wrong graph")
    if meta["method"] in settings.CONFIGS:
        require(int(previous["nodes"]) == nodes and previous["data_sha256"] == sample, "wrong graph sample")
        previous = strings(strict.trial(dict(meta, nodes=nodes), search, previous, target, truth, {}))
    return list(prior.trial(meta, nodes, search, target, truth, previous, shared))


def load(archives):
    receipts = {d: json.loads((ROOT/d/"summary.json").read_bytes()) for d in REFERENCES}
    for d, module in zip(REFERENCES, (strict, prior, marginal.parent, marginal), strict=True):
        require(receipts[d]["analysis"] == digest(Path(module.__file__)), "changed analysis source")
    require(digest(prior.DESIGN) == receipts["orientation/resolved"]["design"], "changed resolution rule")

    def key(r):
        return int(r["graph_id"]), float(r["omega"]), r["method"], float(r["alpha"])

    expected = {key(r): r for d in ("orientation", "settings") for r in published(ROOT/d, "trials.csv")}
    resolved = {(*key(r), r["priority"]): r for r in published(ROOT/"orientation/resolved", "trials.csv")}
    require(len(expected) == 1920 and len(resolved) == 1536, "incomplete reference scores")
    strata, _ = scores.design()
    rows, targets, shared = [], {}, {}

    def collect(g, w, ref, method, search):
        a = search["alpha"]
        meta = dict(n=256, omega=w, alpha=a, method=method, graph_id=g, density=strata[g])
        if g not in targets:
            target = old.targets(20, ref["arcs"])
            targets[g] = target, strict.orient(*target)
        target, truth = targets[g]
        group = g, w, method
        previous = expected.pop((*group, a))
        pair = replay(meta, 20, ref["sample"], search, target, truth, previous, shared.setdefault(group, {}))
        if method not in settings.CONFIGS:
            for r in pair:
                require(strings(r) == resolved.pop((*group, a, r["priority"])), "original resolution changed")
        rows.extend(pair)
        if not any((*group, alpha) in expected for alpha in ALPHA):
            del shared[group]

    _, checks = marginal.load(archives, on_search=collect)
    require(all(receipts["settings/marginal"][k] == v for k, v in checks.items()), "changed marginal inputs")
    require(not expected and not resolved and not shared and len(targets) == 48 and len(rows) == 3840,
            "incomplete replay")
    return rows, checks["archives"]


def analyze(rows):
    strata, draws = scores.design()
    index = {(r["omega"], r["alpha"], r["priority"], r["method"], r["graph_id"]): r for r in rows}
    require(len(index) == len(rows) == len(strata)*80 and all(r["n"] == 256 for r in rows),
            "incomplete or duplicate panel")
    fixed, contrasts, delta = [], [], []
    for w, a, priority in product(OMEGA, ALPHA, prior.PRIORITIES):
        meta = dict(n=256, omega=w, alpha=a, priority=priority)
        panel = {}
        for method in METHODS:
            cell = [index.pop((w, a, priority, method, g)) for g in strata]
            require([r["density"] for r in cell] == list(strata.values()), "changed strata")
            summary, panel[method] = prior.summarize(cell, draws)
            fixed.append(dict(meta, method=method, **summary))
        for left, right in PAIRS:
            row, changes = prior.contrast(panel[left], panel[right], draws)
            contrasts.append(dict(meta, left=left, right=right, **row))
            delta.append(changes)
    require(not index and len(contrasts) == 64 and len(fixed) == 80, "wrong comparison panel")
    bands = prior.scores.prior.fixed_alpha.bands(np.asarray(delta), draws)
    for r, (point, lo, hi) in zip(contrasts, zip(*bands), strict=True):
        require(point == r["cpdag_shd"], "inconsistent SHD comparison")
        r.update(simultaneous_lo=lo if lo < hi else None, simultaneous_hi=hi if lo < hi else None)
    return dict(trials=[r for r in rows if r["method"] in settings.CONFIGS], fixed=fixed, contrasts=contrasts)


def main(archives, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a new directory")
    rows, pins = load(archives)
    tables = analyze(rows)
    output.mkdir(parents=True)
    for name, table in tables.items():
        write(output/f"{name}.csv", table)
    primary = [r for r in rows if r["priority"] == prior.PRIORITIES[0]]
    deps = (prior, strict, old, prior.graph, marginal, marginal.parent.previous, settings, scores,
            scores.prior.bootstrap, prior.scores.prior.fixed_alpha)
    report = dict(archives=pins, analysis=digest(Path(__file__)), design=digest(prior.DESIGN),
                  references={d: digest(ROOT/d/"summary.json") for d in REFERENCES},
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in deps},
                  new_ci_calls=0, searches=len(primary), cpdags_verified=len(rows),
                  previous_cpdags_matched=len(rows)-len(tables["trials"]),
                  original_valid_preserved=sum(r["original_valid"] for r in primary),
                  changed_with_tie_priority=sum(r["tie_changed"] for r in primary),
                  bootstrap=scores.PLAN["bootstrap"], comparisons=len(tables["contrasts"]),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing orientation outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
