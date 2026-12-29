"""Retest the same 694 single-condition GCM queries independently of the new searches."""
import argparse
import csv
import json
from pathlib import Path

from extension import nonlinear_probes as probes, size_graph as study
from extension.kci_dimension_summary import write
from extension.size_graph import PLAN, base
from extension.summarize_networks import digest, require


SIGNALS = base.ROOT / "results/residual-signal/signals.csv"


def queries():
    receipt = json.loads((SIGNALS.parent / "summary.json").read_bytes())
    require(digest(SIGNALS) == receipt["tables"][SIGNALS.name], "wrong prior estimates")
    selected = {}
    with SIGNALS.open(newline="") as f:
        for r in csv.DictReader(f):
            if r["group"] == "removed":
                g, x, y, z = (int(r[k]) for k in ("graph", "x", "y", "z"))
                pairs = selected.setdefault(g, {})
                require((x, y) not in pairs and float(r["p"]) > .10, "invalid stopping query")
                pairs[x, y] = (z, float(r["p"]), float(r["signal_8"]))
    require(sum(map(len, selected.values())) == 694, "missing stopping queries")
    return selected


def target(task):
    return (task["method"] == "gcm_krr" and task["omega"] == 1.6
            and task["split"] == PLAN["split"] and task["alpha"] == .10)


def compare(estimate, actual):
    require(abs(estimate - actual) <= probes.TOLERANCE and (estimate > .10) == (actual > .10),
            "different GCM p-value or decision")


def retest(g, data, pairs):
    """Use an explicitly centered kernel and a direct solve for both sample sizes."""
    rows = []
    for (x, y), (z, old, signal) in sorted(pairs.items()):
        sample = data[:, [x, y, z]]
        compare(probes.reference("gcm_krr", sample[:PLAN["prefix"]], None), old)
        new = probes.reference("gcm_krr", sample, None)
        require(0 <= new <= 1, "invalid GCM reference")
        rows.append(dict(graph_id=g, x=x, y=y, z=z, signal_256=signal, p_256=old,
                         p_1024=new, reject_1024=int(new <= .10)))
    return rows


def join(rows, search):
    """Separate a change in a fixed query from a change in the search path."""
    actual = {(a, b, z[0]): p for a, b, z, p in search["trace"] if len(z) == 1 and p is not None}
    complete = search["status"] == "ok"
    removed = {(a, b): len(z) for a, b, z in search.get("separators", [])}
    edges = set(map(tuple, search.get("edges", [])))
    for r in rows:
        xy = r["x"], r["y"]
        same = actual.get((*xy, r["z"]))
        if same is not None:
            compare(r["p_1024"], same)
        if complete:
            require((xy in removed) != (xy in edges), "inconsistent edge outcome")
            if same is not None and same > .10:
                require(removed[xy] == 1, "wrong first separator")
        yield dict(r, p_1024=round(r["p_1024"], 6), reached=int(same is not None),
                   recorded_p=same, complete=int(complete), removed_order=removed.get(xy),
                   survived_order_one=int(xy not in removed or removed[xy] > 1) if complete else None,
                   retained=int(xy in edges) if complete else None)


def summarize(rows):
    for label in ("all", "below_1", "at_least_1"):
        subset = [r for r in rows if label == "all" or (abs(r["signal_256"]) < 1) == (label == "below_1")]
        result = dict(absolute_signal=label, count=len(subset), reject_fixed=sum(r["reject_1024"] for r in subset))
        if rows and "reached" in rows[0]:
            result.update(reached=sum(r["reached"] for r in subset),
                          reached_and_rejected=sum(r["reached"] * r["reject_1024"] for r in subset),
                          complete=sum(r["complete"] for r in subset),
                          survived_order_one=sum(r["survived_order_one"] or 0 for r in subset),
                          retained=sum(r["retained"] or 0 for r in subset))
        yield result


def run(output):
    require(not output.exists(), "choose a fresh directory")
    earlier, rows = queries(), []
    for task in filter(target, study.schedule()):
        g = task["graph_id"]
        rows.extend(retest(g, study.population(task)[1], earlier.pop(g, {})))
    require(not earlier and len(rows) == 694, "unmatched graph")
    output.mkdir(parents=True)
    write(output / "retest.csv", rows)
    print(list(summarize(rows)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(**vars(parser.parse_args()))
