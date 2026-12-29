"""Run the original paired KCI controls with the lower size cutoff removed."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform

from extension import kci_controls as controls, kci_screen as previous
from extension.challenge import check
from extension.kci_dimension import FIELDS, ROOT, digest


MANIFEST = ROOT / "suites/kci-conservative.json"
PLAN = json.loads(MANIFEST.read_bytes())
BASE = controls.PLAN


def source():
    inputs = MANIFEST, Path(__file__), ROOT / "docs/kci-conservative-plan.md"
    return sha256((previous.source() + "".join(map(digest, inputs))).encode()).hexdigest()


def screen(rows):
    rows = list(rows)
    # The published screen validates every grid method, draw count and rate.
    eligible = previous.screen(rows)
    counts = {r["method"]: int(r["native_rejected"]) for r in rows
              if int(r["case"]) == previous.PLAN["grid_case"] and r["split"] == "null"}
    n = previous.PLAN["grid_draws"]
    result = {m: counts[m] for m in controls.study.PLAN["methods"] if counts[m]/n <= BASE["band"][1]}
    check(eligible.items() <= result.items(), "lost original settings")
    return result


def schedule():
    starts = previous.schedule()
    check(digest(previous.MANIFEST) == PLAN["screen_manifest_sha256"], "different original screen")
    with previous.RATES.open(newline="") as f:
        check(list(screen(csv.DictReader(f))) == PLAN["methods"], "different expanded roster")
    check(PLAN["cases"] == [0, 1] and PLAN["splits"] == list(BASE["counts"])
          and set(BASE["counts"].values()) == {2000}, "different evaluation draws")
    return [(split, start) for split in PLAN["splits"] for start in starts]


def execute(raw, index):
    from causallearn.utils.KCI.KCI import KCI_CInd
    check(callable(KCI_CInd) and len(os.sched_getaffinity(0)) == 1, "one CPU and KCI required")
    versions = json.loads(previous.PRIOR.read_bytes())["versions"]
    check(all(version(k) == v for k, v in versions["packages"].items())
          and platform.python_version() == versions["python"], "wrong control environment")
    jobs = schedule()
    check(0 <= index < len(jobs), "invalid index")
    split, start = jobs[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "shard exists")
    tasks = [(i, split, start, m) for m in PLAN["methods"] for i in PLAN["cases"]]
    with path.with_suffix(".partial").open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
            for rows in pool.imap(controls.block, tasks, chunksize=1):
                writer.writerows(rows)
    path.with_suffix(".partial").rename(path)
    meta = dict(mode="kci-conservative", split=split, start=start, source=source(), sha256=digest(path),
                versions=versions)
    with path.with_suffix(".json").open("x") as f:
        json.dump(meta, f)
    print(index, split, start, meta["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    execute(args.raw, args.index)
