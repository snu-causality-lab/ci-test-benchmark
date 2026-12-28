"""Repeat supervised KCI selection on the complete paired v2.1.0 grid."""

import argparse
import json
from pathlib import Path

import numpy as np

from ci_benchmark.runner import seed_for
from extension import challenge_summary, check_kci_tables, kci_dimension_summary as grid, kci_inference
from extension.challenge import SPLITS, check
from extension.kci_dimension import MANIFEST, PLAN, ROOT, digest
from extension.kci_inference import DEVELOPMENT

CONTROLS = ROOT / "suites/kci-controls.json"
ARCHIVE = ROOT / "results/kci-dimension"
EVALUATION = SPLITS[1:]  # Native rates need no reference nulls.
MODES = ("evaluation", "selection", "joint")


def resamples(spec, plan, case):
    """Row zero is the observed sample. The same draws enter every nested dimension."""
    info = grid.identify(case)
    indices = {}
    for split in DEVELOPMENT + EVALUATION:
        key = seed_for(spec["seed"], info["family"], info["n"], split)
        indices[split] = challenge_summary.samples(
            np.random.default_rng(key), spec["bootstrap"], plan["counts"][split]
        )
    return indices


def rejections(plan, streams, indices):
    """Each matrix has a column per configuration, with the same indices across columns."""
    result = {}
    for split, ix in indices.items():
        p = np.stack([streams[m, split] for m in plan["methods"]])
        check(p.shape[1:] == (plan["counts"][split],) and np.all((0 <= p) & (p <= 1)),
              "expected the complete grid with valid p-values")
        result[split] = (p <= plan["alpha"])[:, ix].sum(axis=-1).T
    return result


def choose(plan, counts):
    """All candidates completed all calls, so maximizing counts maximizes pooled power."""
    low, high = plan["band"]
    size = counts["dev_null"] / plan["counts"]["dev_null"]
    eligible = (low <= size) & (size <= high)
    score = sum(counts[s] for s in DEVELOPMENT[1:])
    # argmax returns the first tie, including the first method when all scores are -1.
    winners = np.argmax(np.where(eligible, score, -1), axis=1)
    return winners, eligible, ~eligible.any(axis=1)


def summarize_case(plan, case, counts):
    winners, eligible, fallback = choose(plan, counts)
    original, chosen = winners[0], winners[1:]
    b = len(chosen)
    methods = plan["methods"]
    info = dict(case=case, **grid.identify(case))
    frequency = []
    for j, method in enumerate(methods):
        selected = np.count_nonzero(chosen == j)
        frequency.append(dict(**info, method=method, fixed_choice=j == original, resamples=b,
                              eligible=np.count_nonzero(eligible[1:, j]), selected=selected,
                              frequency=selected / b, fallback=np.count_nonzero(fallback[1:] & (chosen == j))))

    low, high = plan["band"]
    outcomes = {s: counts[s] / plan["counts"][s] for s in EVALUATION}
    # Mirror the development mixture with evaluation draws only.
    outcomes["dev_mix"] = np.average(
        [outcomes[s.removeprefix("dev_")] for s in DEVELOPMENT[1:]], axis=0,
        weights=[plan["counts"][s] for s in DEVELOPMENT[1:]]
    )
    rows, flags = [], {}
    for split, values in outcomes.items():
        row = dict(**info, split=split, fixed_method=methods[original], fixed_rate=values[0, original],
                   resamples=b, repeat_rate=np.mean(chosen == original), fallback_rate=fallback[1:].mean())
        draws = dict(evaluation=values[1:, original], selection=values[0, chosen],
                     joint=values[np.arange(1, b + 1), chosen])
        for mode, rates in draws.items():
            row[mode + "_mean"] = rates.mean()
            row[mode + "_p025"], row[mode + "_p975"] = np.quantile(rates, [.025, .975])
            if split == "null":
                flags[mode] = (rates >= low) & (rates <= high)
            row[mode + "_band"] = flags[mode].mean() if split == "null" else None
        # Separate post hoc diagnostic. The registered estimates above retain every fallback.
        for label, subset in (("with_candidate", ~fallback[1:]), ("on_fallback", fallback[1:])):
            row["joint_" + label] = draws["joint"][subset].mean() if subset.any() else None
        rows.append(row)
    return rows, frequency, flags


def band_counts(flags):
    """Preserve dependence across cases when counting null estimates inside the band."""
    hist = {}
    for mode in MODES:
        totals = np.sum([case[mode] for case in flags], axis=0)
        hist[mode] = np.bincount(totals, minlength=len(flags) + 1)
    return [dict(in_band=k, **{mode: counts[k] for mode, counts in hist.items()})
            for k in range(len(flags) + 1)]


def load_grid(directory):
    """Check the released inputs, reconstruct data hashes and replay the original selection."""
    receipt = ARCHIVE / "receipt.json"
    saved = json.loads(receipt.read_bytes())
    check(saved["manifest"] == digest(MANIFEST) and saved["summary"] == digest(Path(grid.__file__))
          and saved["inference"] == digest(Path(kci_inference.__file__)), "changed grid or selection code")
    for name in ("rates.csv", "selection.csv"):
        check(saved["tables"][name] == digest(ARCHIVE / name), "changed archived table")
    hashes = {}
    inputs, costs, source = grid.load("grid", directory, hashes)
    del costs
    check(source == saved["grid"] and not source["failures"] and len(hashes) == saved["distinct_datasets"],
          "expected the complete v2.1.0 grid")
    decisions = {}
    rates = {}
    for i, streams in inputs.items():
        for row in kci_inference.select(PLAN, i, streams):
            m = row["method"]
            decisions[i, m] = row
            for s in EVALUATION:
                rates[i, m, s] = dict(chosen=row["chosen"], native_rejected=np.count_nonzero(
                    streams[m, s] <= PLAN["alpha"]))
    check_kci_tables.compare(ARCHIVE / "selection.csv", ("case", "method"), decisions)
    check_kci_tables.compare(ARCHIVE / "rates.csv", ("case", "method", "split"), rates)
    return inputs, decisions, dict(receipt=digest(receipt), grid=source["ordered_sha256"],
                                  metadata=source["metadata_sha256"], trials=source["trials"],
                                  distinct_datasets=len(hashes))


def run(directory, output):
    check(not output.exists(), "use a fresh result directory")
    spec = json.loads(CONTROLS.read_bytes())["reselection"]
    inputs, decisions, source = load_grid(directory)
    rates, frequencies, flags = [], [], []
    for case in PLAN["cases"]:
        counts = rejections(PLAN, inputs[case], resamples(spec, PLAN, case))
        rows, freq, band = summarize_case(PLAN, case, counts)
        check(all(r["fixed_choice"] == decisions[case, r["method"]]["chosen"] for r in freq),
              "selection mismatch")
        rates.extend(rows)
        frequencies.extend(freq)
        flags.append(band)
    output.mkdir(parents=True)
    grid.write(output / "reselection.csv", rates)
    grid.write(output / "selection-frequency.csv", frequencies)
    grid.write(output / "band-counts.csv", band_counts(flags))
    record = dict(manifest=digest(CONTROLS), **spec, inputs=source, numpy=np.__version__,
                  source=digest(Path(__file__)), resampling=digest(Path(challenge_summary.__file__)),
                  verification=digest(Path(check_kci_tables.__file__)),
                  tables={p.name: digest(p) for p in sorted(output.glob("*.csv"))})
    (output / "reselection.json").write_text(json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print("Replayed", source["trials"], "trials and", len(flags) * spec["bootstrap"], "selections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.grid, args.output)
