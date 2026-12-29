"""Verify GCM regression choices and compare them on paired linear nulls."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from math import erfc, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.spatial.distance import cdist
from scipy.stats import binomtest

from extension import gcm_model as model, paired_archive
from extension.challenge import ROOT, check
from extension.check_kci_controls import observations
from extension.check_kci_dimension import compare as compare_p
from extension.gcm_model import PLAN
from extension.kci_conservative_summary import rate
from extension.kci_dimension import digest
from extension.kci_dimension_summary import resources, write
from extension.replay_selection import compare
from extension.sign_extension_check import entropy
from extension.sign_extension_summary import contrast


PUBLISHED = ROOT / "results/paired-grid/model"
N = PLAN["null_draws"]
ARMS = ("kernel", "lasso", "combined")


def oracle(z, targets, train, val):
    """Kernel equations with explicit intercepts and a separate lasso solver on the Gram matrix."""
    m = len(train)
    a = (z - z[train].mean(axis=0)) / z[train].std(axis=0)
    x = a[train]
    dist = cdist(x, x, "sqeuclidean")
    width2 = np.median(dist[dist > 0])
    preds = []
    for factor, penalty in model.KERNEL:
        scale = 2 * factor**2 * width2
        system = np.ones((m + 1, m + 1))
        system[-1, -1] = 0.
        system[:m, :m] = np.exp(-dist / scale) + m * penalty * np.eye(m)
        weights = np.linalg.solve(system, np.vstack((targets[train], [0., 0.])))
        preds.append(np.exp(-cdist(a[val], x, "sqeuclidean") / scale) @ weights[:-1] + weights[-1])
    mean = targets[train].mean(axis=0)
    gram, cov = x.T @ x / m, x.T @ (targets[train] - mean) / m
    for fraction in model.SPARSE:
        threshold = fraction * np.abs(cov).max(axis=0)
        coef = np.zeros_like(cov)
        for _ in range(1000):
            before = coef.copy()
            for j in range(len(coef)):
                update = cov[j] - gram[j] @ coef + gram[j, j] * coef[j]
                coef[j] = np.sign(update) * np.maximum(0., np.abs(update) - threshold) / gram[j, j]
            if np.max(np.abs(coef - before)) < 1e-12:
                break
        else:
            raise ValueError("lasso reference did not converge")
        preds.append(mean + a[val] @ coef)
    return np.stack(preds)


def independent(d, case, losses, results):
    x, y, z = observations(model.prior.prior.draws.prior.signs.PLAN, PLAN["cases"][case], "null", 0)
    targets, z = np.column_stack((x, y)), z[:, :d]
    rows = np.arange(len(x))
    order = np.random.default_rng(entropy(PLAN["seed"], "gcm-cv-folds", 0)).permutation(rows)
    predictions = np.empty((len(model.LABELS), *targets.shape))
    for val in np.array_split(order, 5):
        expected = oracle(z, targets, np.setdiff1d(rows, val), val)
        actual = model.fit(z, targets, val)
        check(np.allclose(expected, np.stack([actual[j] for j in range(len(actual))]), atol=1e-7, rtol=0),
              "different validation predictions")
        predictions[:, val, :] = expected
    mse = ((predictions - targets)**2).mean(axis=1)
    check(np.allclose(mse, losses, atol=1e-7, rtol=0), "different validation errors")
    residuals = targets - oracle(z, targets, rows, rows)
    for name, group in model.GROUPS.items():
        a, b, p = results[name]
        check([a, b] == [min(group, key=lambda j: mse[j, col]) for col in (0, 1)], "different model")
        products = residuals[a, :, 0] * residuals[b, :, 1]
        expected = erfc(abs(products.mean()) * sqrt(len(rows) / 2) / products.std())
        compare_p(p, expected, PLAN["alpha"], 1e-7, (d, case, name))


def read_prior(archive):
    check(digest(archive) == json.loads(model.CV.read_bytes())["archive_sha256"], "different CV archive")

    def transfer(read, emit, results=None):
        previous = {}
        for j, _ in enumerate(model.schedule()):
            data = read(f"gcm-cv/{j:04d}.csv")
            read(f"gcm-cv/{j:04d}.json")
            for row in csv.DictReader(io.StringIO(data.decode("ascii"))):
                key = int(row["dz"]), int(row["case"]), int(row["rep"])
                check(row["status"] == "ok" and key not in previous, "unexpected CV row")
                previous[key] = row
        check(len(previous) == 12000, "incomplete CV data")
        return previous

    return paired_archive.verify_archive(archive, transfer)


def parse(row, key, original):
    d, case, rep = key
    cost = [float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib")]
    cost.extend(int(row[k]) for k in ("warnings", "convergence"))
    check(np.isfinite(cost).all() and min(cost) >= 0 and cost[3] >= cost[4], "invalid cost")
    status = row["status"]
    if status == "ok":
        losses = np.array([float(row[k]) for k in model.LOSSES]).reshape(-1, 2)
        old = np.array([float(original[k]) for k in model.prior.LOSSES]).reshape(-1, 2)
        check(np.allclose(losses[:4], old, atol=1e-10, rtol=0), "changed median width losses")
        results = {name: (a, b, float(row[name + "_p"])) for name, (a, b) in model.choose(losses).items()}
        check(all(0 <= r[-1] <= 1 for r in results.values()), "invalid p-value")
        a, b, p = results["median"]
        check([model.prior.PENALTIES[j] for j in (a, b)] ==
              [float(original[k]) for k in ("penalty_x", "penalty_y")], "different median width choice")
        compare_p(p, float(original["p"]), PLAN["alpha"], 1e-10, key)
        if rep == 0:
            independent(d, case, losses, results)
        extra = [*map(float, losses.ravel()), *(v for result in results.values() for v in result)]
    else:
        check(status in paired_archive.ERRORS, "unknown failure")
        results = {name: (-1, -1, np.nan) for name in model.GROUPS}
        extra = [""] * (len(model.LOSSES) + len(model.RESULTS))
    seed = entropy(PLAN["seed"], "gcm-cv-folds", rep)
    expected = (*key, original["data_sha256"], seed, status, *cost, *extra)
    check(int(original["fold_seed"]) == seed and tuple(row.values()) == tuple(map(str, expected)),
          "changed identification, split, selection or trial fields")
    return results, cost, status


def transfer(read, emit, *, packing=False, results=None):
    tasks, code = model.schedule(), model.source()
    answers, failures = {}, Counter()
    for j, task in enumerate(tasks):
        d, start = task
        name = f"gcm-model/{j:04d}"
        data, meta = read(name + ".csv"), read(name + ".json")
        check(json.dumps(model.metadata(task, sha256(data).hexdigest(), code)).encode() == meta,
              "different model metadata")
        pending = {(d, i, r) for i in (0, 1) for r in range(start, start + PLAN["block"])}
        reader = csv.DictReader(io.StringIO(data.decode("ascii")), quoting=csv.QUOTE_NONE)
        check(tuple(reader.fieldnames) == model.HEADER, "wrong fields")
        for row in reader:
            key = int(row["dz"]), int(row["case"]), int(row["rep"])
            check(key in pending, "unexpected or duplicate trial")
            pending.remove(key)
            answer = parse(row, key, results[key])
            if answer[-1] != "ok":
                failures[answer[-1]] += 1
            answers[key] = answer
        check(not pending, "missing rows")
        emit(name + ".csv", data)
        emit(name + ".json", meta)
    return answers, dict(manifest=digest(model.MANIFEST), source=code, summary=digest(Path(__file__)),
                         batches=len(answers), shards=len(tasks), failed_batches=failures,
                         prior_checks=len(answers) - sum(failures.values()),
                         independent_batches=sum(r == 0 and v[-1] == "ok" for (_, _, r), v in answers.items()),
                         bootstrap=PLAN["bootstrap"])


def simultaneous(cell):
    if cell["failures"]:
        return None, None
    return tuple(binomtest(cell["rejections"], N).proportion_ci(confidence_level=1-.05/18))


def analyze(answers):
    rng = np.random.default_rng(entropy(PLAN["seed"], "linear", "null", "paired"))
    ix = rng.integers(N, size=(PLAN["bootstrap"], N))
    rates, pairs, choices, costs = [], [], [], []
    for d in PLAN["dimensions"]:
        values = {}
        for i, design in enumerate(PLAN["cases"]):
            rows = [answers[d, i, r] for r in range(N)]
            costs.append(dict(dz=d, design=design, batches=N, **resources([r[1] for r in rows])))
            for name in model.GROUPS:
                values[i, name] = np.array([r[0][name][2] for r in rows])
            for name in ARMS:
                key = dict(dz=d, design=design, procedure=name)
                p = values[i, name]
                cell = rate(p)
                lo, hi = simultaneous(cell)
                counts = Counter(r[0][name][:2] for r in rows if r[-1] == "ok")
                sparse = [sum(n for pair, n in counts.items() if pair[col] >= len(model.KERNEL)) for col in (0, 1)]
                rates.append(dict(**key, **cell, simultaneous_lo=lo, simultaneous_hi=hi,
                                  upper_at_most_075=None if hi is None else hi <= .075,
                                  lower_above_10=None if lo is None else lo > .10,
                                  lasso_x=sparse[0], lasso_y=sparse[1]))
                for (a, b), count in sorted(counts.items()):
                    choices.append(dict(**key, x=model.LABELS[a], y=model.LABELS[b], count=count))
                pairs.append(dict(**key, comparison="minus_median", **contrast([p, values[i, "median"]], ix)))
        for name in ARMS:
            for r in range(N):
                x, y = (answers[d, i, r][0][name][0] for i in (0, 1))
                check(min(x, y) < 0 or x == y, "X selection depends on Y")
            pairs.append(dict(dz=d, design="both", procedure=name, comparison="reinforcement_minus_cancellation",
                              **contrast([values[1, name], values[0, name]], ix)))
    return {"rates.csv": rates, "choices.csv": choices, "contrasts.csv": pairs, "costs.csv": costs}


def summarize(raw, previous, output, archive=None, verify=None):
    check(not output.exists() and not output.is_symlink(), "use a fresh output directory")
    tasks = model.schedule()
    old = read_prior(previous)
    if raw.is_file():
        check(archive is None, "cannot repack a release")
        if verify is not None:
            check(digest(raw) == json.loads((verify / "summary.json").read_bytes())["archive_sha256"],
                  "wrong archive")
        answers, report = paired_archive.verify_archive(raw, transfer, results=old)
        archive = raw
    else:
        check(archive is not None, "provide an archive path")
        expected = {f"{j:04d}.{ext}" for j in range(len(tasks)) for ext in ("csv", "json")}
        check({p.name for p in raw.iterdir()} == expected, "unexpected raw files")
        answers, report = paired_archive.pack_archive({"gcm-model": raw}, archive, transfer, results=old)
    report.update(archive_sha256=digest(archive), prior_archive_sha256=digest(previous), tables={})
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp) / "tables"
        work.mkdir()
        for name, rows in analyze(answers).items():
            write(work / name, rows)
            report["tables"][name] = digest(work / name)
        (work / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if verify is not None:
            check(compare(verify, work) == 5, "missing output files")
        work.rename(output)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", dest="verify_dir", action="store_const", const=PUBLISHED)
    group.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.previous, args.output, args.archive, args.verify_dir)
