"""Run the paired sign controls for every KCI configuration retained by the historical screen."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform

from extension import kci_controls as controls
from extension.challenge import check
from extension.kci_dimension import FIELDS, ROOT, digest


MANIFEST = ROOT / "suites/kci-screen.json"
PLAN = json.loads(MANIFEST.read_bytes())
BASE = controls.PLAN
RATES = ROOT / "results/kci-dimension/rates.csv"
PRIOR = ROOT / "results/kci-controls/controls.json"


def source():
    paths = MANIFEST, Path(__file__), ROOT / "docs/kci-screen-plan.md"
    return sha256((controls.source() + "".join(map(digest, paths))).encode()).hexdigest()


def screen(rows):
    counts = {}
    n = PLAN["grid_draws"]
    for row in rows:
        if int(row["case"]) != PLAN["grid_case"] or row["split"] != "null":
            continue
        m = row["method"]
        check(m not in counts and row["family"] == "linear" and int(row["n"]) == BASE["n"]
              and int(row["dz"]) == BASE["dz"] and int(row["scheduled"]) == n, "invalid grid row")
        k = int(row["native_rejected"])
        check(int(row["completed"]) == n and 0 <= k <= n and float(row["native_rate"]) == k / n,
              "incomplete or inconsistent grid results")
        counts[m] = k
    methods = controls.study.PLAN["methods"]
    check(counts.keys() == set(methods) and len(counts) == 40, "missing configuration")
    low, high = BASE["band"]
    return {m: counts[m] for m in methods if low <= counts[m] / n <= high}


def schedule():
    controls.schedule()
    check(digest(RATES) == PLAN["rates_sha256"] and digest(PRIOR) == PLAN["controls_sha256"]
          and controls.source() == json.loads(PRIOR.read_bytes())["source"], "changed screen inputs")
    with RATES.open(newline="") as f:
        counts = screen(csv.DictReader(f))
    check(list(counts) == PLAN["methods"], "screened roster changed")
    return list(range(0, BASE["counts"]["null"], BASE["block"]))


def execute(raw, index):
    check(len(os.sched_getaffinity(0)) == 1, "one logical CPU required")
    versions = json.loads(PRIOR.read_bytes())["versions"]
    check(all(version(k) == v for k, v in versions["packages"].items())
          and platform.python_version() == versions["python"], "wrong control environment")
    starts = schedule()
    check(0 <= index < len(starts), "invalid index")
    start = starts[index]
    raw.mkdir(exist_ok=True, parents=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "shard exists")
    tasks = [(i, "null", start, m) for m in PLAN["methods"] for i in (0, 1)]
    with path.with_suffix(".partial").open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
            for rows in pool.imap(controls.block, tasks, chunksize=1):
                writer.writerows(rows)
    path.with_suffix(".partial").rename(path)
    meta = dict(mode="kci-screen", start=start, source=source(), sha256=digest(path), versions=versions)
    with path.with_suffix(".json").open("x") as f:
        json.dump(meta, f)
    print(index, start, meta["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    execute(args.raw, args.index)
