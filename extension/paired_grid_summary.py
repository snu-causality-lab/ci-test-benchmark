"""Validate and compare paired native null decisions from the 12-setting grid."""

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
from scipy.stats import binomtest

from extension import paired_archive, paired_grid as study, sign_dimensions_summary as prior
from extension.challenge import check, ROOT
from extension.check_kci_dimension import compare as compare_p
from extension.kci_conservative_summary import rate
from extension.kci_dimension import digest
from extension.kci_dimension_summary import resources, write
from extension.replay_selection import compare
from extension.paired_grid import PLAN
from extension.equal_tuning_summary import probes
from extension.sign_defaults_summary import criterion
from extension.paired_screen import pairs as panel
from extension.check_kci_controls import observations
from extension.sign_extension_check import entropy
from extension.sign_extension_summary import contrast


PUBLISHED = ROOT / "results/paired-grid"
N = PLAN["null_draws"]



def numerical_checks(values):
    count = 0
    seed = entropy(PLAN["seed"], "rcot_causal_learn", "linear", PLAN["n"], "null", 0)
    for i, design in enumerate(PLAN["cases"]):
        x, y, z = observations(study.draws.prior.signs.PLAN, design, "null", 0)
        for d in PLAN["dimensions"]:
            for m, p, atol in probes((x.copy(), y.copy(), z[:, :d].copy()), seed):
                actual = values[d, i, m][0]
                if np.isfinite(actual):
                    compare_p(actual, p, PLAN["alpha"], atol, (d, i, m))
                    count += 1
    return count


def read_choices():
    with study.CHOICES.open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["family"] == "linear" and int(r["dz"]) in PLAN["dimensions"]]
    choices = {(int(r["dz"]), r["method"]): dict(group=r["group"], default=r["default"], chosen=r["chosen"],
                                                fallback=r["fallback"]) for r in rows}
    for d in PLAN["dimensions"]:
        for g, methods in study.grid.PLAN["groups"].items():
            block = [choices[d, m] for m in methods]
            check(all(r["group"] == g for r in block) and sum(r["chosen"] == "True" for r in block) == 1,
                  "invalid selection")
    return choices


def verify_rates(rows):
    names = {"cl_empirical": "kci_causal_learn", "cl_median_xy": "cl_median_xy",
             "rcot_100": "rcot_causal_learn", "gcm_krr_0.001": "gcm_krr"}
    previous = {(r["dz"], r["method"]): r for r in panel("sign-dimensions")}
    overlap = [r for r in rows if r["method"] in names]
    check(len(overlap) == 24, "wrong overlap")
    for r in overlap:
        target = previous[r["dz"], names[r["method"]]][r["design"]]
        check(r["worst_low"] <= target <= r["worst_high"], "original decisions changed")


def simultaneous(cell):
    if cell["failures"]:
        return None, None
    return tuple(binomtest(cell["rejections"], N).proportion_ci(confidence_level=1-.05/72))


def read_block(payload, task, full, hashes):
    d, start = task
    rows = csv.DictReader(io.StringIO(payload.decode("ascii")), quoting=csv.QUOTE_NONE)
    check(tuple(rows.fieldnames) == study.draws.HEADER, "different columns")
    remaining = {(i, m, r) for i in (0, 1) for m in PLAN["methods"] for r in range(start, start + PLAN["block"])}
    for row in rows:
        check(None not in row and None not in row.values() and int(row["dz"]) == d, "wrong dimension or fields")
        i, m, r = int(row["case"]), row["method"], int(row["rep"])
        key = i, m, r
        check(key in remaining and row["original_sha256"] == full[i, r], "wrong original or repeated call")
        remaining.remove(key)
        seed = entropy(PLAN["seed"], study.SEEDS[study.grid.SETTINGS[m][0]], "linear", PLAN["n"], "null", r)
        status = row["status"]
        if status == "ok":
            p = float(row["p"])
            check(0 <= p <= 1, "invalid p-value")
        else:
            check(status in paired_archive.ERRORS and not row["p"], "invalid failure")
            p = np.nan
        cost = [float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib")]
        cost.extend(int(row[k]) for k in ("warnings", "convergence"))
        check(np.isfinite(cost).all() and min(cost) >= 0 and cost[3] >= cost[4], "invalid resources")
        expected = (i, m, "null", r, hashes[d][i, "null", r], p if status == "ok" else "", status,
                    *cost, seed, d, full[i, r])
        check(tuple(row.values()) == tuple(map(str, expected)), "different data, seed or trial fields")
        yield (d, i, m), r, p, cost, status
    check(not remaining, "missing trial")


def transfer(read, emit, *, packing=False, results=None):
    tasks = study.schedule()
    full, hashes, _ = prior.reconstruct()
    hashes[100] = {(i, "null", r): h for (i, r), h in full.items()}
    values = {(d, i, m): np.full(N, np.nan) for d in PLAN["dimensions"] for i in (0, 1) for m in PLAN["methods"]}
    costs, failures = defaultdict(list), Counter()
    code, ordered, metadata = study.source(), sha256(), sha256()
    for j, task in enumerate(tasks):
        name = f"paired-grid/{j:04d}"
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
    check(report["trials"] == 144000 and report["reconstructed_datasets"] == 20000, "unexpected counts")
    report["numerical_checks"] = numerical_checks(values)
    return values, costs, report


def analyze(values, costs):
    rates, pairs = [], []
    choices = read_choices()
    rng = np.random.default_rng(seed_for(PLAN["seed"], "linear", "null", "paired"))
    ix = rng.integers(N, size=(PLAN["bootstrap"], N))
    for d in PLAN["dimensions"]:
        for m in PLAN["methods"]:
            arms = [values[d, i, m] for i in (0, 1)]
            cells = list(map(rate, arms))
            flags = choices[d, m]
            bounds = [simultaneous(cell) for cell in cells]
            for i, design in enumerate(PLAN["cases"]):
                rates.append(dict(dz=d, case=i, design=design, method=m, split="null",
                                  simultaneous_lo=bounds[i][0], simultaneous_hi=bounds[i][1],
                                  **cells[i], **resources(costs[d, i, m])))
            pairs.append(dict(dz=d, method=m, **flags, scheduled=N, complete_pairs=np.isfinite(arms).all(0).sum(),
                              cancellation=cells[0]["rate"], reinforcement=cells[1]["rate"],
                              in_band_then_above_10=criterion(*cells),
                              bounds_inside=(bounds[0][0] >= .025 and bounds[0][1] <= .075 and bounds[1][0] > .10)
                              if all(c["completed"] == N for c in cells) else None,
                              **contrast(arms[::-1], ix)))
    verify_rates(rates)
    return rates, pairs


def summarize(raw, output, archive=None, verify=None):
    check(not output.exists() and not output.is_symlink(), "use a fresh output directory")
    if raw.is_file():
        check(archive is None, "cannot repack a release")
        if verify is not None:
            pin = json.loads((verify / "summary.json").read_bytes())["archive_sha256"]
            check(digest(raw) == pin, "wrong release archive")
        values, costs, report = paired_archive.verify_archive(raw, transfer)
        archive = raw
    else:
        check(archive is not None, "supply a fresh archive path")
        expected = {f"{j:04d}.{suffix}" for j in range(len(study.schedule())) for suffix in ("csv", "json")}
        check({p.name for p in raw.iterdir()} == expected, "missing or extra files")
        values, costs, report = paired_archive.pack_archive({"paired-grid": raw}, archive, transfer)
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
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", dest="verify_dir", action="store_const", const=PUBLISHED)
    group.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.output, args.archive, args.verify_dir)
