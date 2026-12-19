"""Paired, process-isolated conditional-independence tests."""

import argparse
import csv
import hashlib
import json
import multiprocessing
import os
import platform
import resource
import time
import uuid
import warnings
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import numpy as np

from .dgps import FAMILIES, generate
from .methods import METHODS, run
from . import challenge_dgps, holdout_dgps, mixed_dgps, paper_dgps

ALL_FAMILIES = (
    FAMILIES | paper_dgps.FAMILIES | challenge_dgps.FAMILIES | holdout_dgps.FAMILIES
    | mixed_dgps.FAMILIES
)
_GENERATORS = (
    dict.fromkeys(FAMILIES, generate)
    | dict.fromkeys(paper_dgps.FAMILIES, paper_dgps.generate)
    | dict.fromkeys(challenge_dgps.FAMILIES, challenge_dgps.generate)
    | dict.fromkeys(holdout_dgps.FAMILIES, holdout_dgps.generate)
    | dict.fromkeys(mixed_dgps.FAMILIES, mixed_dgps.generate)
)

FIELDS = (
    "case",
    "split",
    "alternative",
    "strength",
    "replicate",
    "method",
    "data_sha256",
    "status",
    "pvalue",
    "wall_s",
    "cpu_s",
    "peak_rss_mib",
    "isolation_wall_s",
    "detail",
)


def eligible_methods(suite, case):
    metadata = ALL_FAMILIES[case["family"]]
    track = metadata["track"]
    return [
        method
        for method in case.get("methods", suite["methods"])
        if track in METHODS[method].tracks and case["dz"] >= METHODS[method].min_dz
        and ("column_types" not in metadata or METHODS[method].multitype or METHODS[method].oracle)
    ]


def variants(case):
    yield "reference", "null", 0.0
    yield "null", "null", 0.0
    for alternative, strength in case["alternatives"]:
        yield "alternative", alternative, strength


def read_suite(path):
    suite = json.loads(Path(path).read_text())
    if not suite["cases"] or not suite["methods"]:
        raise ValueError("suite must specify cases and methods")
    if len(suite["methods"]) != len(set(suite["methods"])):
        raise ValueError("duplicate method")
    unknown = set(suite["methods"]) - METHODS.keys()
    if unknown:
        raise ValueError(f"unknown methods: {sorted(unknown)!r}")
    if set(suite["replicates"]) != {"reference", "null", "alternative"}:
        raise ValueError("replicates must specify reference, null and alternative")
    if not all(
        type(count) is int and count > 0 for count in suite["replicates"].values()
    ):
        raise ValueError("replicate counts must be positive integers")
    if not np.isfinite(suite["timeout_s"]) or suite["timeout_s"] <= 0:
        raise ValueError("timeout_s must be finite and positive")
    case_ids = set()
    for case in suite["cases"]:
        case_id = case["id"]
        if not isinstance(case_id, str) or not case_id or case_id in case_ids:
            raise ValueError(f"missing or duplicate case ID: {case_id!r}")
        case_ids.add(case_id)
        selected = case.get("methods", suite["methods"])
        if not set(selected) <= set(suite["methods"]) or len(selected) != len(
            set(selected)
        ):
            raise ValueError(f"invalid case method list: {case_id}")
        if type(case.get("swap_xy", False)) is not bool:
            raise ValueError(f"swap_xy must be a boolean: {case_id}")
        alternatives = list(variants(case))[2:]
        if not alternatives or len(alternatives) != len(set(alternatives)):
            raise ValueError(f"missing or duplicate alternatives: {case_id}")
        for _, name, strength in alternatives:
            if name == "null" or not 0 < strength < 1:
                raise ValueError(f"invalid evaluation alternative: {case_id}")
        if not eligible_methods(suite, case):
            raise ValueError(f"no eligible methods: {case_id}")
    return suite


def seed_for(*keys):
    payload = json.dumps(keys, ensure_ascii=True, separators=(",", ":")).encode()
    return int.from_bytes(hashlib.blake2b(payload, digest_size=16).digest(), "big")


def method_seed_for(method, *keys):
    if method in {"crt_oracle", "crt_gaussian", "crt_local_kde", "crt_local_binary"}:
        name = "crt"
    elif method == "rcot_causal_learn_rff25":
        name = "rcot_causal_learn"
    elif method == "splitkci_fixed_1999":
        name = "splitkci_fixed"
    else:
        name = method
    return seed_for("method", name, *keys)


def installed_versions():
    packages = (
        "numpy",
        "scipy",
        "scikit-learn",
        "causal-learn",
        "momentchi2",
        "tigramite",
        "numba",
        "SDCIT",
        "rpy2-robjects",
        "rpy2-rinterface",
        "xgboost-cpu",
        "JPype1",
    )
    versions = {}
    for package in packages:
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = None
    return versions


def source_digest():
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def draw(spec, seed, swap_xy, is_null):
    x, y, z, truth = _GENERATORS[spec["family"]](spec, np.random.default_rng(seed))
    if bool(truth["is_null"]) != is_null:
        raise ValueError(f"DGP truth disagrees with suite: {spec!r}")
    return (y, x, z, truth) if swap_xy else (x, y, z, truth)


def dgp_spec(case):
    return {
        key: value
        for key, value in case.items()
        if key not in {"id", "alternatives", "methods", "swap_xy"}
    }


def binary_columns(spec, swap_xy):
    """Declared column types of a standalone generator in the submitted order."""
    family, dz = spec["family"], spec["dz"]
    track = ALL_FAMILIES[family]["track"]
    if track == "continuous":
        return None
    if track == "discrete":
        return (True,) * (dz + 2)
    if family in {"mixed", "continuous_binary"}:
        endpoints = (False, True)
        conditions = tuple(i % 2 == 1 for i in range(dz))
    elif family == "binary_dispersion":
        endpoints = (True, False)
        conditions = (False,) * dz
    else:
        raise ValueError(f"missing declared column types for generator {family!r}")
    return (*(endpoints[::-1] if swap_xy else endpoints), *conditions)


def column_arguments(method, spec, swap_xy):
    metadata = ALL_FAMILIES[spec["family"]]
    types = metadata.get("column_types")
    if METHODS[method].multitype:
        if types is None:
            if method == "cmiknn_mixed":
                return {}
            flags = binary_columns(spec, swap_xy) or (False,) * (spec["dz"] + 2)
            types = tuple("nominal" if flag else "continuous" for flag in flags)
            if METHODS[method].typed:
                return {"binary": flags if any(flags) else None}
        elif swap_xy:
            types = (types[1], types[0], *types[2:])
        return {"column_types": types}
    if METHODS[method].typed:
        return {"binary": binary_columns(spec, swap_xy)}
    return {}


def data_digest(*arrays):
    digest = hashlib.sha256()
    for array in arrays:
        digest.update(str((array.shape, array.dtype.str)).encode())
        digest.update(np.ascontiguousarray(array).tobytes())
    return digest.hexdigest()


def peak_rss_mib():
    # getrusage reports bytes on Darwin and KiB on Linux.
    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return raw / (1024 ** (2 if platform.system() == "Darwin" else 1))


def _worker(sender, method, x, y, z, seed, truth, **column_kwargs):
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    try:
        with warnings.catch_warnings(record=True) as notices:
            pvalue = float(
                run(method, x, y, z, np.random.default_rng(seed), truth=truth, **column_kwargs)
            )
        if not np.isfinite(pvalue) or not 0 <= pvalue <= 1:
            raise ValueError(f"invalid p-value: {pvalue!r}")
        status = "ok"
        detail = " | ".join(dict.fromkeys(item.category.__name__ for item in notices))
    except Exception as error:
        pvalue = None
        if isinstance(error, ImportError):
            status = "dependency_error"
        elif isinstance(error, MemoryError):
            status = "memory_error"
        else:
            status = "method_error"
        detail = f"{type(error).__name__}: {error}"[:300]
    with sender:
        sender.send(
            {
                "pvalue": pvalue,
                "status": status,
                "detail": detail,
                "wall_s": time.perf_counter() - wall_start,
                "cpu_s": time.process_time() - cpu_start,
                "peak_rss_mib": peak_rss_mib(),
            }
        )


def isolated_call(method, x, y, z, seed, truth, timeout_s, **column_kwargs):
    # Fork preserves the exact input and oracle callable without serialization.
    # Invoke from a single-threaded parent with one thread per BLAS.
    context = multiprocessing.get_context("fork")
    receiver, sender = context.Pipe(duplex=False)
    worker = context.Process(
        target=_worker, args=(sender, method, x, y, z, seed, truth), kwargs=column_kwargs
    )
    start = time.perf_counter()
    worker.start()
    sender.close()
    with receiver:
        if receiver.poll(max(0, timeout_s - (time.perf_counter() - start))):
            try:
                result = receiver.recv()
            except EOFError:
                worker.join(timeout=0.5)
                result = {
                    "status": "worker_exit",
                    "detail": f"exit code {worker.exitcode}",
                }
        else:
            result = {"status": "timeout", "detail": f"deadline {timeout_s:g} s"}
    worker.join(timeout=0.5 if result["status"] == "ok" else 0)
    if worker.is_alive():
        worker.terminate()
        worker.join(timeout=0.5)
    if worker.is_alive():
        worker.kill()
    worker.join()
    worker.close()
    return dict(result, isolation_wall_s=time.perf_counter() - start)


def case_rows(suite, case):
    spec = dgp_spec(case)
    methods = eligible_methods(suite, case)
    swap_xy = case.get("swap_xy", False)
    column_kwargs = {name: column_arguments(name, spec, swap_xy) for name in methods}
    sampler_key = "sample_y_given_z" if swap_xy else "sample_x_given_z"
    for split, alternative, strength in variants(case):
        dgp = dict(spec, alternative=alternative, strength=strength)
        for repeat in range(suite["replicates"][split]):
            keys = (suite["seed"], case["id"], split, alternative, strength, repeat)
            x, y, z, truth = draw(
                dgp, seed_for("data", *keys), swap_xy, split != "alternative"
            )
            digest = data_digest(x, y, z)
            order = np.random.default_rng(seed_for("order", *keys)).permutation(methods)
            for name in order.tolist():
                # Match the inputs to the fitted and oracle CRT variants.
                seed = method_seed_for(name, *keys)
                information = (
                    {"sample_x_given_z": truth[sampler_key]}
                    if METHODS[name].oracle
                    else None
                )
                result = isolated_call(name, x, y, z, seed, information, suite["timeout_s"], **column_kwargs[name])
                yield {
                    "case": case["id"],
                    "split": split,
                    "alternative": alternative,
                    "strength": strength,
                    "replicate": repeat,
                    "method": name,
                    "data_sha256": digest,
                    **result,
                }


def run_shard(
    suite_file,
    output_dir,
    shard_index,
    shard_count,
    *,
    case_iterator=case_rows,
    execution_mode="cold_worker",
):
    suite = read_suite(suite_file)
    if not 0 <= shard_index < shard_count <= len(suite["cases"]):
        raise ValueError("expected 0 <= shard_index < shard_count <= number of cases")
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"part-{shard_index:03d}.csv"
    metadata = output_dir / f"part-{shard_index:03d}.json"
    if output.exists() or metadata.exists():
        raise FileExistsError(f"shard {shard_index} already has output in {output_dir}")
    temp = output_dir / f".{output.name}.{uuid.uuid4().hex}"
    temp_metadata = temp.with_name(temp.name + ".json")
    information = {
        "suite_sha256": hashlib.sha256(suite_file.read_bytes()).hexdigest(),
        "shard_index": shard_index,
        "shard_count": shard_count,
        "host": platform.node(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "execution_mode": execution_mode,
        "source_sha256": source_digest(),
        "versions": installed_versions(),
        "cpu_affinity": sorted(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity")
        else None,
        "threads": {
            key: os.environ.get(key)
            for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
        },
    }
    try:
        with temp.open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            for case in suite["cases"][shard_index::shard_count]:
                writer.writerows(case_iterator(suite, case))
        with temp_metadata.open("x") as stream:
            json.dump(information, stream, indent=2)
        os.link(temp_metadata, metadata)
        try:
            os.link(temp, output)
        except Exception:
            metadata.unlink()
            raise
    finally:
        temp.unlink(missing_ok=True)
        temp_metadata.unlink(missing_ok=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("suite", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--shard-index", type=int, default=0)
    cli.add_argument("--shard-count", type=int, default=1)
    args = cli.parse_args()
    run_shard(args.suite, args.output, args.shard_index, args.shard_count)


if __name__ == "__main__":
    main()
