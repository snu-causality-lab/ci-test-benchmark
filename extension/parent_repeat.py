"""Run two previously selected settings on independent shared-parent samples."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from extension import direct_parent as old
from extension.direct_parent import parent, data_digest, seed_for, peak_rss_mib
from extension.summarize_networks import digest, require

DESIGN = parent.ROOT / "docs/parent-repeat-plan.md"
SEED, BOOT, BLOCK = 932705143, 631790241, 100
METHODS = (("gcm_krr", "0.0001"), ("kci", "median"))


def source():
    return sha256((old.source()+digest(DESIGN)+digest(Path(__file__))).encode()).hexdigest()


def schedule():
    old.schedule()
    require(SEED != parent.PLAN["seed"] and all(key in parent.GRID for key in METHODS), "bad settings")
    return [(mode, split, start) for split, n in parent.PLAN["counts"].items()
            for mode in (("correlation", "direct") if split in old.EFFECTS else ("null",))
            for start in range(0, n, BLOCK)]


def draw(mode, split, rep):
    rng = np.random.default_rng(seed_for(SEED, "data", split, rep))
    a, b, c, u, v = rng.standard_normal((5, 256))
    mean = .85*old.g(a)
    x = mean+u
    rho = parent.PLAN["correlations"][split]
    y = mean+old.EFFECTS[split]*old.g(x)+v if mode == "direct" else mean+(rho*u+np.sqrt(1-rho*rho)*v)
    return x, y, np.column_stack((a, b, c))


def order(mode, split, rep):
    return np.random.default_rng(seed_for(SEED, "order", mode, split, rep)).permutation(2)


def run(raw, index):
    old.gp.check_runtime()
    jobs = schedule()
    require(0 <= index < len(jobs), "unknown block")
    mode, split, start = jobs[index]
    raw.mkdir(exist_ok=True, parents=True)
    record = dict(mode=mode, split=split, start=start, source=source(),
                  versions=old.gp.gp.study.PLAN["packages"], datasets=[])
    for j in range(start, start+BLOCK):
        data = draw(mode, split, j)
        h = data_digest(*data)
        for a in data:
            a.setflags(write=False)
        calls = []
        for idx in order(mode, split, j):
            key = METHODS[idx]
            r = parent.budget.measure(parent.budget.grid_value, key[0], parent.GRID[key], data, (SEED, split, j))
            calls.append(dict(method=key[0], setting=key[1], status=r.get("error", r["status"]), p=r.get("p"),
                              cpu_s=r["cpu_s"], wall_s=r["wall_s"], rss_mib=peak_rss_mib(),
                              warnings=len(r["warnings"])))
        require(data_digest(*data) == h, "modified sample")
        record["datasets"].append(dict(rep=j, data_sha256=h, calls=calls))
    with (raw/f"{index:04d}.json").open("x") as f:
        json.dump(record, f, separators=(",", ":"), allow_nan=False)
    print(index, mode, split, start, len(record["datasets"]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path)
    cli.add_argument("index", type=int)
    run(**vars(cli.parse_args()))
