"""Check the paired dimension study and reproduce its published tables from the trial archive."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from ci_benchmark.runner import seed_for
from extension import paired_archive, sign_dimensions as study
from extension.challenge import check, ROOT
from extension.check_challenge import matrix_digest
from extension.check_kci_controls import fisher, native_mixture, observations
from extension.check_kci_dimension import compare, gamma_tail, reference_product
from extension.kci_conservative_summary import rate
from extension.kci_dimension import digest
from extension.kci_dimension_summary import resources, write
from extension.replay_selection import compare as check_outputs
from extension.sign_dimensions import PLAN
from extension.sign_extension_check import probes
from extension.sign_extension_summary import contrast, trial


PUBLISHED = ROOT / "results/sign-dimensions"
N = PLAN["null_draws"]


def reconstruct():
    """Independently regenerate each original draw once and hash the four prefixes of Z."""
    full, small, examples = {}, defaultdict(dict), {}
    for i, design in enumerate(PLAN["cases"]):
        for rep in range(N):
            data = observations(study.signs.PLAN, design, "null", rep)
            full[i, rep] = matrix_digest(data)
            x, y, z = data
            for d in PLAN["dimensions"]:
                subset = x, y, z[:, :d].copy()
                small[d][i, "null", rep] = matrix_digest(subset)
                if rep == 0:
                    examples[d, i] = subset
    unique = set(full.values()).union(*(r.values() for r in small.values()))
    check(len(unique) == 20000, "duplicate or missing inputs")
    return full, small, examples


def numerical_checks(values, examples):
    """Use independent linear algebra or direct library calls on the first draw per sign and d."""
    count = 0
    for (d, i), data in examples.items():
        seed = study.signs.method_seed("rcot_causal_learn", "null", 0)
        answers = list(probes(data, seed))
        product = reference_product(data, 1., 1 / np.sqrt(d), 2.)
        answers.extend([("balanced_wide_1_gamma", gamma_tail(*product), 1e-6),
                        ("fisher_all", fisher(data, d), 1e-10),
                        ("cl_median_xy", native_mixture(data), 1e-6)])
        check({m for m, _, _ in answers} == set(PLAN["methods"]), "incomplete probes")
        for m, expected, tolerance in answers:
            actual = values[d, i, m][0]
            if np.isfinite(actual):
                compare(actual, expected, PLAN["alpha"], tolerance, (d, i, m))
                count += 1
    return count


def read_block(payload, task, full, hashes):
    d, start = task
    rows = csv.DictReader(io.StringIO(payload.decode("ascii")), quoting=csv.QUOTE_NONE)
    check(tuple(rows.fieldnames) == study.HEADER, "different columns")
    remaining = {(i, m, r) for i in (0, 1) for m in PLAN["methods"] for r in range(start, start + PLAN["block"])}
    for row in rows:
        check(None not in row and None not in row.values() and int(row["dz"]) == d, "wrong dimension or fields")
        i, m, r = int(row["case"]), row["method"], int(row["rep"])
        check((i, m, r) in remaining and row["original_sha256"] == full[i, r], "wrong original or repeated call")
        p, cost = trial(row, "null", remaining, hashes[d])
        # Only the canonical ASCII representation of checked field values can enter a release.
        expected = (i, m, "null", r, hashes[d][i, "null", r], p if np.isfinite(p) else "", row["status"],
                    *cost, study.signs.method_seed(m, "null", r), d, full[i, r])
        check(tuple(row.values()) == tuple(map(str, expected)), "unexpected trial field")
        yield (d, i, m), r, p, cost, row["status"]
    check(not remaining, "missing trial")


def transfer(read, emit, *, packing=False, results=None):
    tasks = study.schedule()
    full, hashes, examples = reconstruct()
    values = {(d, i, m): np.full(N, np.nan) for d in PLAN["dimensions"] for i in (0, 1) for m in PLAN["methods"]}
    costs, failures = defaultdict(list), Counter()
    code, ordered, metadata = study.source(), sha256(), sha256()
    for j, task in enumerate(tasks):
        name = f"sign-dimensions/{j:04d}"
        data, meta = read(name + ".csv"), read(name + ".json")
        checksum = sha256(data)
        check(json.dumps(study.metadata(task, checksum.hexdigest(), code)).encode() == meta, "changed metadata")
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
                  original_null_datasets=len(full), nested_datasets=sum(map(len, hashes.values())),
                  numerical_probes=numerical_checks(values, examples), prior_tables=PLAN["prior_tables"])
    check(report["trials"] == 112000, "incorrect total")
    return values, costs, report


def previous():
    """Identify the seven archived sign comparisons and verify their paired counts."""
    rates, pairs = {}, {}
    for name in PLAN["prior_tables"]:
        origin, filename = name.split("/")
        with (ROOT / "results" / name).open(newline="") as f:
            for row in csv.DictReader(f):
                if row["split"] != "null":
                    continue
                if filename != "contrasts.csv":
                    m, i = row["method"], int(row["case"])
                    if m in PLAN["methods"] and i in (0, 1):
                        check((m, i) not in rates and int(row["scheduled"]) == int(row["completed"]) == N,
                              "bad original counts")
                        check(row["design"] == PLAN["cases"][i] and int(row["rejections"]) / N == float(row["rate"]),
                              "inconsistent original rate")
                        row.update(failures=0, origin=origin, dz=PLAN["prior_dz"])
                        rates[m, i] = row
                else:
                    m = row["left_method"]
                    if m not in PLAN["methods"] or m != row["right_method"]:
                        continue
                    if origin == "kci-controls" and (row["left_case"], row["right_case"]) != ("1", "0"):
                        continue
                    if origin == "sign-extension" and row["contrast"] != "sign":
                        continue
                    check(m not in pairs, "duplicate original comparison")
                    counts = {k: int(row[k]) for k in ("left_only", "right_only")}
                    stats = {k: float(row[k]) for k in ("diff", "diff_lo", "diff_hi")}
                    check((counts["left_only"] - counts["right_only"]) / N == stats["diff"], "bad original change")
                    upper = None if sum(counts.values()) else 1 - .05**(1 / N)
                    pairs[m] = dict(dz=PLAN["prior_dz"], method=m, origin=origin, contrast="sign",
                                    scheduled=N, complete_pairs=N, **counts, **stats, discordance_upper=upper)
    check(len(rates) == 14 and len(pairs) == 7, "missing original rows")
    for m in PLAN["methods"]:
        change = int(rates[m, 1]["rejections"]) - int(rates[m, 0]["rejections"])
        check(change / N == pairs[m]["diff"], "inconsistent sign comparison")
    return rates, pairs


def analyze(values, costs):
    rates, pairs = [], []
    rng = np.random.default_rng(seed_for(PLAN["seed"], "linear", "null", "paired"))
    ix = rng.integers(N, size=(PLAN["bootstrap"], N))
    base = PLAN["dimensions"][0]
    for d in PLAN["dimensions"]:
        for m in PLAN["methods"]:
            for i, design in enumerate(PLAN["cases"]):
                key = d, i, m
                rates.append(dict(dz=d, case=i, design=design, method=m, split="null", origin="sign-dimensions",
                                  **rate(values[key]), **resources(costs[key])))
            arms = [values[d, i, m] for i in (1, 0)]
            for label in ("sign", "sign_minus_d2"):
                if label == "sign_minus_d2":
                    if d == base:
                        continue
                    arms.extend(values[base, i, m] for i in (1, 0))
                pairs.append(dict(dz=d, method=m, origin="sign-dimensions", contrast=label, scheduled=N,
                                  complete_pairs=np.isfinite(arms).all(0).sum(), **contrast(arms, ix)))
    old, comparisons = previous()
    for m in PLAN["methods"]:
        rates.extend(old[m, i] for i in (0, 1))
        pairs.append(comparisons[m])
    check(len(rates) == 70 and len(pairs) == 56, "wrong table lengths")
    return rates, pairs


def summarize(raw, output, archive=None, verify=None):
    check(not output.exists() and not output.is_symlink(), "choose a fresh output directory")
    if raw.is_file():
        check(archive is None, "cannot repack a release")
        if verify is not None:
            pin = json.loads((verify / "summary.json").read_bytes())["archive_sha256"]
            check(digest(raw) == pin, "wrong release archive")
        values, costs, report = paired_archive.verify_archive(raw, transfer)
        archive = raw
    else:
        check(archive is not None, "supply a new archive path")
        expected = {f"{j:04d}.{suffix}" for j in range(len(study.schedule())) for suffix in ("csv", "json")}
        check({p.name for p in raw.iterdir()} == expected, "missing or extra files")
        values, costs, report = paired_archive.pack_archive({"sign-dimensions": raw}, archive, transfer)
    rates, pairs = analyze(values, costs)
    report.update(archive_sha256=digest(archive), tables={})
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp) / "tables"
        work.mkdir()
        for name, rows in (("rates.csv", rates), ("contrasts.csv", pairs)):
            write(work / name, rows)
            report["tables"][name] = digest(work / name)
        (work / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if verify is not None:
            check(check_outputs(verify, work) == 3, "missing outputs")
        work.rename(output)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Original shard directory or published trial archive")
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path, help="Fresh archive path when packing raw shards")
    check_group = parser.add_mutually_exclusive_group()
    check_group.add_argument("--verify", dest="verify_dir", action="store_const", const=PUBLISHED)
    check_group.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.output, args.archive, args.verify_dir)
