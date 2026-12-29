"""Verify GP trials against the earlier three-covariate empirical KCI trials."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

import numpy as np

from extension import gp_sign as study, paired_archive, sign_dimensions_summary as prior
from extension.challenge import check, ROOT
from extension.kci_conservative_summary import rate
from extension.kci_dimension import digest
from extension.kci_dimension_summary import resources, write
from extension.replay_selection import compare
from extension.sign_extension_check import entropy
from extension.sign_extension_summary import contrast

PLAN, GP = study.study.PLAN, study.METHOD
N, EMPIRICAL = PLAN["null_draws"], "kci_causal_learn"


def empirical(path, full, hashes):
    receipt = json.loads((ROOT/"results/sign-dimensions/summary.json").read_text())
    check(digest(path) == receipt["archive_sha256"], "wrong comparison release")

    def collect(read, write, *, results=None):
        values = np.full((2, N), np.nan)
        for j, task in enumerate(study.study.schedule()):
            data = read(f"sign-dimensions/{j:04d}.csv")
            read(f"sign-dimensions/{j:04d}.json")
            if task[0] != 3:
                continue
            for (_, i, m), r, p, _, _ in prior.read_block(data, task, full, hashes):
                if m == EMPIRICAL:
                    values[i, r] = p
        check(np.isfinite(values).all(), "missing empirical KCI trials")
        return values

    return paired_archive.verify_archive(path, collect)


def read_block(data, j, full, hashes):
    rows = csv.DictReader(io.StringIO(data.decode("ascii")), quoting=csv.QUOTE_NONE)
    check(tuple(rows.fieldnames) == study.study.HEADER, "changed columns")
    remaining = {(i, r) for r in study.pairs(j) for i in (0, 1)}
    for row in rows:
        i, r = int(row["case"]), int(row["rep"])
        check((i, r) in remaining, "unexpected replicate")
        remaining.remove((i, r))
        status = row["status"]
        p = float(row["p"]) if status == "ok" else None
        check((p is not None and 0 <= p <= 1) or (p is None and status in study.ERRORS), "bad outcome")
        cost = [float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib")]
        cost.extend(int(row[k]) for k in ("warnings", "convergence"))
        check(np.isfinite(cost).all() and min(cost) >= 0 and cost[3] >= cost[4], "invalid resources")
        seed = entropy(PLAN["seed"], GP, "linear", PLAN["n"], "null", r)
        expected = (i, GP, "null", r, hashes[3][i, "null", r], "" if p is None else p, status,
                    *cost, seed, 3, full[i, r])
        check(tuple(row.values()) == tuple(map(str, expected)), "unmatched sample, seed or field")
        yield i, r, p, status, cost
    check(not remaining, "incomplete GP block")


def summarize(raw, previous, output, archive=None, probe=False, verify_dir=None):
    check(not output.exists() and not output.is_symlink(), "choose fresh GP output")
    if verify_dir is not None:
        pin = json.loads((verify_dir/"summary.json").read_text())
        check(raw.is_file() and digest(raw) == pin["archive_sha256"], "wrong published GP archive")
    full, hashes, examples = prior.reconstruct()
    baseline = empirical(previous, full, hashes)
    values, costs, failures = np.full((2, N), np.nan), [[], []], Counter()
    code = study.source()

    def transfer(read, emit, *, packing=False, results=None):
        for j in range(N//study.BLOCK):
            name = f"gp-sign/{j:04d}"
            data, meta = read(name+".csv"), read(name+".json")
            expected = dict(index=j, source=code, sha256=sha256(data).hexdigest())
            check(json.dumps(expected).encode() == meta, "incorrect GP metadata")
            for i, r, p, status, cost in read_block(data, j, full, hashes):
                if p is None:
                    failures[status] += 1
                else:
                    values[i, r] = p
                costs[i].append(cost)
            emit(name+".csv", data)
            emit(name+".json", meta)

    if raw.is_dir():
        check(archive is not None and len(list(raw.iterdir())) == 2*N//study.BLOCK, "check GP input")
        paired_archive.pack_archive({"gp-sign": raw}, archive, transfer)
    else:
        check(archive is None, "cannot repack GP release")
        paired_archive.verify_archive(raw, transfer)
        archive = raw

    if probe:
        from causallearn.utils.KCI.KCI import KCI_CInd
        for i in range(2):
            check(np.isfinite(values[i, 0]), "probe timed out")
            x, y, z = examples[3, i]
            np.random.seed(entropy(PLAN["seed"], GP, "linear", PLAN["n"], "null", 0) % 2**32)
            gp = KCI_CInd(est_width="empirical", use_gp=True, approx=True)
            p = gp.compute_pvalue(x[:, None], y[:, None], z)[0]
            prior.compare(values[i, 0], p, .05, 1e-6, (3, i, GP))
        print("Matched direct GP calls for both signs")

    rates = [dict(design=name, **rate(values[i]), **resources(costs[i])) for i, name in enumerate(PLAN["cases"])]
    seed = study.study.seed_for(PLAN["seed"], "linear", "null", "paired")
    ix = np.random.default_rng(seed).integers(N, size=(PLAN["bootstrap"], N))
    pairs = [dict(comparison="GP reinforcement minus cancellation", **contrast(values[::-1], ix))]
    for i, name in enumerate(PLAN["cases"]):
        pairs.append(dict(comparison="GP minus empirical "+name, **contrast([values[i], baseline[i]], ix)))
    output.mkdir(parents=True)
    write(output/"rates.csv", rates)
    write(output/"contrasts.csv", pairs)
    receipt = dict(source=code, analysis=digest(Path(__file__)), archive_sha256=digest(archive),
                   prior_archive_sha256=digest(previous), trials=2*N, bootstrap=PLAN["bootstrap"], failures=failures,
                   tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        check(compare(verify_dir, output) == 3, "missing GP outputs")
    print(receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "previous", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--verify-dir", type=Path)
    summarize(**vars(parser.parse_args()))
