"""Large-sample RCIT and RCoT follow-up using the benchmark's pinned Python port."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from scipy.stats import kstest

from ci_benchmark.metrics import wilson
from ci_benchmark.runner import data_digest, draw, seed_for
from extension.sensitivity import MANIFEST, PLAN, measured, source_id
from extension.summarize_sensitivity import require, write

CONFIG = MANIFEST.with_name("sensitivity-features.json")
SPEC = json.loads(CONFIG.read_bytes())
GRID = [(m, v) for m in SPEC["methods"] for v in PLAN["grid"][m]]


def digest():
    return sha256(source_id().encode() + CONFIG.read_bytes() + Path(__file__).read_bytes()).hexdigest()


def schedule():
    return [(case, split, start) for case in SPEC["cases"] for split in ("null", "alternative")
            for start in range(0, SPEC[split], SPEC["block"])]


def sample(case, split, rep):
    keys = (SPEC["seed"], case["id"], split, rep)
    spec = {k: v for k, v in case.items() if k != "id"}
    spec.update(n=SPEC["n"])
    if split == "null":
        spec.update(alternative="null", strength=0.)
    data = draw(spec, seed_for("data", *keys), False, split == "null")
    return data[:3], keys


def block(directory, index):
    require(len(os.sched_getaffinity(0)) == 1, "bind to one CPU")
    case, split, start = schedule()[index]
    directory.mkdir(parents=True, exist_ok=True)
    rows = []
    for rep in range(start, start + SPEC["block"]):
        data, keys = sample(case, split, rep)
        before = data_digest(*data)
        order = np.random.default_rng(seed_for("order", *keys)).permutation(len(GRID))
        results = [measured(*GRID[i], data, keys) for i in order]
        require(data_digest(*data) == before, "input mutation")
        rows.append(dict(rep=rep, data_sha256=before, results=results))
    path = directory / f"{index:04d}.json"
    with path.open("x") as out:
        json.dump(dict(index=index, source=digest(), rows=rows), out, allow_nan=False)


def summarize(directory, output):
    hashes, inputs, groups = sha256(), set(), {}
    tasks = schedule()
    require(len(list(directory.glob("*.json"))) == len(tasks), "missing or extra tasks")
    source = digest()
    for index, (case, split, start) in enumerate(tasks):
        payload = (directory / f"{index:04d}.json").read_bytes()
        b = json.loads(payload)
        hashes.update(sha256(payload).digest())
        require(b["index"] == index and b["source"] == source and len(b["rows"]) == SPEC["block"], "block")
        for rep, row in enumerate(b["rows"], start):
            data, _ = sample(case, split, rep)
            key = data_digest(*data)
            require(row["rep"] == rep and row["data_sha256"] == key and key not in inputs, "pairing")
            inputs.add(key)
            results = {(r["method"], r["setting"]): r for r in row["results"]}
            require(set(results) == set(GRID) and len(row["results"]) == len(GRID), "grid")
            for (method, v), r in results.items():
                require((r["status"] == "ok" and 0 <= r["p"] <= 1) or r["status"] == "error", "p-value")
                groups.setdefault((case["id"], split, method, v), []).append(r)
    rows = []
    for (case, split, method, value), records in groups.items():
        def pvalues(items):
            return np.array([r.get("p", np.nan) for r in items])
        p = pvalues(records)
        ref = pvalues(groups[case, split, method, PLAN["baseline"][method]])
        require(len(p) == SPEC[split], "incomplete split")
        complete = np.isfinite(p)
        reject = p <= PLAN["alpha"]
        done, count = int(complete.sum()), int(reject.sum())
        lo, hi = wilson(count, done)
        result = dict(case=case, split=split, method=method, features=value, scheduled=len(p), completed=done,
                      rejected=count, rate=count / done if done else None, lo=lo, hi=hi, all_low=count/len(p),
                      all_high=(count+len(p)-done)/len(p))
        if split == "null" and done:
            result["ks_uniform"] = float(kstest(p[complete], "uniform").statistic)
        if complete.all() and np.isfinite(ref).all():
            delta = reject.astype(int) - (ref <= PLAN["alpha"])
            result.update(difference_vs_100=delta.mean(), paired_mcse=delta.std(ddof=1)/np.sqrt(len(p)))
        rows.append(result)
    output.mkdir(parents=True, exist_ok=False)
    table = output / "large-sample.csv"
    write(table, rows)
    receipt = dict(source_sha256=source, ordered_block_digests_sha256=hashes.hexdigest(),
                   table_sha256=sha256(table.read_bytes()).hexdigest(), datasets=len(inputs),
                   scheduled=sum(r["scheduled"] for r in rows), completed=sum(r["completed"] for r in rows))
    (output / "large-sample.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--index", type=int, choices=range(len(schedule())))
    action.add_argument("--summary", type=Path)
    args = parser.parse_args()
    if args.index is None:
        summarize(args.directory, args.summary)
    else:
        block(args.directory, args.index)
