"""Test whether replacing X feature residuals removes the sawtooth size distortion."""

import argparse
import json
from importlib.metadata import version
import os
from pathlib import Path

import numpy as np

from ci_benchmark.ffci_adapter import TETRAD_SHA256, _backend
from ci_benchmark.metrics import wilson
from ci_benchmark.runner import data_digest, seed_for
from . import ffci_factors, replay_data
from .ffci_factors import capture_native_features, frozen_x, residuals, spectrum
from .ffci_gamma_tail import digest, read_csv, write_csv
from .replay_data import SAWTOOTH_SD, draw


CONDITIONS = {"unshifted": "sawtooth-neither", "shifted": "sawtooth-category"}
METHODS = ("default", "known_x")


def plan(manifest):
    config = json.loads(manifest.read_text())
    source = manifest.with_name(config["source_manifest"])
    original = json.loads(source.read_text())
    by_id = {case["id"]: case for case in original["cases"]}
    cases = {condition: by_id[case_id] for condition, case_id in CONDITIONS.items()}
    for condition, shift in (("unshifted", 0), ("shifted", .3)):
        case = cases[condition]
        if (case["source"], case["n"], case["category_shift"], case["quadratic"], case["rho"]) != (
            "sawtooth", config["n"], shift, 0, .5,
        ):
            raise ValueError(f"source case differs from the declared sawtooth design: {condition}")
    if config["seed"] == original["seed"] or config["alpha"] != original["alpha"]:
        raise ValueError("expected a new seed and the original nominal level")
    schedule = [("null", condition, i) for i in range(config["null_pairs"]) for condition in CONDITIONS]
    schedule += [("alternative", "shifted", i) for i in range(config["shifted_alternatives"])]
    return config, source, cases, schedule


def paired_seed(config, split, replicate):
    return seed_for("sawtooth-paired", config["seed"], split, replicate)


def shard_plan(schedule, count, shard):
    return [item for item in schedule if item[2] % count == shard]


def outcomes(query, cutoff):
    result = dict(default_p="", known_x_p="", native_statistic_error="", native_p_error="", x_map_error="",
                  default_error="", known_x_error="")
    try:
        score, pvalue, x, y, z, test, key = capture_native_features(query, levels=8)
        if not np.isfinite(pvalue) or not 0 <= pvalue <= 1:
            raise ValueError("invalid native p-value")
        ridge = max(1., np.square(z).sum() / z.shape[1])
        fit = residuals(z, np.column_stack((x, y)), ridge)
        rx, ry = fit[:, :x.shape[1]], fit[:, x.shape[1]:]
        native_statistic, _, native_p = spectrum(rx, ry, cutoff)
        np.testing.assert_allclose([native_statistic, native_p], [score, pvalue], atol=1e-9, rtol=1e-9)
        result.update(default_p=pvalue, native_statistic_error=abs(native_statistic - score),
                      native_p_error=abs(native_p - pvalue))
    except Exception as error:
        result.update(default_error=f"{type(error).__name__}: {error}"[:300],
                      known_x_error="native feature extraction or baseline check failed")
        return result
    try:
        control, error = frozen_x(test, query, key, x, query.x_mean, noise_sd=SAWTOOTH_SD)
        _, _, pvalue = spectrum(control, ry, cutoff)
        if not np.isfinite(pvalue) or not 0 <= pvalue <= 1:
            raise ValueError("invalid known-X p-value")
        result.update(known_x_p=pvalue, x_map_error=error)
    except Exception as error:
        result["known_x_error"] = f"{type(error).__name__}: {error}"[:300]
    return result


def source_hashes(manifest, source):
    return dict(manifest_sha256=digest(manifest), parent_manifest_sha256=digest(source),
                runner_sha256=digest(Path(__file__)), factors_sha256=digest(Path(ffci_factors.__file__)),
                replay_data_sha256=digest(Path(replay_data.__file__)), tetrad_jar_sha256=TETRAD_SHA256)


def use_one_cpu():
    if not hasattr(os, "sched_getaffinity") or len(os.sched_getaffinity(0)) != 1:
        raise ValueError("bind FFCI sawtooth work to a single logical CPU")


def run(manifest, raw, shard):
    use_one_cpu()
    config, source, cases, schedule = plan(manifest)
    if not 0 <= shard < config["shards"]:
        raise ValueError("unknown shard index")
    _, _, java = _backend()
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"fit-{shard:02}.csv"
    if path.exists() or path.with_suffix(".json").exists():
        raise FileExistsError(path)
    rows = []
    for split, condition, replicate in shard_plan(schedule, config["shards"], shard):
        query = draw(config, cases[condition], split, replicate)
        rows.append(dict(split=split, condition=condition, replicate=replicate,
                         seed=paired_seed(config, split, replicate),
                         data_sha256=data_digest(query.x, query.y, query.z),
                         z_sha256=data_digest(query.z), **outcomes(query, config["eigenvalue_cutoff"])))
    write_csv(path, rows)
    record = dict(shard=shard, rows=len(rows), raw_sha256=digest(path), **source_hashes(manifest, source),
                  versions={**{name: version(name) for name in ("numpy", "scipy", "JPype1")},
                            "java": str(java.lang.System.getProperty("java.runtime.version"))},
                  job=os.environ.get("SLURM_ARRAY_JOB_ID", os.environ.get("SLURM_JOB_ID")))
    write_receipt(path.with_suffix(".json"), record)


def write_receipt(path, record):
    with path.open("x") as stream:
        stream.write(json.dumps(record, indent=2, allow_nan=False) + "\n")


def load_fits(manifest, raw, config, source, schedule):
    fits, records, input_ids, paired_z = {}, [], set(), {}
    source_record = source_hashes(manifest, source)
    for shard in range(config["shards"]):
        path = raw / f"fit-{shard:02}.csv"
        rows = read_csv(path)
        record = json.loads(path.with_suffix(".json").read_text())
        expected = dict(shard=shard, rows=len(rows), raw_sha256=digest(path), **source_record)
        if any(record[key] != value for key, value in expected.items()):
            raise ValueError(f"shard source or output differs from its receipt: {shard}")
        for row, (split, condition, replicate) in zip(rows, shard_plan(schedule, config["shards"], shard), strict=True):
            key = split, condition, replicate
            if (row["split"], row["condition"], int(row["replicate"])) != key:
                raise ValueError(f"incorrect fit key: {key}")
            if int(row["seed"]) != paired_seed(config, split, replicate) or row["data_sha256"] in input_ids:
                raise ValueError(f"incorrect seed or duplicate dataset: {key}")
            if paired_z.setdefault((split, replicate), row["z_sha256"]) != row["z_sha256"]:
                raise ValueError(f"unpaired covariates: {key}")
            for method in METHODS:
                has_error = bool(row[method + "_error"])
                value = row[method + "_p"]
                if has_error != (value == "") or (value and not 0 <= float(value) <= 1):
                    raise ValueError(f"invalid fit status or p-value: {key}, {method}")
            fits[key] = row
            input_ids.add(row["data_sha256"])
        records.append(record)
    if any(record["versions"] != records[0]["versions"] for record in records):
        raise ValueError("fits used different runtime versions")
    return fits, records


def rejection_arrays(fits, schedule, alpha):
    groups = dict.fromkeys((split, condition) for split, condition, _ in schedule)
    result = {}
    for split, condition in groups:
        for method in METHODS:
            values = [fits[k][method + "_p"] for k in schedule if k[:2] == (split, condition)]
            result[split, condition, method] = np.array([float(p) <= alpha if p else np.nan for p in values])
    return result


def metrics(rejections):
    for (split, condition, method), outcome in rejections.items():
        attempted, completed, rejected = len(outcome), int(np.isfinite(outcome).sum()), int(np.nansum(outcome))
        low, high = wilson(rejected, completed) if completed else (None, None)
        yield dict(split=split, condition=condition, method=method, attempted=attempted, completed=completed,
                   failed=attempted - completed, rejected=rejected, rate=rejected / completed if completed else None,
                   wilson_low=low, wilson_high=high, all_attempt_low=rejected / attempted,
                   all_attempt_high=(rejected + attempted - completed) / attempted)


def paired_result(label, arms, rng, draws):
    arrays, coefficients = zip(*arms, strict=True)
    outcomes = np.column_stack(arrays)
    weights = np.array(coefficients)
    complete = np.isfinite(outcomes).all(axis=1)
    changes = outcomes[complete] @ weights
    n = len(changes)
    if n:
        index = rng.integers(n, size=(draws, n))
        lower, upper = (float(v) for v in np.quantile(changes[index].mean(axis=1), [.025, .975]))
    else:
        lower = upper = None
    observed = np.nan_to_num(outcomes) @ weights
    missing = ~np.isfinite(outcomes)
    return dict(contrast=label, attempted=len(outcomes), complete=n,
                difference=float(changes.mean()) if n else None, bootstrap_low=lower, bootstrap_high=upper,
                all_attempt_low=float((observed + missing @ np.minimum(weights, 0)).mean()),
                all_attempt_high=float((observed + missing @ np.maximum(weights, 0)).mean()))


def paired_contrasts(rejections, config):
    default_shift = [(rejections["null", "shifted", "default"], 1), (rejections["null", "unshifted", "default"], -1)]
    known_x_shift = [(rejections["null", "shifted", "known_x"], 1), (rejections["null", "unshifted", "known_x"], -1)]
    comparisons = [("default_shift_excess", default_shift), ("known_x_shift_excess", known_x_shift),
                   ("removed_shift_excess", default_shift + [(a, -w) for a, w in known_x_shift])]
    for split, condition in (("null", "shifted"), ("null", "unshifted"), ("alternative", "shifted")):
        arms = [(rejections[split, condition, "known_x"], 1), (rejections[split, condition, "default"], -1)]
        comparisons.append((f"known_x_minus_default_{split}_{condition}", arms))
    rng = np.random.default_rng(config["bootstrap_seed"])
    return [paired_result(label, arms, rng, config["bootstrap_draws"]) for label, arms in comparisons]


def summarize(manifest, raw, output):
    use_one_cpu()
    config, source, _, schedule = plan(manifest)
    fits, records = load_fits(manifest, raw, config, source, schedule)
    rejection = rejection_arrays(fits, schedule, config["alpha"])
    counts = list(metrics(rejection))
    contrasts = paired_contrasts(rejection, config)
    output.mkdir(parents=True, exist_ok=False)
    metrics_path, paired_path = output / "metrics.csv", output / "paired.csv"
    write_csv(metrics_path, counts)
    write_csv(paired_path, contrasts)
    errors = {key: max((float(row[key]) for row in fits.values() if row[key]), default=None)
              for key in ("native_statistic_error", "native_p_error", "x_map_error")}
    write_receipt(output / "verification.json", dict(
        **source_hashes(manifest, source), versions=records[0]["versions"], trials=len(fits),
        attempts=2 * len(fits), failures=sum(row["failed"] for row in counts),
        native_reconstruction_checks=sum(bool(row["native_p_error"]) for row in fits.values()),
        x_map_checks=sum(bool(row["x_map_error"]) for row in fits.values()),
        maximum_errors=errors, fit_sha256=[r["raw_sha256"] for r in records],
        fit_jobs=sorted({r["job"] for r in records if r["job"]}), summary_job=os.environ.get("SLURM_JOB_ID"),
        near_removal_margin=config["near_removal_margin"], metrics_sha256=digest(metrics_path),
        paired_sha256=digest(paired_path),
    ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("manifest", type=Path)
    run_parser.add_argument("raw", type=Path)
    run_parser.add_argument("shard", type=int)
    summary_parser = subparsers.add_parser("summarize")
    summary_parser.add_argument("manifest", type=Path)
    summary_parser.add_argument("raw", type=Path)
    summary_parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        run(args.manifest, args.raw, args.shard)
    else:
        summarize(args.manifest, args.raw, args.output)
