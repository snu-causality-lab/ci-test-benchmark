"""Replay paired draws, numerical probes, rejection rates and contrasts without the trial runner."""

from collections import defaultdict
import csv
from hashlib import blake2b
import json
from math import erfc, isclose, sqrt
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.distance import cdist

from extension.check_challenge import ROOT, digest, matrix_digest, require
from extension.check_kci_controls import PROBES, counts, observations, shards
from extension.check_kci_dimension import compare


MANIFEST = ROOT / "suites/sign-extension.json"


def entropy(*keys):
    encoded = json.dumps(keys, separators=(",", ":")).encode("ascii")
    return int.from_bytes(blake2b(encoded, digest_size=16).digest(), "big")


def gcm(data, kernel):
    """Fit OLS by projection and ridge by explicit centering and spectral shrinkage."""
    x, y, z = data
    n = len(x)
    targets = np.column_stack((x, y))
    if kernel:
        h = np.eye(n) - 1 / n
        scaled = z / z.std(axis=0)
        distances = cdist(scaled, scaled, "sqeuclidean")
        width2 = np.median(distances[distances > 0])
        gram = h @ np.exp(-distances / (2 * width2)) @ h
        weights, basis = np.linalg.eigh(gram)
        residuals = (basis / (1 + weights / (n * .001))) @ (basis.T @ (h @ targets))
    else:
        q, _ = np.linalg.qr(np.column_stack((np.ones(n), z)))
        residuals = targets - q @ (q.T @ targets)
    products = residuals.prod(axis=1)
    return erfc(abs(products.mean()) * sqrt(n / 2) / products.std())


def probes(data, rcot_seed):
    from causallearn.utils.KCI.KCI import KCI_CInd
    from causallearn.utils.RCIT.RCIT import RCIT

    x, y, z = data
    yield "gcm_linear", gcm(data, False), 1e-10
    yield "gcm_krr", gcm(data, True), 1e-10
    kci = KCI_CInd(est_width="empirical", use_gp=False, approx=True)
    yield "kci_causal_learn", kci.compute_pvalue(x[:, None], y[:, None], z)[0], 1e-6
    generator = np.random.Generator(np.random.PCG64(rcot_seed))
    state = np.random.get_state()
    try:
        np.random.seed(int(generator.integers(0, 2**32, dtype=np.uint32)))
        rcot = RCIT(approx="lpd4", num_f=100, num_f2=5, rcit=False)
        p = rcot.compute_pvalue(x[:, None], y[:, None], z)[0]
    finally:
        np.random.set_state(state)
    yield "rcot_causal_learn", p, 1e-6


def replay(raw, record, plan):
    calls, errors = {}, defaultdict(list)
    for path in shards(raw, record):
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                key = int(row["case"]), row["split"], int(row["rep"]), row["method"]
                require(key not in calls, f"duplicate {key}")
                p = float(row["p"]) if row["p"] else None
                require((p is None and row["status"] not in ("", "ok"))
                        or (p is not None and row["status"] == "ok" and 0 <= p <= 1), f"bad trial {key}")
                calls[key] = row["data_sha256"], int(row["method_seed"]), p
    streams = defaultdict(list)
    matrices = set()
    for split, n in plan["counts"].items():
        for rep in range(n):
            seeds = {m: entropy(plan["seed"], m, "linear", plan["n"], split, rep) for m in plan["methods"]}
            for i, design in enumerate(plan["cases"]):
                sample = observations(plan, design, split, rep)
                checksum = matrix_digest(sample)
                matrices.add(checksum)
                for m, seed in seeds.items():
                    key = i, split, rep, m
                    observed, random_seed, p = calls.pop(key)
                    require((observed, random_seed) == (checksum, seed), f"draw or seed mismatch {key}")
                    streams[design, split, m].append(p)
                if rep in PROBES:
                    for m, expected, tolerance in probes(sample, seeds["rcot_causal_learn"]):
                        actual = streams[design, split, m][-1]
                        key = i, split, rep, m
                        require(actual is not None, f"incomplete probe {key}")
                        errors[m].append(compare(actual, expected, plan["alpha"], tolerance, key))
    require(not calls and len(matrices) == record["matched_datasets"] == 8000, "wrong draw count")
    require(sum(map(len, streams.values())) == record["trials"] == 32000, "wrong call count")
    return streams, {m: dict(probes=len(v), max_abs_difference=max(v)) for m, v in errors.items()}


def check_fields(row, expected, key):
    for field, value in expected.items():
        if value is None or isinstance(value, bool):
            ok = row[field] == ("" if value is None else str(value))
        else:
            ok = isclose(float(row[field]), value, rel_tol=0, abs_tol=1e-12)
        require(ok, f"{key} {field}: {row[field]} differs from {value}")


def check_rates(output, plan, streams):
    todo = set(streams)
    with (output / "rates.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["design"], row["split"], row["method"]
            todo.remove(key)
            stats = counts(streams[key], plan["alpha"])
            n, rejected = stats["scheduled"], stats["rejections"]
            missing = n - stats["completed"]
            check_fields(row, dict(stats, case=plan["cases"].index(key[0]), failures=missing,
                                   worst_low=rejected / n, worst_high=(rejected + missing) / n), key)
    require(not todo, "missing rejection rates")


def check_contrasts(output, plan, streams):
    todo, indices = {}, {}
    a, b = plan["cases"]
    krr, ols = "gcm_krr", "gcm_linear"
    for split, n in plan["counts"].items():
        rng = np.random.Generator(np.random.PCG64(entropy(plan["seed"], "linear", split, "paired")))
        indices[split] = rng.integers(n, size=(plan["bootstrap"], n))
        for m in plan["methods"]:
            todo[split, "sign", b, a, m, m] = ((b, m), (a, m))
        for sign in (a, b):
            todo[split, "method", sign, sign, krr, ols] = ((sign, krr), (sign, ols))
        todo[split, "interaction", b, a, krr, ols] = ((b, krr), (a, krr), (b, ols), (a, ols))
    with (output / "contrasts.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[k] for k in ("split", "contrast", "left_design", "right_design",
                                         "left_method", "right_method"))
            split = key[0]
            arms = [streams[d, split, m] for d, m in todo.pop(key)]
            n = plan["counts"][split]
            scores = []
            for pair in zip(*arms, strict=True):
                if None not in pair:
                    scores.append(sum(w for p, w in zip(pair, (1, -1, -1, 1)) if p <= plan["alpha"]))
            stats = dict(scheduled=n, complete_pairs=len(scores), diff=None, diff_lo=None, diff_hi=None,
                         left_only=None, right_only=None, discordance_upper=None,
                         upper_below_margin=None, inside_margin=None)
            if len(scores) == n:
                boot = np.asarray(scores)[indices[split]].sum(axis=1) / n
                lo, hi = map(float, np.percentile(boot, [2.5, 97.5]))
                stats.update(diff=sum(scores) / n, diff_lo=lo, diff_hi=hi)
                if len(arms) == 2:
                    stats.update(left_only=scores.count(1), right_only=scores.count(-1))
                    if not any(scores):
                        stats["discordance_upper"] = 1 - .05**(1 / n)
                if key == ("null", "sign", b, a, krr, krr):
                    stats.update(upper_below_margin=hi < .05, inside_margin=max(abs(lo), abs(hi)) < .05)
            check_fields(row, stats, key)
    require(not todo, "missing paired contrasts")


def verify(raw, output):
    plan = json.loads(MANIFEST.read_bytes())
    record = json.loads((output / "summary.json").read_bytes())
    require(digest(MANIFEST) == record["manifest"], "different sign schedule")
    for name in ("rates.csv", "contrasts.csv"):
        require(digest(output / name) == record["tables"][name], f"changed {name}")
    streams, errors = replay(raw, record, plan)
    check_rates(output, plan, streams)
    check_contrasts(output, plan, streams)
    return dict(checker_sha256=digest(Path(__file__)), summary_sha256=digest(output / "summary.json"),
                datasets=record["matched_datasets"], trials=record["trials"], rates=len(streams),
                contrasts=14, numerical=errors, decision_disagreements=0)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -m extension.sign_extension_check RAW OUTPUT")
    print(json.dumps(verify(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
