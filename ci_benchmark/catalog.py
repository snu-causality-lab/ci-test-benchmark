"""Export an implementation inventory and suite-by-method matrix."""

import argparse
import csv
import json
from pathlib import Path

from .methods import METHODS
from .runner import ALL_FAMILIES, eligible_methods, read_suite


def _write(path, fields, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def export(suites, output):
    output.mkdir(parents=True, exist_ok=False)
    _write(
        output / "implementations.csv",
        [
            "id",
            "label",
            "tracks",
            "backend",
            "settings",
            "minimum_conditioning_size",
            "oracle",
        ],
        (
            {
                "id": spec.method_id,
                "label": spec.label,
                "tracks": "; ".join(sorted(spec.tracks)),
                "backend": spec.backend,
                "settings": spec.settings,
                "minimum_conditioning_size": spec.min_dz,
                "oracle": spec.oracle,
            }
            for spec in METHODS.values()
        ),
    )
    cases = []
    for path in suites:
        suite = read_suite(path)
        for case in suite["cases"]:
            eligible = set(eligible_methods(suite, case))
            configured = set(case.get("methods", suite["methods"]))
            cases.append(
                {
                    "suite": path.stem,
                    "case": case["id"],
                    "family": case["family"],
                    "track": ALL_FAMILIES[case["family"]]["track"],
                    "n": case["n"],
                    "dz": case["dz"],
                    "relevant_dz": case.get("relevant_dz", ""),
                    "alternatives": json.dumps(
                        case["alternatives"], separators=(",", ":")
                    ),
                    **{
                        method: "configured"
                        if method in eligible
                        else "outside declared scope"
                        if method in configured
                        else ""
                        for method in METHODS
                    },
                }
            )
    _write(
        output / "case-method-matrix.csv",
        [
            "suite",
            "case",
            "family",
            "track",
            "n",
            "dz",
            "relevant_dz",
            "alternatives",
            *METHODS,
        ],
        cases,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("suites", type=Path, nargs="+")
    args = cli.parse_args()
    export(args.suites, args.output)


if __name__ == "__main__":
    main()
