"""Separate rounding of FFCI Gamma tails from calibration on the frozen CC replay."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from math import isfinite
import os
from pathlib import Path
from statistics import median

import numpy as np

from ci_benchmark.ffci_adapter import TETRAD_SHA256, _backend
from ci_benchmark.metrics import reference_ranks, wilson
from .mixed_replay import SPLITS, workload


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def validate_moments(row, statistic):
    if row["statistic"] != statistic or not isfinite(statistic) or statistic < 0:
        raise ValueError("Gamma call does not match the recorded statistic")
    mean, variance = row["mean"], row["variance"]
    if (not all(isfinite(row[k]) and row[k] > 0 for k in ("mean", "variance", "shape", "scale"))
            or row["shape"] != mean * mean / variance or row["scale"] != variance / mean):
        raise ValueError("Gamma parameters disagree with the captured moments")


def gamma_tail(statistic, shape, scale, digits):
    from mpmath import mp

    with mp.workdps(digits):
        return mp.gammainc(mp.mpf(shape), mp.mpf(statistic) / mp.mpf(scale), mp.inf, regularized=True)


def paired_inputs(manifest, config, capture):
    rank_path = manifest.with_name(config["rank_manifest"])
    rank = json.loads(rank_path.read_text())
    suite_path = manifest.with_name(rank["replay_manifest"])
    suite = json.loads(suite_path.read_text())
    index, = [i for i, case in enumerate(suite["cases"]) if case["id"] == rank["case"]]
    _, schedule = workload(suite, "native", index)
    baseline = json.loads((manifest.parent / config["baseline_receipt"]).read_text())
    receipt = json.loads((capture / "rank/summary/verification.json").read_text())
    scores = capture / "rank/scores.csv"
    expected = dict(frozen_manifest_sha256=digest(rank_path), raw_scores_sha256=digest(scores),
                    tetrad_jar_sha256=TETRAD_SHA256, attempted=len(schedule), paired_exact=len(schedule),
                    rank_runner_sha256=digest(Path(__file__).with_name("ffci_score_rank.py")),
                    original_replay=baseline["original_replay"])
    if (digest(suite_path) != baseline["original_replay"]["manifest_sha256"]
            or any(r[k] != v for r in (baseline, receipt) for k, v in expected.items())):
        raise ValueError("score replay does not match the published CC run")
    pairs = []
    for key, score, raw in zip(schedule, read_csv(scores), read_csv(capture / "moments.csv"), strict=True):
        if (score["split"], int(score["replicate"])) != key or score["status"] != "ok":
            raise ValueError(f"missing or out-of-order score at {key}")
        moments = {k: float(value) for k, value in raw.items()}
        validate_moments(moments, float(score["statistic"]))
        pairs.append(dict(split=key[0], replicate=key[1], data_sha256=score["data_sha256"],
                          native_pvalue=float(score["native_pvalue"]), **moments))
    if len({r["data_sha256"] for r in pairs}) != len(schedule):
        raise ValueError("duplicate data across reference or evaluation rows")
    return pairs, suite["alpha"], receipt


def evaluate(rows, config):
    from mpmath import mp

    jpype, _, _ = _backend()
    distribution = jpype.JClass("org.apache.commons.math3.distribution.GammaDistribution")
    gamma = jpype.JClass("org.apache.commons.math3.special.Gamma")
    digits, check = config["decimal_digits"], config["check_digits"]
    if not 65 < digits < check:
        raise ValueError("expected two precision settings above 65 decimal digits")
    max_relative, max_java = 0, 0
    with mp.workdps(check):
        for row in rows:
            t, k, theta = row["statistic"], row["shape"], row["scale"]
            cdf = float(distribution(k, theta).cumulativeProbability(t))
            if 1.0 - cdf != row["native_pvalue"]:
                raise ValueError("recomputed native p-value differs from the archived call")
            direct = float(gamma.regularizedGammaQ(k, t / theta))
            p = gamma_tail(t, k, theta, digits)
            p_check = gamma_tail(t, k, theta, check)
            if not (0 < p <= 1 and 0 < p_check <= 1 and 0 <= direct <= 1):
                raise ValueError("invalid Gamma upper tail")
            relative = abs(p - p_check) / p_check
            if relative > mp.mpf("1e-65"):
                raise ValueError("high-precision tails disagree")
            max_relative = max(max_relative, relative)
            max_java = max(max_java, abs(direct - p_check) / p_check)
            row.update(cdf=cdf, gamma_q=direct, log10_p=mp.nstr(mp.log10(p), 35), high_precision=p)
        return dict(max_relative_precision_difference=float(max_relative),
                    max_relative_java_q_error=float(max_java))


def decisions(rows, split, alpha):
    reference = [r for r in rows if r["split"] == "reference"]
    evaluation = [r for r in rows if r["split"] == split]
    result = {}
    for name, field in (("native", "native_pvalue"), ("gamma_q", "gamma_q"),
                        ("high_precision", "high_precision"), ("statistic", "statistic")):
        ref = np.asarray([r[field] for r in reference])
        test = np.asarray([r[field] for r in evaluation])
        if name == "statistic":
            ref, test = -ref, -test
        else:
            result[name] = test <= alpha
        result[name + "_rank"] = reference_ranks(ref, test) <= alpha
    return result


def summarize(rows, alpha):
    references = sum(r["split"] == "reference" for r in rows)
    for split in SPLITS[1:]:
        outcomes = decisions(rows, split, alpha)
        for name, selected in outcomes.items():
            count, total = int(selected.sum()), len(selected)
            low, high = wilson(count, total)
            yield dict(split=split, calibration=name, reference=references if name.endswith("_rank") else 0,
                       alpha=alpha, attempted=total, rejected=count, wilson_low=low, wilson_high=high,
                       changed_vs_statistic_rank=int(np.count_nonzero(selected != outcomes["statistic_rank"])),
                       changed_vs_high_precision_rank=int(np.count_nonzero(selected != outcomes["high_precision_rank"])))


def tail_summary(rows):
    from mpmath import mp

    logs = [float(r["log10_p"]) for r in rows]
    # Half of the binary64 spacing below 1 and above 0, respectively.
    return dict(calls=len(rows), native_zeros=sum(r["native_pvalue"] == 0 for r in rows),
                cdf_rounds_to_one=sum(r["high_precision"] <= mp.ldexp(1, -54) for r in rows),
                tail_rounds_to_zero=sum(r["high_precision"] <= mp.ldexp(1, -1075) for r in rows),
                java_q_zeros=sum(r["gamma_q"] == 0 for r in rows),
                distinct_tails=len({r["high_precision"] for r in rows}),
                median_statistic=median(r["statistic"] for r in rows),
                median_gamma_mean=median(r["mean"] for r in rows),
                median_shape=median(r["shape"] for r in rows),
                median_scale=median(r["scale"] for r in rows),
                log10_min=min(logs), log10_median=median(logs), log10_max=max(logs))


def run(manifest, capture, output):
    config = json.loads(manifest.read_text())
    rows, alpha, receipt = paired_inputs(manifest, config, capture)
    errors = evaluate(rows, config)
    metrics = list(summarize(rows, alpha))
    tails = {split: tail_summary([r for r in rows if r["split"] == split]) for split in SPLITS}
    output.mkdir(parents=True, exist_ok=False)
    raw = output / "tails.csv"
    write_csv(raw, [{k: v for k, v in row.items() if k != "high_precision"} for row in rows])
    summary = output / "summary"
    summary.mkdir()
    write_csv(summary / "metrics.csv", metrics)
    record = dict(manifest_sha256=digest(manifest), analysis_sha256=digest(Path(__file__)),
                  observer_sha256=digest(Path(__file__).with_name("CaptureFfciGamma.java")),
                  independent_check_sha256=digest(Path(__file__).with_name("check_ffci_gamma.R")),
                  tetrad_jar_sha256=TETRAD_SHA256, raw_scores_sha256=receipt["raw_scores_sha256"],
                  moments_sha256=digest(capture / "moments.csv"), tails_sha256=digest(raw),
                  capture_job=receipt["slurm_job"], analysis_job=os.environ.get("SLURM_JOB_ID"),
                  mpmath=version("mpmath"), paired_exact=len(rows),
                  distinct_java_q=len({r["gamma_q"] for r in rows}),
                  distinct_high_precision=len({r["high_precision"] for r in rows}),
                  **errors, splits=tails)
    (summary / "verification.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("capture", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.manifest, args.capture, args.output)
