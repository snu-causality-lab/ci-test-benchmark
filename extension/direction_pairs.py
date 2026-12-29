"""Compare kernel ridge GCM with every other method on the released direction draws."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import reference_ranks
from ci_benchmark.runner import seed_for
from extension import direction, direction_summary
from extension.challenge import ROOT, check
from extension.challenge_summary import bootstrap, interval, samples
from extension.direction import BASE, PLAN
from extension.kci_dimension import digest
from extension.kci_dimension_summary import write


RESULTS = ROOT / "results/direction"
LEFT = "gcm_krr"
RULES = ("native", "rank")


def verified_inputs(raw):
    """Require the v2.4.0 trial data and public sidecars, including their redaction."""
    path = RESULTS / "summary.json"
    prior = json.loads((RESULTS / "independent.json").read_bytes())
    check(digest(path) == prior["summary_sha256"] and prior["bootstrap"] == PLAN["bootstrap"] == 2000,
          "changed direction receipt or resampling schedule")
    receipt = json.loads(path.read_bytes())
    check(digest(direction.MANIFEST) == receipt["manifest"]
          and digest(Path(direction_summary.__file__)) == receipt["summary"], "changed direction protocol")
    for name, known in receipt["helpers"].items():
        check(digest(ROOT / "extension" / name) == known, f"changed direction helper {name}")
    for name in ("rates.csv", "contrasts.csv"):
        check(digest(RESULTS / name) == receipt["tables"][name], f"changed {name}")
    streams, _, _, observed = direction_summary.read(raw)
    check(not observed["failures"] and all(receipt[k] == v for k, v in observed.items()),
          "expected the complete released direction archive")
    return streams


def decisions(reference, p):
    check(np.isfinite(p).all() and np.isfinite(reference).all(), "incomplete paired stream")
    return dict(native=p <= BASE["alpha"], rank=reference_ranks(reference, p) <= BASE["alpha"])


def verify_rates(row, reference, p):
    check(int(row["valid_reference"]) == len(reference)
          and int(row["scheduled"]) == int(row["completed"]) == len(p), "different published counts")
    for mode, flags in decisions(reference, p).items():
        check(int(row[mode + "_rejected"]) == flags.sum() and float(row[mode + "_rate"]) == flags.mean(),
              f"different published {mode} rate")


def evaluate(reference, p, ix, rx):
    flags = decisions(reference, p)
    native, rank = bootstrap(p, reference, ix, rx, BASE["alpha"])
    return {rule: (flags[rule], values) for rule, values in zip(RULES, (native, rank), strict=True)}


def compare(left, right, rule):
    x, a = left[rule]
    y, b = right[rule]
    check(a[0] == x.mean() and b[0] == y.mean(), "bootstrap disagrees with paired decisions")
    values = dict(left_power=a[0], right_power=b[0], left_only=np.count_nonzero(x & ~y),
                  right_only=np.count_nonzero(y & ~x), **interval(a - b, "diff"))
    return {rule + "_" + name: value for name, value in values.items()}


def analyze(i, streams, rates, fisher):
    info = direction_summary.identify(i)
    rng = np.random.default_rng(seed_for(BASE["seed"], info["family"], info["n"], "paired"))
    rx = samples(rng, PLAN["bootstrap"], BASE["reference"])
    # Preserve the null and local_1.5 positions from the original challenge.
    for _ in range(2):
        samples(rng, PLAN["bootstrap"], BASE["evaluation"])
    ix = samples(rng, PLAN["bootstrap"], BASE["evaluation"])
    nulls, draws = {}, {}
    for m in PLAN["methods"]:
        reference = streams[i, m, "reference"]
        for split in PLAN["splits"][1:]:
            p = streams[i, m, split]
            row = rates.pop((i, m, split))
            verify_rates(row, reference, p)
            if split == "null":
                nulls[m] = {rule: float(row[rule + "_rate"]) for rule in RULES}
            else:
                draws[m, split] = evaluate(reference, p, ix, rx)

    for split in (direction_summary.POSITIVE, direction_summary.NEGATIVE):
        for other in PLAN["methods"]:
            if other == LEFT:
                continue
            row = dict(info, split=split, left_method=LEFT, right_method=other, pairs=BASE["evaluation"])
            for rule in RULES:
                row[rule + "_left_null"] = nulls[LEFT][rule]
                row[rule + "_right_null"] = nulls[other][rule]
                row.update(compare(draws[LEFT, split], draws[other, split], rule))
            if other == "fisher_z":
                previous = fisher.pop((i, split))
                for mode in RULES:
                    for suffix in ("", "_lo", "_hi"):
                        field = mode + "_diff" + suffix
                        check(abs(row[field] - float(previous[field])) < 1e-12,
                              f"changed paired estimate at {i} {split} {field}")
            yield row


def run(raw, output):
    check(not output.exists(), "use a fresh output directory")
    streams = verified_inputs(raw)
    with (RESULTS / "rates.csv").open(newline="") as stream:
        rates = {(int(r["case"]), r["method"], r["split"]): r for r in csv.DictReader(stream)}
    with (RESULTS / "contrasts.csv").open(newline="") as stream:
        fisher = {(int(r["case"]), r["left_split"]): r for r in csv.DictReader(stream)
                  if r["contrast"] == "method" and r["left_method"] == LEFT and r["right_method"] == "fisher_z"}
    check((len(rates), len(fisher)) == (144, 16), "different published schedule")
    rows = [r for i in PLAN["cases"] for r in analyze(i, streams, rates, fisher)]
    check(len(rows) == 80 and not rates and not fisher, "missing comparisons")
    output.mkdir(parents=True, exist_ok=False)
    write(output / "pairs.csv", rows)
    print(json.dumps(dict(pairs=len(rows), rate_rows=144, previous_contrasts=16,
                          pairs_sha256=digest(output / "pairs.csv"))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.raw, args.output)
