"""Paired bootstrap sensitivity to finite reference and evaluation streams."""

import argparse
import hashlib
import itertools
from pathlib import Path

import numpy as np

from .metrics import completed_pvalues, read_rows, write_table
from .runner import read_suite, seed_for

_ALPHA = 0.05


def _interval(draws):
    return tuple(float(x) for x in np.quantile(draws, [0.025, 0.975]))


def bootstrap_rates(reference, evaluation, rng, repeats, alpha=_ALPHA):
    """Reuse each resampled row across methods and resample the two streams independently.

    The conservative rank rule rejects when p is strictly below reference
    order statistic floor(alpha * (R + 1)). When that rank is zero there are no rejections.
    """
    reference = np.asarray(reference)
    evaluation = np.asarray(evaluation)
    if (
        reference.ndim != 2
        or evaluation.ndim != 2
        or reference.shape[1] != evaluation.shape[1]
    ):
        raise ValueError(
            "reference and evaluation should have the same number of method columns"
        )
    if not len(reference) or not len(evaluation) or repeats < 1 or not 0 < alpha < 1:
        raise ValueError("both streams and a positive repeat count are required")
    order = int(np.floor(alpha * (len(reference) + 1))) - 1
    if order < 0:
        return np.zeros((repeats, reference.shape[1]))
    rates = np.empty((repeats, reference.shape[1]))
    for i in range(repeats):
        ref_ids = rng.integers(len(reference), size=len(reference))
        eval_ids = rng.integers(len(evaluation), size=len(evaluation))
        threshold = np.partition(reference[ref_ids], order, axis=0)[order]
        rates[i] = (evaluation[eval_ids] < threshold).mean(axis=0)
    return rates


def _paired_array(left, right):
    keys = sorted(left.keys() & right.keys())
    return np.array([[left[i], right[i]] for i in keys], dtype=float).reshape(-1, 2)


def paired_intervals(groups, suite, repeats):
    by_case = {}
    for key, rows in groups.items():
        case, split, alt, strength, method = key
        if split == "reference":
            continue
        by_case.setdefault((case, split, alt, strength), {})[method] = (
            completed_pvalues(rows)
        )
    for key, methods in sorted(by_case.items()):
        case, split, alt, strength = key
        for left, right in itertools.combinations(sorted(methods), 2):
            ref_left = groups[(case, "reference", "null", 0.0, left)]
            ref_right = groups[(case, "reference", "null", 0.0, right)]
            ref = _paired_array(
                completed_pvalues(ref_left), completed_pvalues(ref_right)
            )
            eval_data = _paired_array(methods[left], methods[right])
            if len(ref) != len(ref_left) or not len(eval_data):
                continue
            rng = np.random.default_rng(
                seed_for("bootstrap", suite["seed"], *key, left, right)
            )
            rates = bootstrap_rates(ref, eval_data, rng, repeats)
            lower, upper = _interval(rates[:, 0] - rates[:, 1])
            yield {
                "case": case,
                "split": split,
                "alternative": alt,
                "strength": strength,
                "alpha": _ALPHA,
                "method_a": left,
                "method_b": right,
                "reference_both_completed": len(ref),
                "evaluation_both_completed": len(eval_data),
                "bootstrap_draws": repeats,
                "bootstrap_p025": lower,
                "bootstrap_p975": upper,
            }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("suite", type=Path)
    cli.add_argument("raw", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--repeats", type=int, default=1000)
    args = cli.parse_args()
    suite = read_suite(args.suite)
    groups = read_rows(
        args.raw, suite, hashlib.sha256(args.suite.read_bytes()).hexdigest()
    )
    rows = list(paired_intervals(groups, suite, args.repeats))
    if not rows:
        raise ValueError(
            "no paired data and complete reference streams for interval calculation"
        )
    write_table(args.output, rows)


if __name__ == "__main__":
    main()
