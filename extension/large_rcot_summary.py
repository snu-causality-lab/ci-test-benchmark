"""Replay large PC-Stable trials and compare paired adjacency F1 with a common marginal step."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import combinations, product
import json
from pathlib import Path
from statistics import median

import numpy as np

from extension import fixed_alpha, graph_settings_summary as adapter, large_rcot as study
from extension import size_graph_summary as prior
from extension.large_rcot import ALPHAS, METHODS, OMEGA, PRIOR, ng, size
from extension.replay_selection import compare
from extension.size_graph_summary import archive, original, previous, scores, write
from extension.summarize_networks import digest, require


HSIC = "hsic_only"
ALL = (*METHODS, "kci_causal_learn", "gcm_krr", HSIC)


def score(meta, ref, search, shared, checks):
    """Replay every query, including the stopping sets and all shared decisions across thresholds."""
    previous.validate_search(search)
    row = original.trial(meta, search, ref["truth"], shared)
    n = prior.check_marginal(ref["marginal"], search)
    kind = "rcot" if meta["method"] in METHODS else "reference"
    checks[kind+"_marginal"] += n
    checks[kind+"_searches"] += 1
    checks[kind+"_queries"] += row["queries"]
    row.update(fp=None, data_sha256=ref["sample"], prefix_sha256=ref["prefix"])
    if search["status"] == "ok":
        edges = set(map(tuple, search["edges"]))
        require(all(ref["marginal"][e] <= search["alpha"] for e in edges), "search added an adjacency")
        row["fp"] = len(edges)-row["retained"]
    return row


def baseline(task, ref, alpha):
    """Stop immediately after order zero, preserving the exact p <= alpha convention."""
    values = ref["marginal"]
    require(set(values) == set(combinations(range(task["nodes"]), 2)), "missing HSIC answer")
    found = {pair for pair, p in values.items() if p <= alpha}
    edges = ref["truth"][0]
    tp = len(found & edges)
    return dict(**task, method=HSIC, alpha=alpha, status="ok", queries=len(values),
                adj_f1=original.independent.f1(found, edges), collider_f1=None, true_edges=len(edges),
                retained=tp, lost_at_0=len(edges)-tp, lost_at_1=None, lost_at_2=None, lost_at_3=None,
                cpu_s=None, wall_s=None, rss_mib=None, warning_count=None, fp=len(found-edges),
                data_sha256=ref["sample"], prefix_sha256=ref["prefix"])


def repeats(shared):
    return sum(bool(k[2]) and len(v) == 2 for k, v in shared.items())


def references(path):
    require(digest(path) == study.REFERENCE, "wrong large reference archive")
    tasks = study.schedule()
    with (PRIOR/"trials.csv").open(newline="") as f:
        published = {(int(r["graph_id"]), r["method"], float(r["alpha"])): r for r in csv.DictReader(f)
                     if float(r["omega"]) == OMEGA}
    require(len(published) == 192, "missing original trials")
    refs, rows, checks = {}, [], Counter()
    source, manifest = size.source(), digest(size.MANIFEST)

    def collect(read, emit, **kwargs):
        # Follow the original packing order, including the unused low-frequency records.
        ordered = sorted(enumerate(size.schedule()), key=lambda it: tuple(
            it[1][k] for k in ("graph_id", "omega", "method", "alpha")))
        current, shared = None, {}
        for i, task in ordered:
            data = read(f"size-graph/{i:04d}.json.gz")
            if task["omega"] != OMEGA:
                continue
            record = archive.graph_payload(data, i)
            g, method, alpha = task["graph_id"], task["method"], task["alpha"]
            if g not in refs:
                arcs, x = prior.regenerate(task)
                sample, prefix = study.sample(task, x)
                refs[g] = dict(arcs=arcs, sample=sample, prefix=prefix, marginal={},
                               truth=original.independent.targets(task["nodes"], arcs))
            ref = refs[g]
            if current != (g, method):
                checks["reference_repeated_conditional"] += repeats(shared)
                current, shared = (g, method), {}
            search = record.pop("search")
            require(archive.version(record.pop("python")) and record == dict(
                shard=i, **task, arcs=ref["arcs"], data_sha256=ref["sample"], prefix_sha256=ref["prefix"],
                source=source, manifest=manifest, versions=ng.PINS), "changed reference sample or code")
            require(search["status"] == "ok" and search["alpha"] == alpha, "wrong reference search")
            row = score({k: v for k, v in task.items() if k != "alpha"}, ref, search, shared, checks)
            expected = published.pop((g, method, alpha))
            require(all(str(row[k]) == value for k, value in expected.items()), "changed published search")
            rows.append(row)
        checks["reference_repeated_conditional"] += repeats(shared)

    archive.verify_archive(path, collect)
    require(not published and len(refs) == len({r["sample"] for r in refs.values()}) == 48,
            "missing reference graphs")
    for task in tasks:
        rows.extend(baseline(task, refs[task["graph_id"]], a) for a in ALPHAS)
    return refs, rows, checks


def probes(task, method, search, data):
    seen = set()
    for a, b, z, p in search["trace"]:
        if z and p is not None and len(z) not in seen:
            expected = adapter.direct(method, data, (a, b, tuple(z), ()), task["graph_id"])
            adapter.previous.compare_p(p, expected, search["alpha"], 1e-7,
                                       (task["graph_id"], method, a, b, z))
            seen.add(len(z))
    return len(seen)


def analyze(rows):
    graphs = scores.graph_ids()
    index = {(r["graph_id"], r["method"], r["alpha"]): r for r in rows}
    require(len(index) == len(rows) and set(index) == set(product(graphs, ALL, ALPHAS)),
            "missing or duplicate graph search")
    tasks = list(ng.layers.schedule(ng.PLAN))
    n = ng.PLAN["evaluation_per_density"]
    require([tasks[g]["density"] for g in graphs] == [d for d in ng.PLAN["density"] for _ in range(n)],
            "wrong graph density order")
    draws = scores.base.resamples(n, 2)
    require(draws.shape == (4000, 48), "changed bootstrap design")
    comparison, contrasts, changes = [], [], []
    for alpha in ALPHAS:
        f1 = {}
        for m in ALL:
            group = [index[g, m, alpha] for g in graphs]
            good = [r for r in group if r["status"] == "ok"]
            f1[m] = np.array([r["adj_f1"] if r["status"] == "ok" else 0. for r in group])
            row = dict(alpha=alpha, method=m, **scores.interval(f1[m], draws, "adj_f1"),
                       scheduled=len(group), completed=len(good), failures=len(group)-len(good),
                       exact=sum(r["fp"] == 0 and r["retained"] == r["true_edges"] for r in good),
                       true_edges=sum(r["true_edges"] for r in good), tp=sum(r["retained"] for r in good),
                       fp=sum(r["fp"] for r in good), queries=sum(r["queries"] for r in group),
                       median_queries=median(r["queries"] for r in group))
            for k in ("cpu_s", "wall_s"):
                row["median_"+k] = median(r[k] for r in group) if m != HSIC else None
                row["total_"+k] = sum(r[k] for r in group) if m != HSIC else None
            row.update(max_worker_mib=max(r["rss_mib"] for r in group) if m != HSIC else None,
                       warnings=sum(r["warning_count"] for r in group) if m != HSIC else None)
            comparison.append(row)
        for left, right in combinations(ALL, 2):
            delta = f1[left]-f1[right]
            changes.append(delta)
            contrasts.append(dict(alpha=alpha, left=left, right=right, **scores.interval(delta, draws, "difference"),
                                  wins=int(sum(delta > 0)), ties=int(sum(delta == 0)), losses=int(sum(delta < 0))))
    _, lo, hi = fixed_alpha.bands(np.array(changes), draws)
    for row, lower, upper in zip(contrasts, lo, hi, strict=True):
        row.update(simultaneous_lo=lower, simultaneous_hi=upper)
    return dict(comparison=comparison, contrasts=contrasts,
                trials=[index[g, m, a] for g, a, m in product(graphs, ALPHAS, ALL)])


def summarize(raw, output, reference, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output directory")
    refs, rows, checks = references(reference)
    source, design = study.source(), digest(study.DESIGN)
    failures = Counter()

    def transfer(read, emit, *, packing=False, results=None):
        for i, task in enumerate(study.schedule()):
            name = f"large-rcot/{i:04d}.json.gz"
            payload = read(name)
            record = archive.graph_payload(payload, i)
            entries = record.pop("searches")
            g = task["graph_id"]
            ref = refs[g]
            require(archive.version(record.pop("python")) and record == dict(
                shard=i, **task, arcs=ref["arcs"], data_sha256=ref["sample"], prefix_sha256=ref["prefix"],
                source=source, design=design, versions=ng.PINS), "changed RCoT input or source")
            if task["rep"] == 0:
                _, data = size.population(task)
                require(ng.data_digest(data) == ref["sample"], "direct check sample differs")
            shared = defaultdict(dict)
            for (m, a), entry in zip(study.order(g), entries, strict=True):
                require(set(entry) == {"method", "search"} and entry["method"] == m
                        and entry["search"]["alpha"] == a, "wrong RCoT configuration")
                search = entry["search"]
                rows.append(score(dict(task, method=m), ref, search, shared[m], checks))
                if search["status"] != "ok":
                    failures[m+"_"+search.get("error", search["status"])] += 1
                if task["rep"] == 0:
                    checks["conditional_probes"] += probes(task, m, search, data)
            checks["rcot_repeated_conditional"] += sum(repeats(cache) for cache in shared.values())
            emit(name, payload)

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == 48, "wrong raw inputs")
        archive.pack_archive({"large-rcot": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            require(digest(raw) == json.loads((verify_dir/"summary.json").read_bytes())["archive_sha256"],
                    "wrong RCoT archive")
        archive.verify_archive(raw, transfer)
        pack = raw
    tables = analyze(rows)
    output.mkdir(parents=True)
    for name, table in tables.items():
        write(output/f"{name}.csv", table)
    deps = (adapter, adapter.previous, adapter.fixed.independent, prior, previous, original, original.independent,
            archive, scores, scores.base, fixed_alpha)
    report = dict(archive_sha256=digest(pack), reference_sha256=study.REFERENCE, source=source, design=design,
                  analysis=digest(Path(__file__)), dependencies={m.__name__: digest(Path(m.__file__)) for m in deps},
                  prior_trials=digest(PRIOR/"trials.csv"), checks=checks, failures=failures,
                  bootstrap=4000, simultaneous_contrasts=20, tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "incomplete replay")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
