"""Reproduce the FFCI column-order comparison against the original v2.9 trials."""
import argparse
from collections import Counter, defaultdict
from functools import partial
import json
from pathlib import Path

import numpy as np

from ci_benchmark.methods import run
from extension import ffci_permute as study, paired_archive, sign_defaults_summary as previous
from extension.challenge import check
from extension.check_challenge import matrix_digest
from extension.check_kci_controls import observations
from extension.check_kci_dimension import compare as compare_p
from extension.ffci_permute import D, N, PLAN, old
from extension.kci_conservative_summary import rate
from extension.kci_dimension import digest
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.sign_extension_check import entropy
from extension.sign_extension_summary import contrast


def inputs(rep):
    """Regenerate in the independent control implementation, keeping the signs paired."""
    order = np.arange(D)
    np.random.default_rng([PLAN["permutation_seed"], rep]).shuffle(order)
    data = {}
    for i, design in enumerate(PLAN["cases"]):
        x, y, z = observations(old.prior.signs.PLAN, design, "null", rep)
        data[0, i] = x, y, z
        data[1, i] = x, y, np.take(z, order, axis=1)
    return data


def baseline(read, emit, *, full, results=None):
    """Read all original FFCI p-values at 100 covariates from the pinned archive."""
    hashes = {D: {(i, "null", r): h for (i, r), h in full.items()}}
    values = np.full((2, N), np.nan)
    for j, task in enumerate(old.schedule()):
        name = f"sign-defaults/{j:04d}"
        data = read(name+".csv")
        read(name+".json")
        if task[0] != D:
            continue
        for (_, i, method), rep, p, _, _ in previous.read_block(data, task, full, hashes):
            if method == PLAN["method"]:
                values[i, rep] = p
    check(np.isfinite(values).all(), "missing original values")
    return values


def validate(row, rep, i, order, data_hash):
    check(row["seeds"] == [PLAN["native_seed"]]*2, "wrong native seed")
    check(all(type(row[k]) is float and np.isfinite(row[k]) and row[k] >= 0
              for k in ("wall_s", "cpu_s", "peak_mib")), "invalid resource data")
    check(type(row["warnings"]) is int and row["warnings"] >= 0, "invalid warnings")
    p, status = row["p"], row["status"]
    check((status == "ok" and type(p) is float and 0 <= p <= 1)
          or (status in old.FAILURES and p is None), "invalid outcome")
    expected = dict(rep=rep, case=i, order=order, data_sha256=data_hash, seeds=row["seeds"], p=p, status=status,
                    wall_s=row["wall_s"], cpu_s=row["cpu_s"], peak_mib=row["peak_mib"], warnings=row["warnings"])
    check(json.dumps(row) == json.dumps(expected), "incorrect data, order or fields")
    return p if p is not None else np.nan


def probe(data, p, key):
    """Repeat through the published entry point with independently regenerated inputs."""
    expected = run(PLAN["method"], *data, np.random.default_rng(0), binary=[False]*(D+2))
    compare_p(p, expected, PLAN["alpha"], PLAN["atol"], key)


def transfer(read, emit, *, probe_first=False, packing=False, results=None):
    code = study.source()
    values = np.full((2, 2, N), np.nan)
    costs, failures, full = defaultdict(list), Counter(), {}
    for j in range(100):
        name = f"ffci-permute/{j:04d}.json"
        payload = read(name)
        record = json.loads(payload)
        reps = study.block(j)
        rows = record["rows"]
        expected = dict(index=j, source=code, delegate=PLAN["delegate"], rows=rows)
        check(json.dumps(expected).encode() == payload and len(rows) == len(reps)*4, "wrong metadata or row count")
        stream = iter(rows)
        for r in reps:
            data = inputs(r)
            for i in (r % 2, 1-r % 2):
                full[i, r] = matrix_digest(data[0, i])
                for k in (r//2 % 2, 1-r//2 % 2):
                    row = next(stream)
                    p = validate(row, r, i, k, matrix_digest(data[k, i]))
                    if not np.isfinite(p):
                        failures[row["status"]] += 1
                    elif probe_first and r == 0:
                        probe(data[k, i], p, (k, i, r))
                    values[k, i, r] = p
                    costs[k, i].append([row[key] for key in ("wall_s", "cpu_s", "peak_mib", "warnings")])
        emit(name, payload)
    check(len(set(full.values())) == 2*N, "duplicate sample")
    return values, costs, failures, full


def contrasts(values):
    n = values.shape[-1]
    seed = entropy(old.PLAN["seed"], "linear", "null", "paired")
    ix = np.random.default_rng(seed).integers(n, size=(PLAN["bootstrap"], n))
    (a, b), (c, d) = values
    tests = [("permuted minus original", "cancellation", [c, a]),
             ("permuted minus original", "reinforcement", [d, b]),
             ("reinforcement minus cancellation", "original", [b, a]),
             ("reinforcement minus cancellation", "permuted", [d, c]),
             ("change in sign contrast", "permuted minus original", [d, c, b, a])]
    return [dict(comparison=name, condition=condition, scheduled=n, complete_pairs=np.isfinite(arms).all(0).sum(),
                 **contrast(arms, ix)) for name, condition, arms in tests]


def summarize(raw, prior, output, archive=None, verify_dir=None, probe_first=False):
    check(not output.exists() and not output.is_symlink(), "choose a fresh output")
    if verify_dir is not None:
        pin = json.loads((verify_dir/"summary.json").read_bytes())
        check(raw.is_file() and digest(raw) == pin["archive_sha256"], "wrong permutation archive")
    check(digest(prior) == PLAN["prior_archive_sha256"], "wrong previous archive")
    process = partial(transfer, probe_first=probe_first)
    if raw.is_file():
        check(archive is None, "cannot repack release")
        values, costs, failures, full = paired_archive.verify_archive(raw, process)
        archive = raw
    else:
        check(archive is not None and len(list(raw.iterdir())) == 100, "expected 100 shards and new archive")
        values, costs, failures, full = paired_archive.pack_archive({"ffci-permute": raw}, archive, process)
    prior_p = paired_archive.verify_archive(prior, partial(baseline, full=full))
    errors = [compare_p(values[0, i, r], prior_p[i, r], PLAN["alpha"], PLAN["atol"], (i, r))
              for i, r in np.argwhere(np.isfinite(values[0]))]
    rates = []
    for k, ordering in enumerate(PLAN["orders"]):
        for i, design in enumerate(PLAN["cases"]):
            wall, cpu, rss, warnings = np.asarray(costs[k, i]).T
            rates.append(dict(order=ordering, design=design, **rate(values[k, i]), median_wall_s=np.median(wall),
                              median_cpu_s=np.median(cpu), total_cpu_s=cpu.sum(), peak_worker_mib=rss.max(),
                              warned_calls=np.count_nonzero(warnings), warnings=int(warnings.sum())))
    pairs = contrasts(values)
    output.mkdir(parents=True)
    write(output/"rates.csv", rates)
    write(output/"contrasts.csv", pairs)
    diff = pairs[1]["diff"]
    receipt = dict(archive_sha256=digest(archive), prior_archive_sha256=digest(prior), source=study.source(),
                   manifest=digest(study.MANIFEST), analysis=digest(Path(__file__)), bootstrap=PLAN["bootstrap"],
                   delegate=PLAN["delegate"], native_seed=PLAN["native_seed"], trials=4*N, failures=failures,
                   checked_against_prior=len(errors), max_absolute_error=max(errors, default=None),
                   moved_over_margin=bool(abs(diff) > PLAN["margin"]) if diff is not None else None,
                   tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        check(compare(verify_dir, output) == 3, "missing outputs")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "prior", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    parser.add_argument("--probe", action="store_true", dest="probe_first")
    summarize(**vars(parser.parse_args()))
