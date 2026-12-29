"""Verify the d=50 replication, then compute paired changes in null rejection."""
import argparse
from collections import Counter
from itertools import product
import json
from math import isfinite
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from ci_benchmark import metrics
from extension import (check_challenge, check_kci_controls as controls, check_kci_dimension,
                       cv_graph_summary as probes, fresh_sign as study, kci_conservative_summary,
                       kci_dimension_summary, paired_archive, sign_extension_check, sign_extension_summary)
from extension.challenge import check
from extension.fresh_sign import CASES, D, METHODS, N, PAIRS, cv, digest
from extension.replay_selection import compare


PLAN = dict(n=N, dz=D, seed=study.DATA)
PROBES = (0, 1000, 1999)
BOOTSTRAP = 2000


def validate(row, method):
    check(set(row) == {"method", "p", "status", "losses", "choices", "wall_s", "cpu_s", "peak_mib",
                       "warnings"} and row["method"] == method, "unexpected call")
    check(all(type(row[k]) is float and isfinite(row[k]) and row[k] >= 0
              for k in ("wall_s", "cpu_s", "peak_mib")) and row["peak_mib"] > 0, "invalid resources")
    check(isinstance(row["warnings"], dict)
          and all(name.isidentifier() and type(n) is int and n > 0 for name, n in row["warnings"].items()),
          "invalid warnings")
    p = row["p"]
    success = row["status"] == "ok"
    check((success and type(p) is float and 0 <= p <= 1)
          or (row["status"] in paired_archive.ERRORS and p is None), "invalid outcome")
    if success and method == "gcm_cv":
        losses = np.asarray(row["losses"], dtype=float)
        check(losses.shape == (4, 2) and np.isfinite(losses).all() and (losses >= 0).all()
              and row["choices"] == [cv.PENALTIES[j] for j in losses.argmin(axis=0)],
              "invalid CV selection")
    else:
        check(row["choices"] is None and row["losses"] is None, "unexpected CV record")


def transfer(read, emit, *, packing=False, results=None):
    rows, hashes, seeds = {}, set(), set()
    verified = Counter()
    code = study.source()
    for i, start in enumerate(study.schedule()):
        name = f"fresh-sign/{i:04d}.json"
        raw = read(name)
        block = json.loads(raw)
        check(json.dumps(block, separators=(",", ":"), allow_nan=False).encode() == raw, "invalid block JSON")
        trials = iter(block.pop("trials"))
        check(block == study.metadata(i, start, code), "changed design or environment")
        for rep in range(start, start + study.BLOCK):
            key = sign_extension_check.entropy(study.FOLDS, "fresh-sign", rep)
            fold = sign_extension_check.entropy(cv.PLAN["seed"], "gcm-cv-folds", key)
            check(fold not in seeds, "reused fold seed")
            seeds.add(fold)
            for case in (rep % 2, 1 - rep % 2):
                sample = controls.observations(PLAN, CASES[case], "null", rep)
                h = check_challenge.matrix_digest(sample)
                trial = next(trials)
                calls = trial.pop("calls")
                check(h not in hashes and trial == dict(case=case, rep=rep, data_sha256=h, fold_seed=fold),
                      "changed sample, seed or pair")
                hashes.add(h)
                for method, call in zip(METHODS, calls, strict=True):
                    validate(call, method)
                    rows[rep, case, method] = call
                    if call["status"] == "ok" and (method == "fisher_z" or rep in PROBES):
                        expected = (controls.fisher(sample, D) if method == "fisher_z"
                                    else probes.cv_probe(*sample, key))
                        check_kci_dimension.compare(call["p"], expected, .05, 1e-9, (method, rep, case))
                        verified[method] += 1
            left, right = (rows[rep, c, "gcm_cv"] for c in (0, 1))
            if left["status"] == right["status"] == "ok":
                check(left["choices"][0] == right["choices"][0]
                      and np.allclose(np.array(left["losses"])[:, 0], np.array(right["losses"])[:, 0],
                                      rtol=0, atol=1e-12), "X fit changed across signs")
        check(not list(trials), "extra trial")
        emit(name, raw)
    check(len(rows) == 4 * PAIRS and len(hashes) == 2 * PAIRS, "incomplete replication")
    return rows, verified


def analyze(rows):
    rng = np.random.default_rng(study.BOOT)
    indices = rng.integers(PAIRS, size=(BOOTSTRAP, PAIRS))
    rates, choices, paired = [], [], []
    for method in METHODS:
        streams = []
        for c, design in enumerate(CASES):
            calls = [rows[r, c, method] for r in range(PAIRS)]
            values = np.asarray([a["p"] for a in calls], dtype=float)
            streams.append(values)
            result = kci_conservative_summary.rate(values)
            lo = hi = None
            if result["completed"] == PAIRS:
                lo, hi = binomtest(result["rejections"], PAIRS).proportion_ci(1 - .05/4, method="exact")
            rates.append(dict(method=method, design=design, **result, simultaneous_lo=lo, simultaneous_hi=hi,
                              median_cpu_s=np.median([a["cpu_s"] for a in calls]),
                              median_wall_s=np.median([a["wall_s"] for a in calls]),
                              total_cpu_s=sum(a["cpu_s"] for a in calls),
                              max_worker_mib=max(a["peak_mib"] for a in calls),
                              warned_calls=sum(bool(a["warnings"]) for a in calls)))
            if method == "gcm_cv":
                counts = Counter(tuple(a["choices"]) for a in calls if a["choices"])
                for x, y in product(cv.PENALTIES, repeat=2):
                    choices.append(dict(design=design, penalty_x=x, penalty_y=y, count=counts[x, y],
                                        completed=result["completed"]))
        delta = sign_extension_summary.contrast(streams[::-1], indices)
        paired.append(dict(method=method, left=CASES[1], right=CASES[0], **delta))
    return dict(rates=rates, choices=choices, contrasts=paired)


def summarize(raw, output, pack=None, verify_dir=None):
    check(not output.exists() and not output.is_symlink(), "choose a fresh output")
    if pack is not None:
        check(verify_dir is None and len(list(raw.iterdir())) == len(study.schedule()), "unexpected input")
        rows, checks = paired_archive.pack_archive({"fresh-sign": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            pin = json.loads((verify_dir / "summary.json").read_bytes())
            check(digest(raw) == pin["archive_sha256"], "wrong archive")
        rows, checks = paired_archive.verify_archive(raw, transfer)
        pack = raw
    tables = analyze(rows)
    output.mkdir(parents=True)
    for key, table in tables.items():
        kci_dimension_summary.write(output / f"{key}.csv", table)
    dependencies = (metrics, check_challenge, controls, check_kci_dimension, probes, kci_conservative_summary,
                    kci_dimension_summary, paired_archive, sign_extension_check, sign_extension_summary)
    summary = dict(archive_sha256=digest(pack), analysis=digest(Path(__file__)), source=study.source(),
                   dependencies={m.__name__: digest(Path(m.__file__)) for m in dependencies},
                   n=N, dz=D, pairs=PAIRS, bootstrap=BOOTSTRAP, calls=len(rows), checks=checks,
                   failures=Counter(a["status"] for a in rows.values() if a["status"] != "ok"),
                   warnings=sum((Counter(a["warnings"]) for a in rows.values()), Counter()),
                   tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output / "summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
    if verify_dir is not None:
        check(compare(verify_dir, output) == 4, "missing fresh-sign table")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    summarize(**vars(parser.parse_args()))
