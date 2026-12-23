"""Run paired sensitivity trials without changing any registered CI configuration."""

import argparse
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
from time import perf_counter, process_time
import warnings

import numpy as np
from scipy.spatial.distance import pdist
from scipy.stats import zscore

from ci_benchmark.methods import _gcm_krr, run, run_port
from ci_benchmark.runner import data_digest, draw, peak_rss_mib, seed_for, variants

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/sensitivity.json"
PLAN = json.loads(MANIFEST.read_bytes())
NATIVE = {"empirical": "kci_causal_learn", "median": "kci_causal_learn_median",
          "gp": "kci_causal_learn_gp"}


def source_id():
    paths = [MANIFEST, Path(__file__).resolve(), ROOT / "extension/one_cpu.py",
             *sorted((ROOT / "ci_benchmark").glob("*.py"))]
    return sha256(b"".join(str(p.relative_to(ROOT)).encode() + b"\0" + sha256(p.read_bytes()).digest()
                           for p in paths)).hexdigest()


def settings(case):
    grid = [(method, value) for method, values in PLAN["grid"].items() for value in values]
    if case.get("boundary"):
        grid.extend(("kci", key) for key in PLAN["boundary_rules"])
    return grid


def schedule():
    block = PLAN["block"]
    if any(count % block for count in PLAN["replicates"].values()):
        raise ValueError("incomplete block")
    return [(case, split, alt, strength, start, group)
            for case in PLAN["cases"]
            for split, alt, strength in variants(PLAN["sources"][case["source"]])
            for start in range(0, PLAN["replicates"][split], block)
            for group in ("gp", "grid")]


def dataset(case, split, alt, strength, rep):
    source = PLAN["sources"][case["source"]]
    spec = dict(family=source["family"], n=source["n"], dz=source["dz"],
                alternative=alt, strength=strength)
    # Each smaller n uses a prefix of the larger draw, including the 199/200 comparison.
    keys = (PLAN["seed"], case["source"], split, alt, rep)
    x, y, z, _ = draw(spec, seed_for("data", *keys), False, split != "alternative")
    n = case["n"]
    return (x[:n], y[:n], z[:n]), keys


def widths(x, y, z, rule):
    """Explicit sigmas for the 0.1.4.8 conditional Gaussian kernels, n <= 1000."""
    if not 1 <= len(x) <= 1000 or z.shape[1] == 0:
        raise ValueError("width decomposition requires 1–1000 rows and nonempty Z")
    scale = {"fixed_12": 1.2, "fixed_07": .7}.get(rule, 1.2 if len(x) < 200 else .7)
    empirical = float(scale * np.sqrt(z.shape[1]))
    if rule in ("empirical", "fixed_12", "fixed_07"):
        return (empirical,) * 3
    if rule not in ("median", "median_xy", "median_z"):
        raise ValueError("unknown width rule")

    def sigma(a):
        distances = pdist(a)
        return float(np.sqrt(2.) * np.median(distances[distances > 0]))

    a, b, c = (zscore(m, ddof=1, axis=0) for m in (x[:, None], y[:, None], z))
    sx, sy = (empirical, empirical) if rule == "median_z" else (sigma(np.c_[a, .5*c]), sigma(b))
    return sx, sy, empirical if rule == "median_xy" else sigma(c)


def manual_kci(x, y, z, rule):
    from causallearn.utils.KCI.KCI import KCI_CInd

    sx, sy, sz = widths(x, y, z, rule)
    test = KCI_CInd(est_width="manual", kwidthx=sx, kwidthy=sy, kwidthz=sz,
                    use_gp=False, approx=True)
    return test.compute_pvalue(x[:, None], y[:, None], z)[0]


def evaluate(method, value, data, keys):
    x, y, z = data
    rng = np.random.default_rng(seed_for("test", method, *keys))
    if method == "kci":
        p = run(NATIVE[value], x, y, z, rng) if value in NATIVE else manual_kci(x, y, z, value)
    elif method in ("rcot", "rcit"):
        p = run_port(x, y, z, rng, rcit=method == "rcit", conditioning_features=value)
    elif method == "gcm_krr":
        p = _gcm_krr(x, y, z, rng, None, ridge=value)
    else:
        raise ValueError("unknown method")
    if not 0 <= p <= 1:
        raise ValueError("invalid p-value")
    return float(p)


def measured(method, value, data, keys):
    result = dict(method=method, setting=value)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        try:
            result.update(p=evaluate(method, value, data, keys), status="ok")
        except Exception as error:
            result.update(status="error", error=type(error).__name__, detail=str(error)[:300])
        result.update(wall_s=perf_counter() - start, cpu_s=process_time() - cpu)
    result["warnings"] = sorted({item.category.__name__ for item in notices})
    return result


def run_block(root, index):
    if len(os.sched_getaffinity(0)) != 1:
        raise RuntimeError("bind worker and numerical libraries to one CPU")
    case, split, alt, strength, start, group = schedule()[index]
    configs = [k for k in settings(case) if (k == ("kci", "gp")) == (group == "gp")]
    versions = {pkg: version(pkg) for pkg in ("numpy", "scipy", "scikit-learn", "causal-learn", "momentchi2")}
    if versions["causal-learn"] != "0.1.4.8":
        raise RuntimeError("width rules require causal-learn 0.1.4.8")
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{index:04d}.json"
    if path.exists():
        raise FileExistsError(path)
    rows = []
    for rep in range(start, start + PLAN["block"]):
        data, keys = dataset(case, split, alt, strength, rep)
        digest = data_digest(*data)
        order = np.random.default_rng(seed_for("order", *keys)).permutation(len(configs))
        results = [measured(*configs[i], data, keys) for i in order]
        if digest != data_digest(*data):
            raise RuntimeError("CI test mutated a shared input")
        rows.append(dict(rep=rep, data_sha256=digest, results=results))
    payload = dict(source=source_id(), versions=versions, task=[case["id"], split, alt, strength, start, group],
                   index=index, rows=rows, peak_mib=peak_rss_mib())
    tmp = path.with_suffix(".partial")
    with tmp.open("x") as out:
        json.dump(payload, out, allow_nan=False)
    tmp.rename(path)
    print(index, len(rows), len(configs), sum(c["status"] == "error" for r in rows for c in r["results"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path)
    parser.add_argument("index", nargs="?", type=int)
    args = parser.parse_args()
    if args.directory is None:
        print(len(schedule()))
    elif args.index is not None and 0 <= args.index < len(schedule()):
        run_block(args.directory, args.index)
    else:
        parser.error("an output directory requires a valid zero-based block index")
