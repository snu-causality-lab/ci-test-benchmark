"""Validate and compare paired native null decisions from GFCM and FFCI."""

import argparse
from collections import Counter, defaultdict
import csv
from functools import partial
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from ci_benchmark.runner import seed_for
from extension import paired_archive, sign_defaults as study, sign_dimensions_summary as prior
from extension.challenge import check, ROOT
from extension.check_kci_dimension import compare as compare_p
from extension.kci_conservative_summary import rate
from extension.kci_dimension import digest
from extension.kci_dimension_summary import resources, write
from extension.replay_selection import compare
from extension.sign_defaults import PLAN
from extension.sign_extension_check import entropy
from extension.sign_extension_summary import contrast


PUBLISHED = ROOT / "results/sign-defaults"
N = PLAN["null_draws"]


def check_prior(path, full, hashes):
    """Compare both the full and the truncated identifiers with the released v2.7.0 trials."""
    check(digest(path) == PLAN["prior_archive_sha256"], "wrong dimension release")

    def verify(read, emit, *, results=None):
        total = 0
        for j, task in enumerate(study.prior.schedule()):
            name = f"sign-dimensions/{j:04d}"
            data = read(name + ".csv")
            read(name + ".json")
            total += sum(1 for _ in prior.read_block(data, task, full, hashes))
        return total

    matched = paired_archive.verify_archive(path, verify)
    check(matched == 112000, "missing prior observations")
    print(f"Checked both data identifiers for {matched} prior calls.")


def probe_backends(values):
    """One probe per method and sign at each dimension, with raw continuous inputs."""
    from ci_benchmark.ffci_adapter import run_ffci
    from ci_benchmark.gfcm_adapter import _backend
    from extension.check_kci_controls import observations

    config, unified_test = _backend()
    checked = 0
    for i, design in enumerate(PLAN["cases"]):
        x, y, z = observations(study.prior.signs.PLAN, design, "null", 0)
        for d in PLAN["dimensions"]:
            for m in PLAN["methods"]:
                actual = values[d, i, m][0]
                if not np.isfinite(actual):
                    continue
                rng = np.random.default_rng(entropy(PLAN["seed"], m, "linear", PLAN["n"], "null", 0))
                data = x.copy(), y.copy(), z[:, :d].copy()
                if m == "gfcm_author":
                    p = unified_test(*data, config=config, seed=int(rng.integers(2**32)),
                                     x_cat=False, y_cat=False, z_cat=[False] * d)
                else:
                    p = run_ffci(*data, rng, None, binary=[False] * (d + 2))
                compare_p(actual, float(p), PLAN["alpha"], 1e-6, (d, i, m))
                checked += 1
    print(f"Rechecked {checked} completed calls with continuous endpoint flags.")


def read_block(payload, task, full, hashes):
    d, start = task
    rows = csv.DictReader(io.StringIO(payload.decode("ascii")), quoting=csv.QUOTE_NONE)
    check(tuple(rows.fieldnames) == study.HEADER, "different columns")
    remaining = {(i, m, r) for i in (0, 1) for m in PLAN["methods"] for r in range(start, start + PLAN["block"])}
    for row in rows:
        check(None not in row and None not in row.values() and int(row["dz"]) == d, "wrong dimension or fields")
        i, m, r = int(row["case"]), row["method"], int(row["rep"])
        key = i, m, r
        check(key in remaining and row["original_sha256"] == full[i, r], "wrong original or repeated call")
        remaining.remove(key)
        seed = entropy(PLAN["seed"], m, "linear", PLAN["n"], "null", r)
        status = row["status"]
        if status == "ok":
            p = float(row["p"])
            check(0 <= p <= 1, "invalid p-value")
        else:
            check(status in study.FAILURES and not row["p"], "invalid failure")
            p = np.nan
        cost = [float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib")]
        cost.extend(int(row[k]) for k in ("warnings", "convergence"))
        check(np.isfinite(cost).all() and min(cost) >= 0 and cost[3] >= cost[4], "invalid resources")
        expected = (i, m, "null", r, hashes[d][i, "null", r], p if status == "ok" else "", status,
                    *cost, seed, d, full[i, r])
        check(tuple(row.values()) == tuple(map(str, expected)), "different data, seed or trial fields")
        yield (d, i, m), r, p, cost, status
    check(not remaining, "missing trial")


def transfer(read, emit, *, original=None, probe=False, packing=False, results=None):
    tasks = study.schedule()
    full, hashes, _ = prior.reconstruct()
    hashes[100] = {(i, "null", r): h for (i, r), h in full.items()}
    if original is not None:
        check_prior(original, full, hashes)
    values = {(d, i, m): np.full(N, np.nan) for d in PLAN["dimensions"] for i in (0, 1) for m in PLAN["methods"]}
    costs, failures = defaultdict(list), Counter()
    code, ordered, metadata = study.source(), sha256(), sha256()
    for j, task in enumerate(tasks):
        name = f"sign-defaults/{j:04d}"
        data, meta = read(name + ".csv"), read(name + ".json")
        checksum = sha256(data)
        check(json.dumps(study.metadata(task, checksum.hexdigest(), code)).encode() == meta, "different metadata")
        ordered.update(checksum.digest())
        metadata.update(sha256(meta).digest())
        for key, rep, p, cost, status in read_block(data, task, full, hashes):
            values[key][rep] = p
            costs[key].append(cost)
            if status != "ok":
                failures[status] += 1
        emit(name + ".csv", data)
        emit(name + ".json", meta)
    report = dict(source=code, manifest=digest(study.MANIFEST), summary=digest(Path(__file__)),
                  ordered_sha256=ordered.hexdigest(), metadata_sha256=metadata.hexdigest(),
                  shards=len(tasks), trials=sum(map(len, costs.values())), failures=failures,
                  reconstructed_datasets=sum(map(len, hashes.values())), bootstrap=PLAN["bootstrap"])
    check(report["trials"] == 40000 and report["reconstructed_datasets"] == 20000, "unexpected counts")
    if probe:
        probe_backends(values)
    return values, costs, report


def criterion(cancellation, reinforcement):
    if cancellation["failures"] or reinforcement["failures"]:
        return None
    lo, hi = PLAN["band"]
    return bool(lo <= cancellation["rate"] <= hi and reinforcement["rate"] > PLAN["reinforcement_threshold"])


def analyze(values, costs):
    rates, pairs = [], []
    rng = np.random.default_rng(seed_for(PLAN["seed"], "linear", "null", "paired"))
    ix = rng.integers(N, size=(PLAN["bootstrap"], N))
    for d in PLAN["dimensions"]:
        for m in PLAN["methods"]:
            arms = [values[d, i, m] for i in (0, 1)]
            cells = list(map(rate, arms))
            for i, design in enumerate(PLAN["cases"]):
                rates.append(dict(dz=d, case=i, design=design, method=m, split="null",
                                  **cells[i], **resources(costs[d, i, m])))
            pairs.append(dict(dz=d, method=m, scheduled=N, complete_pairs=np.isfinite(arms).all(0).sum(),
                              cancellation=cells[0]["rate"], reinforcement=cells[1]["rate"],
                              in_band_then_above_10=criterion(*cells), **contrast(arms[::-1], ix)))
    return rates, pairs


def summarize(raw, output, archive=None, verify=None, original=None, probe=False):
    check(not output.exists() and not output.is_symlink(), "use a fresh output directory")
    process = partial(transfer, original=original, probe=probe)
    if raw.is_file():
        check(archive is None, "cannot repack a release")
        if verify is not None:
            pin = json.loads((verify / "summary.json").read_bytes())["archive_sha256"]
            check(digest(raw) == pin, "wrong release archive")
        values, costs, report = paired_archive.verify_archive(raw, process)
        archive = raw
    else:
        check(archive is not None, "supply a fresh archive path")
        expected = {f"{j:04d}.{suffix}" for j in range(len(study.schedule())) for suffix in ("csv", "json")}
        check({p.name for p in raw.iterdir()} == expected, "missing or extra files")
        values, costs, report = paired_archive.pack_archive({"sign-defaults": raw}, archive, process)
    rates, pairs = analyze(values, costs)
    report.update(archive_sha256=digest(archive), tables={},
                  complete_comparisons=sum(r["in_band_then_above_10"] is not None for r in pairs),
                  in_band_then_above_10=sum(r["in_band_then_above_10"] is True for r in pairs))
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp) / "tables"
        work.mkdir()
        for name, rows in (("rates.csv", rates), ("contrasts.csv", pairs)):
            write(work / name, rows)
            report["tables"][name] = digest(work / name)
        (work / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if verify is not None:
            check(compare(verify, work) == 3, "missing outputs")
        work.rename(output)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Original shard directory or released archive")
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--prior", type=Path, help="Also check all paired identifiers in the v2.7.0 archive")
    parser.add_argument("--probe", action="store_true", help="Recheck one call per dimension, method and sign")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", dest="verify_dir", action="store_const", const=PUBLISHED)
    group.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.output, args.archive, args.verify_dir, args.prior, args.probe)
