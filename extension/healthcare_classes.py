"""Swap HEALTHCARE null and alternative queries independently on the same draws."""

import argparse
from collections import defaultdict
import csv
import gzip
import json
from math import isclose
from pathlib import Path

import numpy as np

from extension import healthcare_subsets as subsets
from extension import healthcare_summary as full
from extension import network_local as local
from extension import summarize_networks as stats
from extension.summarize_networks import digest, require


# Bank indices for the null and alternative components of balanced accuracy.
BANKS = ("original", "oracle")
RULES = {"local_fixed": (0, 0), "oracle_nulls": (1, 0),
         "oracle_alts": (0, 1), "oracle_fixed": (1, 1)}
PAIRS = (("oracle_nulls", "local_fixed"), ("oracle_alts", "local_fixed"),
         ("oracle_fixed", "oracle_nulls"), ("oracle_fixed", "oracle_alts"),
         ("oracle_fixed", "local_fixed"), ("oracle_nulls", "oracle_alts"),
         *((key, "typed_default") for key in RULES))


def original_rates(row):
    # Only on these complete banks is the null rejection rate 1 - specificity.
    for label in ("null", "alt"):
        require(int(row[label + "_scheduled"]) == int(row[label + "_valid"]) == 8,
                "unexpected or incomplete original bank")
    return int(row["null_correct"]) / 8, int(row["alt_correct"]) / 8


def read_inputs(answers, scores):
    plan, spec, bank, stored, prior, pin = subsets.verified_inputs(answers, scores)
    correct, completed = subsets.read_outcomes(answers, plan, spec, bank)
    require(completed == pin["completed"] == correct.size == pin["scheduled"], "incomplete oracle bank")
    null = np.asarray([int(q["is_null"]) for q in bank], dtype=bool)
    require(null.sum() == 12 and (~null).sum() == 186, "unexpected oracle classes")
    # The v2.5.0 reader already verified every row and its balanced accuracy.
    # Read the two component counts retained in that archive as well.
    with gzip.open(scores, "rt", newline="") as f:
        original = {(int(r["n"]), r["method"], int(r["rep"])): original_rates(r)
                    for r in csv.DictReader(f) if r["case"] == spec["case"]}
    draws = {}
    panel = plan["panels"][spec["panel"]]
    for k, n in enumerate(plan["n"]):
        group = [prior[spec["case"], n, m] for m in panel]
        old = np.array([[original[n, m, rep] for m in panel] for rep in range(plan["replicates"])])
        balanced = np.array([[r["balanced"] for r in rows] for rows in group]).T
        require(np.array_equal(old.mean(axis=2), balanced), "original class scores changed")
        # Array axes are paired draw, method and class. Include all graph alternatives.
        new = np.stack([correct[k][..., mask].mean(axis=2).T for mask in (null, ~null)], axis=2)
        f1 = np.array([[r["adj_f1"] for r in rows] for rows in group]).T
        draws[n] = old, new, f1
    return spec, plan, draws, stored, pin


def analyze(spec, plan, draws):
    panel = plan["panels"][spec["panel"]]
    default = stats.TYPED_DEFAULT[spec["panel"]]
    case = [c["id"] for c in plan["cases"]].index(spec["case"])
    rates, choices, contrasts = [], [], []
    for train, split in enumerate(local.SPLITS):
        pools = defaultdict(list)
        for n in plan["n"]:
            old, new, f1 = draws[n]
            banks = (old, new)
            indices = [stats.sample_indices(plan, case, n, i, plan["replicates"] // 2) for i in (0, 1)]
            target = stats.empirical_means(f1[1-train::2], indices[1-train])
            evaluation = new[1-train::2].mean(axis=0)
            weights, training = {}, {}
            for rule, (a, b) in RULES.items():
                # Each class gets half the weight irrespective of the number of queries.
                values = np.stack([banks[a][:, :, 0], banks[b][:, :, 1]], axis=2)
                tr, ev = values[train::2], values[1-train::2]
                scores = stats.empirical_means(tr.mean(axis=2), indices[train])
                weights[rule] = stats.winner_weights(scores)
                training[rule] = float(weights[rule][0] @ scores[0])
                for j, method in enumerate(panel):
                    row = dict(split=split, n=n, rule=rule, method=method,
                               null_bank=BANKS[a], alt_bank=BANKS[b], balanced=float(scores[0, j]),
                               weight=float(weights[rule][0, j]),
                               bootstrap_weight=float(weights[rule][1:, j].mean()), adj_f1=float(target[0, j]))
                    for half, values_half in (("train", tr), ("eval", ev)):
                        null, alt = values_half[:, j].mean(axis=0)
                        row[half + "_null_accuracy"] = float(null)
                        row[half + "_null_rejection"] = float(1 - null)
                        row[half + "_alt_accuracy"] = float(alt)
                    rates.append(row)
            weights["typed_default"] = stats.fixed_weights([default], panel, target.shape)
            for rule, w in weights.items():
                selection = w[0]
                # All rules, including the default, are checked on the same held-out bank.
                null, alt = selection @ evaluation
                choices.append(dict(split=split, n=n, rule=rule,
                                    methods="|".join(m for m, x in zip(panel, selection) if x),
                                    training_score=training.get(rule), adj_f1=float(selection @ target[0]),
                                    eval_oracle_null_accuracy=float(null), eval_oracle_null_rejection=float(1 - null),
                                    eval_oracle_alt_accuracy=float(alt)))
            for left, right in PAIRS:
                delta = weights[left] - weights[right]
                pair = target @ delta[0], np.sum(target * delta, axis=1)
                key = left + "_minus_" + right
                pools[key].append(pair)
                contrasts.append(dict(split=split, n=n, contrast=key, **local.summarize([pair])))
        for key, pairs in pools.items():
            contrasts.append(dict(split=split, n="all", contrast=key, **local.summarize(pairs)))
    return dict(rates=rates, choices=choices, contrasts=contrasts)


def check_prior(tables, stored, pin):
    def match(x, y):
        return isclose(float(x), float(y), abs_tol=1e-12, rel_tol=0)

    for row in tables["choices"]:
        if row["rule"] in ("local_fixed", "oracle_fixed", "typed_default"):
            previous = stored[row["split"], row["n"], row["rule"]]
            require(previous["methods"] == row["methods"] and match(row["adj_f1"], previous["adj_f1"]),
                    "original selection or F1 changed")
            if row["training_score"] is not None:
                require(match(row["training_score"], previous["training_score"]), "training score changed")
    path = full.PUBLISHED / "contrasts.csv"
    require(digest(path) == pin["tables"][path.name], "changed previous contrasts")
    rows = {(r["split"], str(r["n"]), r["contrast"]): r for r in tables["contrasts"]}
    checked = 0
    with path.open(newline="") as f:
        for old in csv.DictReader(f):
            if old["contrast"].startswith("witnessed_fixed"):
                continue
            row = rows[old["split"], old["n"], old["contrast"]]
            require(all(match(old[k], row[k]) for k in row if k not in ("split", "n", "contrast")),
                    "prior estimate or bootstrap interval changed")
            checked += 1
    require(checked == 36, "missing prior comparisons")
    return checked


def run(answers, scores, destination):
    require(not destination.exists(), "use a fresh output path")
    spec, plan, draws, stored, pin = read_inputs(answers, scores)
    tables = analyze(spec, plan, draws)
    checked = check_prior(tables, stored, pin)
    destination.mkdir(parents=True)
    hashes = {}
    for name, rows in tables.items():
        path = destination / (name + ".csv")
        with path.open("x", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        hashes[path.name] = digest(path)
    record = dict(code_sha256=digest(Path(__file__)), source_summary_sha256=digest(full.PUBLISHED / "summary.json"),
                  answers_sha256=pin["answers_sha256"], paired_scores_sha256=spec["paired_scores_sha256"],
                  prior_contrasts_checked=checked, bootstrap=plan["bootstrap"], new_ci_calls=0,
                  new_searches=0, tables=hashes)
    (destination / "summary.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("answers", "scores", "destination"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.answers, args.scores, args.destination)
