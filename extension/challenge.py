"""Evaluate fixed CI panels on synthetic and empirical covariates."""

import argparse
import csv
from hashlib import sha256
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
from time import perf_counter, process_time
import warnings

import numpy as np
from scipy import special

from ci_benchmark.methods import METHODS, run
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/challenge-v2.json"
PLAN = json.loads(MANIFEST.read_bytes())
PENGUINS = ROOT / "extension/challenge-data/penguins.csv"
SPLITS = ("reference", "null", *PLAN["effects"])
FIELDS = ("case", "family", "n", "dz", "panel", "split", "rep", "method", "data_sha256",
          "status", "p", "wall_s", "cpu_s", "peak_mib", "warnings")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def source_id():
    files = [MANIFEST, PENGUINS, Path(__file__).resolve(), *sorted((ROOT / "ci_benchmark").glob("*.py"))]
    return sha256("".join(sha256(p.read_bytes()).hexdigest() for p in files).encode()).hexdigest()


def penguins(path=PENGUINS):
    check(sha256(path.read_bytes()).hexdigest() == PLAN["source"]["sha256"], "Palmer data changed")
    rows = []
    with path.open() as f:
        for r in csv.DictReader(f):
            fields = [r[k] for k in ("bill_length_mm", "body_mass_g", "species", "sex")]
            if not set(fields) & {"NA", ""}:
                rows.append([float(fields[0]), float(fields[1]), ("Adelie", "Chinstrap", "Gentoo").index(fields[2]),
                             ("female", "male").index(fields[3])])
    values = np.asarray(rows)
    vals = values[:, :2]
    vals[:] = (vals - vals.mean(0)) / vals.std(0)
    return values


def panel(family):
    if family == "binary":
        return "categorical"
    return "mixed" if family.startswith("penguins_") else "continuous"


def draw(case, split, rep, population=None, seed=PLAN["seed"]):
    family, n, d = case
    kind = panel(family)
    # Coordinate-major sampling keeps active variables fixed when Z grows.
    key = seed, family, n, split, rep
    e, f = np.random.default_rng(seed_for("innovations", *key)).normal(size=(2, n))
    rng = np.random.default_rng(seed_for("covariates", *key))
    types = ("continuous",) * (2 + d)
    offset = 0.
    if kind == "mixed":
        z = population[rng.integers(len(population), size=n)]
        a, b, species, male = z.T
        offset = .6 * (species == 2) - .3 * male
        active = species == 1
        types = tuple("continuous" if c == "c" else "nominal" for c in family[-2:] + "ccnn")
    elif kind == "categorical":
        z = rng.integers(2, size=(d, n)).T.astype(float)
        a, b = 2 * z[:, :2].T - 1.
        active = (a == 1) & (b == 1)
        types = ("nominal",) * (2 + d)
    else:
        z = rng.normal(size=(d, n)).T.copy()
        a, b = z[:, :2].T
        active = a > special.ndtri(.9)
    check(split in SPLITS, "unregistered effect")
    rho = 0.
    if split.startswith("local_"):
        rho = float(split.split("_")[1]) / np.sqrt(n)
    elif split == "localized":
        rho = .75 * active
    v = rho * e + np.sqrt(1 - rho**2) * f
    if family == "student":
        e, v = special.stdtrit(3, special.ndtr(np.stack([e, v])))
    if family in {"linear", "binary"}:
        mx, my = .6 * a - .3 * b, .3 * a + .5 * b
    else:
        mx, my = np.sin(2 * a) + .4 * a * b + offset, np.cos(b) + .4 * a * b + offset
    sigma = .05 if family == "small_noise" else 1.
    x, y = mx + sigma * e, my + sigma * v
    if types[0] == "nominal":
        x = (x > 0).astype(float)
    if types[1] == "nominal":
        y = (y > 0).astype(float)
    return x, y, z, types


def cases():
    return [(i, start) for i in range(len(PLAN["cases"])) for start in range(0, PLAN["evaluation"], PLAN["block"])]


def method_run(task):
    i, start, method = task
    case = PLAN["cases"][i]
    family, n, d = case
    kind = panel(family)
    population = penguins() if kind == "mixed" else None
    rows = []
    for split in SPLITS:
        for rep in range(start, start + PLAN["block"]):
            x, y, z, types = draw(case, split, rep, population)
            h = data_digest(x, y, z)
            rng = np.random.default_rng(seed_for(PLAN["seed"], method, family, n, split, rep))
            kwargs = {"column_types": types} if METHODS[method].multitype else {}
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                t0, t1 = perf_counter(), process_time()
                try:
                    p = run(method, x, y, z, rng, **kwargs)
                    check(np.isfinite(p) and 0 <= p <= 1, "invalid p")
                    status = "ok"
                except ImportError:
                    raise
                except Exception as exc:
                    status, p = type(exc).__name__, None
                    if not any(row[9] != "ok" for row in rows):
                        print(method, family, split, rep, str(exc)[:300], file=sys.stderr)
                wall, cpu = perf_counter() - t0, process_time() - t1
            check(h == data_digest(x, y, z), "test mutated its inputs")
            rows.append([i, family, n, d, kind, split, rep, method, h, status,
                         p, wall, cpu, peak_rss_mib(), len(notices)])
    return rows


def execute(directory, shard):
    check(PLAN["reference"] == PLAN["evaluation"] and PLAN["evaluation"] % PLAN["block"] == 0,
          "unequal blocks")
    check(0 <= shard < len(cases()), "invalid shard")
    check(len(os.sched_getaffinity(0)) == 1, "bind to one CPU")
    i, start = cases()[shard]
    methods = PLAN["panels"][panel(PLAN["cases"][i][0])]
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / f"{shard:04d}.csv"
    check(not path.exists(), "shard already exists")
    with path.with_suffix(".partial").open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(FIELDS)
        with mp.get_context("spawn").Pool(1, maxtasksperchild=1) as pool:
            for method in methods:
                rows = pool.apply(method_run, ((i, start, method),))
                writer.writerows(rows)
                print(shard, method, sum(r[9] == "ok" for r in rows), len(rows), flush=True)
    path.with_suffix(".partial").rename(path)
    path.with_suffix(".json").write_text(json.dumps({"source": source_id(), "sha256": sha256(path.read_bytes()).hexdigest(),
                                                     "python": sys.version.split()[0], "numpy": np.__version__}) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("shard", type=int)
    args = parser.parse_args()
    execute(args.output, args.shard)
