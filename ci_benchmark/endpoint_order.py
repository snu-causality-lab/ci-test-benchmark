"""Measure endpoint-order sensitivity on paired mixed dispersion datasets."""

import argparse
import json
import platform
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import challenge_dgps
from .graph_metrics import sample_summary
from .methods import METHODS, run
from .metrics import write_table
from .runner import (
    data_digest,
    installed_versions,
    method_seed_for,
    seed_for,
    source_digest,
)


_DGP = "binary_dispersion"
_PROCEDURES = {
    # Each pair lists the procedure for binary X and continuous X, respectively.
    "oracle_crt": ("crt_oracle", "crt_oracle"),
    "fitted_local_crt": ("crt_local_binary", "crt_local_kde"),
    "gcm_krr_control": ("gcm_krr", "gcm_krr"),
}


def _call(method, x, y, z, sampler, seed):
    rng = np.random.default_rng(seed)
    truth = {"sample_x_given_z": sampler} if METHODS[method].oracle else None
    try:
        return run(method, x, y, z, rng, truth=truth), ""
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def pairs(*, seed, n, dz, null, alternative, strength):
    """Draw each dataset once and share its CRT split across both orientations."""
    for split, count, effect in (
        ("null", null, 0.0),
        ("alternative", alternative, strength),
    ):
        spec = {
            "family": _DGP,
            "n": n,
            "dz": dz,
            "alternative": "null" if split == "null" else "conditional_dispersion",
            "strength": effect,
        }
        for replicate in range(count):
            keys = (seed, "endpoint-order", split, replicate)
            x, y, z, truth = challenge_dgps.generate(
                spec, np.random.default_rng(seed_for("data", *keys))
            )
            digest = data_digest(x, y, z)
            for procedure, (binary, continuous) in _PROCEDURES.items():
                fit_seed = method_seed_for(binary, *keys)
                binary_p, binary_error = _call(
                    binary, x, y, z, truth["sample_x_given_z"], fit_seed
                )
                continuous_p, continuous_error = _call(
                    continuous, y, x, z, truth["sample_y_given_z"], fit_seed
                )
                yield {
                    "split": split,
                    "strength": effect,
                    "replicate": replicate,
                    "procedure": procedure,
                    "data_sha256_binary_continuous_z": digest,
                    "test_seed": fit_seed,
                    "binary_x_method": binary,
                    "continuous_x_method": continuous,
                    "binary_x_pvalue": binary_p,
                    "continuous_x_pvalue": continuous_p,
                    "binary_x_error": binary_error,
                    "continuous_x_error": continuous_error,
                }


def summarize(rows, alpha):
    groups = defaultdict(list)
    for row in rows:
        groups[row["split"], row["procedure"]].append(row)
    for (split, procedure), group in groups.items():
        binary, continuous = _PROCEDURES[procedure]
        binary_decisions = []
        continuous_decisions = []
        difference = []
        for row in group:
            p_binary, p_continuous = row["binary_x_pvalue"], row["continuous_x_pvalue"]
            if p_binary is not None:
                binary_decisions.append(p_binary <= alpha)
            if p_continuous is not None:
                continuous_decisions.append(p_continuous <= alpha)
            if p_binary is not None and p_continuous is not None:
                difference.append(int(p_continuous <= alpha) - int(p_binary <= alpha))
        binary_rate, _ = sample_summary(binary_decisions)
        continuous_rate, _ = sample_summary(continuous_decisions)
        mean, mcse = sample_summary(difference)
        discordance, discordance_mcse = sample_summary([d != 0 for d in difference])
        yield {
            "split": split,
            "strength": group[0]["strength"],
            "procedure": procedure,
            "binary_x_method": binary,
            "continuous_x_method": continuous,
            "alpha": alpha,
            "attempted_pairs": len(group),
            "binary_x_completed": len(binary_decisions),
            "continuous_x_completed": len(continuous_decisions),
            "both_completed": len(difference),
            "binary_x_nominal_rejection": binary_rate,
            "continuous_x_nominal_rejection": continuous_rate,
            "rejected_only_binary_x": difference.count(-1),
            "rejected_only_continuous_x": difference.count(1),
            "paired_discordance_rate": discordance,
            "paired_discordance_mcse": discordance_mcse,
            "paired_continuous_minus_binary": mean,
            "paired_difference_mcse": mcse,
        }


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, help="new output directory")
    cli.add_argument("--seed", type=int, default=2026121314)
    cli.add_argument("--n", type=int, default=240)
    cli.add_argument("--dz", type=int, default=1)
    cli.add_argument("--null", type=int, default=1000)
    cli.add_argument("--alternative", type=int, default=600)
    cli.add_argument("--strength", type=float, default=0.85)
    cli.add_argument("--alpha", type=float, default=0.05)
    args = cli.parse_args(argv)
    if (
        args.n < 8
        or args.dz < 0
        or args.seed < 0
        or min(args.null, args.alternative) < 2
    ):
        cli.error(
            "require n >= 8, dz >= 0, seed >= 0 and at least two datasets per split"
        )
    if not (0 < args.strength <= 1 and 0 < args.alpha < 1):
        cli.error("require 0 < strength <= 1 and 0 < alpha < 1")
    args.output.mkdir(parents=True, exist_ok=False)
    design = {
        "seed": args.seed,
        "n": args.n,
        "dz": args.dz,
        "null": args.null,
        "alternative": args.alternative,
        "strength": args.strength,
    }
    manifest = {
        **design,
        "alpha": args.alpha,
        "family": _DGP,
        "execution_mode": "in_process_nominal_diagnostic",
        "python": platform.python_version(),
        "versions": installed_versions(),
        "source_sha256": source_digest(),
        "procedures": _PROCEDURES,
        "assumptions": {
            "oracle_crt": "Each direction uses the exact law for the resampled endpoint.",
            "fitted_local_crt": "Changing endpoints also changes the conditional fit from binary to KDE.",
            "gcm_krr_control": "Symmetry diagnostic for numeric endpoints; calibration is evaluated on its own.",
        },
    }
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    rows = list(pairs(**design))
    write_table(args.output / "pairs.csv", rows)
    write_table(args.output / "summary.csv", list(summarize(rows, args.alpha)))


if __name__ == "__main__":
    main()
