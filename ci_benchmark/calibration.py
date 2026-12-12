"""Summarize null p-value distributions and resolution of reference ranks."""

import argparse
import hashlib
from pathlib import Path

import numpy as np

from .metrics import completed_pvalues, read_rows, reference_ranks, write_table
from .runner import read_suite


def null_diagnostics(values):
    p = np.sort(np.asarray(values, dtype=float))
    if not len(p):
        return {
            "distinct_pvalues": 0,
            "fraction_at_zero": None,
            "fraction_at_one": None,
            "max_cdf_excess_over_uniform": None,
            "max_cdf_deficit_below_uniform": None,
        }
    before = np.arange(len(p)) / len(p)
    after = before + 1 / len(p)
    return {
        "distinct_pvalues": len(np.unique(p)),
        "fraction_at_zero": float(np.mean(p == 0)),
        "fraction_at_one": float(np.mean(p == 1)),
        "max_cdf_excess_over_uniform": float(max(0, np.max(after - p))),
        "max_cdf_deficit_below_uniform": float(max(0, np.max(p - before))),
    }


def summarize(groups):
    for (case, split, _, _, method), rows in sorted(groups.items()):
        if split != "null":
            continue
        reference = groups[case, "reference", "null", 0.0, method]
        pvalues = list(completed_pvalues(rows).values())
        ref = list(completed_pvalues(reference).values())
        reference_complete = len(ref) == len(reference)
        attained_min = (
            float(reference_ranks(ref, [min(pvalues)])[0])
            if reference_complete and pvalues
            else None
        )
        yield {
            "case": case,
            "method": method,
            "attempted": len(rows),
            "completed": len(pvalues),
            **null_diagnostics(pvalues),
            "reference_attempted": len(reference),
            "reference_completed": len(ref),
            "reference_distinct_pvalues": len(np.unique(ref)),
            "reference_min_raw_p": min(ref, default=None),
            "reference_count_at_min": ref.count(min(ref)) if ref else 0,
            "matched_p_if_raw_p_is_zero": (1 + ref.count(0.0)) / (len(ref) + 1)
            if reference_complete
            else None,
            "evaluation_min_raw_p": min(pvalues, default=None),
            "evaluation_min_matched_p": attained_min,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    suite = read_suite(args.suite)
    digest = hashlib.sha256(args.suite.read_bytes()).hexdigest()
    write_table(args.output, list(summarize(read_rows(args.raw, suite, digest))))


if __name__ == "__main__":
    main()
