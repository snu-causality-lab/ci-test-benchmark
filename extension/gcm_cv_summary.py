"""Verify the paired GCM cross-validation archive and compare decisions with fixed fits."""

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

from extension import gcm_cv as study, paired_archive, paired_grid_summary as grid
from extension.challenge import ROOT, check
from extension.check_kci_controls import observations
from extension.check_kci_dimension import compare as compare_p
from extension.gcm_cv import PENALTIES, PLAN
from extension.kci_conservative_summary import rate
from extension.kci_dimension import digest
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.sign_extension_check import entropy
from extension.sign_extension_summary import contrast


PUBLISHED = ROOT / "results/paired-grid/cv"
N = PLAN["null_draws"]


def independent(d, case, rep):
    """Fit raw responses with a separate intercept and an augmented linear system."""
    x, y, z = observations(study.prior.draws.prior.signs.PLAN, PLAN["cases"][case], "null", rep)
    targets, z = np.column_stack((x, y)), z[:, :d]
    n = len(x)

    def predict(train, val, ridge):
        scaled = z / z[train].std(axis=0)
        distances = cdist(scaled[train], scaled[train], "sqeuclidean")
        denominator = 2 * np.median(distances[distances > 0])
        m = len(train)
        matrix = np.ones((m + 1, m + 1))
        matrix[-1, -1] = 0
        matrix[:m, :m] = np.exp(-distances / denominator) + m * ridge * np.eye(m)
        weights = np.linalg.solve(matrix, np.vstack([targets[train], [0., 0.]]))
        cross = np.exp(-cdist(scaled[val], scaled[train], "sqeuclidean") / denominator)
        return cross @ weights[:-1] + weights[-1]

    order = np.random.default_rng(entropy(PLAN["seed"], "gcm-cv-folds", rep)).permutation(n)
    losses = np.empty((4, 2))
    for j, penalty in enumerate(PENALTIES):
        prediction = np.empty_like(targets)
        for val in np.array_split(order, 5):
            prediction[val] = predict(np.setdiff1d(order, val), val, penalty)
        losses[j] = np.mean((targets - prediction) ** 2, axis=0)
    residuals = targets.copy()
    for col, index in enumerate(losses.argmin(axis=0)):
        # Predictions must align with the original target rows, regardless of training order.
        residuals[:, col] -= predict(order, np.arange(n), PENALTIES[index])[:, col]
    products = residuals.prod(axis=1)
    return losses, erfc(abs(products.mean()) * sqrt(n / 2) / products.std())


def prior_answers(archive):
    receipt = json.loads(study.GRID.read_bytes())
    check(digest(archive) == receipt["archive_sha256"], "different paired grid archive")
    full, hashes, _ = grid.prior.reconstruct()
    hashes[100] = {(i, "null", r): h for (i, r), h in full.items()}

    def read_grid(read, emit, results=None):
        values = {}
        for j, task in enumerate(study.schedule()):
            payload = read(f"paired-grid/{j:04d}.csv")
            read(f"paired-grid/{j:04d}.json")
            for (d, case, method), rep, p, *_ in grid.read_block(payload, task, full, hashes):
                if method.startswith("gcm_krr_"):
                    values[d, case, rep, method] = p
        check(len(values) == 48000, "missing fixed fits")
        return values

    return paired_archive.verify_archive(archive, read_grid), hashes


def parse(row, key, fixed, fingerprint):
    d, case, rep = key
    status = row["status"]
    cost = [float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib")] + [int(row["warnings"])]
    check(np.isfinite(cost).all() and min(cost) >= 0, "invalid resource record")
    values = [float(row[k]) for k in study.FIXED]
    for penalty, p in zip(PENALTIES, values, strict=True):
        compare_p(p, fixed[d, case, rep, f"gcm_krr_{penalty}"], PLAN["alpha"], 1e-10, key)
    if status == "ok":
        p = float(row["p"])
        check(0 <= p <= 1, "invalid p-value")
        losses = np.array([float(row[k]) for k in study.LOSSES]).reshape(-1, 2)
        x, y = study.choose(losses)
        if x == y:
            compare_p(p, values[x], PLAN["alpha"], 1e-10, key)
        if rep == 0:
            expected, q = independent(d, case, rep)
            check(np.allclose(losses, expected, atol=1e-10, rtol=0)
                  and study.choose(expected) == (x, y), "different validation predictions")
            compare_p(p, q, PLAN["alpha"], 1e-10, key)
        extra = [PENALTIES[x], PENALTIES[y], *map(float, losses.ravel())]
    else:
        check(status in paired_archive.ERRORS, "unknown failure")
        x, y, p = -1, -1, np.nan
        extra = [""] * (2 + len(study.LOSSES))
    expected = (*key, fingerprint, entropy(PLAN["seed"], "gcm-cv-folds", rep), status,
                p if status == "ok" else "", *cost, *extra, *values)
    check(tuple(row.values()) == tuple(map(str, expected)), "wrong trial fields or penalty choice")
    return p, cost, (x, y), values, status


def transfer(read, emit, *, packing=False, results=None):
    fixed, hashes = results
    tasks = study.schedule()
    code = study.source()
    answers = {}
    failures = Counter()
    for j, task in enumerate(tasks):
        d, start = task
        name = f"gcm-cv/{j:04d}"
        payload, meta = read(name + ".csv"), read(name + ".json")
        check(json.dumps(study.metadata(task, sha256(payload).hexdigest(), code)).encode() == meta,
              "different CV metadata")
        pending = {(d, i, r) for i in (0, 1) for r in range(start, start + PLAN["block"])}
        rows = csv.DictReader(io.StringIO(payload.decode("ascii")), quoting=csv.QUOTE_NONE)
        check(tuple(rows.fieldnames) == study.HEADER, "wrong fields")
        for row in rows:
            key = int(row["dz"]), int(row["case"]), int(row["rep"])
            check(key in pending, "unexpected or duplicate row")
            pending.remove(key)
            value = parse(row, key, fixed, hashes[d][key[1], "null", key[2]])
            if value[-1] != "ok":
                failures[value[-1]] += 1
            answers[key] = value
        check(not pending, "missing trials")
        emit(name + ".csv", payload)
        emit(name + ".json", meta)
    return answers, dict(manifest=digest(study.MANIFEST), source=code, summary=digest(Path(__file__)),
                         trials=len(answers), shards=len(tasks), failures=failures, fixed_checks=4*len(answers),
                         independent_checks=sum(r == 0 and v[-1] == "ok" for (_, _, r), v in answers.items()),
                         bootstrap=PLAN["bootstrap"])


def simultaneous(cell):
    if cell["failures"]:
        return None, None
    return tuple(binomtest(cell["rejections"], cell["scheduled"]).proportion_ci(confidence_level=1-.05/6))


def analyze(answers):
    selected = grid.read_choices()
    rng = np.random.default_rng(entropy(PLAN["seed"], "linear", "null", "paired"))
    ix = rng.integers(N, size=(PLAN["bootstrap"], N))
    rates, choices, pairs = [], [], []
    for d in PLAN["dimensions"]:
        cv = []
        x_picks = []
        picked = [j for j, p in enumerate(PENALTIES) if selected[d, f"gcm_krr_{p}"]["chosen"] == "True"]
        check(len(picked) == 1, "unexpected development choice")
        for i, case in enumerate(PLAN["cases"]):
            rows = [answers[d, i, r] for r in range(N)]
            p = np.array([r[0] for r in rows])
            cv.append(p)
            wall, cpu, rss, warnings = np.array([r[1] for r in rows]).T
            x_picks.append(np.array([r[2][0] for r in rows]))
            fixed = np.array([r[3] for r in rows])
            cell = rate(p)
            lo, hi = simultaneous(cell)
            rates.append(dict(dz=d, design=case, **cell, simultaneous_lo=lo, simultaneous_hi=hi,
                              upper_at_most_075=None if hi is None else hi <= .075,
                              lower_above_10=None if lo is None else lo > .10,
                              median_wall_s=np.median(wall), median_cpu_s=np.median(cpu),
                              total_cpu_s=cpu.sum(), peak_worker_mib=rss.max(), warnings=int(warnings.sum())))
            counts = Counter(r[2] for r in rows)
            for a, x in enumerate(PENALTIES):
                for b, y in enumerate(PENALTIES):
                    choices.append(dict(dz=d, design=case, penalty_x=x, penalty_y=y,
                                        count=counts[a, b], completed=cell["completed"]))
            for label, j in (("default", 0), ("development", picked[0]), ("fixed_0.01", 2)):
                baseline = fixed[:, j]
                pairs.append(dict(dz=d, design=case, comparison=f"cv_minus_{label}", penalty=PENALTIES[j],
                                  cv_rate=cell["rate"], other_rate=rate(baseline)["rate"],
                                  **contrast([p, baseline], ix)))
        check(np.all((x_picks[0] == x_picks[1]) | (x_picks[0] < 0) | (x_picks[1] < 0)),
              "X choice changed when only Y changed")
        pairs.append(dict(dz=d, design="both", comparison="reinforcement_minus_cancellation", penalty=None,
                          cv_rate=rate(cv[1])["rate"], other_rate=rate(cv[0])["rate"], **contrast(cv[::-1], ix)))
    return {"rates.csv": rates, "choices.csv": choices, "contrasts.csv": pairs}


def summarize(raw, previous, output, archive=None, verify=None):
    check(not output.exists() and not output.is_symlink(), "use a fresh output directory")
    study.schedule()
    original = prior_answers(previous)
    if raw.is_file():
        check(archive is None, "cannot repack an archive")
        if verify is not None:
            check(digest(raw) == json.loads((verify / "summary.json").read_bytes())["archive_sha256"],
                  "different CV archive")
        answers, report = paired_archive.verify_archive(raw, transfer, results=original)
        archive = raw
    else:
        check(archive is not None, "supply an archive path")
        expected = {f"{j:04d}.{ext}" for j in range(len(study.schedule())) for ext in ("csv", "json")}
        check({p.name for p in raw.iterdir()} == expected, "unexpected raw files")
        answers, report = paired_archive.pack_archive({"gcm-cv": raw}, archive, transfer, results=original)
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
            check(compare(verify, work) == 4, "missing output files")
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
