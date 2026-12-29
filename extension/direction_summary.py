"""Check the paired direction experiment and summarize native and inclusive-rank results."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.runner import seed_for
from extension import check_challenge, direction
from extension.challenge import check, ROOT
from extension.challenge_summary import interval, samples
from extension.direction import PLAN, BASE
from extension.kci_dimension import digest
from extension.kci_dimension_summary import resources, write
from extension.kci_inference import evaluate


POSITIVE, NEGATIVE = "local_3", "negative_3"


def reconstruct(i, split, rep):
    """Replay via the independent v2 checker, including the negative innovation term."""
    case = BASE["cases"][i]
    family, n, _ = case
    seed = BASE["seed"]
    data, _ = check_challenge.reconstruct(case, POSITIVE if split == NEGATIVE else split, rep, seed, None)
    if split != NEGATIVE:
        return data
    x, positive, z = data
    noise = check_challenge.rng_for("innovations", seed, family, n, POSITIVE, rep)
    e, f = noise.standard_normal(n), noise.standard_normal(n)
    a, b = z[:, 0], z[:, 1]
    mu = .3 * a + .5 * b if family == "linear" else np.cos(b) + .4 * a * b
    rho = 3 / np.sqrt(n)
    negative = mu + (f * np.sqrt(1 - rho**2) - rho * e)
    check(np.allclose(positive - negative, 2 * rho * e, atol=1e-14, rtol=0), "unpaired innovations")
    return x, negative, z


def read(raw):
    tasks = direction.schedule()
    expected = {raw / f"{j:04d}.{ext}" for j in range(len(tasks)) for ext in ("csv", "json")}
    check(set(raw.iterdir()) == expected, "unexpected or missing shards")
    streams = {(i, m, s): np.full(BASE["evaluation"], np.nan) for i in PLAN["cases"]
               for m in PLAN["methods"] for s in PLAN["splits"]}
    source, ordered, metadata = direction.source(), sha256(), sha256()
    hashes, costs, failures, versions, hosts = {}, defaultdict(list), Counter(), {}, Counter()
    for j, (i, start) in enumerate(tasks):
        path = raw / f"{j:04d}.csv"
        sidecar = path.with_suffix(".json")
        meta = json.loads(sidecar.read_bytes())
        check(meta["mode"] == "direction" and meta["source"] == source and meta["task"] == [i, start]
              and digest(path) == meta["sha256"], "inconsistent shard")
        check(all(meta["packages"][name] == pin for name, pin in PLAN["packages"].items()), "wrong package")
        for k in ("python", "packages"):
            check(versions.setdefault(k, meta[k]) == meta[k], "inconsistent versions")
        hosts[meta["host"]] += 1
        ordered.update(bytes.fromhex(meta["sha256"]))
        metadata.update(bytes.fromhex(digest(sidecar)))
        reps = range(start, start + PLAN["block"])
        remaining = {(m, s, r) for m in PLAN["methods"] for s in PLAN["splits"] for r in reps}
        for split in PLAN["splits"]:
            for rep in reps:
                hashes[i, split, rep] = check_challenge.matrix_digest(reconstruct(i, split, rep))
        with path.open(newline="") as stream:
            reader = csv.DictReader(stream)
            check(tuple(reader.fieldnames) == direction.HEADER, "wrong columns")
            for row in reader:
                method, split, rep = row["method"], row["split"], int(row["rep"])
                check(i == int(row["case"]) and (method, split, rep) in remaining, "unexpected or duplicate call")
                remaining.remove((method, split, rep))
                check(row["data_sha256"] == hashes[i, split, rep], "data reconstruction failed")
                check(int(row["method_seed"]) == direction.method_seed(i, method, split, rep), "changed seed")
                key = i, method, split
                if row["status"] == "ok":
                    p = float(row["p"])
                    check(0 <= p <= 1, "invalid p-value")
                    streams[key][rep] = p
                else:
                    check(row["status"] in ("ArithmeticError", "LinAlgError", "FloatingPointError", "OverflowError",
                                            "ZeroDivisionError", "RuntimeError", "ValueError")
                          and not row["p"], "invalid failure")
                    failures[row["status"]] += 1
                cost = [float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib")]
                cost.extend(int(row[k]) for k in ("warnings", "convergence"))
                check(np.isfinite(cost).all() and min(cost) >= 0 and cost[3] >= cost[4], "invalid resources")
                costs[key].append(cost)
        check(not remaining, "missing trials")
    check(len(set(hashes.values())) == len(hashes) == 7680, "duplicate or missing matrices")
    receipt = dict(source=source, datasets=len(hashes), trials=sum(map(len, costs.values())), failures=failures,
                   shards=len(tasks), ordered_sha256=ordered.hexdigest(), metadata_sha256=metadata.hexdigest(),
                   versions=versions, hosts=hosts)
    check(receipt["trials"] == 46080, "unexpected workload")
    return streams, costs, hashes, receipt


def compare_archive(raw, grid, streams, hashes):
    """Optionally compare all historical inputs and decisions against the released raw archives."""
    if grid:
        receipt = ROOT / "results/kci-dimension/receipt.json"
        data = json.loads(receipt.read_bytes())["grid"]
        count, root = data["shards"], data["ordered_sha256"]
    else:
        receipt = ROOT / "results/challenge-v2/independent.json"
        data = json.loads(receipt.read_bytes())
        count, root = data["shards"], data["raw_ordered_sha256"]
    todo = {(i, m, s, r) for (i, m, s), p in streams.items() if s != NEGATIVE and (m == "kci_causal_learn") == grid
            for r in range(len(p))}
    total = len(todo)
    previous, maximum = sha256(), 0.
    for j in range(count):
        path = raw / f"{j:04d}.csv"
        previous.update(bytes.fromhex(digest(path)))
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                i, s, r = int(row["case"]), row["split"], int(row["rep"])
                if (i, s, r) not in hashes or (grid and row["method"] != "cl_empirical"):
                    continue
                m = "kci_causal_learn" if grid else row["method"]
                key = i, m, s, r
                check(key in todo and row["status"] == "ok" and row["data_sha256"] == hashes[i, s, r],
                      f"different archive inputs {key}")
                todo.remove(key)
                now, prior = streams[i, m, s][r], float(row["p"])
                check(abs(now - prior) <= 1e-6 and (now <= BASE["alpha"]) == (prior <= BASE["alpha"]),
                      f"different archived result {key}")
                maximum = max(maximum, float(abs(now - prior)))
    check(not todo and previous.hexdigest() == root, "archive incomplete or changed")
    return dict(receipt_sha256=digest(receipt), matched_calls=total, max_abs_difference=maximum)


def identify(i):
    family, n, dz = BASE["cases"][i]
    return dict(case=i, family=family, n=n, dz=dz)


def analyze(i, streams):
    info = identify(i)
    # Match the original challenge indices, including the skipped local_1.5 stream.
    rng = np.random.default_rng(seed_for(BASE["seed"], info["family"], info["n"], "paired"))
    rx = samples(rng, PLAN["bootstrap"], BASE["reference"])
    null_ix = samples(rng, PLAN["bootstrap"], BASE["evaluation"])
    samples(rng, PLAN["bootstrap"], BASE["evaluation"])
    paired_ix = samples(rng, PLAN["bootstrap"], BASE["evaluation"])
    rates, draws, contrasts = [], {}, []
    for m in PLAN["methods"]:
        for split in PLAN["splits"][1:]:
            ix = null_ix if split == "null" else paired_ix
            stats, draws[m, split] = evaluate(streams[i, m, split], streams[i, m, "reference"],
                                             ix, rx, BASE["alpha"])
            rates.append(dict(info, method=m, split=split, **stats))
    pairs = [("direction", m, POSITIVE, m, NEGATIVE) for m in PLAN["methods"]]
    pairs.extend(("method", m, s, "fisher_z", s) for s in (POSITIVE, NEGATIVE) for m in PLAN["methods"][1:])
    for kind, m, s, baseline, comparison in pairs:
        row = dict(info, contrast=kind, left_method=m, left_split=s, right_method=baseline, right_split=comparison)
        for rule in ("native", "rank"):
            a, b = draws[m, s][rule], draws[baseline, comparison][rule]
            diff = a - b if a is not None and b is not None else None
            row.update(interval(diff, rule + "_diff"))
        contrasts.append(row)
    return rates, contrasts


def check_published(rates):
    todo = {(r["case"], r["method"], r["split"]): r for r in rates if r["split"] != NEGATIVE}
    check(len(todo) == 96, "expected 96 historical rows")
    for folder in ("challenge-v2", "kci-dimension"):
        with (ROOT / "results" / folder / "rates.csv").open(newline="") as stream:
            for row in csv.DictReader(stream):
                i, m, s = int(row["case"]), row["method"], row["split"]
                if i not in PLAN["cases"] or s not in ("null", POSITIVE):
                    continue
                if folder == "kci-dimension":
                    if m != "cl_empirical":
                        continue
                    m = "kci_causal_learn"
                got = todo.pop((i, m, s))
                for name in ("native_rate", "rank_rate", "completed", "valid_reference", "scheduled"):
                    check(float(row[name]) == got[name], f"different {folder} {i} {m} {s} {name}")
    check(not todo, "missing published rows")


def summarize(raw, output, challenge_raw=None, grid_raw=None):
    check(not output.exists(), "use a fresh output directory")
    streams, costs, hashes, receipt = read(raw)
    for name, path in (("challenge", challenge_raw), ("grid", grid_raw)):
        if path is not None:
            receipt[name] = compare_archive(path, name == "grid", streams, hashes)
    rates, contrasts, measurements = [], [], []
    for i in PLAN["cases"]:
        rows, comparisons = analyze(i, streams)
        rates.extend(rows)
        contrasts.extend(comparisons)
    check_published(rates)
    for (i, m, s), values in streams.items():
        measurements.append(dict(identify(i), method=m, split=s, scheduled=len(values),
                                 completed=np.isfinite(values).sum(), **resources(costs[i, m, s])))
    output.mkdir(parents=True, exist_ok=False)
    tables = {}
    for name, rows in (("rates.csv", rates), ("contrasts.csv", contrasts), ("resources.csv", measurements)):
        write(output / name, rows)
        tables[name] = digest(output / name)
    receipt.update(manifest=digest(direction.MANIFEST), summary=digest(Path(__file__)), tables=tables,
                   published_rows_verified=96, helpers={p: digest(ROOT / "extension" / p) for p in
                   ("kci_dimension_summary.py", "kci_inference.py", "challenge_summary.py", "check_challenge.py")})
    with (output / "summary.json").open("x") as stream:
        stream.write(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(receipt["datasets"], receipt["trials"], receipt["failures"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--challenge-raw", type=Path)
    parser.add_argument("--grid-raw", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.output, args.challenge_raw, args.grid_raw)
