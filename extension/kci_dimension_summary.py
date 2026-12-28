"""Check planned KCI trials and summarize paired settings, resources and development choices."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.runner import data_digest, seed_for
from extension import challenge, kci_inference
from extension.challenge import check
from extension.challenge_summary import samples
from extension.kci_dimension import FIELDS, MANIFEST, PLAN, dataset, digest, runner_hash, schedule


def identify(case):
    family, n, d = challenge.PLAN["cases"][case]
    return dict(family=family, n=n, dz=d)


def read_trial(row, task, remaining, hashes):
    i, split, _ = task
    rep, method = int(row["rep"]), row["method"]
    check(int(row["case"]) == i and row["split"] == split and (method, rep) in remaining,
          "unexpected or duplicate trial")
    remaining.remove((method, rep))
    check(row["data_sha256"] == hashes[i, split, rep], "unpaired or unexpected data")
    status = row["status"]
    if status == "ok":
        p = float(row["p"])
        check(0 <= p <= 1, "bad p-value")
    else:
        check(status in ("TimeoutError", "FloatingPointError", "ArithmeticError", "LinAlgError",
                         "OverflowError", "ZeroDivisionError") and not row["p"], "invalid failure")
        p = np.nan
    costs = [float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib")]
    costs.extend([int(row["warnings"]), int(row["convergence"])])
    check(min(costs) >= 0 and np.isfinite(costs).all() and costs[3] >= costs[4], "invalid cost")
    return p, costs


def load(mode, raw, hashes):
    tasks = schedule(mode)
    spec = PLAN["gp"] if mode == "gp" else PLAN
    methods = [spec["name"]] if mode == "gp" else PLAN["methods"]
    paths = [raw / f"{i:04d}.csv" for i in range(len(tasks))]
    check(set(raw.iterdir()) == set(paths) | {p.with_suffix(".json") for p in paths}, "unexpected raw files")
    streams = {i: {(m, split): np.full(size, np.nan) for m in methods for split, size in spec["counts"].items()}
               for i in PLAN["cases"]}
    costs, hosts, failures = defaultdict(list), Counter(), Counter()
    source, ordered, sidecars = runner_hash(mode), sha256(), sha256()
    versions = {}
    total = 0
    for task, path in zip(tasks, paths, strict=True):
        i, split, start = task
        sidecar = path.with_suffix(".json")
        meta = json.loads(sidecar.read_bytes())
        check(meta["task"] == list(task) and meta["source"] == source and meta["mode"] == mode
              and meta["sha256"] == digest(path), "inconsistent shard")
        check("causal-learn==" + meta["packages"]["causal-learn"] == PLAN["backend"], "backend mismatch")
        for field in ("python", "packages"):
            check(versions.setdefault(field, meta[field]) == meta[field], "inconsistent versions")
        hosts[meta["host"]] += 1
        ordered.update(bytes.fromhex(meta["sha256"]))
        sidecars.update(bytes.fromhex(digest(sidecar)))
        reps = range(start, start + spec["block"])
        remaining = {(m, j) for m in methods for j in reps}
        for rep in reps:
            key = i, split, rep
            if key not in hashes:
                hashes[key] = data_digest(*dataset(*key))
        with path.open(newline="") as f:
            reader = csv.DictReader(f)
            check(tuple(reader.fieldnames) == FIELDS, "bad column order")
            for row in reader:
                p, cost = read_trial(row, task, remaining, hashes)
                if row["status"] != "ok":
                    failures[row["status"]] += 1
                streams[i][row["method"], split][int(row["rep"])] = p
                costs[i, row["method"], split].append(cost)
                total += 1
        check(not remaining, "incomplete shard")
    check(len(set(hashes.values())) == len(hashes), "duplicate dataset across streams")
    return streams, costs, dict(source=source, ordered_sha256=ordered.hexdigest(),
                                metadata_sha256=sidecars.hexdigest(), versions=versions, hosts=hosts,
                                trials=total, failures=failures, shards=len(paths))


def resources(cost):
    wall, cpu, rss, warnings, convergence = np.asarray(cost).T
    return dict(median_wall_s=np.median(wall), median_cpu_s=np.median(cpu),
                total_cpu_s=cpu.sum(), peak_worker_mib=rss.max(), warned_calls=np.count_nonzero(warnings),
                convergence_calls=np.count_nonzero(convergence), warnings=int(warnings.sum()))


def pilot(i, streams, costs):
    method = PLAN["gp"]["name"]
    rng = np.random.default_rng(seed_for(PLAN["seed"], identify(i)["family"], "gp-bootstrap"))
    ref = streams[method, "reference"]
    rx = samples(rng, PLAN["bootstrap"], len(ref))
    for split in ("null", "local_3"):
        values = streams[method, split]
        ix = samples(rng, PLAN["bootstrap"], len(values))
        rates, _ = kci_inference.evaluate(values, ref, ix, rx, PLAN["alpha"])
        yield dict(case=i, method=method, split=split, **identify(i), **rates, **resources(costs[i, method, split]))


def write(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def summarize(grid, gp, output):
    check(not output.exists(), "use a fresh result directory")
    tables = defaultdict(list)
    hashes = {}
    inputs, costs, primary = load("grid", grid, hashes)
    extra, pilot_costs, secondary = load("gp", gp, hashes)
    check(primary["versions"] == secondary["versions"], "inconsistent GP environment")
    for i in PLAN["cases"]:
        result = kci_inference.analyze(PLAN, i, inputs[i])
        for table, rows in result.items():
            for r in rows:
                r.update(identify(i))
                if table == "rates":
                    r.update(resources(costs[i, r["method"], r["split"]]))
                if table == "selection":
                    dev = [c for split in kci_inference.DEVELOPMENT for c in costs[i, r["method"], split]]
                    r.update(resources(dev))
            tables[table].extend(rows)
        tables["gp"].extend(pilot(i, extra[i], pilot_costs))
        for mode, streams, measurements in (("grid", inputs, costs), ("gp", extra, pilot_costs)):
            for (method, split), p in streams[i].items():
                tables["cost"].append(dict(case=i, **identify(i), study=mode, method=method, split=split,
                                           scheduled=len(p), completed=np.isfinite(p).sum(),
                                           **resources(measurements[i, method, split])))
    output.mkdir(parents=True)
    for table, rows in tables.items():
        write(output / (table + ".csv"), rows)
    receipt = dict(manifest=digest(MANIFEST), grid=primary, gp=secondary, distinct_datasets=len(hashes),
                   summary=digest(Path(__file__)), inference=digest(Path(kci_inference.__file__)),
                   tables={p.name: digest(p) for p in sorted(output.glob("*.csv"))})
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print("Verified", len(hashes), "datasets and", primary["trials"] + secondary["trials"], "calls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path)
    parser.add_argument("gp", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summarize(args.grid, args.gp, args.output)
