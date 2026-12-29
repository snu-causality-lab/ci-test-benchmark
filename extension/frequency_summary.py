"""Regenerate paired samples, replay every threshold and compare two training grids."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from extension import common_hsic_summary as original, frequency as study, frequency_scores as scores
from extension import paired_archive as archive
from extension.frequency import GRID, ROOT, ng
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require

PRIOR = ROOT/"results/common-hsic"


def regenerate(task):
    """Propagate in the original layer order before applying the label permutation."""
    gid, p = task["graph_id"], task["nodes"]
    arcs, _, _ = ng.layers.population(ng.PLAN, gid, task)
    graph, noise, _ = np.random.SeedSequence([ng.PLAN["seed"], gid]).spawn(3)
    labels = np.random.default_rng(graph).permutation(p)
    rank = np.argsort(labels)
    data = np.random.default_rng(noise).standard_normal((ng.PLAN["n"], p))
    for a, b, weight in arcs:
        require(rank[a] < rank[b], "non-topological arc")
        v = data[:, rank[a]]
        data[:, rank[b]] += weight * (np.sin(v*task["omega"]) + .7*(np.cos(v) - np.exp(-.5)))
    return list(map(list, arcs)), ng.data_digest(data[:, rank])


def validate_search(r):
    fields = {"alpha", "trace", "wall_s", "cpu_s", "rss_mib", "warning_count"}
    if r["status"] == "ok":
        fields.update(original.independent.GRAPH_FIELDS)
    elif r["status"] == "method_error":
        require(r.get("error") in archive.ERRORS, "unknown error")
        fields.add("error")
    else:
        require(r["status"] == "QueryLimit", "unknown status")
    require(set(r) == fields | {"status"} and all(archive.numeric(r[k]) for k in fields-{"error"})
            and all(r[k] >= 0 for k in ("wall_s", "cpu_s", "rss_mib", "warning_count")),
            "invalid search record")


def references():
    path = PRIOR/"trials.csv"
    receipt = json.loads((PRIOR/"summary.json").read_text())
    require(receipt["source"] == study.hsic.source() and digest(path) == receipt["tables"][path.name],
            "prior search version mismatch")
    with path.open() as f:
        rows = {(int(r["graph_id"]), r["method"], float(r["alpha"])): r for r in csv.DictReader(f)
                if r["model"] == "curved" and r["method"] in GRID["methods"]}
    require(len(rows) == 432, "missing original trials")
    return rows


def follow(searches, truth):
    """Follow the same true adjacencies after changing the threshold."""
    before, = (r for r in searches if r["alpha"] == .1)
    require(before["status"] == "ok", "missing reference run")
    lost = {(a, b): (tuple(z), p) for a, b, z, p in before["trace"]
            if (a, b) in truth and len(z) == 1 and p > .1}
    baseline = set(map(tuple, before["edges"]))
    for row in searches:
        alpha = row["alpha"]
        if alpha <= .1:
            continue
        candidates = {ij for ij, (_, p) in lost.items() if p <= alpha}
        counts = Counter(graphs=1, removed=len(lost), below_or_equal=len(candidates))
        if row["status"] == "ok":
            seen = {(a, b, tuple(z)) for a, b, z, _ in row["trace"]}
            queried = {ij for ij, (z, _) in lost.items() if (*ij, z) in seen}
            after = set(map(tuple, row["edges"]))
            early = {(a, b) for a, b, z in row["separators"] if len(z) <= 1}
            counts.update(completed=1, repeated=len(queried), repeated_and_rejected=len(queried & candidates),
                          survived_first=len(lost.keys() - early), retained=len(lost.keys() & after),
                          retained_from_candidates=len(after & candidates),
                          original_tp_lost=len((baseline & truth) - after),
                          new_tp=len((after & truth) - baseline), new_fp=len(after - truth - baseline),
                          original_fp_lost=len(baseline - truth - after))
        yield alpha, counts


def transfer(read, emit, *, packing=False, results=None):
    code, checksum = study.source(), digest(study.MANIFEST)
    refs = references()
    current, adapter = None, None
    rows, hashes = [], set()
    transitions = {alpha: Counter() for alpha in GRID["alpha"][3:]}
    # Keep the p-values of only one dataset in memory across all cutoffs.
    tasks = sorted(enumerate(study.schedule()), key=lambda t: (t[1]["graph_id"], t[1]["omega"], t[1]["method"]))
    for j, task in tasks:
        name = f"frequency/{j:04d}.json.gz"
        data = read(name)
        record = archive.graph_payload(data, j)
        searches = record.pop("searches")
        require(archive.version(record.pop("python")), "invalid interpreter version")
        gid, omega, method = task["graph_id"], task["omega"], task["method"]
        if current != (gid, omega):
            current, adapter = (gid, omega), None
            arcs, fingerprint = regenerate(task)
            hashes.add(fingerprint)
            truth = original.independent.targets(task["nodes"], arcs)
            first = None
        if adapter != method:
            adapter, shared = method, {}
        expected = dict(shard=j, **task, arcs=arcs, data_sha256=fingerprint, source=code,
                        manifest=checksum, versions=ng.PINS)
        require(record == expected and [r["alpha"] for r in searches] == task["thresholds"], "wrong shard")
        meta = {k: v for k, v in task.items() if k != "thresholds"}
        for r in searches:
            validate_search(r)
            row = original.trial(meta, r, truth, shared)
            if r["status"] == "ok":
                zero = r["trace"][:190]
                require(len(zero) == 190 and all(not z for _, _, z, _ in zero), "missing marginal tests")
                if first is None:
                    first = zero
                for a, b in zip(first, zero, strict=True):
                    require(a[:3] == b[:3] and abs(a[-1]-b[-1]) <= 1e-12
                            and all((a[-1] > t) == (b[-1] > t) for t in GRID["alpha"]), "different HSIC")
            if omega == 1.6 and r["alpha"] in ng.PLAN["alphas"]:
                base = refs.pop((gid, method, r["alpha"]))
                require(all(str(row[k]) == v for k, v in base.items()
                            if k not in ("cpu_s", "wall_s", "rss_mib", "warning_count")), "changed baseline")
            row["fp"] = len(r["edges"])-row["retained"] if r["status"] == "ok" else None
            rows.append(row)
        if omega == 1.6 and method == "gcm_krr" and task["split"] == "evaluation":
            for alpha, counts in follow(searches, truth[0]):
                transitions[alpha].update(counts)
        emit(name, data)
    require(not refs and len(hashes) == 216 and len(rows) == 2592, "incomplete panel")
    require(all(r["graphs"] == 48 and r["removed"] == 694 for r in transitions.values()),
            "different reference deletions")
    return rows, [dict(alpha=a, **counts) for a, counts in transitions.items()]


def main(raw, output, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output directory")
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(study.schedule()), "wrong raw directory")
        rows, changes = archive.pack_archive({"frequency": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            pin = json.loads((verify_dir/"summary.json").read_text())
            require(digest(raw) == pin["archive_sha256"], "wrong frequency archive")
        rows, changes = archive.verify_archive(raw, transfer)
        pack = raw
    tables = dict(trials=rows, transitions=changes, **scores.analyze(rows))
    output.mkdir(parents=True)
    for k, table in tables.items():
        write(output/f"{k}.csv", table)
    dependencies = (__file__, scores.__file__, scores.base.__file__, original.__file__, original.independent.__file__)
    report = dict(archive_sha256=digest(pack), source=study.source(), manifest=digest(study.MANIFEST),
                  analysis=sha256("".join(digest(Path(f)) for f in dependencies).encode()).hexdigest(),
                  datasets=216, original_results_checked=432, searches=len(rows), calls=sum(r["queries"] for r in rows),
                  status=Counter(r["status"] for r in rows), tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 8, "missing frequency outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
