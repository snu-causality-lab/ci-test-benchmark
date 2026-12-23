"""Recompute transfer contrasts from p-values and edges with bootstrap count weights."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean

import numpy as np

from extension.discovery import PLAN, ROOT, bank, design

CONFIG = json.loads((ROOT / "suites/transfer.json").read_text())
CASES = {c["id"]: c for c in PLAN["cases"]}


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def observations(raw, results):
    scores, digest = {}, sha256()
    for path in sorted(raw.glob("*.jsonl")):
        data = path.read_bytes()
        digest.update(sha256(data).digest())
        for row in map(json.loads, data.splitlines()[1:]):
            case, n, method, i = (row[k] for k in ("case", "n", "method", "rep"))
            c, seed = CASES[case], row["graph_seed"]
            graph, labels, _ = design(c.get("model", case), seed, bool(c.get("fci")))
            edges = graph.pag_edges if c.get("fci") else graph.edges
            truth = {frozenset(e[:2]) for e in edges}
            found = {frozenset(e[:2]) for e in row["live"]["edges"]}
            f1 = 1. - len(truth ^ found) / (len(truth) + len(found))
            correct = defaultdict(list)
            for q, p in zip(bank(labels, seed), row["fixed"]["p"], strict=True):
                correct[labels[q], len(q[2])].append((p <= PLAN["alpha"]) != labels[q])
            tnr, tpr = [fmean(fmean(v) for (b, _), v in correct.items() if b == label)
                        for label in (True, False)]
            scores[case, n, method, i] = ((tnr + tpr) * .5, f1, 1. - tnr, tpr)
    receipt = json.loads((results / "verification.json").read_text())
    if len(scores) != 10560 or digest.hexdigest() != receipt["ordered_block_digests_sha256"]:
        raise ValueError("mismatched inputs")
    return scores


def resample(scores):
    # Multiplicity weights replace row indexing. Position zero is the observed mean.
    b = CONFIG["resamples"]
    halves = {}
    for case, c in CASES.items():
        panel = PLAN["panels"][c["panel"]]
        for n in PLAN["n"]:
            for parity in (0, 1):
                data = np.array([[scores[case, n, m, i] for m in panel] for i in range(parity, 48, 2)])
                freq = np.ones((b + 1, 24))
                seeds = PLAN["graph_seeds"] if c.get("random_graph") else [0]
                for j, seed in enumerate(seeds):
                    cols = np.arange(j, 24, len(seeds))
                    rng = np.random.default_rng([CONFIG["bootstrap_seed"], c["stream"], n, parity, seed])
                    sampled = rng.integers(0, len(cols), size=(b, len(cols)))
                    for pos, k in enumerate(cols):
                        freq[1:, k] = (sampled == pos).sum(1)
                halves[case, n, parity] = np.einsum("ij,jkl->ikl", freq / 24, data)
    return halves


def recompute(row, parity, halves, reselect):
    case, n = row["case"], int(row["n"])
    test = halves[case, n, 1 - parity][:, :, 1]
    train = np.mean([halves[v, n, parity] for v in row["sources"].split("|")], axis=0)
    local = halves[case, n, parity]
    panel = PLAN["panels"][CASES[case]["panel"]]
    outcome = dict(reference=test[:, panel.index("gfcm_author")], uniform=test.mean(axis=1))
    for key, k in [("fixed", 0), ("pilot", 1), ("local_fixed", 0), ("local_pilot", 1)]:
        score = (local if key.startswith("local") else train)[:, :, k]
        best = (score[:, :, None] + 1e-12 >= score[:, None, :]).all(axis=2)
        weights = best if reselect else np.broadcast_to(best[0], test.shape)
        outcome[key] = np.average(test, axis=1, weights=weights)
    for field in row:
        if "_minus_" in field and not field.endswith(("_lo", "_hi")):
            a, b = field.split("_minus_")
            if b == "local":
                b = "local_" + a
            yield field, outcome[a] - outcome[b]


def replay(raw, results):
    halves = resample(observations(raw, results))
    errors = []

    def verify(a, b):
        err = float(np.max(np.abs(np.asarray(a) - np.asarray(b, dtype=float))))
        if not np.isfinite(err) or err > 1e-11:
            raise ValueError((a, b, err))
        errors.append(err)

    for row in read(results / "methods.csv"):
        c, n = row["case"], int(row["n"])
        k = PLAN["panels"][CASES[c]["panel"]].index(row["method"])
        for parity, h in enumerate(["even_", "odd_"]):
            verify(halves[c, n, parity][0, k], [row[h + f] for f in ("balanced", "adj_f1", "type_i", "power")])

    nchecks = 0
    for parity, split in enumerate(("comparisons", "reversed")):
        draws = defaultdict(list)
        for row in read(results / (split + ".csv")):
            for mode in ("", "_reselect"):
                for field, diff in recompute(row, parity, halves, bool(mode)):
                    draws[field, mode].append((row["group"], row["case"], diff))
                    verify(diff[0], row[field])
                    verify(np.percentile(diff[1:], [2.5, 97.5]),
                           [row[field + mode + s] for s in ("_lo", "_hi")])
                    nchecks += 1
        for row in read(results / "aggregate.csv"):
            if row["split"] != split:
                continue
            for mode, prefix in [("", ""), ("_reselect", "reselect_")]:
                pieces = defaultdict(list)
                for group, case, values in draws[row["contrast"], mode]:
                    if row["pool"] in ("all_cases", "equal_streams", group):
                        part = (group, CASES[case]["stream"]) if row["pool"] == "equal_streams" else "one"
                        pieces[part].append(values)
                y = np.mean([np.mean(v, axis=0) for v in pieces.values()], axis=0)
                verify(y[0], row["mean"])
                verify(np.percentile(y[1:], [2.5, 97.5]), [row[prefix + s] for s in ("lo", "hi")])
                nchecks += 1
    if nchecks != 1568:
        raise ValueError("missing contrasts")
    return dict(recomputed_contrast_intervals=nchecks, max_absolute_error=max(errors),
                replay_sha256=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    report = replay(args.raw, args.results)
    with (args.results / "replay.json").open("x") as stream:
        print(json.dumps(report, indent=2), file=stream)
    print(report)
