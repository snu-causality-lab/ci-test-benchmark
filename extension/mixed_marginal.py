"""Compare marginal and conditional rejection on the same mixed evaluation nulls."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.stats import fisher_exact, rankdata

from ci_benchmark.metrics import wilson
from extension import challenge_diagnostics as diagnostics
from extension import check_challenge as independent
from extension.challenge import MANIFEST, PLAN, ROOT, PENGUINS, cases, check
from extension.challenge_summary import digest, samples


SPEC = ROOT / "suites/mixed-marginal.json"
TESTS = {"penguins_cc": "spearman_permutation", "penguins_cn": "rank_sum_permutation",
         "penguins_nn": "fisher_exact"}


def centered(x):
    """Twice each centered midrank, including tied values."""
    return (2 * rankdata(x, method="average") - (len(x) + 1)).astype(np.int64)


def control(test, x, y, rng, permutations):
    x, y = np.asarray(x), np.asarray(y)
    check(test in TESTS.values(), "unknown marginal test")
    check(x.shape == y.shape and x.ndim == 1 and x.size > 0 and
          np.isfinite(x).all() and np.isfinite(y).all(), "invalid endpoints")
    if test != "spearman_permutation":
        check(np.isin(y, [0, 1]).all(), "expected binary Y")
    if test == "fisher_exact":
        check(np.isin(x, [0, 1]).all(), "expected binary X")
    if np.ptp(x) == 0 or np.ptp(y) == 0:
        return 1.
    if test == "fisher_exact":
        index = 2 * x.astype(int) + y.astype(int)
        table = np.bincount(index, minlength=4).reshape(2, 2)
        return float(fisher_exact(table, alternative="two-sided").pvalue)

    # Both references keep the marginal ranks and group sizes fixed.
    # The omitted positive scale factor is constant over permutations.
    a = centered(x)
    b = centered(y) if test == "spearman_permutation" else y.astype(np.int64)
    observed = abs(a @ b)
    shuffled = rng.permuted(np.broadcast_to(b, (permutations, b.size)), axis=1)
    count = np.count_nonzero(np.abs(shuffled @ a) >= observed)
    return (1 + count) / (1 + permutations)


def endpoints(i, rep, pool, expected):
    case = PLAN["cases"][i]
    data, types = independent.reconstruct(case, "null", rep, PLAN["seed"], pool)
    independent.verify_types(data, types, *case)
    check(independent.matrix_digest(data) == expected, f"dataset digest mismatch at {i}, {rep}")
    return data[:2]


def draw_hashes(raw, i, shards):
    """Collect per-draw hashes after checking the entire original paired schedule."""
    hashes = {}
    for shard, (case, _) in enumerate(cases()):
        if case != i:
            continue
        path = raw / f"{shard:04d}.csv"
        check(digest(path) == shards[path.name], "changed shard")
        with path.open(newline="") as f:
            for r in csv.DictReader(f):
                if r["split"] == "null":
                    rep, h = int(r["rep"]), r["data_sha256"]
                    check(hashes.setdefault(rep, h) == h, "unpaired draw")
    check(set(hashes) == set(range(PLAN["evaluation"])), "incomplete evaluation nulls")
    return [hashes[rep] for rep in range(len(hashes))]


def run(raw, destination):
    check(not destination.exists(), "use a fresh output directory")
    spec = json.loads(SPEC.read_bytes())
    check(spec["manifest_sha256"] == digest(MANIFEST) and
          spec["archive_summary_sha256"] == digest(diagnostics.RESULTS / "summary.json") and
          digest(PENGUINS) == PLAN["source"]["sha256"], "changed historical inputs")
    check(spec["split"] == "null" and spec["alpha"] == PLAN["alpha"] and
          spec["replicates"] == PLAN["evaluation"] and spec["bootstrap"] == PLAN["bootstrap"] and
          spec["permutations"] > 0, "unexpected schedule")
    expected = [[i, case[0], TESTS[case[0]]] for i, case in enumerate(PLAN["cases"]) if case[0] in TESTS]
    check(spec["cases"] == expected, "unexpected mixed controls")
    streams, shards, checks = diagnostics.verified_inputs(raw)
    pool = independent.empirical_covariates(PENGUINS)
    rates, contrasts = [], []
    matrices, probabilities, decisions = sha256(), sha256(), sha256()
    for i, family, test in spec["cases"]:
        check(PLAN["cases"][i] == [family, spec["n"], spec["dz"]], "case mismatch")
        values = []
        for rep, h in enumerate(draw_hashes(raw, i, shards)):
            x, y = endpoints(i, rep, pool, h)
            rng = np.random.default_rng([spec["seed"], i, rep])
            p = control(test, x, y, rng, spec["permutations"])
            check(0 <= p <= 1, "invalid marginal p-value")
            values.append(p)
            matrices.update(bytes.fromhex(h))
        reject = np.asarray(values) <= spec["alpha"]
        probabilities.update(np.asarray(values, dtype="<f8").tobytes())
        decisions.update(reject.astype("u1").tobytes())
        rng = np.random.default_rng([spec["seed"], i, spec["replicates"]])
        ix = samples(rng, spec["bootstrap"], len(reject))
        meta = dict(case=i, family=family, n=spec["n"], dz=spec["dz"], control=test)
        count = int(reject.sum())
        lo, hi = wilson(count, len(values))
        rates.append(dict(meta, scheduled=len(values), completed=len(values),
                          rejections=count, rate=count / len(values), lo=lo, hi=hi))
        for method in PLAN["panels"]["mixed"]:
            adjusted = streams[i, method, "null"] <= spec["alpha"]
            row = diagnostics.compare(reject, adjusted, ix)
            contrasts.append(dict(meta, method=method, **row))

    destination.mkdir(parents=True)
    tables = {}
    for name, rows in (("rates.csv", rates), ("paired.csv", contrasts)):
        path = destination / name
        with path.open("x", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        tables[name] = digest(path)
    receipt = dict(plan_sha256=digest(SPEC), code_sha256=digest(Path(__file__)),
                   diagnostic_sha256=digest(Path(diagnostics.__file__)), original=checks,
                   data_sha256=matrices.hexdigest(), p_sha256=probabilities.hexdigest(),
                   decisions_sha256=decisions.hexdigest(), controls=sum(r["scheduled"] for r in rates),
                   matched_ci_calls=sum(r["scheduled"] for r in contrasts), new_ci_calls=0, tables=tables)
    (destination / "summary.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(rates, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run(args.raw, args.destination)
