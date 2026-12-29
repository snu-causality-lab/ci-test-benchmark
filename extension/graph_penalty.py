"""Compare kernel ridge GCM penalties on the same curved graphs and marginal HSIC answers."""

import argparse
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from ci_benchmark.methods import _gcm_krr
from extension import common_hsic as experiment, common_hsic_summary as hsic, paired_archive
from extension.common_hsic import BASE, PLAN, ng
from extension.summarize_networks import digest, require


ROOT = ng.layers.ROOT
PRIOR = ROOT / "results/common-hsic"
DESIGN = ROOT / "docs/graph-penalty-plan.md"
BUDGET = ROOT / "suites/budget-scale.json"
GRID = json.loads(BUDGET.read_bytes())["grid"]["gcm_krr"]
ALPHA, GCM, KCI = .10, "gcm_krr", "kci_causal_learn"
ARCHIVE = "common-hsic-v2.7.0.tar.gz"


def schedule():
    require(PLAN["primary"] == dict(model="curved", method=GCM, alpha=ALPHA) and PLAN["marginal"] == KCI
            and GRID == [.001, .0001, .01, .1], "different graph or penalty plan")
    jobs = [(i, t) for i, t in experiment.schedule() if t["model"] == "curved" and t["method"] == GCM]
    require([t["graph_id"] for _, t in jobs] == list(range(72)), "different curved DAG schedule")
    return jobs


def source():
    return sha256((experiment.source() + digest(Path(__file__)) + digest(DESIGN) + digest(BUDGET)).encode()).hexdigest()


def extract(archive, destination):
    hashes = (ROOT / "results/sign-dimensions/SHA256SUMS").read_text().splitlines()
    pin = next(h.split()[0] for h in hashes if h.split()[1] == ARCHIVE)
    require(digest(archive) == pin, "wrong HSIC archive")
    paired_archive.verify_archive(archive, hsic.transfer, destination)


def references():
    receipt = json.loads((PRIOR / "summary.json").read_bytes())
    require(receipt["source"] == experiment.source() and receipt["manifest"] == digest(experiment.MANIFEST)
            and receipt["tables"]["trials.csv"] == digest(PRIOR / "trials.csv"), "changed HSIC results")
    with (PRIOR / "trials.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if r["model"] == "curved" and float(r["alpha"]) == ALPHA
                and r["method"] in (GCM, KCI)]
    refs = {(int(r["graph_id"]), r["method"]): r for r in rows}
    require(len(refs) == len(rows) == 144 and all(r["status"] == "ok" for r in rows), "missing references")
    return refs


def same_trace(old, new):
    require(len(old) == len(new), "different trace lengths")
    for left, right in zip(old, new, strict=True):
        p, q = left[-1], right[-1]
        require(left[:-1] == right[:-1] and p is not None and q is not None and abs(p - q) <= 1e-12
                and (p > ALPHA) == (q > ALPHA), "different CI answer or query")


def search(data, gid, marginal, penalty):
    """Feed the initial PC pass the archived p-values in the original pair order."""
    answers = iter(marginal)

    def test(method, x, y, z, rng):
        if z.shape[1]:
            return _gcm_krr(x, y, z, rng, None, ridge=penalty)
        return next(answers)[-1]

    result = ng.search(data, GCM, gid, ALPHA, test=test)
    same_trace(marginal, result["trace"][:len(marginal)])
    return result


def run(raw, out, gid):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "one CPU and pinned environment required")
    jobs = schedule()
    require(0 <= gid < len(jobs), "invalid index")
    shard, task = jobs[gid]
    payload = (raw / f"{shard:04d}.json.gz").read_bytes()
    paired_archive.graph_data(payload, shard, task, experiment.source(), digest(experiment.MANIFEST))
    previous = paired_archive.graph_payload(payload, shard)
    arcs, data, _ = ng.population(task)
    require(previous["arcs"] == list(map(list, arcs)) and previous["data_sha256"] == ng.data_digest(data),
            "different graph or data")
    baseline = next(r for r in previous["searches"] if r["alpha"] == ALPHA)
    marginal = [q for q in baseline["trace"] if not q[2]]
    require(baseline["status"] == "ok" and len(marginal) == 190, "incomplete baseline")
    results = []
    for penalty in GRID:
        result = search(data, gid, marginal, penalty)
        if penalty == GRID[0]:
            same_trace(baseline["trace"], result["trace"])
        results.append(dict(penalty=penalty, **result))
    record = dict(task=task, source=source(), shard_sha256=sha256(payload).hexdigest(),
                  data_sha256=ng.data_digest(data), baseline=baseline, searches=results)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{gid:04d}.json.gz"
    with gzip.open(path, "xt") as stream:
        json.dump(record, stream, allow_nan=False, separators=(",", ":"))
    print(gid, [r["status"] for r in results], flush=True)


def counts(task, method, penalty, truth, edges, stats):
    success = stats["status"] == "ok"
    return dict(graph_id=task["graph_id"], density=task["density"], split=task["split"],
                method=method, penalty=penalty, status=stats["status"], queries=stats["queries"],
                true_edges=len(truth), tp=len(truth & edges) if success else None,
                fp=len(edges - truth) if success else None, adj_f1=stats["adj_f1"])


def collect(out, raw=None):
    refs = references()
    jobs = schedule()
    require(set(out.iterdir()) == {out / f"{i:04d}.json.gz" for i in range(len(jobs))}, "different run files")
    code = source()
    trials, hashes = [], sha256()
    for gid, (shard, task) in enumerate(jobs):
        with gzip.open(out / f"{gid:04d}.json.gz") as f:
            record = json.load(f)
        arcs, data, _ = ng.population(task)
        truth = hsic.independent.targets(task["nodes"], arcs)
        require(record["task"] == task and record["source"] == code
                and record["data_sha256"] == ng.data_digest(data), "wrong penalty run")
        old = record["baseline"]
        hashes.update(bytes.fromhex(record["shard_sha256"]))
        if raw is not None:
            path = raw / f"{shard:04d}.json.gz"
            with gzip.open(path) as f:
                original = json.load(f)
            require(digest(path) == record["shard_sha256"] and old in original["searches"]
                    and original["data_sha256"] == record["data_sha256"]
                    and original["arcs"] == list(map(list, arcs)), "different original trace")
        require(old["alpha"] == ALPHA and old["status"] == "ok"
                and [r["penalty"] for r in record["searches"]] == GRID, "unexpected search schedule")
        reference = refs.pop((gid, GCM))
        baseline = hsic.trial(task, old, truth, {})
        require(all(str(baseline[k]) == reference[k] for k in reference), "different published GCM baseline")
        for r in record["searches"]:
            require(r["alpha"] == ALPHA, "different cutoff")
            stats = hsic.independent.replay(r, task["nodes"], BASE["depth"], BASE["queries_per_search"], truth, {})
            same_trace(old["trace"][:190], r["trace"][:190])
            if r["penalty"] == GRID[0]:
                same_trace(old["trace"], r["trace"])
            edges = set(map(tuple, r.get("edges", ())))
            trials.append(counts(task, GCM, r["penalty"], truth[0], edges, stats))

        # The published KCI row reports TP, truth size and unrounded F1. Recover |estimated edges|.
        ref = refs.pop((gid, KCI))
        tp, f1 = int(ref["retained"]), float(ref["adj_f1"])
        require(ref["split"] == task["split"] and ref["density"] == task["density"]
                and int(ref["true_edges"]) == len(truth[0]) and f1 > 0, "unpaired KCI reference")
        fp = round(2 * tp / f1) - len(truth[0]) - tp
        require(0 <= fp <= 190 - len(truth[0]) and 2 * tp / (len(truth[0]) + tp + fp) == f1,
                "inconsistent KCI counts")
        trials.append(dict(trials[-1], method=KCI, penalty=None, status=ref["status"],
                           queries=int(ref["queries"]), tp=tp, fp=fp, adj_f1=f1))
    require(not refs, "unused references")
    return trials, hashes.hexdigest()


def choose(train, indices):
    return int(train.mean(axis=1).argmax()), train[:, indices].mean(axis=2).argmax(axis=0)


def evaluate(trials):
    def matrix(split):
        return np.array([[r["adj_f1"] for r in trials if r["penalty"] == p and r["split"] == split]
                         for p in [*GRID, None]])

    train = hsic.scores.resamples(BASE["training_per_density"], 1)
    test = hsic.scores.resamples(BASE["evaluation_per_density"], 2)
    training, held = matrix("training"), matrix("evaluation")
    choice, picks = choose(training[:-1], train)
    fixed = held[:, test].mean(axis=2)
    repeated = held[picks[:, None], test].mean(axis=1)
    rows = []
    for j, p in enumerate([*GRID, None]):
        group = [r for r in trials if r["penalty"] == p and r["split"] == "evaluation"]
        ok = [r for r in group if r["status"] == "ok"]
        row = dict(method=group[0]["method"], penalty=p, chosen=j == choice,
                   train_f1=float(training[j].mean()), selection_frequency=float(np.mean(picks == j)) if p else None,
                   completed=len(ok), scheduled=len(group), tp=sum(r["tp"] for r in ok), fp=sum(r["fp"] for r in ok),
                   adj_f1=float(held[j].mean()))
        for key, ref in (("minus_default", 0), ("minus_kci", -1)):
            row[key] = float((held[j] - held[ref]).mean())
            row[key + "_lo"], row[key + "_hi"] = hsic.scores.comparison(fixed[j] - fixed[ref])
            if j == choice:
                row[key + "_reselected_lo"], row[key + "_reselected_hi"] = hsic.scores.comparison(repeated - fixed[ref])
        rows.append(row)
    return rows


def summary(out, tables, archive=None):
    if archive:
        with TemporaryDirectory() as temp:
            extracted = Path(temp) / "archive"
            extract(archive, extracted)
            trials, checksum = collect(out, extracted / "hsic")
    else:
        trials, checksum = collect(out)
    scores = evaluate(trials)
    tables.mkdir(parents=True, exist_ok=False)
    path = tables / "trials.csv"
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, trials[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(trials)
    receipt = dict(source=source(), versions=ng.PINS, plan=digest(DESIGN), alpha=ALPHA,
                   raw_shards_sha256=checksum, archive_sha256=digest(archive) if archive else None,
                   prior_trials_sha256=digest(PRIOR / "trials.csv"), trials_sha256=digest(path),
                   graphs=72, baseline_traces=72, searches=288, bootstrap=BASE["paired_resamples"],
                   failures=sum(r["status"] != "ok" for r in trials), scores=scores)
    (tables / "summary.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    for function, names in ((extract, "archive destination"), (run, "raw out gid"), (summary, "out tables")):
        command = sub.add_parser(function.__name__)
        command.set_defaults(func=function)
        for name in names.split():
            command.add_argument(name, type=int if name == "gid" else Path)
        if function is summary:
            command.add_argument("--archive", type=Path)
    arguments = vars(parser.parse_args())
    arguments.pop("func")(**arguments)
