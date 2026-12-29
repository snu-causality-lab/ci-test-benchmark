"""Compare five procedures on identical, structurally determined graph nulls."""
import argparse
from collections import Counter, defaultdict
import csv
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from extension import check_kci_dimension as independent, cv_graph_summary as cv_checks
from extension import frequency_summary as prior, graph_nulls as study, graph_queries_summary as old
from extension import nonlinear_graphs_summary as bootstrap, paired_archive as archive
from extension.graph_nulls import PLAN, GCM, KCI, balanced, base, cv, ng
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require

METHODS = PLAN["methods"] + PLAN["paired_reference"] + [PLAN["additional_reference"]]
PAIRS = list(zip(PLAN["methods"], PLAN["paired_reference"], strict=True))
ALPHA = PLAN["alpha"]


def references(queries, searches):
    """Verify both release archives and align each answer with its graph and observations."""
    require(digest(queries) == PLAN["query_archive"] and digest(searches) == PLAN["balanced_archive"],
            "wrong reference archive")
    refs = {}
    banks = {}

    def fixed(read, emit, *, results=None):
        for i, task in enumerate(study.queries.schedule()):
            payload = read(f"graph-queries/{i:04d}.json")
            if task["split"] != PLAN["split"]:
                continue
            g, w, method = task["graph_id"], task["omega"], task["method"]
            if (g, w) not in refs:
                arcs, fingerprint = prior.regenerate(task)
                if g not in banks:
                    banks[g] = arcs, list(study.nulls(task, arcs))
                require(arcs == banks[g][0], "graph changed across frequencies")
                refs[g, w] = dict(arcs=arcs, sample=fingerprint, bank=banks[g][1], answers={}, trace=defaultdict(list))
            ref = refs[g, w]
            record = json.loads(payload)
            require(all(record[k] == v for k, v in task.items()) and ref["sample"] == record["data_sha256"]
                    and method not in ref["answers"], "changed fixed query reference")
            rows = [r for r in record["rows"] if r["null"]]
            for row, (a, b, z, _) in zip(rows, ref["bank"], strict=True):
                old.validate(row, (a, b, z, True), {})
            ref["answers"][method] = [r["p"] for r in rows]

    def traces(read, emit, *, results=None):
        tasks = sorted(enumerate(balanced.schedule()), key=lambda it: tuple(
            it[1][k] for k in ("graph_id", "omega", "n", "alpha")))
        for i, task in tasks:
            payload = read(f"balanced-graph/{i:04d}.json.gz")
            if task["n"] != PLAN["n"]:
                continue
            ref = refs[task["graph_id"], task["omega"]]
            record = archive.graph_payload(payload, i)
            r = record["search"]
            require(all(record[k] == v for k, v in task.items()) and record["arcs"] == ref["arcs"]
                    and record["data_sha256"] == ref["sample"] and r["status"] == "ok"
                    and r["alpha"] == task["alpha"], "changed balanced search")
            questions = {q[:3] for q in ref["bank"]}
            for a, b, z, p in r["trace"]:
                key = a, b, tuple(z)
                if key in questions:
                    ref["trace"][key].append((r["alpha"], p))

    archive.verify_archive(queries, fixed)
    archive.verify_archive(searches, traces)
    require(len(banks) == 48 and len(refs) == len({r["sample"] for r in refs.values()}) == 144,
            "missing or repeated graph sample")
    return refs


def validate(row, question, method):
    a, b, z, common = question
    p, status, choice = row["p"], row["status"], row["choice"]
    require((status == "ok" and type(p) is float and 0 <= p <= 1)
            or (status in study.queries.ERRORS and p is None), "invalid outcome")
    if method == GCM and status == "ok":
        require(isinstance(choice, list) and len(choice) == 2
                and all(type(c) is int and 0 <= c < len(cv.PENALTIES) for c in choice), "bad penalty choice")
    else:
        require(choice is None, "unexpected penalty choice")
    require(all(type(row[k]) is float and np.isfinite(row[k]) and row[k] >= 0
                for k in ("wall_s", "cpu_s", "peak_mib"))
            and type(row["warnings"]) is int and row["warnings"] >= 0, "invalid resources")
    expected = dict(a=a, b=b, z=z, common=common, method=method, status=status, p=p, choice=choice,
                    wall_s=row["wall_s"], cpu_s=row["cpu_s"], warnings=row["warnings"], peak_mib=row["peak_mib"])
    require(json.dumps(row) == json.dumps(expected), "unexpected question or fields")


def probe(data, gid, question, method, p):
    a, b, z, _ = question
    args = data[:, a], data[:, b], data[:, z]
    if method == KCI:
        expected = independent.gamma_tail(*independent.reference_product(args, 1., len(z)**-.5, 2.))
    else:
        expected = cv_checks.cv_probe(*args, gid)
    return independent.compare(p, expected, ALPHA, 1e-7, (method, gid, a, b, z))


def count(x):
    complete, reject = np.isfinite(x), x <= ALPHA
    c = dict(scheduled=len(x))
    for i, m in enumerate(METHODS):
        c[m+"_completed"] = int(complete[:, i].sum())
        c[m+"_rejected"] = int(reject[:, i].sum())
    for left, right in PAIRS:
        i, j = METHODS.index(left), METHODS.index(right)
        paired = complete[:, i] & complete[:, j]
        c[left+"_pairs"] = int(paired.sum())
        c[left+"_only"] = int((paired & reject[:, i] & ~reject[:, j]).sum())
        c[right+"_only"] = int((paired & reject[:, j] & ~reject[:, i]).sum())
    return c


def transfer(read, emit, *, refs, packing=False, results=None):
    graphs, costs, errors, probes = [], defaultdict(list), Counter(), defaultdict(list)
    matches, distinct, delta, missed = Counter(), 0, 0., 0
    code = study.source()
    for i, task in enumerate(study.schedule()):
        name = f"graph-nulls/{i:04d}.json"
        payload = read(name)
        rows = json.loads(payload)["rows"]
        g, w = task["graph_id"], task["omega"]
        ref = refs.pop((g, w))
        expected = dict(shard=i, **task, source=code, data_sha256=ref["sample"], versions=ng.PINS,
                        fold_seed=cv.fold_seed(g), rows=rows)
        bank = ref["bank"]
        require(json.dumps(expected).encode() == payload and len(rows) == 2*len(bank), "bad null record")
        seen = set()
        if task["rep"] == 0:
            _, data = base.population(task)
            require(ng.data_digest(data) == ref["sample"], "probe data changed")
        trials, answers = iter(rows), ref["answers"]
        for m in PLAN["methods"]:
            answers[m] = []
        for q in bank:
            for m in PLAN["methods"]:
                r = next(trials)
                validate(r, q, m)
                p = r["p"]
                answers[m].append(p)
                costs[w, m].append(r)
                if p is None:
                    errors[r["status"]] += 1
                elif task["rep"] == 0 and (m, len(q[2])) not in seen:
                    probes[m].append(probe(data, g, q, m, p))
                    seen.add((m, len(q[2])))
                if m == KCI and q[:3] in ref["trace"]:
                    distinct += 1
                    for alpha, previous in ref["trace"][q[:3]]:
                        if p is None:
                            missed += 1
                        else:
                            delta = max(delta, independent.compare(p, previous, alpha, 1e-7, (g, w, q)))
                            matches[alpha] += 1
        matrix = np.array([answers[m] for m in METHODS], float).T
        orders = np.array([len(q[2]) for q in bank])
        common = np.array([bool(q[3]) for q in bank])
        for subset, mask in (("all", orders > 0), ("common_parent", common)):
            for order in [0, *PLAN["orders"]]:
                selected = mask & (orders == order) if order else mask
                graphs.append(dict(graph_id=g, density=task["density"], omega=w, subset=subset,
                                   order=order or "all", **count(matrix[selected])))
        emit(name, payload)
    require(not refs, "missing graph tasks")
    checks = dict(failures=errors, matched_by_alpha=matches, distinct_overlaps=distinct, missed_overlaps=missed,
                  max_overlap_delta=delta, probes={m: dict(count=len(v), max_delta=max(v)) for m, v in probes.items()})
    resources = []
    for (w, method), group in sorted(costs.items()):
        choices = [r["choice"] for r in group if r["choice"] is not None]
        resources.append(dict(omega=w, method=method, calls=len(group), failures=sum(r["p"] is None for r in group),
                              warnings=sum(r["warnings"] for r in group), peak_mib=max(r["peak_mib"] for r in group),
                              **{k: sum(r[k] for r in group) for k in ("wall_s", "cpu_s")},
                              **{f"{axis}_{p}": sum(c[j] == i for c in choices) if method == GCM else None
                                 for j, axis in enumerate("xy") for i, p in enumerate(cv.PENALTIES)}))
    return graphs, resources, checks


def ratio(k, n, draws):
    """Query-weighted numerator and denominator totals on paired graph draws."""
    if not n.sum():
        return None, None
    point = float(k.sum()/n.sum())
    denominator = n[draws].sum(1)
    if not denominator.all():
        return point, None
    values = k[draws].sum(1)/denominator
    return point, values if np.ptp(values) > 0 else None


def bands(rows, arrays):
    """One max statistic per draw over all differences with estimable uncertainty."""
    deviations = []
    for row, draws in zip(rows, arrays, strict=True):
        row.update(se=None, simultaneous_lo=None, simultaneous_hi=None)
        if draws is not None:
            row["se"] = float(draws.std(ddof=1))
            deviations.append(abs(draws-row["difference"])/row["se"])
    if not deviations:
        return None
    critical = float(np.quantile(np.max(deviations, axis=0), .95))
    for row in rows:
        if row["se"] is not None:
            half = critical*row["se"]
            row.update(simultaneous_lo=max(-1., row["difference"]-half), simultaneous_hi=min(1., row["difference"]+half))
    return critical


def check_rates(rates):
    path = base.ROOT/"results/frequency/queries/rates.csv"
    receipt = json.loads(path.with_name("summary.json").read_bytes())
    require(digest(path) == receipt["tables"][path.name], "changed original rates")
    with path.open(newline="") as f:
        previous = {(float(r["omega"]), r["method"], r["order"]): r for r in csv.DictReader(f)
                    if r["label"] == "null" and r["split"] == PLAN["split"]}
    for row in rates:
        if row["subset"] == "all" and row["method"] in METHODS[2:]:
            old_row = previous.pop((row["omega"], row["method"], str(row["order"])))
            require(all(int(old_row[k]) == row[k] for k in ("scheduled", "completed", "rejected")),
                    "different original counts")
    require(not previous, "missing reference rates")


def analyze(graphs):
    tasks = list(ng.layers.schedule(ng.PLAN))
    ids = [i for i, t in enumerate(tasks) if t["split"] == PLAN["split"]]
    n = ng.PLAN["evaluation_per_density"]
    require([tasks[i]["density"] for i in ids] == [d for d in ng.PLAN["density"] for _ in range(n)],
            "wrong graph strata")
    draws = bootstrap.resamples(n, 2)
    groups = defaultdict(dict)
    for r in graphs:
        grouped = groups[r["omega"], r["subset"], r["order"]]
        g = r["graph_id"]
        require(g not in grouped and r["density"] == tasks[g]["density"], "duplicated or mislabeled graph")
        grouped[g] = r
    rates, contrasts, arrays = [], [], []
    expected = dict(zip(PLAN["orders"], PLAN["counts"], strict=True), all=sum(PLAN["counts"]))
    for (w, subset, order), group in groups.items():
        require(set(group) == set(ids), "incomplete graph group")

        def column(k):
            return np.array([group[i][k] for i in ids])

        scheduled = column("scheduled")
        total = int(scheduled.sum())
        if subset == "all":
            require(total == expected[order], "changed query count")
        support = {d+"_graphs": int(np.count_nonzero(scheduled[j*n:(j+1)*n]))
                   for j, d in enumerate(ng.PLAN["density"])}
        cell = dict(omega=w, subset=subset, order=order, scheduled=total, **support,
                    low_support=sum(support.values()) < 10)
        for method in METHODS:
            k, completed = column(method+"_rejected"), column(method+"_completed")
            rate, values = ratio(k, completed, draws)
            lo, hi = bootstrap.comparison(values) if values is not None else (None, None)
            hits, done = int(k.sum()), int(completed.sum())
            rates.append(dict(**cell, method=method, completed=done, rejected=hits, rate=rate, lo=lo, hi=hi,
                              worst_low=old.fraction(hits, total), worst_high=old.fraction(hits+total-done, total)))
        for left, right in PAIRS:
            a, b, pairs = column(left+"_only"), column(right+"_only"), column(left+"_pairs")
            complete = np.array_equal(pairs, scheduled)
            diff, values = ratio(a-b, pairs, draws) if complete else (None, None)
            lo, hi = bootstrap.comparison(values) if values is not None else (None, None)
            contrasts.append(dict(**cell, left=left, right=right, paired=int(pairs.sum()),
                                  left_only=int(a.sum()), right_only=int(b.sum()), difference=diff, lo=lo, hi=hi))
            arrays.append(values)
    require(len(contrasts) == 48, "missing planned comparisons")
    check_rates(rates)
    critical = bands(contrasts, arrays)
    return rates, contrasts, dict(critical=critical, estimable=sum(a is not None for a in arrays))


def main(raw, output, queries, balanced, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output")
    if verify_dir is not None:
        pin = json.loads((verify_dir/"summary.json").read_bytes())
        require(pack is None and digest(raw) == pin["archive_sha256"], "wrong null archive")
    process = partial(transfer, refs=references(queries, balanced))
    if pack is not None:
        require(len(list(raw.iterdir())) == 144, "wrong number of raw shards")
        graphs, costs, checks = archive.pack_archive({"graph-nulls": raw}, pack, process)
    else:
        graphs, costs, checks = archive.verify_archive(raw, process)
        pack = raw
    rates, contrasts, simultaneous = analyze(graphs)
    output.mkdir(parents=True)
    for name, table in dict(graphs=graphs, costs=costs, rates=rates, contrasts=contrasts).items():
        write(output/f"{name}.csv", table)
    deps = (study, bootstrap, archive, prior, independent, cv_checks, old)
    analysis = sha256((digest(Path(__file__))+"".join(digest(Path(m.__file__)) for m in deps)).encode()).hexdigest()
    report = dict(archive_sha256=digest(pack), source=study.source(), manifest=digest(study.MANIFEST),
                  analysis=analysis, queries_archive=digest(queries), balanced_archive=digest(balanced),
                  bootstrap=PLAN["bootstrap"], simultaneous=simultaneous, graphs=48, tasks=144,
                  calls=sum(r["calls"] for r in costs), **checks,
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 5, "missing graph null outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--balanced", type=Path, required=True)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
