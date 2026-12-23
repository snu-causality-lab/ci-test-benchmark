"""Lock external-network choices using the earlier synthetic development runs."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean


def locked_choices(plan, development, transfer):
    sources = transfer["groups"]
    by_key = {(r["case"], int(r["n"]), r["method"]): r for r in development}
    if len(by_key) != len(development):
        raise ValueError("duplicate development row")
    rows = []
    for panel, methods in plan["panels"].items():
        streams = sources[f"PC-{panel}"]
        for n in plan["n"]:
            for rule, column in (("fixed", "even_balanced"), ("pilot", "even_adj_f1")):
                scores = {}
                for method in methods:
                    groups = [[by_key[case, n, method] for case in stream] for stream in streams]
                    if any(int(r["even_fixed_ok"]) != 24 or int(r["even_live_ok"]) != 24
                           for stream in groups for r in stream):
                        raise ValueError("incomplete development results")
                    scores[method] = mean(mean(float(r[column]) for r in stream)
                                          for stream in groups)
                best = max(scores.values())
                winners = [method for method in methods if best - scores[method] <= 1e-12]
                rows.append(dict(panel=panel, n=n, rule=rule, winners=winners, scores=scores))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root
    plan_path = root / "suites/networks.json"
    plan = json.loads(plan_path.read_text())
    score_path = root / "results/transfer/methods.csv"
    groups_path = root / "suites/transfer.json"
    for path, key in ((score_path, "dev_methods_sha256"), (groups_path, "dev_group_sha256")):
        if sha256(path.read_bytes()).hexdigest() != plan[key]:
            raise ValueError(f"development input hash mismatch for {path}")
    with score_path.open(newline="") as handle:
        scores = list(csv.DictReader(handle))
    rows = locked_choices(plan, scores, json.loads(groups_path.read_text()))
    record = dict(plan_sha256=sha256(plan_path.read_bytes()).hexdigest(),
                  source_methods_sha256=plan["dev_methods_sha256"],
                  source_groups_sha256=plan["dev_group_sha256"], choices=rows)
    with args.destination.open("x") as handle:
        json.dump(record, handle, indent=2, allow_nan=False)
        handle.write("\n")


if __name__ == "__main__":
    main()
