"""Recheck the nominal G² null rejections reported for earlier categorical suites."""

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

from ci_benchmark import runner
from ci_benchmark.methods import run


METHOD = "g2_stratified_perm"


def archived_g2(file):
    # Keep relative imports in the same package while loading the old dispatcher.
    name = "ci_benchmark.archived_methods"
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module.run


def replay(path, archived_run):
    suite = runner.read_suite(path)
    for case in suite["cases"]:
        if METHOD not in runner.eligible_methods(suite, case):
            continue
        spec = dict(runner.dgp_spec(case), alternative="null", strength=0.0)
        repeats = suite["replicates"]["null"]
        digest = hashlib.sha256()
        rejected_before = rejected_after = changed_pvalues = 0
        for replicate in range(repeats):
            keys = (suite["seed"], case["id"], "null", "null", 0.0, replicate)
            x, y, z, _ = runner.draw(
                spec, runner.seed_for("data", *keys), case.get("swap_xy", False), True
            )
            digest.update(bytes.fromhex(runner.data_digest(x, y, z)))
            seed = runner.method_seed_for(METHOD, *keys)
            before = archived_run(METHOD, x, y, z, np.random.default_rng(seed))
            after = run(METHOD, x, y, z, np.random.default_rng(seed))
            changed_pvalues += before != after
            rejected_before += before <= .05
            rejected_after += after <= .05
        yield {
            "case": case["id"], "repeats": repeats, "input_digests_sha256": digest.hexdigest(),
            "archived_rejections": rejected_before, "corrected_rejections": rejected_after,
            "changed_pvalues": changed_pvalues,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    parser.add_argument("archived_methods", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x") as stream:
        records = {
            "suite_sha256": hashlib.sha256(args.suite.read_bytes()).hexdigest(),
            "archived_methods_sha256": hashlib.sha256(args.archived_methods.read_bytes()).hexdigest(),
            "corrected_source_sha256": runner.source_digest(),
            "cases": list(replay(args.suite, archived_g2(args.archived_methods))),
        }
        json.dump(records, stream, indent=2)
        stream.write("\n")
