"""Independently check the v2 challenge data, schedule and rates."""

from bisect import bisect_right
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from hashlib import blake2b, sha256
import json
from math import isclose, isfinite
from pathlib import Path
import sys

import numpy as np
from scipy.special import ndtr, ndtri, stdtrit


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "suites/challenge-v2.json"
SOURCE = "extension/challenge-data/penguins.csv"
RUNNER = "extension/challenge.py"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def empirical_covariates(source):
    species = {"Adelie": 0., "Chinstrap": 1., "Gentoo": 2.}
    sex = {"female": 0., "male": 1.}
    combined = []
    with source.open(newline="") as stream:
        for row in csv.DictReader(stream):
            a, b = row["bill_length_mm"], row["body_mass_g"]
            group, label = row["species"], row["sex"]
            if any(not field or field == "NA" for field in (a, b, group, label)):
                continue
            combined.append((float(a), float(b), species[group], sex[label]))
    pool = np.asarray(combined, dtype="float64")
    require(pool.shape == (333, 4), "unexpected complete-case penguin pool")
    measurements = pool[:, :2]
    centered = measurements - np.add.reduce(measurements, axis=0) / len(measurements)
    scale = np.sqrt(np.add.reduce(centered**2, axis=0) / len(measurements))
    pool[:, :2] = centered / scale
    return pool


def input_type(family):
    if family == "binary":
        return "categorical"
    if family in ("penguins_cc", "penguins_cn", "penguins_nn"):
        return "mixed"
    require(family in ("linear", "curved", "small_noise", "student"), f"unknown model {family}")
    return "continuous"


def rng_for(purpose, seed, family, n, split, rep):
    payload = json.dumps([purpose, seed, family, n, split, rep], separators=(",", ":")).encode("ascii")
    entropy = int.from_bytes(blake2b(payload, digest_size=16).digest(), byteorder="big")
    return np.random.Generator(np.random.PCG64(entropy))


def reconstruct(case, split, rep, seed, pool):
    """Recompute the frozen equations without importing the benchmark runner."""
    family, n, dz = case
    method_panel = input_type(family)
    cov_rng = rng_for("covariates", seed, family, n, split, rep)
    innovations = rng_for("innovations", seed, family, n, split, rep)
    first = innovations.standard_normal(n)
    second = innovations.standard_normal(n)
    if method_panel == "mixed":
        require(dz == 4, "mixed design requires the four empirical covariates")
        z = pool[cov_rng.integers(0, len(pool), size=n), :]
        a, b, c, sex = z.T
        in_region = c == 1
        group_shift = .6 * (c == 2) - .3 * sex
        endpoint_nominal = (family == "penguins_nn", family in {"penguins_cn", "penguins_nn"})
        nominal_z = (False, False, True, True)
    elif method_panel == "categorical":
        z = cov_rng.integers(0, 2, size=n * dz).reshape(dz, n).T.astype("float64")
        a, b = 2 * z[:, 0] - 1, 2 * z[:, 1] - 1
        in_region = (z[:, 0] == 1) & (z[:, 1] == 1)
        group_shift = 0.
        endpoint_nominal = True, True
        nominal_z = (True,) * dz
    else:
        seq = [cov_rng.standard_normal(n) for _ in range(dz)]
        z = np.column_stack(seq)
        a, b = seq[:2]
        in_region = a > ndtri(.9)
        group_shift = 0.
        endpoint_nominal = False, False
        nominal_z = (False,) * dz

    coefficients = {
        "reference": 0., "null": 0., "local_1.5": 1.5 / np.sqrt(n), "local_3": 3. / np.sqrt(n),
        "localized": .75 * in_region,
    }
    rho = coefficients[split]
    second = first * rho + second * np.sqrt(1 - rho**2)
    if family == "student":
        first, second = [stdtrit(3, ndtr(r)) for r in (first, second)]
    if family in ("linear", "binary"):
        means = .6 * a - .3 * b, .3 * a + .5 * b
    else:
        product = .4 * a * b
        means = np.sin(2 * a) + product + group_shift, np.cos(b) + product + group_shift
    sigma = .05 if family == "small_noise" else 1.
    endpoints = [mu + err * sigma for mu, err in zip(means, (first, second), strict=True)]
    for index, nominal in enumerate(endpoint_nominal):
        if nominal:
            endpoints[index] = (endpoints[index] > 0).astype("float64")
    types = tuple("nominal" if value else "continuous" for value in (*endpoint_nominal, *nominal_z))
    return (*endpoints, z), types


def matrix_digest(arrays):
    parts = [repr((value.shape, value.dtype.str)).encode() + value.tobytes(order="C")
             for value in arrays]
    return sha256(b"".join(parts)).hexdigest()


def verify_types(arrays, types, family, n, dz):
    require([value.shape for value in arrays] == [(n,), (n,), (n, dz)], "incorrect matrix dimensions")
    require(all(np.isfinite(value).all() for value in arrays), "nonfinite observations")
    for i, (column, kind) in enumerate(zip((*arrays[:2], *arrays[2].T), types, strict=True)):
        if kind == "nominal":
            legal = [0, 1, 2] if family.startswith("penguins_") and i == 4 else [0, 1]
            require(np.isin(column, legal).all(), "categorical value outside declared support")


def assert_nested(earlier, larger, key):
    x, y, z = earlier
    other_x, other_y, other_z = larger
    require(z.shape[1] < other_z.shape[1]
            and np.array_equal(x, other_x) and np.array_equal(y, other_y)
            and np.array_equal(z, other_z[:, :z.shape[1]]),
            f"endpoints or active covariate prefix changed with dz at {key}")


def schedule(plan):
    block = plan["block"]
    require(plan["reference"] == plan["evaluation"] > 0 and plan["evaluation"] % block == 0,
            "reference and evaluation draws must cover the same index blocks")
    return [(i, start) for i in range(len(plan["cases"]))
            for start in range(0, plan["evaluation"], block)]


def source_fingerprint(root):
    parts = [root / rel for rel in (MANIFEST, SOURCE, RUNNER)]
    parts.extend(sorted((root / "ci_benchmark").glob("*.py")))
    return sha256("".join(digest(path) for path in parts).encode()).hexdigest()


def check_shards(raw, root, plan):
    blocks = schedule(plan)
    stems = {f"{i:04d}" for i in range(len(blocks))}
    for suffix in ("csv", "json"):
        require({path.stem for path in raw.glob(f"*.{suffix}")} == stems, f"wrong {suffix} shard roster")
    require(not any(raw.glob("*.partial")), "incomplete raw shards")
    splits = ("reference", "null", *plan["effects"])
    pool_file = root / SOURCE
    require(digest(pool_file) == plan["source"]["sha256"], "semisynthetic source digest changed")
    pool = empirical_covariates(pool_file)
    source_id = source_fingerprint(root)
    checksum = sha256()
    calls = defaultdict(list)
    matrix_keys = {}
    shard_hashes = {}
    failure_types = Counter()
    versions = set()
    nested = {}
    nested_comparisons = 0

    last_dim = defaultdict(set)
    for name, n, d in plan["cases"]:
        last_dim[name, n].add(d)
    for index, (case_index, start) in enumerate(blocks):
        base = raw / f"{index:04d}"
        path = base.with_suffix(".csv")
        sidecar = json.loads(base.with_suffix(".json").read_text())
        file_hash = digest(path)
        require(sidecar["sha256"] == file_hash and sidecar["source"] == source_id, f"wrong provenance in {path.name}")
        shard_hashes[path.name] = file_hash
        checksum.update(bytes.fromhex(file_hash))
        versions.add((sidecar["python"], sidecar["numpy"]))
        case = plan["cases"][case_index]
        name, n, dz = case
        panel = input_type(name)
        reps = list(range(start, start + plan["block"]))
        draws = {}
        for split in splits:
            for rep in reps:
                data, types = reconstruct(case, split, rep, plan["seed"], pool)
                verify_types(data, types, name, n, dz)
                wanted = matrix_digest(data)
                key = case_index, split, rep
                require(wanted not in matrix_keys, f"same full matrix in {matrix_keys.get(wanted)} and {key}")
                matrix_keys[wanted] = key
                draws[split, rep] = wanted
                if len(last_dim[name, n]) > 1:
                    paired = name, n, split, rep
                    if dz == min(last_dim[name, n]):
                        nested[paired] = data
                    else:
                        assert_nested(nested[paired], data, paired)
                        nested_comparisons += 1
                        if dz == max(last_dim[name, n]):
                            nested.pop(paired)

        expected = {(method, split, rep) for method in plan["panels"][panel]
                    for split in splits for rep in reps}
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                method, split, rep = row["method"], row["split"], int(row["rep"])
                trial = method, split, rep
                require(trial in expected, f"duplicate or misplaced trial {trial}: {path.name}")
                expected.remove(trial)
                require((int(row["case"]), row["family"], int(row["n"]), int(row["dz"]), row["panel"])
                        == (case_index, name, n, dz, panel), f"wrong case in {path.name}: {trial}")
                require(row["data_sha256"] == draws[split, rep], f"data replay differed: {case_index} {split} {rep}")
                require(all(isfinite(float(row[k])) and float(row[k]) >= 0
                            for k in ("wall_s", "cpu_s", "peak_mib"))
                        and int(row["warnings"]) >= 0, "invalid resource data")
                if row["status"] == "ok":
                    p = float(row["p"])
                    require(0 <= p <= 1, f"invalid p-value for {trial}")
                else:
                    require(row["status"] and row["p"] == "", "failed trial contains a p-value")
                    p = None
                    failure_types[row["status"]] += 1
                calls[case_index, method, split].append(p)
        require(not expected, f"missing trials in {path.name}: {len(expected)}")
    require(not nested and len(versions) == 1, "incomplete nested pairing or mixed runner versions")
    python, numpy = next(iter(versions))
    return calls, dict(shards=len(blocks), datasets=len(matrix_keys), raw_rows=sum(map(len, calls.values())),
                       nested_comparisons=nested_comparisons, failures=dict(failure_types),
                       raw_ordered_sha256=checksum.hexdigest(), runner_source_sha256=source_id,
                       manifest_sha256=digest(root / MANIFEST), penguin_rows=len(pool),
                       source_python=python, source_numpy=numpy), shard_hashes


def estimate(reference, evaluation, alpha):
    valid = [p for p in evaluation if p is not None]
    completed_reference = [p for p in reference if p is not None]
    native = sum(p <= alpha for p in valid)
    matched = None
    if len(completed_reference) == len(reference) > 0:
        ordered = sorted(completed_reference)
        maximum = Fraction(str(alpha)) * (len(ordered) + 1)
        matched = sum(1 + bisect_right(ordered, p) <= maximum for p in valid)
    total, ne = len(evaluation), len(valid)
    result = dict(scheduled=total, completed=ne, valid_reference=len(completed_reference))
    for mode, count in (("native", native), ("rank", matched)):
        result.update({mode + "_rate": count / ne if count is not None and ne else None,
                       mode + "_worst_low": count / total if count is not None else None,
                       mode + "_worst_high": (count + (total - ne)) / total if count is not None else None})
    return result


def matches(value, text):
    if value is None:
        return text == ""
    return bool(text) and isclose(value, float(text), abs_tol=1e-14, rel_tol=0)


def verify_rates(results, plan, calls):
    rates = results / "rates.csv"
    expected = {k for k in calls if k[-1] != "reference"}
    number_of_rates = len(expected)
    native, calibrated, unavailable = 0, 0, 0
    with rates.open(newline="") as stream:
        for row in csv.DictReader(stream):
            case, method, split = int(row["case"]), row["method"], row["split"]
            key = case, method, split
            require(key in expected, f"extra or repeated rate row {key}")
            expected.remove(key)
            family, n, dz = plan["cases"][case]
            require((row["family"], int(row["n"]), int(row["dz"]), row["panel"]) ==
                    (family, n, dz, input_type(family)), f"invalid rate metadata {key}")
            reference = calls[case, method, "reference"]
            estimates = estimate(reference, calls[key], plan["alpha"])
            for field, value in estimates.items():
                require(matches(value, row[field]),
                        f"{key} {field}: expected {value}, received {row[field]}")
            native += estimates["native_rate"] is not None
            calibrated += estimates["rank_rate"] is not None
            unavailable += estimates["rank_rate"] is None
    require(not expected, f"missing rate rows: {len(expected)}")
    return dict(rate_rows=number_of_rates, native_rates=native, rank_rates=calibrated, rank_unavailable=unavailable,
                rate_table_sha256=digest(rates))


def run(raw, results, report, *, root=ROOT):
    require(not report.exists(), "use a fresh report path")
    plan = json.loads((root / MANIFEST).read_text())
    calls, archive, shard_hashes = check_shards(raw, root, plan)
    receipt = json.loads((results / "summary.json").read_text())
    require((receipt["manifest"], receipt["runner"], receipt["datasets"], receipt["attempts"],
             receipt["cases"], receipt["failures"], receipt["shards"]) ==
            (archive["manifest_sha256"], archive["runner_source_sha256"], archive["datasets"],
             archive["raw_rows"], len(plan["cases"]), sum(archive["failures"].values()), shard_hashes),
            "result receipt disagrees with the archived trials")
    require(set(receipt["tables"]) == {"rates.csv", "paired.csv", "coverage.csv"}, "wrong result table roster")
    require(all(digest(results / name) == known for name, known in receipt["tables"].items()),
            "result table changed after summary")
    verification = dict(**archive, **verify_rates(results, plan, calls),
                        summary_receipt_sha256=digest(results / "summary.json"),
                        checker_sha256=digest(Path(__file__)))
    with report.open("x") as stream:
        stream.write(json.dumps(verification, indent=2, sort_keys=True) + "\n")
    return verification


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: python -m extension.check_challenge RAW_DIR RESULT_DIR NEW_REPORT.json")
    run(*map(Path, sys.argv[1:]))
