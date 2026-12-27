"""Paired resampling of the published CI test guide, including its eligibility rules."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import warnings

import numpy as np
from scipy.stats import norm

from extension import build_method_profiles as guide
from extension import rating_inputs as inputs
from extension.summarize_networks import digest, require, sample_indices


NATIVE = ("—", "○", "△", "×")
POWER = ("—", "Standard", "Weak", "Strong", "Variable")


def bootstrap_indices(rng, repetitions, count, *, paired_halves=False):
    """The first row reproduces the observed sample, followed by bootstrap copies."""
    idx = np.empty((repetitions + 1, count), dtype=int)
    idx[0] = np.arange(count)
    if paired_halves:
        require(count % 2 == 0, "Network draws need two equal halves")
        for parity in (0, 1):
            idx[1:, parity::2] = 2 * rng.integers(count // 2, size=(repetitions, count // 2)) + parity
    else:
        idx[1:] = rng.integers(count, size=(repetitions, count))
    return idx


def cutoff(ref, alpha):
    """Reject strictly below the order statistic matching the inclusive reference rank."""
    samples = ref.reshape(len(ref), -1)
    rank = int(alpha * (samples.shape[1] + 1))
    boundary = (np.partition(samples, rank - 1, axis=1)[:, rank - 1] if rank
                else np.zeros(len(samples)))
    return np.where(np.isfinite(samples).all(axis=1), boundary, np.nan)


def thresholds(null, reference, alpha):
    if reference is not None:
        return cutoff(reference, alpha)[:, None]
    # Fit each threshold to the opposite parity, preserving all queries on a draw.
    out = np.empty((len(null), null.shape[1], 1))
    for parity in (0, 1):
        out[:, parity::2, 0] = cutoff(null[:, 1 - parity::2], alpha)[:, None]
    return out


def ratio(num, den):
    return np.divide(num, den, out=np.full(num.shape, np.nan), where=den != 0)


def in_band(x):
    return (x >= guide.SIZE_BAND[0]) & (x <= guide.SIZE_BAND[1])


def native_size(values, alpha, inner):
    """Grade each null. Network lower limits resample whole draws within an outer sample."""
    success = np.isfinite(values)
    reject = values <= alpha
    axes = tuple(range(1, values.ndim))
    total = values[0].size
    valid, rejected = success.sum(axis=axes), reject.sum(axis=axes)
    rates = ratio(rejected, valid)
    eligible = valid >= guide.MIN_COMPLETION * total
    candidate = eligible & (rejected >= .10 * total)
    high = np.zeros(len(values), dtype=bool)
    if inner is None:
        # The lower Wilson limit exceeds alpha exactly when the score statistic exceeds z.
        high = candidate & (rejected - alpha * valid > norm.ppf(.975) * np.sqrt(alpha * (1 - alpha) * valid))
    elif candidate.any():
        accepted = success[candidate].sum(axis=2).astype(float)
        rejections = reject[candidate].sum(axis=2).astype(float)
        draws = ratio(rejections @ inner, accepted @ inner)
        high[candidate] = np.nanquantile(draws, .025, axis=1) > alpha
    return np.select([~eligible, high, in_band(rates)], [0, 3, 1], default=2)


def observed_rates(values, boundary, alpha):
    p = values[0]
    n = int(np.isfinite(p).sum())
    nominal = (p <= alpha).sum() / n if n else np.nan
    matched = (p < boundary[0]).sum() / n if n and np.isfinite(boundary[0]).all() else np.nan
    return n, nominal, matched


def compare_rates(expected, key, values, boundary, alpha):
    n, nominal, matched = observed_rates(values, boundary, alpha)
    for mode, rate in (("native", nominal), ("calibrated", matched)):
        if mode == "calibrated" and key[0] != inputs.NETWORK and not np.isfinite(boundary[0]).all():
            continue  # Incomplete references omit this row from the original standalone table.
        row = expected.pop((*key, mode))
        require((int(row["attempted"]), int(row["completed"])) == (values[0].size, n)
                and np.isclose(rate, float(row["rejection_rate"] or "nan"), atol=1e-12, rtol=0, equal_nan=True),
                f"Archived counts or rates differ for {key}, {mode}")
    return matched


def median(rows):
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered", category=RuntimeWarning)
        return np.nanmedian(np.stack(rows), axis=0)


def relative_power(eligible, owners):
    """Each eligible method class contributes one median in each resampled condition."""
    classes = defaultdict(list)
    for method, rates in eligible.items():
        classes[owners[method]].append(rates)
    scores = [median(rows) for rows in classes.values()]
    center = median(scores)
    center[np.isfinite(scores).sum(axis=0) < 3] = np.nan
    return {method: rates - center for method, rates in eligible.items()}


def power_codes(differences):
    center = median(differences)
    values = np.asarray(differences)
    margin = guide.POWER_MARGIN - 1e-12
    variable = (values >= margin).any(axis=0) & (values <= -margin).any(axis=0)
    return np.select([np.isfinite(values).sum(axis=0) < 2, variable, center >= margin, center <= -margin],
                     [0, 4, 3, 2], default=1)


def evidence():
    original = guide.read_csv("docs/ci-tests/evidence.csv")
    rows = [r for r in original if r["suite"] != inputs.NETWORK or r["calibration"] == "native"]
    rows += guide.read_csv("docs/ci-tests/network-ranks.csv")
    expected = {(r["suite"], r["case"], int(r["n"]), r["method"], r["query_outcome"],
                 r["strength"], r["calibration"]): r for r in rows}
    require(len(expected) == len(rows), "Duplicate source rows")
    return expected


def group_rows(rows, protocol, networks):
    """Count a fitted network or generator class once across sample sizes and studies."""
    specs = {suite: inputs.read(f"suites/{name}.json") for suite, name, _ in guide.STUDIES}
    grouped = defaultdict(dict)
    for row in rows:
        suite, case, method = row["suite"], row["case"], row["method"]
        if suite == inputs.NETWORK:
            i, desc = next((i, c) for i, c in enumerate(networks["cases"]) if c["id"] == case)
            n, panel, design = row["n"], desc["panel"].title(), case
            require(len(row["null"]) == networks["replicates"] and n in networks["n"], "Network schedule changed")
        else:
            spec = specs[suite]
            desc = next(c for c in spec["cases"] if c["id"] == case)
            family = desc["family"]
            n, panel, i = desc["n"], guide.panel(family), None
            design = protocol["design_groups"].get(family, family)
            require(all(len(row[k]) == spec["replicates"][k] for k in ("reference", "null")),
                    "Standalone reference or null schedule changed")
        group = grouped[suite, case, n, panel, design, i]
        require(method not in group, "Duplicate method in case")
        group[method] = row
    return grouped


def sample(pvalues, indices, network):
    array = np.asarray(pvalues, dtype=float)
    require(array.ndim == (2 if network else 1) and len(array) == indices.shape[1]
            and np.all(np.isnan(array) | ((0 <= array) & (array <= 1))), "Invalid p-value stream")
    return array[indices]


def case_results(meta, methods, protocol, networks, rng, expected, owners, oracles):
    suite, case, n, panel, design, case_id = meta
    network = suite == inputs.NETWORK
    alpha, repetitions = protocol["alpha"], protocol["bootstrap"]
    shared = {}
    inner = None
    if network:
        count = networks["replicates"]
        indices = sample_indices(networks, case_id, n, None, count)
        inner = np.stack([np.bincount(idx, minlength=count) for idx in indices], axis=1).astype(float)

    def draw(key, values):
        if network:
            key = "dataset"
        if key not in shared:
            shared[key] = bootstrap_indices(rng, repetitions, len(values), paired_halves=network)
        return sample(values, shared[key], network)

    nulls, alternatives, diagnostics = {}, defaultdict(dict), {}
    for method, row in sorted(methods.items()):
        null = draw("null", row["null"])
        reference = None if network else draw("reference", row["reference"])
        boundary = thresholds(null, reference, alpha)
        base = suite, case, n, method
        null_key = (*base, "null", "" if network else "0.0")
        old = expected[(*null_key, "native")]
        matched = compare_rates(expected, null_key, null, boundary, alpha)
        native = native_size(null, alpha, inner)
        require(NATIVE[native[0]] == observed_native(old), f"Native size flag mismatch for {base}")
        nulls[method] = native
        complete = np.isfinite(null).reshape(len(null), -1).all(axis=1)
        valid = complete & np.isfinite(boundary).reshape(len(null), -1).all(axis=1)
        eligible = valid & in_band((null < boundary).reshape(len(null), -1).mean(axis=1))
        for label, strength, raw in row["alternatives"]:
            key = (*base, label, strength)
            alt = draw((label, strength), raw)
            prior = expected.get((*key, "calibrated"), {})
            observed = compare_rates(expected, key, alt, boundary, alpha)
            ok = eligible & np.isfinite(alt).reshape(len(alt), -1).all(axis=1) & (method not in oracles)
            power = (alt < boundary).reshape(len(alt), -1).mean(axis=1)
            alternatives[label, strength][method] = np.where(ok, power, np.nan)
            diagnostics[method, label, strength] = dict(
                method=method, input_type=panel, design=design, suite=suite, case=case, n=n,
                outcome=label, strength=strength, native_eligible=float((native[1:] != 0).mean()),
                calibrated_null_rate=float(matched) if np.isfinite(matched) else None,
                calibrated_power=float(observed) if np.isfinite(observed) else None,
                qualified=float(ok[1:].mean()), observed_difference=prior.get("power_minus_family_median", ""))
    for (label, strength), eligible in alternatives.items():
        for method, diff in relative_power(eligible, owners).items():
            record = diagnostics[method, label, strength]
            require(np.isclose(diff[0], float(record["observed_difference"] or "nan"),
                               atol=1e-12, rtol=0, equal_nan=True), f"Relative power mismatch in {record}")
            record["compared"] = float(np.isfinite(diff[1:]).mean())
            yield record, nulls[method], diff


def observed_native(row):
    if not row["rejection_rate"] or int(row["completed"]) / int(row["attempted"]) < guide.MIN_COMPLETION:
        return "—"
    if float(row["missing_answer_low"]) >= .10 and float(row["interval_low"]) > .05:
        return "×"
    return "○" if in_band(float(row["rejection_rate"])) else "△"


def summary(method, kind, entries, reps):
    """Count independent design groups separately from settings or alternatives."""
    native = {(r["suite"], r["case"], r["n"], r["design"]): codes for r, codes, _ in entries}
    power = [(r["design"], diff) for r, _, diff in entries]
    native_rows = [k for k, codes in native.items() if codes[0]]
    power_rows = [(d, diff[0]) for d, diff in power if np.isfinite(diff[0])]
    if entries:
        size = np.max(list(native.values()), axis=0)
        grades = power_codes([v for _, v in power])
    else:
        size = grades = np.zeros(reps + 1, dtype=int)
    observed_size, observed_power = NATIVE[size[0]], POWER[grades[0]]
    require(observed_power == guide.power_grade([v for _, v in power_rows]), "Power grade mismatch")
    row = dict(method=method, input_type=kind,
               observed_power_grade=observed_power, power_comparisons=len(power_rows),
               power_designs=len({d for d, _ in power_rows}), observed_native_grade=observed_size,
               native_conditions=len(native_rows), native_designs=len({k[-1] for k in native_rows}))
    for metric, codes, labels in [
        ("power", grades, ["unrated", "standard", "weak", "strong", "variable"]),
        ("native", size, ["unrated", "near", "intermediate", "high"]),
    ]:
        row[metric + "_same_grade"] = float((codes[1:] == codes[0]).mean()) if codes[0] else None
        for code, name in enumerate(labels):
            row[metric + "_" + name] = float((codes[1:] == code).mean())
    deletions = []
    for design in sorted({k[-1] for k in native}):
        size_code = max((codes[0] for k, codes in native.items() if k[-1] != design), default=0)
        kept = [v for d, v in power_rows if d != design]
        deletions.append(dict(method=method, input_type=kind, omitted_design=design,
                              native_grade=NATIVE[size_code], power_grade=guide.power_grade(kept),
                              power_comparisons=len(kept)))
    return row, deletions


def write_table(path, rows):
    with path.open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(args):
    require(not args.destination.exists(), "Use a fresh output directory")
    protocol = json.loads(args.manifest.read_text(encoding="utf8"))
    for name, pin in protocol["input_sha256"].items():
        require(digest(guide.ROOT / name) == pin, f"Changed input {name}")
    networks = inputs.read("suites/networks.json")
    require(protocol["alpha"] == networks["alpha"] == .05
            and tuple(protocol["attained_size"]) == guide.SIZE_BAND
            and protocol["power_margin"] == guide.POWER_MARGIN
            and protocol["native_completion"] == guide.MIN_COMPLETION, "Different rating rules")
    streams = inputs.streams(args, networks)
    grouped = group_rows(streams, protocol, networks)
    families = inputs.read("docs/ci-tests/profiles.json")["families"]
    owners = {method: f["slug"] for f in families for method in f["ids"]}
    catalog = guide.read_csv(inputs.CATALOG)
    oracles = {r["id"] for r in catalog if r["oracle"] == "True"}
    expected = evidence()
    checks = len(expected)
    rng = np.random.default_rng(protocol["seed"])
    entries = defaultdict(list)
    diagnostics = []
    for meta, methods in sorted(grouped.items()):
        for row, native, power in case_results(meta, methods, protocol, networks, rng, expected, owners, oracles):
            entries[row["method"]].append((row, native, power))
            diagnostics.append(row)
    require(not expected, f"Unmatched evidence rows {list(expected)[:2]}")
    ratings, deletions = [], []
    for config in catalog:
        method = config["id"]
        data = entries[method]
        for panel in ("All", *guide.PANELS):
            selection = [item for item in data if panel == "All" or item[0]["input_type"] == panel]
            if panel == "All" or selection:
                row, dropped = summary(method, panel, selection, protocol["bootstrap"])
                ratings.append(row)
                deletions.extend(dropped)
    if args.export:
        inputs.export(streams, args.manifest, args.export)
    destination = args.destination
    destination.mkdir(parents=True)
    tables = {"stability.csv": ratings, "conditions.csv": diagnostics, "omit-design.csv": deletions}
    for name, rows in tables.items():
        write_table(destination / name, rows)
    receipt = dict(manifest_sha256=digest(args.manifest), evidence_rows=checks, bootstrap=protocol["bootstrap"],
                   configurations=len(catalog), conditions=len(grouped), streams=len(streams),
                   compact_archive_sha256=digest(args.export or args.replay) if args.export or args.replay else None,
                   sources={p.name: digest(p) for p in (Path(__file__), Path(inputs.__file__))},
                   tables={name: digest(destination / name) for name in tables})
    (destination / "summary.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")
    print(json.dumps(receipt))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path)
    for name in (*inputs.ARCHIVES, "networks", "export", "replay"):
        parser.add_argument("--" + name, type=Path)
    run(parser.parse_args())
