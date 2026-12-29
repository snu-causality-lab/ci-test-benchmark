"""Verify the PC-Stable traces and compare GCM penalty selection on 48 evaluation DAGs."""
import argparse
from collections import Counter, defaultdict
import csv
from functools import partial
from hashlib import sha256
from itertools import product
import json
from math import erfc, sqrt
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

from extension import cv_graph as study, frequency as base, frequency_summary as previous
from extension import size_graph_scores as scores, size_graph_summary as size
from extension.check_kci_dimension import compare as compare_p
from extension.cv_graph import METHOD, PLAN, balanced, cv, ng
from extension.frequency_summary import archive, original, write
from extension.replay_selection import compare
from extension.sign_extension_check import entropy
from extension.summarize_networks import digest, require


METHODS = [METHOD, *PLAN["comparators"]]
RESULTS = base.ROOT / "results/frequency"


def cv_probe(x, y, z, graph_id):
    """Solve uncentered kernel systems with an unpenalized intercept and raw responses."""
    targets = np.column_stack((x, y))
    rows = np.arange(len(x))
    order = np.random.default_rng(entropy(cv.PLAN["seed"], "gcm-cv-folds", graph_id)).permutation(rows)

    def predict(train, val, penalty):
        scale = z[train].std(axis=0)
        scaled = z / np.where(scale > 0, scale, 1.)
        distances = cdist(scaled[train], scaled[train], "sqeuclidean")
        width2 = np.median(distances[distances > 0]) if np.any(distances > 0) else 1.
        m = len(train)
        system = np.ones((m + 1, m + 1))
        system[-1, -1] = 0.
        system[:m, :m] = np.exp(-distances / (2 * width2)) + m * penalty * np.eye(m)
        fit = np.linalg.solve(system, np.vstack([targets[train], [0., 0.]]))
        cross = np.exp(-cdist(scaled[val], scaled[train], "sqeuclidean") / (2 * width2))
        return cross @ fit[:-1] + fit[-1]

    loss = []
    for penalty in cv.PENALTIES:
        predictions = np.empty_like(targets, dtype=float)
        for val in np.array_split(order, 5):
            predictions[val] = predict(np.setdiff1d(rows, val), val, penalty)
        loss.append(((targets - predictions)**2).mean(axis=0))
    residuals = targets.astype(float)
    for col, index in enumerate(np.argmin(loss, axis=0)):
        residuals[:, col] -= predict(rows, rows, cv.PENALTIES[index])[:, col]
    products = residuals.prod(axis=1)
    return erfc(abs(products.mean()) * sqrt(len(rows) / 2) / products.std())


def score(task, search, arcs, fingerprint, marginal, shared):
    previous.validate_search(search)
    size.check_marginal(marginal, search)
    truth = original.independent.targets(task["nodes"], arcs)
    meta = {k: v for k, v in task.items() if k not in ("alpha", "thresholds")}
    row = original.trial(meta, search, truth, shared)
    row["fp"] = len(search["edges"]) - row["retained"] if search["status"] == "ok" else None
    row.update(n=PLAN["n"], data_sha256=fingerprint, prefix_sha256=fingerprint)
    return row


def selected(task):
    if task["split"] != PLAN["split"] or task["omega"] not in PLAN["omega"]:
        return False
    if "thresholds" in task:
        return bool(set(task["thresholds"]).intersection(PLAN["alpha"]))
    return task["n"] == PLAN["n"] and task["alpha"] in PLAN["alpha"]


def published(directory, name):
    path = directory / name
    receipt = json.loads((directory / "summary.json").read_bytes())
    require(digest(path) == receipt["tables"][name], "different published scores")
    with path.open(newline="") as stream:
        return [r for r in csv.DictReader(stream) if int(r.get("n", PLAN["n"])) == PLAN["n"]
                and float(r["omega"]) in PLAN["omega"] and float(r["alpha"]) in PLAN["alpha"]
                and r.get("split", PLAN["split"]) == PLAN["split"]]


def references(reference, balanced_archive):
    """Read the two pinned archives in packing order. Replay only matched n = 256 runs."""
    hashes, marginal, rows = {}, defaultdict(dict), []

    def collect(read, emit, *, tag, directory, tasks, fields, results=None):
        stored = {(int(r["graph_id"]), float(r["omega"]), float(r["alpha"]), r["method"]): r
                  for r in published(directory, "trials.csv")}
        current = None
        for i, task in sorted(enumerate(tasks), key=lambda item: tuple(item[1][k] for k in fields)):
            payload = read(f"{tag}/{i:04d}.json.gz")
            if not selected(task):
                continue
            record = archive.graph_payload(payload, i)
            g, w, m = task["graph_id"], task["omega"], task["method"]
            if current != (g, w, m):
                current, shared = (g, w, m), {}
            fingerprint = record["data_sha256"]
            require(hashes.setdefault((g, w), fingerprint) == fingerprint, "different reference samples")
            searches = record["searches"] if tag == "frequency" else [record["search"]]
            for r in searches:
                if r["alpha"] not in PLAN["alpha"]:
                    continue
                row = score(task, r, record["arcs"], fingerprint, marginal[g, w], shared)
                expected = stored.pop((g, w, r["alpha"], m))
                require(all(str(row[k]) == v for k, v in expected.items()), "prior graph scores changed")
                rows.append(row)
        require(not stored, "missing published results")

    for path, pin, tag, directory, tasks, fields in (
        (reference, "frequency_archive", "frequency", RESULTS, base.schedule(), ("graph_id", "omega", "method")),
        (balanced_archive, "balanced_archive", "balanced-graph", RESULTS / "balanced", balanced.schedule(),
         ("graph_id", "omega", "n", "alpha")),
    ):
        require(digest(path) == PLAN[pin], "wrong reference archive")
        archive.verify_archive(path, partial(collect, tag=tag, directory=directory, tasks=tasks, fields=fields))
    require(len(rows) == 576 and len(set(hashes.values())) == len(marginal) == 96
            and all(len(screen) == 190 for screen in marginal.values()), "missing reference runs")
    return rows, hashes, marginal


def transfer(read, emit, *, hashes, marginal, packing=False, results=None):
    code, manifest = study.source(), digest(study.MANIFEST)
    rows, count, hsic = [], 0, 0
    current = None
    for i, task in sorted(enumerate(study.schedule()), key=lambda t: tuple(
            t[1][k] for k in ("graph_id", "omega", "alpha"))):
        name = f"cv-graph/{i:04d}.json.gz"
        payload = read(name)
        record = archive.graph_payload(payload, i)
        search = record.pop("search")
        require(archive.version(record.pop("python")), "invalid interpreter")
        key = task["graph_id"], task["omega"]
        if current != key:
            current, shared = key, {}
            arcs, full = size.regenerate(task)
            data = full[:PLAN["n"]]
            fingerprint = ng.data_digest(data)
            require(fingerprint == hashes[key], "observations differ")
        expected = dict(shard=i, **task, arcs=arcs, data_sha256=fingerprint, prefix_sha256=fingerprint,
                        source=code, manifest=manifest, versions=ng.PINS)
        require(expected == record and search["alpha"] == task["alpha"], "unexpected CV record")
        rows.append(score(task, search, arcs, fingerprint, marginal[key], shared))
        hsic += sum(not z and p is not None for _, _, z, p in search["trace"])
        if task["rep"] == 0:
            checked = set()
            for a, b, z, p in search["trace"]:
                if z and len(z) not in checked and p is not None:
                    q = cv_probe(data[:, a], data[:, b], data[:, z], task["graph_id"])
                    compare_p(p, q, search["alpha"], 1e-9, (key, a, b, z))
                    checked.add(len(z))
                    count += 1
        emit(name, payload)
    require(len(rows) == 192, "missing CV searches")
    return rows, count, hsic


def analyze(rows):
    graphs = scores.graph_ids()
    expected = set(product(PLAN["omega"], PLAN["alpha"], METHODS, graphs))
    tasks = list(ng.layers.schedule(ng.PLAN))
    index = {}
    for row in rows:
        key = tuple(row[k] for k in ("omega", "alpha", "method", "graph_id"))
        require(key in expected and row["n"] == PLAN["n"] and
                all(row[k] == tasks[key[-1]][k] for k in ("density", "split", "rep")),
                "duplicate or unpaired trial")
        expected.remove(key)
        index[key] = row
    require(not expected, "missing graph trial")
    draws = scores.base.resamples(ng.PLAN["evaluation_per_density"], 2)
    fixed, contrasts, differences = [], [], []
    for w, a in product(PLAN["omega"], PLAN["alpha"]):
        values = {}
        for m in METHODS:
            trials = [index[w, a, m, g] for g in graphs]
            good = [r for r in trials if r["status"] == "ok"]
            values[m] = np.array([r["adj_f1"] if r["status"] == "ok" else 0. for r in trials])
            counts = {f"lost_at_{j}": sum(r[f"lost_at_{j}"] for r in good) for j in range(4)}
            fixed.append(dict(n=PLAN["n"], omega=w, alpha=a, method=m, adj_f1=values[m].mean(),
                              collider_f1=np.array([r["collider_f1"] if r["status"] == "ok" else 0.
                                                    for r in trials]).mean(),
                              **scores.resources(trials), true_edges=sum(r["true_edges"] for r in good),
                              **counts, warnings=sum(r["warning_count"] for r in trials)))
        for m in PLAN["comparators"]:
            delta = values[METHOD] - values[m]
            differences.append(delta)
            contrasts.append(dict(n=PLAN["n"], omega=w, alpha=a, left=METHOD, right=m,
                                  **scores.interval(delta, draws, "difference"),
                                  wins=int(sum(delta > 0)), ties=int(sum(delta == 0)), losses=int(sum(delta < 0))))
    require(len(contrasts) == 12 and len(draws) == PLAN["bootstrap"], "wrong comparison count")
    bands = scores.fixed_alpha.bands(np.array(differences), draws)
    for row, (point, lo, hi) in zip(contrasts, zip(*bands), strict=True):
        require(abs(row["difference"] - point) <= 1e-12, "different paired mean")
        row.update(simultaneous_lo=lo, simultaneous_hi=hi)
    return fixed, contrasts


def main(raw, output, reference, balanced_archive, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh directory")
    old, hashes, marginal = references(reference, balanced_archive)
    replay = partial(transfer, hashes=hashes, marginal=marginal)
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(study.schedule()), "wrong raw directory")
        rows, probes, hsic = archive.pack_archive({"cv-graph": raw}, pack, replay)
    else:
        if verify_dir:
            require(digest(raw) == json.loads((verify_dir / "summary.json").read_bytes())["archive_sha256"],
                    "wrong CV archive")
        rows, probes, hsic = archive.verify_archive(raw, replay)
        pack = raw
    fixed, contrasts = analyze(old + rows)
    baseline = {(float(r["omega"]), float(r["alpha"]), r["method"]): r
                for r in published(RESULTS / "balanced", "fixed.csv")}
    for r in fixed:
        if r["method"] != METHOD:
            previous_row = baseline.pop((r["omega"], r["alpha"], r["method"]))
            require(all(str(r[k]) == v for k, v in previous_row.items()), "different prior summary")
    require(not baseline, "missing comparison")
    output.mkdir(parents=True)
    for name, data in (("trials", rows), ("fixed", fixed), ("contrasts", contrasts)):
        write(output / f"{name}.csv", data)
    deps = (scores, scores.fixed_alpha, scores.base, size, previous, original, original.independent, archive)
    analysis = sha256((digest(Path(__file__)) + "".join(digest(Path(m.__file__)) for m in deps)).encode())
    report = dict(source=study.source(), manifest=digest(study.MANIFEST), analysis=analysis.hexdigest(),
                  archive_sha256=digest(pack), frequency_archive=digest(reference), balanced_archive=digest(balanced_archive),
                  datasets=len(hashes), searches=len(rows), reference_searches=len(old), cv_probes=probes,
                  cv_marginal_checks=hsic, status=Counter(r["status"] for r in rows),
                  calls=sum(r["queries"] for r in rows), tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output / "summary.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    if verify_dir:
        require(compare(verify_dir, output) == 4, "missing outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--balanced-archive", type=Path, required=True)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
