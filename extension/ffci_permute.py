"""Check the effect of conditioning-column order on Tetrad's continuous FFCI."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark import ffci_adapter as native
from ci_benchmark.runner import data_digest, peak_rss_mib
from extension import sign_defaults as old
from extension.challenge import ROOT, check
from extension.kci_dimension import digest

MANIFEST = ROOT / "suites/ffci-permute.json"
PLAN = json.loads(MANIFEST.read_bytes())
D = PLAN["dz"]
N = PLAN["null_draws"]


def source():
    old.schedule()
    receipt = json.loads((ROOT/"results/sign-defaults/summary.json").read_bytes())
    check(digest(old.MANIFEST) == PLAN["prior_manifest_sha256"] == receipt["manifest"]
          and old.source() == receipt["source"] and receipt["archive_sha256"] == PLAN["prior_archive_sha256"],
          "wrong original experiment")
    check(D == 100 and PLAN["method"] == "ffci_tetrad" and PLAN["orders"] == ["original", "permuted"]
          and all(PLAN[k] == old.PLAN[k] for k in ("null_draws", "cases", "n", "alpha", "bootstrap")),
          "changed paired schedule")
    paths = MANIFEST, ROOT/"docs/ffci-permute-plan.md", Path(__file__)
    return sha256((old.source() + "".join(map(digest, paths))).encode()).hexdigest()


def block(index):
    size = PLAN["block"]
    check(0 <= index < 100 and size*100 == N, "invalid shard")
    return range(index*size, (index+1)*size)


def permutation(rep):
    return np.random.Generator(np.random.PCG64([PLAN["permutation_seed"], rep])).permutation(D)


def reorder(data, order):
    x, y, z = data
    return x, y, z[:, order].copy()


def field(obj, name):
    member = obj.getClass().getDeclaredField(name)
    member.setAccessible(True)
    return member.get(obj)


def inspect(test):
    delegate = field(test, "continuousDelegate")
    seeds = [int(field(obj, "seed")) for obj in (test, delegate)]
    check(str(delegate.getClass().getName()) == PLAN["delegate"] and seeds == [PLAN["native_seed"]]*2,
          "unexpected continuous delegate or seed")
    return seeds


def query(data, rep, i, order):
    before = data_digest(*data)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        t, c = perf_counter(), process_time()
        tr, ds, variables, given = native._dataset(*data, column_types=("continuous",)*(D+2))
        test = tr.search.test.FfCi(ds)
        seeds = inspect(test)
        try:
            p = native._query_pvalue(test, variables, given)
            if not 0 <= p <= 1:
                raise FloatingPointError("invalid p-value")
            status = "ok"
        except (ImportError, MemoryError):
            raise
        except Exception as exc:
            failure = type(exc).__name__
            status, p = failure if failure in old.FAILURES else "BackendError", None
        wall, cpu = perf_counter() - t, process_time() - c
    check(before == data_digest(*data), "input mutation")
    return dict(rep=rep, case=i, order=order, data_sha256=before, seeds=seeds, p=p, status=status,
                wall_s=wall, cpu_s=cpu, peak_mib=peak_rss_mib(), warnings=len(notices))


def run(raw, index):
    reps = block(index)
    check(len(os.sched_getaffinity(0)) == 1 and platform.python_version() == old.PLAN["python"]
          and all(version(k) == pin for k, pin in old.PLAN["packages"].items()), "wrong affinity or environment")
    code = source()
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json"
    check(not path.exists(), "existing shard")
    rows = []
    for r in reps:
        columns = permutation(r)
        for i in (r % 2, 1 - r % 2):
            data, _ = old.draw(i, r, D)
            for j in (r//2 % 2, 1 - r//2 % 2):
                rows.append(query(reorder(data, columns) if j else data, r, i, j))
    record = dict(index=index, source=code, delegate=PLAN["delegate"], rows=rows)
    with path.open("x") as stream:
        json.dump(record, stream, allow_nan=False)
    print(index, code, len(rows), digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    run(args.raw, args.index)
