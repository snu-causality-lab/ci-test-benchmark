"""Recover one reusable-worker case by replaying variants or replicate chunks."""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from ci_benchmark import accuracy, metrics, runner


_CONTEXT_KEYS = (
    "execution_mode",
    "source_sha256",
    "versions",
    "threads",
    "python",
    "numpy",
)


def _component(root, index, suite, case, variant, original_sha, chunk_size, chunk_index):
    directory = root / f"variant-{index:03d}"
    split, alternative, strength = variant
    total = suite["replicates"][split]
    width = chunk_size if chunk_size is not None else total
    offset = width * chunk_index
    if not 0 <= offset < total:
        raise ValueError(f"invalid chunk index {chunk_index} for variant {index}")
    recovery = {"original_suite_sha256": original_sha, "variant": variant}
    if chunk_size is not None:
        directory /= f"chunk-{chunk_index:03d}"
        recovery.update(
            chunk_index=chunk_index, chunk_size=chunk_size, replicate_offset=offset
        )

    counts = dict.fromkeys(suite["replicates"], 1)
    counts[split] = min(width, total - offset)
    selected_case = case
    if split == "alternative":
        selected_case = dict(case, alternatives=[[alternative, strength]])
    component = dict(suite, replicates=counts, cases=[selected_case], recovery=recovery)
    manifest = directory / "suite.json"
    content = json.dumps(component, indent=2) + "\n"
    return manifest, content.encode(), offset


def _run(args, suite, case, variants, original_sha):
    index = args.variant_index
    if not 0 <= index < len(variants):
        raise ValueError(f"variant index must be in 0..{len(variants) - 1}")
    manifest, expected, _ = _component(
        args.components,
        index,
        suite,
        case,
        variants[index],
        original_sha,
        args.chunk_size,
        args.chunk_index,
    )
    manifest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with manifest.open("xb") as stream:
            stream.write(expected)
    except FileExistsError:
        if manifest.read_bytes() != expected:
            raise ValueError(
                f"derived manifest differs from expected design: {manifest}"
            )
    accuracy.run_shard(manifest, manifest.parent / "raw", 0, 1)


def _check_sentinels(groups, sentinels, manifest, variant, offset):
    for key, replicates in groups.items():
        if offset and key[1:4] == variant:
            # Local row zero is a later original row in this selected stream.
            continue
        row = replicates[0]
        digest = row["data_sha256"]
        pvalue = float(row["pvalue"]) if row["status"] == "ok" else None
        if key not in sentinels:
            sentinels[key] = (digest, pvalue)
            continue
        previous_digest, previous_pvalue = sentinels[key]
        if digest != previous_digest:
            raise ValueError(f"sentinel data disagree for {key!r} in {manifest}")
        if previous_pvalue is None:
            sentinels[key] = (digest, pvalue)
        elif pvalue is not None and not math.isclose(
            previous_pvalue, pvalue, abs_tol=1e-8, rel_tol=0.0
        ):
            raise ValueError(f"sentinel p-values disagree for {key!r} in {manifest}")


def _check_original_data(suite, case, groups):
    case_id = case["id"]
    spec = runner.dgp_spec(case)
    swap_xy = case.get("swap_xy", False)
    method = runner.eligible_methods(suite, case)[0]
    for split, alternative, strength in runner.variants(case):
        dgp = dict(spec, alternative=alternative, strength=strength)
        for repeat, row in groups[case_id, split, alternative, strength, method].items():
            seed = runner.seed_for(
                "data", suite["seed"], case_id, split, alternative, strength, repeat
            )
            x, y, z, _ = runner.draw(dgp, seed, swap_xy, split != "alternative")
            if row["data_sha256"] != runner.data_digest(x, y, z):
                raise ValueError(
                    f"original data digest disagrees for {(case_id, split, alternative, strength, repeat)!r}"
                )


def _merge(args, suite, case, variants, original_sha):
    args.raw.mkdir(parents=True, exist_ok=True)
    output = args.raw / f"part-{args.case_index:03d}.csv"
    sidecar = output.with_suffix(".json")
    if output.exists() or sidecar.exists():
        raise FileExistsError(f"original shard already exists: {output}")

    source_sha = runner.source_digest()
    context_keys = _CONTEXT_KEYS
    if args.chunk_size is not None:
        context_keys += ("host", "platform")
    common_context = None
    sentinels, records = {}, []
    plan = (
        (index, variant, chunk_index)
        for index, variant in enumerate(variants)
        for chunk_index in range(
            1
            if args.chunk_size is None
            else 1 + (suite["replicates"][variant[0]] - 1) // args.chunk_size
        )
    )
    with TemporaryDirectory(dir=args.raw, prefix=".replay-") as temp:
        staging = Path(temp)
        staged_csv = staging / output.name
        staged_json = staging / sidecar.name
        with staged_csv.open("x", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=runner.FIELDS, extrasaction="ignore"
            )
            writer.writeheader()
            for index, variant, chunk_index in plan:
                manifest, expected, offset = _component(
                    args.components,
                    index,
                    suite,
                    case,
                    variant,
                    original_sha,
                    args.chunk_size,
                    chunk_index,
                )
                if manifest.read_bytes() != expected:
                    raise ValueError(
                        f"derived manifest differs from expected design: {manifest}"
                    )
                suite_sha = hashlib.sha256(expected).hexdigest()
                raw_dir = manifest.parent / "raw"
                metadata = json.loads((raw_dir / "part-000.json").read_text())
                context = {key: metadata[key] for key in context_keys}
                if (
                    context["execution_mode"] != "reusable_worker"
                    or context["source_sha256"] != source_sha
                    or metadata["shard_count"] != 1
                    or metadata["shard_index"] != 0
                ):
                    raise ValueError(
                        f"incompatible source, mode or shard metadata: {manifest}"
                    )
                if common_context is None:
                    common_context = context
                elif context != common_context:
                    raise ValueError(f"component execution contexts differ: {manifest}")
                component = runner.read_suite(manifest)
                groups = metrics.read_rows(raw_dir, component, suite_sha)
                _check_sentinels(groups, sentinels, manifest, variant, offset)
                raw_csv = raw_dir / "part-000.csv"
                with raw_csv.open(newline="") as component_stream:
                    for row in csv.DictReader(component_stream):
                        if (
                            row["split"], row["alternative"], float(row["strength"])
                        ) == variant:
                            row["replicate"] = int(row["replicate"]) + offset
                            writer.writerow(row)
                with raw_csv.open("rb") as component_stream:
                    component_sha = hashlib.file_digest(
                        component_stream, "sha256"
                    ).hexdigest()
                records.append(
                    {
                        "variant": variant,
                        "manifest": str(manifest.relative_to(args.components)),
                        "raw_sha256": component_sha,
                        "metadata": metadata,
                    }
                )
                if args.chunk_size is not None:
                    records[-1].update(
                        chunk_index=chunk_index,
                        replicate_offset=offset,
                        replicate_count=component["replicates"][variant[0]],
                    )

        merged_metadata = {
            **common_context,
            "suite_sha256": original_sha,
            "shard_index": args.case_index,
            "shard_count": len(suite["cases"]),
            "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
            "recovery": {
                "worker_lifecycle": "Each component starts independent workers.",
                "absolute_sentinel_pvalue_tolerance": 1e-8,
                "components": records,
            },
        }
        staged_json.write_text(json.dumps(merged_metadata, indent=2) + "\n")
        groups = metrics.read_rows(
            staging, suite, original_sha, selected_shards=[args.case_index]
        )
        if args.chunk_size is not None:
            _check_original_data(suite, case, groups)
        os.link(staged_json, sidecar)
        try:
            os.link(staged_csv, output)
        except OSError:
            sidecar.unlink()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run one component with the archived backend")
    merge = commands.add_parser("merge", help="verify and assemble a one-case shard")
    for command in (run, merge):
        command.add_argument("suite", type=Path)
        command.add_argument("components", type=Path)
        command.add_argument("--case-index", type=int, required=True)
        command.add_argument(
            "--chunk-size", type=int, help="maximum selected replicates per chunk"
        )
    run.add_argument("--variant-index", type=int, required=True)
    run.add_argument(
        "--chunk-index", type=int, default=0, help="zero-based chunk within variant"
    )
    merge.add_argument("raw", type=Path)
    args = parser.parse_args()
    if args.chunk_size is not None and args.chunk_size <= 0:
        parser.error("--chunk-size must be positive")
    suite = runner.read_suite(args.suite)
    if not 0 <= args.case_index < len(suite["cases"]):
        parser.error("--case-index must identify a case in the original manifest")
    case = suite["cases"][args.case_index]
    variants = tuple(runner.variants(case))
    suite_sha = hashlib.sha256(args.suite.read_bytes()).hexdigest()
    if args.command == "run":
        _run(args, suite, case, variants, suite_sha)
    else:
        _merge(args, suite, case, variants, suite_sha)


if __name__ == "__main__":
    main()
