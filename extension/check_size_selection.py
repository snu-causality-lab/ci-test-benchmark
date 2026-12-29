"""Independently replay guide ranks and check size-selection tables using the standard library.

Use the pinned challenge aggregates for panel and exclusion checks only.
"""

from bisect import bisect_right
from collections import defaultdict
import csv
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
from statistics import mean, median
import sys


ROOT = Path(__file__).resolve().parents[1]
NETWORK = "External networks"
RULES = ("screened", "complete", "no_cutoff_ties", "relax_standalone")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf8"))


def rows(name):
    with (ROOT / name).open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def verify(path, fields, expected):
    remaining = dict(expected)
    for row in rows(path):
        key = tuple(row[k] for k in fields.split())
        require(key in remaining, f"{path.name} extra or repeated row {key}")
        for field, value in remaining.pop(key).items():
            got = row[field]
            if isinstance(value, (Fraction, float)):
                valid = isclose(float(got), float(value), abs_tol=1e-13, rel_tol=0)
            else:
                valid = got == ("" if value is None else str(value))
            require(valid, f"{path.name} {key} {field}: expected {value}, got {got}")
    require(not remaining, f"{path.name} missing {len(remaining)} rows")


def rank_rate(folds):
    hits = total = 0
    tied = False
    for training, test in folds:
        if None in training or None in test:
            return None, False
        ordered = sorted(training)
        m = len(ordered) + 1
        hits += sum(20 * (1 + bisect_right(ordered, p)) <= m for p in test)
        total += len(test)
        cutoff = ordered[m // 20 - 1]
        tied |= training.count(cutoff) > 1 or cutoff in test
    return Fraction(hits, total), tied


def replay(streams):
    evidence = [r for r in rows("docs/ci-tests/evidence.csv")
                if r["query_outcome"] == "null" and r["calibration"] == "native"]
    metadata = {(r["suite"], r["case"], r["method"], r["n"] if r["suite"] == NETWORK else ""):
                (r["n"], r["input_type"]) for r in evidence}
    require(len(metadata) == len(streams) == 387, "unexpected guide schedule")
    nulls, cells = {}, defaultdict(dict)
    for row in streams:
        suite, case, method = row["suite"], row["case"], row["method"]
        n, panel = metadata.pop((suite, case, method, str(row.get("n", ""))))
        null = row["null"]
        if suite == NETWORK:
            # The opposite half supplies the reference for all queries on each draw.
            def halves(draws):
                return [[p for draw in draws[b::2] for p in draw] for b in (0, 1)]

            reference = list(reversed(halves(null)))
        else:
            reference = [row["reference"]]

        def rate(values):
            test = halves(values) if suite == NETWORK else [values]
            return rank_rate(zip(reference, test, strict=True))

        size, tied = rate(null)
        if suite != NETWORK:
            pooled = null + reference[0]
            duplicate = len(set(pooled)) != len(pooled) if size is not None else None
            nulls[suite, case, n, method] = (len(reference[0]), len(null), size, duplicate)
        for outcome, strength, values in row["alternatives"]:
            power, alt_tie = rate(values)
            cells[suite, case, n, outcome, strength][method] = (panel, size, power, tied or alt_tie)
    return nulls, cells


def in_band(size):
    return 1 <= 40 * size <= 3


def eligible(cell, network):
    _, size, power, tie = cell
    if size is None or power is None:
        return set()
    keep = {"complete"}
    if not tie:
        keep.add("no_cutoff_ties")
    if in_band(size):
        keep.add("screened")
    if not network or in_band(size):
        keep.add("relax_standalone")
    return keep


def grade(values):
    if len(values) < 2:
        return "—"
    if 10 * min(values) <= -1 and 10 * max(values) >= 1:
        return "Variable"
    center = 10 * median(values)
    return "Weak" if center <= -1 else "Strong" if center >= 1 else "Standard"


def grades(cells):
    families = read("docs/ci-tests/profiles.json")["families"]
    owner = {m: group["slug"] for group in families for m in group["ids"]}
    oracle = {r["id"] for r in rows("results/typed-mixed/catalog/implementations.csv") if r["oracle"] == "True"}
    scores = defaultdict(list)
    for key, methods in cells.items():
        require(key[0] != "Challenge", "challenge leaked into grades")
        for rule in RULES:
            selected = [m for m in methods if m not in oracle and rule in eligible(methods[m], key[0] == NETWORK)]
            groups = defaultdict(list)
            for m in selected:
                groups[owner[m]].append(methods[m][2])
            if len(groups) >= 3:
                center = median(map(median, groups.values()))
                for m in selected:
                    for scope in ("All", methods[m][0]):
                        scores[m, scope, rule].append(methods[m][2] - center)
    expected = {}
    for original in rows("results/rating-stability/stability.csv"):
        key = original["method"], original["input_type"]
        record = expected[key] = {}
        for rule in RULES:
            values = scores.pop((*key, rule), [])
            record[rule] = grade(values)
            record[rule + "_comparisons"] = len(values)
        require(record["screened"] == original["observed_power_grade"]
                and record["screened_comparisons"] == int(original["power_comparisons"]), f"baseline changed {key}")
    require(not scores and len(expected) == 90, "unexpected grade scopes")
    return expected


def challenge(path, nulls, cells):
    data = rows(path)
    base = {(r["case"], r["method"]): r for r in data if r["split"] == "null"}
    require(len(base) == 80 and len(data) == 320, "challenge schedule changed")
    for row in data:
        case, n, method = row["case"], row["n"], row["method"]
        null = base[case, method]
        size = Fraction(null["rank_rate"]).limit_denominator(240)
        if row["split"] == "null":
            nulls["Challenge", case, n, method] = (240, 240, size, bool(int(null["pooled_null_tie"])))
        else:
            tied = int(null["reference_at_cutoff"]) > 1 or any(int(r["at_cutoff"]) for r in (null, row))
            power = Fraction(row["rank_rate"]).limit_denominator(240)
            cells["Challenge", case, n, row["split"], ""][method] = (row["panel"], size, power, tied)


def exclusions(nulls):
    budgets = defaultdict(list)
    budgets[1000, 1000] = []
    for m, n, size, tie in nulls.values():
        budgets[m, n].append((size, tie))
    for (m, n), data in budgets.items():
        k = (m + 1) // 20
        allowed = [x for x in range(n + 1) if in_band(Fraction(x, n))]
        # Beta-binomial probabilities up to a common factor, by successive ratios.
        weights = [Fraction(1)]
        for x in range(n):
            weights.append(weights[-1] * (n - x) * (x + k) / ((x + 1) * (m - k + n - x)))
        excluded = 1 - sum(weights[x] for x in allowed) / sum(weights)
        valid = [x for x, _ in data if x is not None]
        distinct = [x for x, tie in data if tie is False]
        yield (str(m), str(n)), dict(rank=k, minimum=min(allowed), maximum=max(allowed), ideal_excluded=excluded,
                                     streams=len(data), complete=len(valid), excluded=sum(not in_band(x) for x in valid),
                                     distinct=len(distinct), distinct_excluded=sum(not in_band(x) for x in distinct))


def panels(cells):
    roster = {r["panel"]: r["candidates"].split("|") for r in rows("results/common-panel-power/coverage.csv")}
    schedule = {(r["suite"], r["case"], r["n"], r["alternative"], r["strength"]): (r["panel"], r["population"])
                for r in rows("results/common-panel-power/conditions.csv") if r["status"] != "unscheduled"}
    for kind, methods in read("suites/challenge-v2.json")["panels"].items():
        roster["challenge-" + kind] = methods
    for key, candidates in cells.items():
        if key[0] == "Challenge":
            schedule[key] = "challenge-" + next(iter(candidates.values()))[0], key[1]

    flags, grouped = {}, defaultdict(list)
    for key, (panel, population) in schedule.items():
        methods = roster[panel]
        accepted = {m: eligible(cells[key][m], key[0] == NETWORK) for m in methods}
        record = flags[(panel, *key)] = dict(population=population)
        for rule, reason in zip(RULES[:3], ("outside", "incomplete", "tied"), strict=True):
            rejected = [m for m in methods if rule not in accepted[m]]
            record[rule] = not rejected
            record[reason] = "|".join(m for m in rejected if rule == "complete" or accepted[m])
            for m in methods:
                effect = key[3] if key[0] == "Challenge" else "all"
                grouped[panel, effect, rule, m].append(None if rejected else (population, *cells[key][m][1:3]))

    power = {}
    for key, data in grouped.items():
        kept = [item for item in data if item]
        sizes = [item[1] for item in kept]
        populations = {item[0] for item in kept}

        def pooled(column):
            if kept:
                return mean(mean(r[column] for r in kept if r[0] == pop) for pop in populations)

        power[key] = dict(scheduled=len(data), retained=len(kept), retained_populations=len(populations),
                          mean_size=pooled(1), mean_power=pooled(2), min_size=min(sizes, default=None),
                          max_size=max(sizes, default=None))
    return flags, power


def run(archive, directory):
    plan = read("suites/size-selection.json")
    stability = read("results/rating-stability/summary.json")
    source = directory / "challenge-cells.csv"
    require(digest(archive) == stability["compact_archive_sha256"], "guide archive mismatch")
    require(digest(source) == plan["challenge_cells_sha256"], "challenge table mismatch")
    with gzip.open(archive, "rt", encoding="utf8") as stream:
        nulls, cells = replay(json.load(stream)["streams"])
    labels = grades(cells)
    challenge(source, nulls, cells)
    flags, power = panels(cells)
    budgets = dict(exclusions(nulls))
    require((len(nulls), len(flags), len(budgets)) == (257, 115, 4), "unexpected schedule")
    streams = {key: dict(reference=m, evaluation=n, complete=size is not None, size=size, pooled_null_tie=tie)
               for key, (m, n, size, tie) in nulls.items()}
    tables = {"grades.csv": ("method input_type", labels), "exclusion.csv": ("reference evaluation", budgets),
              "nulls.csv": ("suite case n method", streams),
              "conditions.csv": ("panel suite case n alternative strength", flags),
              "panel-power.csv": ("panel effect rule method", power)}
    for name, (fields, expected) in tables.items():
        verify(directory / name, fields, expected)
    return dict(checker_sha256=digest(Path(__file__)), archive_sha256=digest(archive),
                challenge_cells_sha256=digest(source), grade_policies=len(RULES), challenge_grades=0,
                rows={name: len(data) for name, (_, data) in tables.items()},
                tables={name: digest(directory / name) for name in tables})


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -m extension.check_size_selection ARCHIVE DIRECTORY")
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
