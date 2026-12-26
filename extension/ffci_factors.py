"""Matched changes to the mixed FFCI regression on the GFCM CC design."""

import argparse
import csv
from importlib.metadata import version
import json
import os
from pathlib import Path

import numpy as np
from scipy.linalg import solve
from scipy.special import gammaincc

from ci_benchmark.ffci_adapter import TETRAD_SHA256, _backend, _dataset
from ci_benchmark.runner import data_digest
from .ffci_gamma_tail import digest, read_csv
from .mixed_replay import code_digest
from .replay_data import SOURCE_SHA256, draw
from .replay_statistics import _STATISTIC_LINE


def centered(matrix):
    return matrix - matrix.mean(axis=0)


def design(z, group, kind):
    if kind == "additive":
        return z
    if kind != "interaction" or not np.array_equal(np.unique(group), [0, 1, 2]):
        raise ValueError("expected three nominal levels")
    # Two orthogonal Helmert contrasts with unit RMS under equal stratum weights.
    contrasts = np.array([[1, 1], [-1, 1], [0, -2]]) * np.sqrt([1.5, .5])
    slopes = [centered(z[:, :-3] * c[:, None]) for c in contrasts[group.astype(int)].T]
    return np.column_stack([z, *slopes])


def residuals(z, features, penalty):
    gram = z.T @ z
    gram.flat[::len(gram) + 1] += penalty
    return features - z @ solve(gram, z.T @ features, assume_a="pos")


def spectrum(rx, ry, cutoff):
    """Reproduce covCentered and kronResCov, including their different centering."""
    x, y = centered(rx), centered(ry)
    n = len(x)
    stat = n * np.sum((x.T @ y / (n - 1)) ** 2)
    products = (x[:, :, None] * y[:, None, :]).reshape(n, -1)
    eig = np.linalg.eigvalsh(products.T @ products / (n - 1))
    if not np.all(np.isfinite(eig)) or eig[0] < -1e-10 * eig[-1] or eig[-1] <= cutoff:
        raise ValueError("invalid product spectrum")
    weights = eig[eig > cutoff]
    mean, variance = weights.sum(), 2 * (weights @ weights)
    return stat, weights, gammaincc(mean * mean / variance, stat * mean / variance)


def gaussian_residual(x, mean, fx, frequency, phase, *, noise_sd=1.0):
    """Integrate the realized cosine map against a fresh Gaussian observation."""
    raw = np.cos(x[:, None] * frequency + phase)
    sd = raw.std(0, ddof=1)
    error = np.max(np.abs(centered(raw) / sd - fx))
    if not error < 1e-8:
        raise ValueError("X feature map differs from Tetrad")
    expected = np.cos(mean[:, None] * frequency + phase) * np.exp(-(noise_sd * frequency)**2 / 2)
    return (raw - expected) / sd, error


def cache(test, name):
    field = test.getClass().getDeclaredField(name)
    field.setAccessible(True)
    return {str(key): value for key, value in field.get(test).items()}


def frozen_x(test, query, key, fx, mean, *, noise_sd=1.0):
    jpype, _, java = _backend()
    seed = int(key.split("|seed=")[1].split("|")[0])
    bw2, = [v for k, v in cache(test, "bw2Cache").items() if k.startswith("X|")]
    source = jpype.JClass("org.apache.commons.rng.simple.RandomSource").XO_RO_SHI_RO_128_PP
    rng = source.create(java.lang.Long(seed), jpype.JArray(java.lang.Object)(0))
    sampler = jpype.JClass("org.apache.commons.rng.sampling.distribution.ZigguratSampler$NormalizedGaussian").of(rng)
    method, = [m for m in test.getClass().getDeclaredMethods() if m.getName() == "sampleOrthogonalW"]
    method.setAccessible(True)
    width = fx.shape[1]
    w = method.invoke(None, jpype.JInt(width), jpype.JInt(1), jpype.JDouble(np.sqrt(2 / bw2)), sampler)
    freq = np.asarray(w).ravel() / query.x.std(ddof=1)
    phase = 2 * np.pi * np.array([rng.nextDouble() for _ in range(width)]) - query.x.mean() * freq
    return gaussian_residual(query.x, mean, fx, freq, phase, noise_sd=noise_sd)


def capture_native_features(query, check_lambda=None, *, levels=3):
    _, tetrad, java = _backend()
    _, data, variables, given = _dataset(query.x, query.y, query.z, column_types=query.types)
    test = tetrad.search.test.FfCi(data)
    if check_lambda is not None:
        test.setLambda(check_lambda)
    test.setVerbose(True)
    logger = tetrad.util.TetradLogger.getInstance()
    buffer = java.io.ByteArrayOutputStream()
    previous = logger.isLogging()
    logger.addOutputStream(buffer)
    logger.setLogging(True)
    try:
        result = test.checkIndependence(variables.get(0), variables.get(1), given)
        logger.flush()
    finally:
        logger.removeOutputStream(buffer)
        logger.setLogging(previous)
    score, = _STATISTIC_LINE.findall(str(buffer.toString()))
    matrices = {}
    keys = {}
    for key, block in cache(test, "featCache").items():
        tag = key.split("|")[0]
        keys[tag] = key
        matrices[tag] = np.array(block.getDDRM().getData()).reshape(len(query.x), block.getNumCols())
    x, y, z = (matrices[tag] for tag in "XYZ")
    if (x.shape[1], y.shape[1], z.shape[1]) != (10, 10 + levels, 100 + levels):
        raise ValueError("unexpected FFCI feature dimensions")
    np.testing.assert_allclose(y[:, -levels:], z[:, -levels:], atol=1e-10)
    return float(score), float(result.getPValue()), x, y, z, test, keys["X"]


def native_features(query, check_lambda=None):
    score, pvalue, x, y, z, test, key = capture_native_features(query, check_lambda)
    mean = .8 * query.z[:, 0] + query.z[:, 1] - 1
    return score, pvalue, x, y, z, frozen_x(test, query, key, x, mean)


def fits(config, fx, fy, z, group, control):
    targets = np.column_stack((fx, fy))
    # Keep the original absolute ridge penalty when columns are added.
    base = max(1., np.sum(z**2) / z.shape[1])
    for kind in config["conditional_designs"]:
        matrix = design(z, group, kind)
        for multiplier in config["ridge_multipliers"]:
            penalty = base * multiplier
            resid = residuals(matrix, targets, penalty)
            x, y = resid[:, :fx.shape[1]], resid[:, fx.shape[1]:]
            yield kind, multiplier, penalty, x, y
            if kind == "additive" and multiplier == 1:
                yield config["x_control"], multiplier, penalty, control, y


def settings(manifest):
    config = json.loads(manifest.read_text())
    suite_path = manifest.with_name(config["replay_manifest"])
    suite = json.loads(suite_path.read_text())
    case, = [c for c in suite["cases"] if c["id"] == config["case"]]
    receipt = json.loads((manifest.parent / config["tail_receipt"]).read_text())
    original = json.loads((manifest.parent / config["tail_receipt"]).with_name("verification.json").read_text())
    replay = original["original_replay"]
    if (case["id"] != "gfcm-cc" or digest(suite_path) != replay["manifest_sha256"]
            or replay["code_sha256"] != code_digest() or receipt["tetrad_jar_sha256"] != TETRAD_SHA256
            or replay["author_source_sha256"] != SOURCE_SHA256):
        raise ValueError("replay sources differ from the published CC experiment")
    return config, suite, case, receipt


def schedule(config, suite, case):
    counts = suite["replicates"][case["source"]]
    seeds = set(range(case["reference_seed"], case["reference_seed"] + counts["reference"]))
    result = []
    for cohort, start in (("replay", case["evaluation_seed"]), ("fresh", config["fresh_evaluation_seed"])):
        block = set(range(start, start + max(counts["null"], counts["alternative"])))
        if seeds & block:
            raise ValueError("overlapping seed ranges")
        seeds.update(block)
        for split in ("null", "alternative"):
            result.extend((cohort, split, i, start + i) for i in range(counts[split]))
    return result


def run(manifest, archive, output, shard):
    config, suite, case, receipt = settings(manifest)
    if not 0 <= shard < config["shards"] or len(os.sched_getaffinity(0)) != 1:
        raise ValueError("expected a declared shard on one CPU")
    if digest(archive) != receipt["tails_sha256"]:
        raise ValueError("incorrect archived tail file")
    baseline = {(r["split"], int(r["replicate"])): r for r in read_csv(archive)}
    work = schedule(config, suite, case)[shard::config["shards"]]
    output.mkdir(exist_ok=True, parents=True)
    raw = output / f"fit-{shard:02}.csv"
    checks = set()
    rows = 0
    with raw.open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["cohort", "split", "replicate", "seed", "data_sha256", "design", "ridge",
                         "penalty", "statistic", "mean", "variance", "gamma_p", "x_map_error",
                         "native_stat_error", *[f"w{i}" for i in range(130)]])
        for cohort, split, i, seed in work:
            query = draw(suite, dict(case, evaluation_seed=seed - i), split, i)
            key = data_digest(query.x, query.y, query.z)
            native, p, x, y, z, (control, error) = native_features(query)
            if cohort == "replay":
                ref = baseline[split, i]
                if key != ref["data_sha256"] or native != float(ref["statistic"]) or p != float(ref["native_pvalue"]):
                    raise ValueError(f"native replay changed at {split}/{i}")
            for kind, ridge, penalty, rx, ry in fits(config, x, y, z, query.z[:, 1], control):
                t, weights, tail = spectrum(rx, ry, config["eigenvalue_cutoff"])
                mean, variance = weights.sum(), 2 * (weights @ weights)
                diff = ""
                if kind == "additive":
                    if ridge == 1:
                        diff = abs(t - native)
                        np.testing.assert_allclose([t, tail], [native, p], atol=1e-9, rtol=1e-9)
                        if cohort == "replay":
                            np.testing.assert_allclose([mean, variance], [float(ref["mean"]), float(ref["variance"])],
                                                       rtol=1e-9)
                    elif (cohort, split) not in checks:
                        low_t, low_p, *_ = native_features(query, ridge)
                        np.testing.assert_allclose([t, tail], [low_t, low_p], atol=1e-9, rtol=1e-8)
                        checks.add((cohort, split))
                if not np.isfinite(tail) or not 0 <= tail <= 1:
                    raise ValueError("invalid Gamma tail")
                writer.writerow([cohort, split, i, seed, key, kind, ridge, penalty, t, mean, variance,
                                 tail, error, diff, *np.pad(weights, (0, 130 - len(weights)))])
                rows += 1
    record = dict(shard=shard, datasets=len(work), rows=rows, native_low_ridge_checks=len(checks),
                  manifest_sha256=digest(manifest), runner_sha256=digest(Path(__file__)),
                  replay_code_sha256=code_digest(), archive_sha256=digest(archive), raw_sha256=digest(raw),
                  versions={name: version(name) for name in ("numpy", "scipy", "JPype1", "dagsampler", "networkx")},
                  job=os.environ.get("SLURM_ARRAY_JOB_ID", os.environ.get("SLURM_JOB_ID")))
    raw.with_suffix(".json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("shard", type=int)
    args = parser.parse_args()
    run(args.manifest, args.archive, args.output, args.shard)
