"""Budgeted development search and disjoint evaluation-suite freeze."""

import argparse
import collections
import hashlib
import json
import os
import re
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path

from scipy.stats import beta

from .metrics import completed_pvalues, read_rows
from .runner import METHODS, eligible_methods, read_suite


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def load_plan(path):
    plan = json.loads(path.read_text())
    if not 0 < plan["alpha"] < plan["size_tolerance"] < 1:
        raise ValueError("require 0 < alpha < size_tolerance < 1")
    if not 0 < plan["simultaneous_error"] < 1:
        raise ValueError("simultaneous_error must be in (0, 1)")
    budget = plan["budget"]
    if budget["cpus"] != 1 or budget["wall_s"] <= 0 or budget["memory_mib"] <= 0:
        raise ValueError("require one CPU and positive wall time and memory")
    names, methods = set(), set()
    if not plan["families"]:
        raise ValueError("the tuning plan has no candidate families")
    for family in plan["families"]:
        name, candidates = family["id"], family["candidates"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name) or name in names:
            raise ValueError(f"invalid or duplicate family ID: {name!r}")
        if (
            len(candidates) < 2
            or len(candidates) != len(set(candidates))
            or family["default"] not in candidates
            or methods.intersection(candidates)
        ):
            raise ValueError(f"invalid candidate list: {name!r}")
        if any(METHODS[method].oracle for method in candidates):
            raise ValueError(f"oracle method cannot enter tuning: {name}")
        names.add(name)
        methods.update(candidates)
    return plan


def family_manifest(plan, family):
    suite = dict(plan["development"], methods=family["candidates"])
    for case in suite["cases"]:
        if eligible_methods(suite, case) != family["candidates"]:
            raise ValueError(f"all tuning candidates must run in {case['id']!r}")
    return suite


def _cpu_s():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def run_family(plan_path, family_index, root):
    plan = load_plan(plan_path)
    if not 0 <= family_index < len(plan["families"]):
        raise ValueError("family index out of bounds")
    family = plan["families"][family_index]
    budget = plan["budget"]
    # Slurm applies the memory cap to all warm workers together.
    if (
        not os.environ.get("SLURM_JOB_ID")
        or os.environ.get("SLURM_CPUS_PER_TASK") != str(budget["cpus"])
        or os.environ.get("SLURM_MEM_PER_NODE") != str(budget["memory_mib"])
        or any(
            os.environ.get(key) != "1"
            for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
        )
    ):
        raise RuntimeError("run in the declared one-CPU Slurm memory allocation")
    directory = root / family["id"]
    directory.mkdir(parents=True, exist_ok=False)
    manifest = directory / "development.json"
    write_json(manifest, family_manifest(plan, family))
    read_suite(manifest)

    before_cpu = _cpu_s()
    start = time.monotonic()
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "ci_benchmark.accuracy",
            str(manifest),
            str(directory / "raw"),
        ],
        start_new_session=True,
    )
    try:
        exit_code = process.wait(
            timeout=max(0, budget["wall_s"] - (time.monotonic() - start))
        )
        status = "complete" if exit_code == 0 else "run_failed"
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        exit_code = process.wait()
        status = "wall_budget_exhausted"
    elapsed = time.monotonic() - start
    if status == "complete" and elapsed > budget["wall_s"]:
        status = "wall_budget_exhausted"
    write_json(
        directory / "budget.json",
        {
            "family": family["id"],
            "plan_sha256": digest(plan_path),
            "manifest_sha256": digest(manifest),
            "allocation": budget,
            "slurm_job_id": os.environ["SLURM_JOB_ID"],
            "wall_s": elapsed,
            "waited_tree_cpu_s": _cpu_s() - before_cpu,
            "exit_code": exit_code,
            "status": status,
        },
    )


def upper_size(rejections, observed, per_interval_error):
    """One-sided exact binomial bound for a prespecified null stream."""
    if rejections == observed:
        return 1.0
    return float(
        beta.ppf(1 - per_interval_error, rejections + 1, observed - rejections)
    )


def score_candidate(groups, candidate, plan, bound_error):
    alpha = plan["alpha"]
    nulls = {}
    alt_power = collections.defaultdict(list)
    failures = collections.Counter()
    method_cpu_s = 0.0
    for (case, split, _alternative, _strength, method), rows in groups.items():
        if method != candidate:
            continue
        failures.update(row["status"] for row in rows.values() if row["status"] != "ok")
        method_cpu_s += sum(
            float(row["cpu_s"]) for row in rows.values() if row["cpu_s"]
        )
        values = completed_pvalues(rows)
        if split == "reference":
            continue
        rejected = sum(p <= alpha for p in values.values())
        if split == "null":
            worst_rejected = rejected + len(rows) - len(values)
            nulls[case] = {
                "rejections": rejected,
                "attempts": len(rows),
                "complete": len(values),
                "upper": upper_size(worst_rejected, len(rows), bound_error),
            }
        else:
            alt_power[case].append(rejected / len(rows))
    if not nulls or alt_power.keys() != nulls.keys():
        raise ValueError(f"missing scoring cells for {candidate}")
    mean_power = sum(sum(rates) / len(rates) for rates in alt_power.values()) / len(
        alt_power
    )
    worst_upper = max(stat["upper"] for stat in nulls.values())
    return {
        "candidate": candidate,
        "nulls": nulls,
        "within_case_powers": alt_power,
        "mean_case_power": mean_power,
        "worst_size_upper": worst_upper,
        "method_cpu_s": method_cpu_s,
        "failures": failures,
        "eligible": not failures and worst_upper <= plan["size_tolerance"],
    }


def select(plan_path, root, output):
    plan = load_plan(plan_path)
    checks = sum(len(f["candidates"]) for f in plan["families"]) * len(
        plan["development"]["cases"]
    )
    per_interval_error = plan["simultaneous_error"] / checks
    data_digests = {}
    source_context = None
    result = []
    for family in plan["families"]:
        directory = root / family["id"]
        manifest_path = directory / "development.json"
        manifest = read_suite(manifest_path)
        budget = json.loads((directory / "budget.json").read_text())
        if (
            manifest != family_manifest(plan, family)
            or budget["family"] != family["id"]
            or budget["plan_sha256"] != digest(plan_path)
            or budget["manifest_sha256"] != digest(manifest_path)
            or budget["allocation"] != plan["budget"]
            or budget["status"]
            not in {"complete", "wall_budget_exhausted", "run_failed"}
        ):
            raise ValueError(f"mismatched or invalid tuning artifacts: {directory}")
        candidates = []
        if budget["status"] == "complete":
            if budget["wall_s"] > plan["budget"]["wall_s"]:
                raise ValueError(
                    f"completed family exceeded wall allocation: {directory}"
                )
            meta = json.loads((directory / "raw" / "part-000.json").read_text())
            context = tuple(
                meta[k]
                for k in (
                    "source_sha256",
                    "versions",
                    "threads",
                    "execution_mode",
                    "host",
                )
            )
            if source_context is None:
                source_context = context
            if context != source_context:
                raise ValueError(
                    "family runs used different code, dependencies, host or settings"
                )
            groups = read_rows(directory / "raw", manifest, budget["manifest_sha256"])
            for key, rows in groups.items():
                for repeat, row in rows.items():
                    dataset = (*key[:4], repeat)
                    sha = row["data_sha256"]
                    if data_digests.setdefault(dataset, sha) != sha:
                        raise ValueError(f"unpaired development dataset: {dataset}")
            candidates = [
                score_candidate(groups, candidate, plan, per_interval_error)
                for candidate in family["candidates"]
            ]
        eligible = [row for row in candidates if row["eligible"]]
        eligible.sort(
            key=lambda row: (
                -row["mean_case_power"],
                row["worst_size_upper"],
                row["candidate"] != family["default"],
                row["candidate"],
            )
        )
        result.append(
            {
                "family": family["id"],
                "default": family["default"],
                "budget": budget,
                "selected": eligible[0]["candidate"] if eligible else None,
                "candidates": candidates,
            }
        )
    write_json(
        output,
        {
            "plan_sha256": digest(plan_path),
            "development_seed": plan["development"]["seed"],
            "development_families": sorted(
                {c["family"] for c in plan["development"]["cases"]}
            ),
            "number_of_size_checks": checks,
            "per_interval_error": per_interval_error,
            "families": result,
        },
    )


def freeze(plan_path, selection_path, template_path, output):
    plan = load_plan(plan_path)
    selection = json.loads(selection_path.read_text())
    template = read_suite(template_path)
    dev_families = {case["family"] for case in plan["development"]["cases"]}
    if (
        selection["plan_sha256"] != digest(plan_path)
        or selection["development_seed"] != plan["development"]["seed"]
        or set(selection["development_families"]) != dev_families
    ):
        raise ValueError("selection does not come from the frozen plan")
    if template["seed"] == selection["development_seed"] or any(
        case["family"] in dev_families for case in template["cases"]
    ):
        raise ValueError("evaluation must use a different seed and generator families")
    if [r["family"] for r in selection["families"]] != [
        f["id"] for f in plan["families"]
    ]:
        raise ValueError("selection has unexpected method families")
    methods = list(template["methods"])
    for family, row in zip(plan["families"], selection["families"], strict=True):
        selected = row["selected"]
        if row["default"] != family["default"] or (
            selected is not None and selected not in family["candidates"]
        ):
            raise ValueError("selection named an unexpected candidate")
        if family["default"] not in methods:
            raise ValueError("holdout template omitted a tuning-family default")
        if selected and selected not in methods:
            methods.append(selected)
        for case in template["cases"]:
            if (
                selected
                and "methods" in case
                and family["default"] in case["methods"]
                and selected not in case["methods"]
            ):
                case["methods"].append(selected)
    template["methods"] = methods
    template["tuning_selection_sha256"] = digest(selection_path)
    template["evaluation_template_sha256"] = digest(template_path)
    write_json(output, template)
    read_suite(output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run-family")
    run.add_argument("plan", type=Path)
    run.add_argument("index", type=int)
    run.add_argument("root", type=Path)
    choose = sub.add_parser("select")
    choose.add_argument("plan", type=Path)
    choose.add_argument("root", type=Path)
    choose.add_argument("output", type=Path)
    holdout = sub.add_parser("freeze")
    holdout.add_argument("plan", type=Path)
    holdout.add_argument("selection", type=Path)
    holdout.add_argument("template", type=Path)
    holdout.add_argument("output", type=Path)
    args = cli.parse_args()
    if args.command == "run-family":
        run_family(args.plan, args.index, args.root)
    elif args.command == "select":
        select(args.plan, args.root, args.output)
    else:
        freeze(args.plan, args.selection, args.template, args.output)


if __name__ == "__main__":
    main()
