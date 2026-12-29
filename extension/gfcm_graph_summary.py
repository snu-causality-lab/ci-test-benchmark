"""Replay GFCM traces and compare the same curved evaluation searches with archived KCI."""

import argparse
import csv
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import numpy as np

from ci_benchmark.runner import data_digest
from extension import check_nonlinear_graphs as independent, gfcm_graph as study, paired_archive
from extension.gfcm_graph import BASE, ng
from extension.kci_dimension_summary import write
from extension.nonlinear_graphs_summary import resamples, scores
from extension.replay_selection import compare
from extension.summarize_networks import digest, require


PRIOR = ng.MANIFEST.parents[1] / "results/nonlinear-graphs"
PUBLISHED = PRIOR.parent / "gfcm-graph"
KCI, GFCM = "kci_causal_learn", "gfcm_author"
ALPHA = .1
RESOURCES = ("cpu_s", "wall_s", "rss_mib", "warning_count")


def schedule():
    expected = [(i, dict(task, method=GFCM)) for i, task in enumerate(ng.schedule())
                if task["model"] == "curved" and task["method"] == KCI and task["split"] == "evaluation"]
    require(list(study.schedule()) == expected and len(expected) == 48 and BASE["depth"] == 3
            and BASE["paired_resamples"] == 4000, "unexpected curved comparison")
    return expected


def inputs():
    record = json.loads((PRIOR / "summary.json").read_bytes())
    require(record["manifest"] == digest(ng.MANIFEST) and record["source"] == ng.source(), "wrong graph source")
    for name in ("shards.csv", "trials.csv", "fixed.csv"):
        require(record["tables"][name] == digest(PRIOR / name), f"changed prior table {name}")
    with (PRIOR / "shards.csv").open(newline="") as f:
        shards = list(csv.DictReader(f))
    require([int(r["shard"]) for r in shards] == list(range(864)), "incomplete prior shards")
    trials = {}
    with (PRIOR / "trials.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            if (r["model"], r["method"], r["split"], float(r["alpha"])) != ("curved", KCI, "evaluation", ALPHA):
                continue
            gid = int(r["graph_id"])
            require(gid not in trials and r["status"] == "ok", "bad archived KCI search")
            trials[gid] = r
    require(len(trials) == 48, "missing KCI searches")
    return shards, trials


def check_resources(row):
    require(all(type(row[k]) in (int, float) and isfinite(row[k]) and row[k] >= 0 for k in RESOURCES)
            and type(row["warning_count"]) is int, "invalid resources")


def archived(task, target, row):
    """Recompute per-DAG KCI scores from the original counts, including the denominators."""
    require(all(row[k] == str(v) for k, v in dict(task, method=KCI).items())
            and float(row["alpha"]) == ALPHA and row["status"] == "ok", "unpaired KCI record")
    values = dict(task, method=KCI, status="ok", queries=int(row["queries"]), alpha=ALPHA)
    for label, truth in zip(("adj", "collider"), target, strict=True):
        k = label + "_"
        actual, found, correct = (int(row[k + field]) for field in ("true", "found", "correct"))
        require(actual == len(truth) and 0 <= correct <= min(actual, found), "bad KCI counts")
        f1 = 2 * correct / (actual + found)
        require(f1 == float(row[k + "f1"]), "bad KCI score")
        values.update({k + "f1": f1, k + "true": actual, k + "found": found, k + "correct": correct})
    for field in RESOURCES:
        values[field] = int(row[field]) if field == "warning_count" else float(row[field])
    check_resources(values)
    return values


def replay(search, task, target):
    """Check graph semantics independently of the benchmark's PC-Stable implementation."""
    require(search["alpha"] == ALPHA, "wrong alpha")
    fields = {"alpha", "status", "trace", *RESOURCES}
    if search["status"] == "ok":
        fields.update(independent.GRAPH_FIELDS)
    elif search["status"] == "method_error":
        require(search["error"] in paired_archive.ERRORS, "unexpected error class")
        fields.add("error")
    else:
        require(search["status"] == "QueryLimit", "unexpected search status")
    require(set(search) == fields and all(paired_archive.numeric(search[k]) for k in fields - {"status", "error"}),
            "unexpected search fields")
    check_resources(search)
    checked = independent.replay(search, task["nodes"], BASE["depth"], BASE["queries_per_search"], target, {})
    ok = checked["status"] == "ok"
    row = dict(task, alpha=ALPHA, status=checked["status"], queries=checked["queries"])
    for label, field, truth in zip(("adj", "collider"), ("edges", "colliders"), target, strict=True):
        row.update(scores(truth, set(map(tuple, search.get(field, []))), ok, label))
        require(row[label + "_f1"] == checked[label + "_f1"], "replay score mismatch")
    row.update({k: search[k] for k in RESOURCES})
    return row


def transfer(read, emit, *, packing=False, results=None):
    shards, trials = inputs()
    manifest, source = digest(study.MANIFEST), study.source()
    rows, seen, ordered = [], set(), sha256()
    for i, task in schedule():
        name = f"gfcm-graph/{i:04d}.json.gz"
        data = read(name)
        record = paired_archive.graph_payload(data, i)
        searches = record.pop("searches")
        arcs, sample, _ = ng.population(task)
        fingerprint = data_digest(sample)
        require(fingerprint == shards[i]["data_sha256"] and fingerprint not in seen, "unpaired or repeated data")
        seen.add(fingerprint)
        require(paired_archive.version(record.pop("python"))
                and record == dict(shard=i, **task, source=source, manifest=manifest, versions=ng.PINS,
                                   arcs=list(map(list, arcs)), data_sha256=fingerprint), "wrong graph metadata")
        require(len(searches) == 1, "expected one threshold per GFCM search")
        target = independent.targets(task["nodes"], arcs)
        kci = archived(task, target, trials.pop(task["graph_id"]))
        gfcm = replay(searches[0], task, target)
        rows.extend((kci, gfcm))
        ordered.update(sha256(data).digest())
        emit(name, data)
    require(not trials and len(seen) == 48, "missing a paired graph")
    return rows, dict(source=source, manifest=manifest, summary=digest(Path(__file__)), paired_graphs=len(seen),
                      prior_summary=digest(PRIOR / "summary.json"), ordered_sha256=ordered.hexdigest(),
                      replayed_gfcm_queries=sum(r["queries"] for r in rows if r["method"] == GFCM),
                      bootstrap=BASE["paired_resamples"], alpha=ALPHA)


def difference(a, b, ix):
    x = np.asarray(a, float) - np.asarray(b, float)
    lo, hi = np.quantile(x[ix].mean(axis=1), [.025, .975])
    return dict(diff=x.mean(), lo=lo, hi=hi, higher=(x > 0).sum(), tied=(x == 0).sum(), lower=(x < 0).sum())


def aggregate(rows, density, ix):
    summary, contrasts = [], []
    by_method = {m: [r for r in rows if r["method"] == m] for m in (KCI, GFCM)}
    keys = [(r["graph_id"], r["density"]) for r in by_method[KCI]]
    require(len(keys) == len(set(keys)) == ix.shape[1]
            and keys == [(r["graph_id"], r["density"]) for r in by_method[GFCM]], "unpaired DAGs")
    for method, group in by_method.items():
        row = dict(density=density, method=method, scheduled=len(group),
                   completed=sum(r["status"] == "ok" for r in group),
                   median_queries=median(r["queries"] for r in group),
                   median_wall_s=median(r["wall_s"] for r in group),
                   median_cpu_s=median(r["cpu_s"] for r in group),
                   total_cpu_s=sum(r["cpu_s"] for r in group),
                   max_worker_mib=max(r["rss_mib"] for r in group),
                   warnings=sum(r["warning_count"] for r in group))
        for label in ("adj", "collider"):
            row[label + "_f1"] = np.mean([r[label + "_f1"] for r in group])
            for field in ("true", "correct", "found"):
                name = label + "_" + field
                row["completed_" + name] = sum(r[name] for r in group if r["status"] == "ok")
        summary.append(row)
    for metric in ("adj_f1", "collider_f1", "queries", "wall_s", "cpu_s"):
        a, b = ([r[metric] for r in by_method[m]] for m in (KCI, GFCM))
        contrasts.append(dict(density=density, metric=metric, scheduled=len(a), left=KCI, right=GFCM,
                              left_mean=np.mean(a), right_mean=np.mean(b), **difference(a, b, ix)))
    return summary, contrasts


def analyze(rows):
    n = BASE["evaluation_per_density"]
    indices = resamples(n, 2)
    summary, contrasts = aggregate(rows, "all", indices)
    for j, density in enumerate(BASE["density"]):
        group = [r for r in rows if r["density"] == density]
        require([r["rep"] for r in group if r["method"] == KCI] == list(range(n)), "wrong density order")
        entries, diff = aggregate(group, density, indices[:, j*n:(j+1)*n] - j*n)
        summary.extend(entries)
        contrasts.extend(diff)
    with (PRIOR / "fixed.csv").open(newline="") as f:
        fixed, = [r for r in csv.DictReader(f)
                  if r["model"] == "curved" and r["method"] == KCI and float(r["alpha"]) == ALPHA]
    for key in ("adj_f1", "collider_f1", "median_queries", "median_wall_s", "median_cpu_s", "max_worker_mib"):
        require(abs(float(fixed[key]) - summary[0][key]) < 1e-12, f"wrong archived {key}")
    return summary, contrasts


def run(raw, output, archive=None, verify=None):
    require(not output.exists() and not output.is_symlink(), "use a fresh output directory")
    if raw.is_file():
        require(archive is None, "cannot repack the release")
        if verify is not None:
            pin = json.loads((verify / "summary.json").read_bytes())["archive_sha256"]
            require(digest(raw) == pin, "wrong archive")
        rows, report = paired_archive.verify_archive(raw, transfer)
        archive = raw
    else:
        require(archive is not None, "supply a fresh archive path")
        expected = {f"{i:04d}.json.gz" for i, _ in schedule()}
        require({p.name for p in raw.iterdir()} == expected, "missing or extra records")
        rows, report = paired_archive.pack_archive({"gfcm-graph": raw}, archive, transfer)
    scores_table, differences = analyze(rows)
    report.update(archive_sha256=digest(archive), tables={})
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp) / "tables"
        work.mkdir()
        for name, table in (("trials.csv", rows), ("scores.csv", scores_table), ("contrasts.csv", differences)):
            write(work / name, table)
            report["tables"][name] = digest(work / name)
        (work / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if verify is not None:
            require(compare(verify, work) == 4, "wrong output count")
        work.rename(output)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path)
    verification = parser.add_mutually_exclusive_group()
    verification.add_argument("--verify", dest="verify_dir", action="store_const", const=PUBLISHED)
    verification.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    run(args.raw, args.output, args.archive, args.verify_dir)
