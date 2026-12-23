"""Recover the reasons for missed colliders from the two archived PC-Stable runs."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"
PAIRS = set(combinations(range(6), 2))
TARGET = (0, 2, 1)
LEFT, RIGHT, OUTER = (0, 2), (1, 2), (0, 1)
REASONS = ("recovered", "missing_0_2_only", "missing_1_2_only", "missing_both",
           "shielded", "sepset_includes_2")


def classify(pc):
    edges = {tuple(pair) for pair in pc["edges"]}
    sep = {(i, j): tuple(z) for i, j, z in pc["separating_sets"]}
    if (pc["status"] != "ok" or edges | set(sep) != PAIRS or edges & set(sep)
            or len(edges) != len(pc["edges"]) or len(sep) != len(pc["separating_sets"])):
        raise ValueError("incomplete skeleton or separator map")
    if any(len(z) > 2 or len(set(z)) != len(z) or not set(z) <= set(range(6)) - set(pair)
           for pair, z in sep.items()):
        raise ValueError("invalid separating set")
    inferred = {(i, c, j) for (i, j), z in sep.items() for c in range(6) if c not in z
                and tuple(sorted((i, c))) in edges and tuple(sorted((j, c))) in edges}
    tp = int(TARGET in inferred)
    recorded = pc["unshielded_colliders"]
    if (inferred != set(map(tuple, pc["colliders"])) or
            (recorded["tp"], recorded["fn"], recorded["fp"]) != (tp, 1 - tp, len(inferred) - tp)):
        raise ValueError("collider reconstruction disagrees with archive")
    lost = int(LEFT in sep) + 2 * int(RIGHT in sep)
    if lost:
        return REASONS[lost], sep
    if OUTER in edges:
        return "shielded", sep
    return ("sepset_includes_2" if 2 in sep[OUTER] else "recovered"), sep


def write(path, fields, rows):
    with path.open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


def run(original, followup, output):
    configs = json.loads((RESULTS / "verification/graph-configs.json").read_text())
    checks = json.loads((RESULTS / "gfcm-ffci/graphs/verification.json").read_text())
    counts, separators, receipt = defaultdict(Counter), Counter(), {}
    for name, path, metadata, n in (("original", original, configs["graph-mixed"], 16),
                                    ("followup", followup, checks["mixed"], 32)):
        payload = path.read_bytes()
        digest = sha256(payload).hexdigest()
        if digest != metadata["raw_sha256"]:
            raise ValueError(f"{name} archive hash mismatch")
        data = json.loads(payload)
        dag = set(map(tuple, data["dag_edges"]["mixed_sinks"]))
        if (dag != {(0, 2), (1, 2), (1, 3), (2, 3), (2, 4), (3, 5)}
                or (data["n"], data["replicates"], data["max_order"], data["alpha"]) != (120, n, 2, .05)):
            raise ValueError("unexpected graph or settings")
        keys, inputs = set(), {}
        for row in data["rows"]:
            rep, method = row["replicate"], row["method"]
            if (row["graph"] != "mixed_sinks" or (rep, method) in keys
                    or inputs.setdefault(rep, row["data_sha256"]) != row["data_sha256"]):
                raise ValueError("invalid pairing")
            keys.add((rep, method))
            reason, sep = classify(row["pc_stable"])
            counts[name, method][reason] += 1
            for pair in (LEFT, RIGHT, OUTER):
                if pair in sep:
                    z = sep[pair]
                    separators[name, method, "%d-%d" % pair, len(z), " ".join(map(str, z))] += 1
        if keys != set(product(range(n), data["methods"])) or len(set(inputs.values())) != n:
            raise ValueError("incomplete archive schedule")
        receipt[name] = dict(raw_sha256=digest, paired_datasets=n, runs=len(keys), seed=data["seed"])
    output.mkdir(parents=True, exist_ok=False)
    write(output / "collider-losses.csv", ("run", "method", "datasets", *REASONS),
          ((*key, sum(c.values()), *(c[r] for r in REASONS)) for key, c in sorted(counts.items())))
    write(output / "separating-sets.csv", ("run", "method", "pair", "order", "given", "count"),
          ((*key, total) for key, total in sorted(separators.items())))
    (output / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("followup", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.original, args.followup, args.output)
