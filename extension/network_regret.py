"""Resample query positions and simulated draws on the nine fitted networks."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from math import isclose
from pathlib import Path

import numpy as np

from extension import network_local as local
from extension.kci_dimension_summary import write
from extension.rating_inputs import NETWORK
from extension.summarize_networks import TYPED_DEFAULT, digest, require, sample_indices, winner_weights


SEED = 2026122953
RULES = ("typed_default", "local_fixed", "fixed", "pilot")
MODES = ("queries", "draws", "joint")


def correct(p, alpha, null):
    require(p.ndim == 2 and p.shape[1] and np.all(np.isnan(p) | ((0 <= p) & (p <= 1))),
            "invalid fixed-query p-values")
    # Both comparisons are false for a failed call (NaN).
    return p > alpha if null else p <= alpha


def read_inputs(queries, scores):
    plan = json.loads(local.PLAN.read_bytes())
    pin = json.loads((local.ARCHIVE / "local/summary.json").read_bytes())
    require(digest(local.PLAN) == pin["plan_sha256"] and digest(scores) == pin["draws_sha256"],
            "wrong paired scores or plan")
    prior = local.unpack(plan, scores.read_bytes())
    require(digest(queries) == "376a86781fbec593a8f701bb3e2680de06a85a5a44861aee300db56bcc69a832",
            "wrong v2.0.0 query archive")
    with gzip.open(queries, "rt") as f:
        raw = json.load(f)["streams"]
    banks, shapes, counts, valid_counts = {}, {}, Counter(), {}
    for row in raw:
        if row["suite"] != NETWORK:
            continue
        key = row["case"], int(row["n"]), row["method"]
        require(key in prior and key not in banks, "off-plan or duplicate query bank")
        (label, strength, alt), = row["alternatives"]
        require(label == "fixed query bank" and strength == "", "unexpected alternative")
        components = []
        for j, values in enumerate((row["null"], alt)):
            p = np.asarray(values, dtype=float)
            valid = np.isfinite(p)
            ok = correct(p, plan["alpha"], j == 0)
            require(len(p) == plan["replicates"] and shapes.setdefault((key[0], j), p.shape) == p.shape,
                    "misaligned bank")
            counts["scheduled"] += p.size
            counts["completed"] += int(valid.sum())
            valid_counts[key, ("null", "alt")[j]] = valid.sum(axis=1)
            components.append(ok)
        banks[key] = components
    require(banks.keys() == prior.keys(), "missing query records")
    # Check both classes separately on every draw, including unsuccessful calls.
    with gzip.open(scores, "rt", newline="") as f:
        for r in csv.DictReader(f):
            key = r["case"], int(r["n"]), r["method"]
            for label, ok in zip(("null", "alt"), banks[key], strict=True):
                require(ok.shape[1] == int(r[label + "_scheduled"])
                        and valid_counts[key, label][int(r["rep"])] == int(r[label + "_valid"])
                        and ok[int(r["rep"])].sum() == int(r[label + "_correct"]),
                        "per-draw class count mismatch")
    require((counts["scheduled"], counts["completed"]) == (203520, 203467), "wrong query counts")
    return plan, prior, banks, counts, pin


def frequencies(indices, width):
    weights = np.zeros((len(indices) + 1, width))
    weights[0] = 1.
    np.add.at(weights[1:], (np.arange(len(indices))[:, None], indices), 1.)
    return weights / width


def query_weights(case, kind, width, repeats):
    rng = np.random.default_rng([SEED, case, kind])
    return frequencies(rng.integers(width, size=(repeats, width)), width)


def accuracy(data, draws, queries, mode):
    """Rows index draws and columns index query positions within a truth class."""
    means = draws[:1] @ data if mode == "queries" else draws @ data
    return (means * (queries[:1] if mode == "draws" else queries)).sum(axis=1)


def paired_scores(plan, prior, banks, mode):
    scores = {}
    half = plan["replicates"] // 2
    for case, spec in enumerate(plan["cases"]):
        name = spec["id"]
        panel = plan["panels"][spec["panel"]]
        bank = banks[name, plan["n"][0], panel[0]]
        weights = [query_weights(case, j, part.shape[1], plan["bootstrap"]) for j, part in enumerate(bank)]
        for n in plan["n"]:
            for parity in (0, 1):
                d = frequencies(sample_indices(plan, case, n, parity, half), half)
                balanced, utility = [], []
                for method in panel:
                    key = name, n, method
                    parts = [accuracy(part[parity::2], d, w, mode)
                             for part, w in zip(banks[key], weights, strict=True)]
                    balanced.append((parts[0] + parts[1]) / 2)
                    outcomes = np.asarray([r["adj_f1"] for r in prior[key][parity::2]])
                    values = d @ outcomes
                    if mode == "queries":
                        values[:] = values[0]
                    utility.append(values)
                scores[name, n, parity] = np.column_stack(balanced), np.column_stack(utility)
    return scores


def choose(panel, default, utility, local_accuracy, peer_accuracy, pilot):
    """The ceiling uses one method for the whole evaluation half of a cell."""
    def winners(weights):
        return "|".join(m for m, w in zip(panel, weights[0], strict=True) if w > 0)

    results = {"typed_default": (default, utility[:, panel.index(default)]),
               "best": (winners(winner_weights(utility)), utility.max(axis=1))}
    for name, values in (("local_fixed", local_accuracy), ("fixed", peer_accuracy), ("pilot", pilot)):
        weights = winner_weights(values)
        results[name] = winners(weights), (weights * utility).sum(axis=1)
    return results


def describe(values, key):
    samples = values[1:]
    lo, hi = np.quantile(samples, [.025, .975])
    return {key: values[0], key + "_mean": samples.mean(), key + "_p025": lo, key + "_p975": hi}


def analyze(plan, scores, mode):
    cells, overview = [], []
    panel = {c["id"]: c["panel"] for c in plan["cases"]}
    for train, split in enumerate(local.SPLITS):
        pool = defaultdict(list)
        for name, kind in panel.items():
            peers = [p for p in panel if p != name and panel[p] == kind]
            for n in plan["n"]:
                shared = [scores[p, n, train] for p in peers]
                peer, pilot = (np.mean([r[j] for r in shared], axis=0) for j in (0, 1))
                results = choose(plan["panels"][kind], TYPED_DEFAULT[kind], scores[name, n, 1-train][1],
                                 scores[name, n, train][0], peer, pilot)
                best, ceiling = results["best"]
                default = results["typed_default"][1]
                for rule in RULES:
                    method, observed = results[rule]
                    regret, gain = ceiling - observed, observed - default
                    require(regret.min() >= -1e-12, "score exceeds best held-out method")
                    cells.append(dict(split=split, case=name, n=n, rule=rule, methods=method, best=best,
                                      best_adj_f1=ceiling[0], adj_f1=observed[0], regret=regret[0],
                                      minus_default=gain[0]))
                    for scope in (name, "all"):
                        pool[scope, rule].append((ceiling, observed, regret, gain))
        for (scope, rule), rows in pool.items():
            ceiling, observed, regret, gain = np.mean(rows, axis=0)
            overview.append(dict(split=split, case=scope, rule=rule, resample=mode, cells=len(rows),
                                 best_adj_f1=ceiling[0], adj_f1=observed[0],
                                 cells_at_best=sum(float(r[2][0]) <= 1e-12 for r in rows),
                                 **describe(regret, "regret"), **describe(gain, "minus_default")))
    return cells, overview


def close(x, y):
    return isclose(float(x), float(y), abs_tol=1e-12, rel_tol=0.)


def verify(cells, overview, pin):
    def rows(filename):
        path = local.ARCHIVE / "local" / filename
        require(digest(path) == pin["tables"][filename], "changed target-selection results")
        with path.open(newline="") as f:
            return list(csv.DictReader(f))

    choices = {(r["split"], r["case"], int(r["n"]), r["rule"]): r for r in rows("choices.csv")}
    for r in cells:
        before = choices.pop((r["split"], r["case"], r["n"], r["rule"]))
        require(before["methods"] == r["methods"] and close(before["adj_f1"], r["adj_f1"]),
                "different observed choice or search utility")
    require(not choices and len(cells) == 360, "missing observed selection")
    contrasts = {(r["split"], r["case"] or "all", r["contrast"]): r for r in rows("overview.csv")
                 if r["scope"] in ("all", "only")}
    for r in overview:
        if r["rule"] == "typed_default" or r["resample"] != "draws":
            continue
        before = contrasts[r["split"], r["case"], r["rule"] + "_minus_typed_default"]
        for old, new in (("adj_f1", "minus_default"), ("adj_f1_reselect_lo", "minus_default_p025"),
                         ("adj_f1_reselect_hi", "minus_default_p975")):
            require(close(r[new], before[old]), "different original comparison or interval")


def substitute(gain, regret, subset, count):
    # Only the five HEALTHCARE scores change. All targets have five sizes.
    shift = float(subset["difference"]) / count
    return dict(original_minus_default=gain, new_minus_default=gain + shift,
                new_minus_default_p025=gain + float(subset["p025"]) / count,
                new_minus_default_p975=gain + float(subset["p975"]) / count,
                original_regret=regret, new_regret=regret - shift)


def healthcare(overview):
    fixed = {(r["split"], r["case"]): r for r in overview
             if r["resample"] == "queries" and r["rule"] == "local_fixed"}
    path = local.ARCHIVE / "healthcare-bank/subsets/contrasts.csv"
    require(digest(path) == "6ca9a1130ed7b0e2b779a804c9ad95fe30744e8ee3ebb5cc49b44d6e72bf1896",
            "changed matched-count results")
    results = []
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["n"] != "all" or row["reference"] != "local_fixed":
                continue
            split = row["split"]
            target, overall = fixed[split, "healthcare"], fixed[split, "all"]
            require(close(target["adj_f1"], row["reference_adj_f1"]), "different original HEALTHCARE result")
            results.append(dict(split=split, design=row["design"], banks=row["banks"],
                                **substitute(overall["minus_default"], overall["regret"], row, 9)))
    require(len(results) == 4, "missing matched-count results")
    return results


def run(queries, scores, output):
    require(not output.exists(), "choose a fresh output directory")
    plan, prior, banks, counts, pin = read_inputs(queries, scores)
    overview = []
    for mode in MODES:
        cells, rows = analyze(plan, paired_scores(plan, prior, banks, mode), mode)
        verify(cells, rows, pin)
        overview.extend(rows)
    tables = dict(cells=cells, overview=overview, healthcare=healthcare(overview))
    output.mkdir(parents=True)
    hashes = {}
    for name, rows in tables.items():
        path = output / (name + ".csv")
        write(path, rows)
        hashes[path.name] = digest(path)
    report = dict(code_sha256=digest(Path(__file__)), queries_sha256=digest(queries), scores_sha256=digest(scores),
                  plan_sha256=digest(local.PLAN), query_resampling_seed=SEED, resamples=plan["bootstrap"],
                  query_counts=counts, bank_sizes={c["id"]: [q.shape[1] for q in banks[
                      c["id"], plan["n"][0], plan["panels"][c["panel"]][0]]] for c in plan["cases"]},
                  choices_checked=len(cells), draws_checked=sum(map(len, prior.values())), new_ci_calls=0,
                  new_searches=0, tables=hashes)
    (output / "summary.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("queries", "scores", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.queries, args.scores, args.output)
