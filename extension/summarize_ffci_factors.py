"""Check paired data and compare Gamma and full-spectrum decisions at nominal 5%."""

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess

import numpy as np

from ci_benchmark.ffci_adapter import TETRAD_SHA256
from ci_benchmark.metrics import wilson
from . import ffci_factors
from .ffci_factors import schedule, settings
from .ffci_gamma_tail import digest, read_csv, write_csv
from .mixed_replay import code_digest


def variants(config):
    cells = [(kind, ridge) for kind in config["conditional_designs"] for ridge in config["ridge_multipliers"]]
    return [*cells, (config["x_control"], 1.)]


def row_key(row):
    return (row["cohort"], row["split"], int(row["replicate"]), row["design"], float(row["ridge"]))


def verify_shard(path, shard, manifest, archive_digest, work, cells):
    record = json.loads(path.with_suffix(".json").read_text())
    expected = dict(shard=shard, datasets=len(work), rows=len(work) * len(cells),
                    manifest_sha256=digest(manifest), archive_sha256=archive_digest,
                    runner_sha256=digest(Path(ffci_factors.__file__)), raw_sha256=digest(path),
                    replay_code_sha256=code_digest())
    if any(record[k] != v for k, v in expected.items()):
        raise ValueError("shard differs from the declared workload or source")
    rows = read_csv(path)
    keys = {(c, s, i, kind, ridge): seed for c, s, i, seed in work for kind, ridge in cells}
    if len(rows) != len(keys) or {row_key(r): int(r["seed"]) for r in rows} != keys:
        raise ValueError("missing, duplicate, or unexpected fit")
    return rows, record


def spectral(rows, path, dest, config, alpha):
    script = Path(__file__).with_name("ffci_spectrum.R")
    subprocess.run(["Rscript", "--vanilla", str(script), str(path), str(dest),
                    config["compquadform_version"], str(alpha), str(config["davies_accuracy"]),
                    str(config["davies_limit"]), str(config["imhof_check_radius"])], check=True)
    for row, check in zip(rows, read_csv(dest), strict=True):
        if row_key(row) != row_key(check):
            raise ValueError("spectrum paired with the wrong fit")
        for k in ("gamma_p", "statistic", "mean", "penalty", "x_map_error"):
            row[k] = float(row[k])
        for k in ("davies_p", "gamma_error"):
            row[k] = float(check[k])
        row["imhof"] = None if check["imhof_difference"] == "NA" else float(check["imhof_difference"])
        row["negative_imhof"] = int(check["negative_imhof"])
        yield {k: v for k, v in row.items() if not k.startswith("w")}


def summarize(group, cells, alpha, config, rng):
    outcomes, metrics = {}, []
    for kind, ridge in cells:
        matching = sorted((r for r in group if (r["design"], float(r["ridge"])) == (kind, ridge)),
                          key=lambda r: int(r["replicate"]))
        for method in ("gamma", "davies"):
            reject = np.array([r[method + "_p"] <= alpha for r in matching])
            outcomes[kind, ridge, method] = reject
            count, n = int(reject.sum()), len(reject)
            low, high = wilson(count, n)
            metrics.append(dict(design=kind, ridge=ridge, reference=method, alpha=alpha, attempted=n,
                                completed=n, rejected=count, rate=count / n, wilson_low=low, wilson_high=high,
                                median_statistic=np.median([r["statistic"] for r in matching]),
                                median_reference_mean=np.median([r["mean"] for r in matching])))
    comparisons = [((*cell, "gamma"), (*cell, "davies")) for cell in cells]
    # Order is additive/high, additive/low, interaction/high, interaction/low, frozen X.
    for a, b in ((0, 1), (0, 2), (1, 3), (2, 3), (0, 3), (0, 4)):
        comparisons.extend(((*cells[a], m), (*cells[b], m)) for m in ("gamma", "davies"))
    index = rng.integers(n, size=(config["bootstrap_draws"], n))
    paired = []
    for left, right in comparisons:
        a, b = outcomes[left], outcomes[right]
        difference = b.astype(int) - a.astype(int)
        lower, upper = np.quantile(difference[index].mean(axis=1), [.025, .975])
        paired.append(dict(from_design=left[0], from_ridge=left[1], from_reference=left[2],
                           to_design=right[0], to_ridge=right[1], to_reference=right[2], pairs=len(a),
                           from_only=int((a & ~b).sum()), to_only=int((b & ~a).sum()),
                           difference=difference.mean(), bootstrap_low=lower, bootstrap_high=upper))
    return metrics, paired


def run(manifest, raw, output):
    if len(os.sched_getaffinity(0)) != 1:
        raise ValueError("use a single CPU for aggregation")
    config, suite, case, receipt = settings(manifest)
    plan = schedule(config, suite, case)
    cells = variants(config)
    if (config["conditional_designs"] != ["additive", "interaction"]
            or config["ridge_multipliers"] != [1, .0001] or config["x_control"] != "frozen_map_gaussian"):
        raise ValueError("unexpected ordering of the planned contrasts")
    output.mkdir(parents=True, exist_ok=False)
    records, rows = [], []
    inputs = {}
    for shard in range(config["shards"]):
        path = raw / f"fit-{shard:02}.csv"
        work = plan[shard::config["shards"]]
        block, record = verify_shard(path, shard, manifest, receipt["tails_sha256"], work, cells)
        if records and record["versions"] != records[0]["versions"]:
            raise ValueError("different runtime versions across fits")
        records.append(record)
        for row in spectral(block, path, output / path.name, config, suite["alpha"]):
            key = row_key(row)[:3]
            if inputs.setdefault(key, row["data_sha256"]) != row["data_sha256"]:
                raise ValueError("different data across residual fits")
            rows.append(row)
    if len(set(inputs.values())) != len(plan):
        raise ValueError("duplicate datasets across seeds or splits")
    groups = defaultdict(list)
    for r in rows:
        groups[r["cohort"], r["split"]].append(r)
    rng = np.random.default_rng(config["bootstrap_seed"])
    metrics, contrasts = [], []
    for (cohort, split), group in sorted(groups.items()):
        m, c = summarize(group, cells, suite["alpha"], config, rng)
        metrics.extend(dict(cohort=cohort, split=split, **r) for r in m)
        contrasts.extend(dict(cohort=cohort, split=split, **r) for r in c)
    summary = output / "summary"
    summary.mkdir()
    write_csv(summary / "metrics.csv", metrics)
    write_csv(summary / "paired.csv", contrasts)
    checked = [r["imhof"] for r in rows if r["imhof"] is not None]
    result = dict(manifest_sha256=digest(manifest), runner_sha256=records[0]["runner_sha256"],
                  summary_sha256=digest(Path(__file__)), tetrad_jar_sha256=TETRAD_SHA256,
                  spectral_script_sha256=digest(Path(__file__).with_name("ffci_spectrum.R")),
                  count_script_sha256=digest(Path(__file__).with_name("check_ffci_factors.R")),
                  archive_sha256=receipt["tails_sha256"], versions=records[0]["versions"],
                  compquadform=config["compquadform_version"],
                  r_version=subprocess.check_output(["Rscript", "--vanilla", "-e", "cat(as.character(getRversion()))"],
                                                    text=True).strip(),
                  fit_jobs=sorted({r["job"] for r in records}), summary_job=os.environ.get("SLURM_JOB_ID"),
                  fit_sha256=[r["raw_sha256"] for r in records],
                  spectral_sha256=[digest(p) for p in sorted(output.glob("fit-*.csv"))],
                  unique_datasets=len(inputs), archived_exact=sum(c == "replay" for c, _, _ in inputs),
                  paired_fits=len(rows), native_low_ridge_checks=sum(r["native_low_ridge_checks"] for r in records),
                  max_native_stat_error=max(float(r["native_stat_error"]) for r in rows if r["native_stat_error"]),
                  max_x_feature_error=max(r["x_map_error"] for r in rows),
                  max_gamma_error=max(r["gamma_error"] for r in rows),
                  imhof_checks=len(checked), max_imhof_difference=max(checked),
                  negative_imhof_within_error=sum(r["negative_imhof"] for r in rows),
                  min_davies_distance_to_alpha=min(abs(r["davies_p"] - suite["alpha"]) for r in rows))
    (summary / "verification.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.manifest, args.raw, args.output)
