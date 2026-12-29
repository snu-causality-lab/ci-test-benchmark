"""Reconstruct PC-Stable traces, verify nested samples and compare graph recovery."""
import argparse
from collections import Counter
import csv
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from extension import frequency_summary as previous, size_graph as study
from extension import size_graph_diagnostic as diagnostic, size_graph_scores as scores
from extension.frequency_summary import archive, original, write
from extension.replay_selection import compare
from extension.size_graph import PLAN, base, ng
from extension.summarize_networks import digest, require


def regenerate(task):
    """Recreate the weighted SEM in topological coordinates before relabeling."""
    g, p = task["graph_id"], task["nodes"]
    arcs, _, _ = ng.layers.population(ng.PLAN, g, task)
    graph, noise, _ = np.random.SeedSequence([ng.PLAN["seed"], g]).spawn(3)
    rank = np.argsort(np.random.default_rng(graph).permutation(p))
    data = np.random.default_rng(noise).standard_normal((PLAN["n"], p))
    for a, b, w in arcs:
        require(rank[a] < rank[b], "invalid topological order")
        x = data[:, rank[a]]
        data[:, rank[b]] += w * (np.sin(x*task["omega"]) + .7*(np.cos(x) - np.exp(-.5)))
    return list(map(list, arcs)), data[:, rank]


def references(path):
    """Check the archived prefix trials, including all 694 original GCM stopping queries."""
    require(digest(path) == PLAN["reference_archive_sha256"], "wrong frequency reference")
    tasks, prefixes, matched = base.schedule(), {}, set()
    selected = diagnostic.queries()

    def read_original(read, emit, **kwargs):
        def inspect(name, payload):
            i = int(Path(name).name.split(".")[0])
            t = tasks[i]
            if t["method"] != "gcm_krr" or t["split"] != PLAN["split"] or t["omega"] not in PLAN["omega"]:
                return
            record = archive.graph_payload(payload, i)
            g = t["graph_id"]
            prefixes[g, t["omega"]] = record["data_sha256"]
            if diagnostic.target(dict(t, alpha=.10)):
                truth = original.independent.targets(t["nodes"], record["arcs"])[0]
                r, = (r for r in record["searches"] if r["alpha"] == .10)
                lost = {(a, b): (z[0], p) for a, b, z, p in r["trace"]
                        if len(z) == 1 and (a, b) in truth and p > .10}
                expected = selected.get(g, {})
                require(lost.keys() == expected.keys() and all(
                    z == expected[xy][0] and abs(p - expected[xy][1]) <= 1e-12
                    for xy, (z, p) in lost.items()), "wrong earlier queries")
                matched.add(g)

        rows, _ = previous.transfer(read, inspect)
        return [dict(r, n=PLAN["prefix"]) for r in rows if r["split"] == PLAN["split"]
                and r["omega"] in PLAN["omega"] and r["alpha"] in PLAN["alpha"]]

    old = archive.verify_archive(path, read_original)
    require(len(old) == 384 and len(set(prefixes.values())) == 96 and matched == set(scores.graph_ids())
            and set(selected) <= matched, "missing original samples")
    return old, prefixes, selected


def check_marginal(answers, search):
    """Require identical HSIC inputs and decisions at all common thresholds."""
    count = 0
    for a, b, z, p in search["trace"]:
        if z or p is None:
            break
        prior = answers.setdefault((a, b), p)
        require(abs(prior-p) <= 1e-12 and all((prior > t) == (p > t) for t in PLAN["alpha"]),
                "different HSIC p-value or decision")
        count += 1
    require(count == 190 or search["status"] != "ok", "incomplete marginal step")
    return count


def transfer(read, emit, *, prefixes, selected, packing=False, results=None):
    code, manifest = study.source(), digest(study.MANIFEST)
    rows, follow, samples, checked = [], [], set(), Counter()
    current, method = None, None
    tasks = sorted(enumerate(study.schedule()), key=lambda it: tuple(
        it[1][k] for k in ("graph_id", "omega", "method", "alpha")))
    for i, task in tasks:
        name = f"size-graph/{i:04d}.json.gz"
        payload = read(name)
        record = archive.graph_payload(payload, i)
        r = record.pop("search")
        require(archive.version(record.pop("python")), "wrong interpreter")
        g, w = task["graph_id"], task["omega"]
        if current != (g, w):
            current, method, answers = (g, w), None, {}
            arcs, data = regenerate(task)
            prefix = ng.data_digest(data[:PLAN["prefix"]])
            require(prefix == prefixes.pop(current), "first 256 rows differ")
            checksum = ng.data_digest(data)
            samples.add(checksum)
            truth = original.independent.targets(task["nodes"], arcs)
        if method != task["method"]:
            method, shared = task["method"], {}
        expected = dict(shard=i, **task, arcs=arcs, data_sha256=checksum, prefix_sha256=prefix,
                        source=code, manifest=manifest, versions=ng.PINS)
        require(record == expected and r["alpha"] == task["alpha"], "changed sample, code or schedule")
        previous.validate_search(r)
        meta = {k: v for k, v in task.items() if k != "alpha"}
        row = original.trial(meta, r, truth, shared)
        checked["marginal_answers"] += check_marginal(answers, r)
        row["fp"] = len(r["edges"]) - row["retained"] if r["status"] == "ok" else None
        row.update(data_sha256=checksum, prefix_sha256=prefix)
        rows.append(row)
        if diagnostic.target(task):
            diagnostic_rows = diagnostic.retest(g, data, selected.pop(g, {}))
            follow.extend(diagnostic.join(diagnostic_rows, r))
        emit(name, payload)
    require(not prefixes and not selected and len(samples) == 96 and len(rows) == 384 and len(follow) == 694,
            "missing graph or diagnostic")
    checked.update(original_stopping_queries=len(follow), repeated_stopping_queries=sum(r["reached"] for r in follow))
    return rows, follow, checked


def verify_previous(contrasts):
    path = base.ROOT / "results/frequency/contrasts.csv"
    receipt = json.loads((path.parent / "summary.json").read_bytes())
    require(digest(path) == receipt["tables"][path.name], "changed original contrasts")
    with path.open(newline="") as f:
        prior = {(float(r["omega"]), float(r["alpha_kci"]), r["metric"]): r for r in csv.DictReader(f)
                 if r["rule"] == "fixed" and float(r["omega"]) in PLAN["omega"]
                 and float(r["alpha_kci"]) in PLAN["alpha"]}
    for r in contrasts:
        old = prior.pop((r["omega"], r["alpha"], r["metric"]))
        require(all(abs(r["difference_256"+suffix] - float(old[key])) <= 1e-12
                    for suffix, key in (("", "difference"), ("_lo", "conditional_lo"), ("_hi", "conditional_hi"))),
                "different paired difference or interval at n=256")
    require(not prior, "missing original contrast")


def main(raw, output, reference, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a new output directory")
    prior, prefixes, selected = references(reference)
    replay = partial(transfer, prefixes=prefixes, selected=selected)
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(study.schedule()), "wrong raw directory")
        rows, follow, checks = archive.pack_archive({"size-graph": raw}, pack, replay)
    else:
        if verify_dir is not None:
            receipt = json.loads((verify_dir / "summary.json").read_bytes())
            require(digest(raw) == receipt["archive_sha256"], "wrong size comparison archive")
        rows, follow, checks = archive.verify_archive(raw, replay)
        pack = raw
    tables = dict(trials=rows, stopping=follow, transitions=list(diagnostic.summarize(follow)),
                  **scores.analyze(prior + rows))
    verify_previous(tables["contrasts"])
    output.mkdir(parents=True)
    for k, table in tables.items():
        write(output / f"{k}.csv", table)
    deps = (diagnostic, diagnostic.probes, scores, scores.fixed_alpha, scores.base, previous,
            previous.scores, original, original.independent, archive)
    analysis = sha256((digest(Path(__file__)) + "".join(digest(Path(m.__file__)) for m in deps)).encode())
    report = dict(archive_sha256=digest(pack), reference_sha256=digest(reference), source=study.source(),
                  manifest=digest(study.MANIFEST), signals=digest(diagnostic.SIGNALS), analysis=analysis.hexdigest(),
                  datasets=96, searches=len(rows), reference_searches=len(prior), checks=checks,
                  calls=sum(r["queries"] for r in rows), status=Counter(r["status"] for r in rows),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output / "summary.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 6, "incomplete sample size replay")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
