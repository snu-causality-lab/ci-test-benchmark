"""Vary HEALTHCARE query composition at fixed bank size using archived scores."""

import argparse
import csv
import gzip
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

import numpy as np

from extension import healthcare_summary as full
from extension import network_local as local
from extension.summarize_networks import TYPED_DEFAULT, digest, require, winner_weights


SEED = 2026122937
BANKS = 2000
MODES = ("by_order", "by_class")
REFERENCES = ("local_fixed", "typed_default", "witnessed_fixed")


def sample(bank, mode, count):
    """Draw independently across banks and without replacement within each bank."""
    rng = np.random.default_rng([SEED, MODES.index(mode)])
    orders = (1, 2) if mode == "by_order" else (None,)
    size = 8 // len(orders)
    strata = [[int(q["query"]) for q in bank if int(q["retained"]) and int(q["is_null"]) == label
               and (order is None or int(q["order"]) == order)]
              for label in (1, 0) for order in orders]
    require(all(len(group) >= size for group in strata), "insufficient eligible queries")
    selected = np.empty((count, 16), dtype=int)
    for i in range(count):
        selected[i] = np.concatenate([rng.choice(group, size, replace=False) for group in strata])
    return np.sort(selected, axis=1)


def choose(correct, f1, train, banks):
    """Rows of banks index the same queries for all methods and draws."""
    by_query = correct[:, train::2].mean(axis=1)
    # Equal numbers of scheduled nulls and alternatives make this balanced accuracy.
    scores = by_query[:, banks].mean(axis=2).T
    weights = winner_weights(scores)
    target = f1[:, 1-train::2].mean(axis=1)
    return weights, (weights * target).sum(axis=1)


def describe(selected, baseline):
    """Average each bank over the requested sizes before describing the distribution."""
    values = np.mean(selected, axis=0)
    reference = float(np.mean(baseline))
    delta = values - reference
    lo, hi = np.percentile(delta, [2.5, 97.5])
    return dict(banks=len(values), adj_f1=float(values.mean()), reference_adj_f1=reference,
                difference=float(delta.mean()), p025=float(lo), p975=float(hi),
                higher=int(np.sum(delta > 1e-12)), tied=int(np.sum(abs(delta) <= 1e-12)),
                lower=int(np.sum(delta < -1e-12)))


def verified_inputs(answers, scores):
    pin = json.loads((full.PUBLISHED / "summary.json").read_bytes())
    spec = json.loads(full.MANIFEST.read_bytes())
    plan = json.loads(local.PLAN.read_bytes())
    expected = {answers: pin["answers_sha256"], scores: spec["paired_scores_sha256"],
                full.MANIFEST: pin["manifest_sha256"], local.PLAN: spec["archive_plan_sha256"]}
    for filename in ("bank.csv", "choices.csv"):
        expected[full.PUBLISHED / filename] = pin["tables"][filename]
    for path, checksum in expected.items():
        require(digest(path) == checksum, f"input digest mismatch for {path.name}")
    with (full.PUBLISHED / "bank.csv").open(newline="") as f:
        bank = list(csv.DictReader(f))
    require(len(bank) == spec["oracle_queries"] and
            len({(q["i"], q["j"], q["z"]) for q in bank}) == len(bank), "bank size or duplicate key")
    for idx, q in enumerate(bank):
        null = q["is_null"] == "1"
        retained = null or float(q["effect"]) >= spec["minimum_dependence_witness"]
        require(int(q["query"]) == idx and int(q["retained"]) == retained, "wrong witness or query ID")
    require(sum(int(q["retained"]) for q in bank) == pin["retained"] == 165 and
            sum(int(q["is_null"]) for q in bank) == pin["nulls"] == 12, "wrong class counts")
    with (full.PUBLISHED / "choices.csv").open(newline="") as f:
        choices = {(r["split"], int(r["n"]), r["rule"]): r for r in csv.DictReader(f)}
    return plan, spec, bank, choices, local.unpack(plan, scores.read_bytes()), pin


def read_outcomes(answers, plan, spec, bank):
    """Leave failed answers at zero in their own scheduled truth class."""
    panel = plan["panels"][spec["panel"]]
    correct = np.zeros((len(plan["n"]), len(panel), plan["replicates"], len(bank)), dtype=bool)
    completed = 0
    with gzip.open(answers, "rt", newline="") as f:
        rows = csv.reader(f)
        require(tuple(next(rows)) == full.COLUMNS, "unexpected answer columns")
        for k, n in enumerate(plan["n"]):
            for j, method in enumerate(panel):
                for rep in range(plan["replicates"]):
                    for idx, query in enumerate(bank):
                        row = next(rows)
                        require(row[:5] == [str(n), method, str(rep), str(idx), query["is_null"]],
                                "answer schedule mismatch")
                        p = full.response(row[5], row[6])
                        if p is not None:
                            correct[k, j, rep, idx] = (p > plan["alpha"]) == bool(int(query["is_null"]))
                            completed += 1
        require(next(rows, None) is None, "extra answers")
    return correct, completed


def references(panel, default, training, target, stored):
    """Reconstruct the frozen choices before contrasting the random banks."""
    checks = {}
    for rule, values in training.items():
        w = winner_weights(values[None, :])[0]
        checks[rule] = w
        require(isclose(float(w @ values), float(stored[rule]["training_score"]),
                        abs_tol=1e-12, rel_tol=0), f"changed {rule} training accuracy")
    checks["typed_default"] = np.array([float(m == default) for m in panel])
    result = {}
    for rule, w in checks.items():
        selected = "|".join(m for m, weight in zip(panel, w) if weight)
        require(selected == stored[rule]["methods"], f"changed {rule} winner")
        result[rule] = float(w @ target)
        require(isclose(result[rule], float(stored[rule]["adj_f1"]), abs_tol=1e-12, rel_tol=0),
                f"changed {rule} F1")
    return result


def run(answers, scores, destination):
    require(not destination.exists(), "use a fresh destination")
    plan, spec, bank, choices, prior, pin = verified_inputs(answers, scores)
    correct, completed = read_outcomes(answers, plan, spec, bank)
    require(completed == pin["completed"] and correct.size == pin["scheduled"], "wrong answer counts")
    panel = plan["panels"][spec["panel"]]
    nulls = [int(q["query"]) for q in bank if int(q["is_null"])]
    alternatives = [int(q["query"]) for q in bank if int(q["retained"]) and not int(q["is_null"])]
    # Generate the two samples once, before iterating over split halves or sample sizes.
    samples = {mode: sample(bank, mode, BANKS) for mode in MODES}
    contrasts, weights = [], []
    for train, split in enumerate(local.SPLITS):
        results = {mode: [] for mode in MODES}
        baselines = {key: [] for key in REFERENCES}
        for index, n in enumerate(plan["n"]):
            groups = [prior[spec["case"], n, m] for m in panel]
            f1 = np.array([[r["adj_f1"] for r in group] for group in groups])
            fixed = np.array([[r["balanced"] for r in group[train::2]] for group in groups])
            observed = correct[index]
            query_scores = observed[:, train::2].mean(axis=1)
            witnessed = (query_scores[:, nulls].mean(axis=1) + query_scores[:, alternatives].mean(axis=1)) / 2
            training = dict(local_fixed=fixed.mean(axis=1), witnessed_fixed=witnessed)
            original = {rule: choices[split, n, rule] for rule in REFERENCES}
            ref = references(panel, TYPED_DEFAULT[spec["panel"]], training,
                             f1[:, 1-train::2].mean(axis=1), original)
            for rule in REFERENCES:
                baselines[rule].append(ref[rule])
            for mode, subset in samples.items():
                w, values = choose(observed, f1, train, subset)
                results[mode].append(values)
                for method, shares in zip(panel, w.T, strict=True):
                    weights.append(dict(design=mode, split=split, n=n, method=method, banks=BANKS,
                                        mean_weight=float(np.mean(shares)), sole=int(np.sum(shares == 1)),
                                        shared=int(np.sum((shares > 0) & (shares < 1)))))
        for mode, rows in results.items():
            for rule, baseline in baselines.items():
                for n, values, ref in zip(plan["n"], rows, baseline, strict=True):
                    contrasts.append(dict(design=mode, split=split, n=n, reference=rule,
                                          **describe([values], [ref])))
                contrasts.append(dict(design=mode, split=split, n="all", reference=rule,
                                      **describe(rows, baseline)))
    destination.mkdir(parents=True)
    hashes = {}
    for name, records in (("contrasts.csv", contrasts), ("weights.csv", weights)):
        path = destination / name
        with path.open("x", newline="") as f:
            writer = csv.DictWriter(f, list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
        hashes[name] = digest(path)
    draws = {mode: sha256(np.asarray(v, dtype="<i4").tobytes()).hexdigest() for mode, v in samples.items()}
    summary = dict(code_sha256=digest(Path(__file__)), source_summary_sha256=digest(full.PUBLISHED / "summary.json"),
                   answers_sha256=pin["answers_sha256"], paired_scores_sha256=spec["paired_scores_sha256"],
                   seed=SEED, banks_per_design=BANKS, indices_sha256=draws, tables=hashes, new_ci_calls=0,
                   percentiles="Across sampled query banks with all simulation draws held fixed")
    (destination / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("answers", "scores", "destination"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.answers, args.scores, args.destination)
