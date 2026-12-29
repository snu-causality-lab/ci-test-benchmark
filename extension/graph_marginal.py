"""Stratify the archived fixed nulls by marginal HSIC on the same observations."""
import argparse
import csv
from itertools import combinations, product
import json
from pathlib import Path

import numpy as np

from ci_benchmark.graph import _d_separated
from extension import graph_settings_summary as parent
from extension.graph_settings_summary import ROOT, archive, fixed, scores, study, write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require


METHODS = scores.SEARCH_METHODS
IGNORE = "hsic_ignore_z"
OMEGA = (.4, 1.6)
ALPHA = (.05, .10)
SUBSETS = ("all", "flagged", "not_flagged")
TOTAL = scores.TOTALS["all"]


def match_hsic(reference, search, nodes):
    """Require every marginal answer and identical decisions at both thresholds."""
    trace = search["trace"]
    n = nodes*(nodes-1)//2
    require(search["status"] == "ok" and len(trace) >= n and all(r[2] for r in trace[n:]),
            "incomplete HSIC step")
    largest = 0.
    for pair, (a, b, z, p) in zip(combinations(range(nodes), 2), trace[:n], strict=True):
        require(not z and (a, b) == pair and p is not None and 0 <= p <= 1, "invalid HSIC query")
        prior = reference.setdefault(pair, p)
        largest = max(largest, abs(prior-p))
        require(largest <= 1e-12 and all((p <= t) == (prior <= t) for t in ALPHA), "different HSIC result")
    return largest


def check_bank(arcs, bank):
    """A positive-order first separator implies an open path before conditioning."""
    edges = {(i, j) for i, j, _ in arcs}
    for a, b, z, _ in bank:
        require(z and not _d_separated(edges, a, b, ()) and _d_separated(edges, a, b, z),
                "unexpected d-separation in the fixed bank")


def counts(p, hsic, alpha):
    require(p.shape == (len(hsic), len(METHODS)) and np.all((0 <= p) & (p <= 1)), "invalid fixed response")
    require(np.all((0 <= hsic) & (hsic <= 1)), "invalid HSIC answer")
    reject = {m: p[:, j] <= alpha for j, m in enumerate(METHODS)}
    flag = hsic <= alpha
    out = []
    for name, keep in zip(SUBSETS, (np.ones(len(hsic), bool), flag, ~flag), strict=True):
        row = dict(subset=name, scheduled=int(keep.sum()), hsic_ignore_z=int((flag & keep).sum()))
        row.update({m: int((v & keep).sum()) for m, v in reject.items()})
        for j, (a, b) in enumerate(study.PAIRS):
            row[f"left_only_{j}"] = int((keep & reject[a] & ~reject[b]).sum())
            row[f"right_only_{j}"] = int((keep & reject[b] & ~reject[a]).sum())
        out.append(row)
    return out


def load(archives, on_search=None):
    pins = {}

    def pinned(name, directory):
        path = archives/name
        receipt = json.loads((ROOT/directory/"summary.json").read_bytes())
        pins[name] = digest(path)
        require(pins[name] == receipt["archive_sha256"], "wrong archive")
        return path

    refs = fixed.references(pinned("graph-queries-v2.12.0.tar.gz", "queries"),
                            pinned("balanced-graph-v2.12.0.tar.gz", "balanced"))
    refs = {k: v for k, v in refs.items() if k[1] in OMEGA}
    for key, r in refs.items():
        r["key"] = key
        check_bank(r["arcs"], r["bank"])
        r.update(hsic={}, searches=set())
    discrepancies = []

    def screen(ref, method, search):
        key = method, search["alpha"]
        require(method in METHODS and key[1] in ALPHA and key not in ref["searches"], "duplicate search")
        ref["searches"].add(key)
        discrepancies.append(match_hsic(ref["hsic"], search, 20))
        if on_search is not None:
            on_search(*ref["key"], ref, method, search)

    def checked(task, record, i):
        ref = refs[task["graph_id"], task["omega"]]
        require(record["shard"] == i and all(record[k] == v for k, v in task.items())
                and record["data_sha256"] == ref["sample"] and record.get("arcs", ref["arcs"]) == ref["arcs"],
                "changed graph or sample")
        return ref

    def more_nulls(read, emit, **kwargs):
        for i, task in enumerate(study.prior.schedule()):
            raw = read(f"graph-nulls/{i:04d}.json")
            if task["omega"] not in OMEGA:
                continue
            record = json.loads(raw)
            ref = checked(task, record, i)
            for m in fixed.PLAN["methods"]:
                ref["answers"][m] = []
            for (q, m), r in zip(product(ref["bank"], fixed.PLAN["methods"]), record["rows"], strict=True):
                fixed.validate(r, q, m)
                ref["answers"][m].append(r["p"])

    archive.verify_archive(pinned("graph-nulls-v2.13.0.tar.gz", "nulls"), more_nulls)
    for tag, version, directory, module, order in (
        ("frequency", "2.9.0", "", study.base, ("method",)),
        ("balanced-graph", "2.12.0", "balanced", fixed.balanced, ("n", "alpha")),
        ("cv-graph", "2.13.0", "cv", parent.previous.study, ("alpha",)),
    ):
        def earlier(read, emit, **kwargs):
            tasks = sorted(enumerate(module.schedule()), key=lambda it: tuple(
                it[1][k] for k in ("graph_id", "omega", *order)))
            for i, t in tasks:
                raw = read(f"{tag}/{i:04d}.json.gz")
                if not parent.previous.selected(t):
                    continue
                record = archive.graph_payload(raw, i)
                ref = checked(t, record, i)
                for r in record["searches"] if tag == "frequency" else [record["search"]]:
                    if r["alpha"] in ALPHA:
                        screen(ref, t["method"], r)
        archive.verify_archive(pinned(f"{tag}-v{version}.tar.gz", directory), earlier)

    def settings(read, emit, **kwargs):
        for i, t in enumerate(study.schedule()):
            raw = read(f"graph-settings/{i:04d}.json.gz")
            if t["omega"] not in OMEGA:
                continue
            record = archive.graph_payload(raw, i)
            ref = checked(t, record, i)
            for m, s in zip(study.order(t), record["settings"], strict=True):
                require(s["method"] == m, "changed configuration")
                for q, r in zip(ref["bank"], s["calls"], strict=True):
                    parent.validate(q, r)
                ref["answers"][m] = [r["p"] for r in s["calls"]]
                for search in s["searches"]:
                    screen(ref, m, search)

    archive.verify_archive(pinned("graph-settings-v2.15.0.tar.gz", "settings"), settings)
    rows = []
    strata, _ = scores.design()
    for (g, w), ref in sorted(refs.items()):
        require(ref["searches"] == set(product(METHODS, ALPHA)) and len(ref["hsic"]) == 190,
                "missing HSIC comparison")
        hsic = np.array([ref["hsic"][a, b] for a, b, _, _ in ref["bank"]])
        p = np.array([ref["answers"][m] for m in METHODS], dtype=float).T
        for a in ALPHA:
            rows.extend(dict(graph_id=g, density=strata[g], omega=w, alpha=a, **r) for r in counts(p, hsic, a))
    queries = sum(len(ref["bank"]) for ref in refs.values())
    require(len(refs) == 96 and len(discrepancies) == 1920 and queries == 2*TOTAL, "incomplete panel")
    return rows, dict(archives=pins, searches=len(discrepancies), hsic_calls=len(discrepancies)*190,
                      unique_hsic=len(refs)*190, max_hsic_delta=max(discrepancies),
                      marginally_d_connected=queries, fixed_answers=queries*len(METHODS), new_ci_calls=0)


def analyze(rows):
    strata, draws = scores.design()
    index = {(r["omega"], r["alpha"], r["subset"], r["graph_id"]): r for r in rows}
    require(len(index) == len(rows), "duplicate graph")
    rates, contrasts, arrays = [], [], []
    for w, a, subset in product(OMEGA, ALPHA, SUBSETS):
        group = [index.pop((w, a, subset, g)) for g in strata]
        require([r["density"] for r in group] == list(strata.values()), "changed density order")

        def column(k):
            return np.array([r[k] for r in group])

        n = column("scheduled")
        require(subset != "all" or int(n.sum()) == TOTAL, "different fixed bank")
        meta = dict(n=256, omega=w, alpha=a, subset=subset, graphs=int((n > 0).sum()), scheduled=int(n.sum()))
        for m in (IGNORE, *METHODS):
            k = column(m)
            point, samples = scores.ratio(k, n, draws)
            lo, hi = scores.interval(samples)
            rates.append(dict(meta, method=m, rejected=int(k.sum()), rate=point, lo=lo, hi=hi))
        for j, (left, right) in enumerate(study.PAIRS):
            x, y = column(f"left_only_{j}"), column(f"right_only_{j}")
            require(np.array_equal(x-y, column(left)-column(right)), "unpaired rejection counts")
            point, samples = scores.ratio(x-y, n, draws)
            lo, hi = scores.interval(samples)
            contrasts.append(dict(meta, left=left, right=right, left_only=int(x.sum()), right_only=int(y.sum()),
                                  difference=point, lo=lo, hi=hi))
            arrays.append(samples)
    require(not index and len(contrasts) == 60, "changed comparison list")
    fixed.bands(contrasts, arrays)
    return dict(graphs=rows, rates=rates, contrasts=contrasts)


def main(archives, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh directory")
    rows, report = load(archives)
    tables = analyze(rows)
    path = ROOT/"settings/nulls.csv"
    require(digest(path) == json.loads((path.parent/"summary.json").read_bytes())["tables"][path.name],
            "changed previous totals")
    with path.open(newline="") as f:
        previous = {(float(r["omega"]), r["method"]): int(r["rejected"]) for r in csv.DictReader(f)
                    if r["subset"] == "all" and float(r["omega"]) in OMEGA and r["method"] in METHODS}
    for r in tables["rates"]:
        if r["subset"] == "all" and r["alpha"] == .05 and r["method"] in METHODS:
            require(previous.pop((r["omega"], r["method"])) == r["rejected"], "changed rejection total")
    require(not previous, "missing previous totals")
    output.mkdir(parents=True)
    for name, table in tables.items():
        write(output/f"{name}.csv", table)
    report.update(bootstrap=4000, analysis=digest(Path(__file__)), reference=digest(path),
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in (
                      archive, parent, parent.previous, study, fixed, fixed.old, fixed.bootstrap, scores)},
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "incomplete marginal outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
