"""Verify paired trials and summarize independent null calibration for the second release."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import reference_ranks
from ci_benchmark.runner import seed_for
from extension.challenge import FIELDS, MANIFEST, PLAN, SPLITS, cases, check, panel, source_id


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(directory):
    schedule = cases()
    files = sorted(directory.glob("*.csv"))
    check([p.name for p in files] == [f"{i:04d}.csv" for i in range(len(schedule))], "missing or extra shards")
    version = source_id()
    streams, paired, resources, hashes = {}, {}, {}, {}
    for path, (i, start) in zip(files, schedule, strict=True):
        meta = json.loads(path.with_suffix(".json").read_text())
        hashes[path.name] = digest(path)
        check(meta["sha256"] == hashes[path.name] and meta["source"] == version, "inconsistent input")
        family, n, d = PLAN["cases"][i]
        kind = panel(family)
        expected = {(method, split, rep) for method in PLAN["panels"][kind] for split in SPLITS
                    for rep in range(start, start + PLAN["block"])}
        with path.open() as f:
            reader = csv.DictReader(f)
            check(tuple(reader.fieldnames) == FIELDS, "unexpected columns")
            for row in reader:
                method, split, rep = row["method"], row["split"], int(row["rep"])
                check((int(row["case"]), row["family"], int(row["n"]), int(row["dz"]), row["panel"])
                      == (i, family, n, d, kind), "wrong case")
                check((method, split, rep) in expected, "duplicate or off-plan trial")
                expected.remove((method, split, rep))
                h = row["data_sha256"]
                check(len(h) == 64 and paired.setdefault((i, split, rep), h) == h, "unpaired samples")
                p = float(row["p"]) if row["p"] else np.nan
                check((row["status"] == "ok" and 0 <= p <= 1) or
                      (row["status"] not in ("", "ok") and not row["p"]), "inconsistent response")
                k = i, method, split
                if k not in streams:
                    streams[k] = np.full(PLAN["evaluation"], np.nan)
                    resources[k] = []
                streams[k][rep] = p
                cost = [float(row[field]) for field in ("wall_s", "cpu_s", "peak_mib", "warnings")]
                check(np.isfinite(cost).all() and min(cost) >= 0, "invalid resources")
                resources[k].append(cost)
        check(not expected, "incomplete schedule")
    check(len(set(paired.values())) == len(paired), "repeated dataset")
    return streams, resources, hashes, len(paired)


def samples(rng, count, size):
    return np.vstack([np.arange(size), rng.integers(size, size=(count, size))])


def bootstrap(p, ref, ix, rx, alpha):
    """The inclusive rank test rejects strictly below the kth reference value."""
    observed = p[ix]
    native = (observed <= alpha).mean(1)
    order = int(alpha * (len(ref) + 1))
    check(order > 0, "rank resolution is too low")
    cuts = np.partition(ref[rx], order - 1, axis=1)[:, order - 1]
    rank = (observed < cuts[:, None]).mean(1)
    check(np.isclose(rank[0], np.mean(reference_ranks(ref, p) <= alpha)), "rank discrepancy")
    return native, rank


def interval(values, name):
    if values is None:
        return {name + suffix: None for suffix in ("", "_lo", "_hi")}
    lo, hi = np.quantile(values[1:], [.025, .975])
    return {name: values[0], name + "_lo": lo, name + "_hi": hi}


def rates(p, ref, alpha):
    good = p[np.isfinite(p)]
    calibrated = reference_ranks(ref, good) if np.isfinite(ref).all() else None
    result = {}
    for name, values in (("native", good), ("rank", calibrated)):
        k = np.count_nonzero(values <= alpha) if values is not None else None
        result[name + "_rate"] = k / len(good) if k is not None and len(good) else None
        result[name + "_worst_low"] = k / len(p) if k is not None else None
        result[name + "_worst_high"] = (k + len(p) - len(good)) / len(p) if k is not None else None
    return result


def summarize(directory, destination):
    check(not destination.exists(), "use a fresh destination")
    streams, costs, hashes, data_count = load(directory)
    all_rates, contrasts, coverage = [], [], []
    alpha, band = PLAN["alpha"], PLAN["attained_band"]
    for i, (family, n, d) in enumerate(PLAN["cases"]):
        kind = panel(family)
        methods = PLAN["panels"][kind]
        default = methods[0]
        meta = dict(case=i, family=family, n=n, dz=d, panel=kind)
        rng = np.random.default_rng(seed_for(PLAN["seed"], family, n, "paired"))
        rx = samples(rng, PLAN["bootstrap"], PLAN["reference"])
        nulls = {}
        for split in SPLITS[1:]:
            ix = samples(rng, PLAN["bootstrap"], PLAN["evaluation"])
            failed, outside = [], []
            base = None
            for method in methods:
                p = streams[i, method, split]
                ref = streams[i, method, "reference"]
                nr, ne = int(np.isfinite(ref).sum()), int(np.isfinite(p).sum())
                complete = nr == len(ref) and ne == len(p)
                values = bootstrap(p, ref, ix, rx, alpha) if complete else None
                if method == default:
                    base = values
                stats = rates(p, ref, alpha)
                if split == "null":
                    nulls[method] = complete, stats["rank_rate"]
                if not (complete and nulls[method][0]):
                    failed.append(method)
                elif not band[0] <= nulls[method][1] <= band[1]:
                    outside.append(method)
                cost = np.array(costs[i, method, split])
                identity = dict(meta, method=method, split=split)
                row = dict(identity, scheduled=len(p), completed=ne, valid_reference=nr, **stats,
                           median_wall_s=np.median(cost[:, 0]), median_cpu_s=np.median(cost[:, 1]),
                           peak_worker_mib=cost[:, 2].max(), warning_count=int(cost[:, 3].sum()))
                diff = dict(identity, baseline=default)
                for j, label in enumerate(("native", "rank")):
                    a = interval(values[j] if values else None, label + "_rate")
                    del a[label + "_rate"]
                    row.update(a)
                    diff.update(interval(values[j] - base[j] if base and values else None, label + "_diff"))
                all_rates.append(row)
                if method != default:
                    contrasts.append(diff)
            coverage.append(dict(meta, split=split, candidates=len(methods), retained=not (failed or outside),
                                 incomplete="|".join(failed), outside_band="|".join(outside)))
    destination.mkdir(parents=True)
    tables = {}
    for name, rows in (("rates.csv", all_rates), ("paired.csv", contrasts), ("coverage.csv", coverage)):
        path = destination / name
        with path.open("x", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        tables[name] = digest(path)
    receipt = dict(manifest=digest(MANIFEST), runner=source_id(), summary=digest(Path(__file__)),
                   cases=len(PLAN["cases"]), datasets=data_count, attempts=sum(map(len, streams.values())),
                   failures=sum(int(np.isnan(x).sum()) for x in streams.values()), tables=tables, shards=hashes)
    (destination / "summary.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print({k: v for k, v in receipt.items() if k not in ("tables", "shards")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.destination)
