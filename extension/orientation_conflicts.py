"""Locate incompatible collider requests directly in the archived CI answers."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path

from extension import balanced_graph_summary as checks, frequency_orientation as study, paired_archive
from extension.frequency_orientation import PLAN, ROOT, edge, old
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require


ORIENTATION = ROOT/"orientation"
# Illustrate the first evaluation graph with the original .05 threshold.
EXAMPLE = (1024, .4, .05, "gcm_krr", 12)
FIELDS = ("n", "omega", "alpha", "method", "graph_id")


def truth(nodes, arcs):
    dag = frozenset((a, b) for a, b, _ in arcs)
    skeleton, colliders = old.targets(nodes, arcs)
    return nodes, dag, skeleton, colliders, checks.oracle(nodes, dag)


def inspect(search, target):
    """For each direction record every first separator that requests its arrowhead."""
    nodes, dag, actual, true_colliders, separate = target
    separators = {}
    for i, j, z, p in search["trace"]:
        require((i, j) not in separators and i < j and 0 <= p <= 1, "answer after first separator")
        if p > search["alpha"]:
            separators[i, j] = tuple(z), p
    require(sorted([i, j, list(z)] for (i, j), (z, _) in separators.items()) == sorted(search["separators"]),
            "different separator decisions")
    skeleton = set(combinations(range(nodes), 2)) - separators.keys()
    require(sorted(skeleton) == sorted(map(tuple, search["edges"])), "different final skeleton")
    requests, triples = defaultdict(list), set()
    unsupported = unsupported_empty = 0
    for (i, j), (z, p) in separators.items():
        for v in range(nodes):
            if v in z or edge(i, v) not in skeleton or edge(j, v) not in skeleton:
                continue
            triples.add((i, v, j))
            local = (i, j) not in actual and edge(i, v) in actual and edge(j, v) in actual
            dsep = separate(i, j, z)
            true_collider = (i, v, j) in true_colliders
            require(not (local and dsep) or true_collider, "noncollider path would remain open")
            unsupported += int(not dsep)
            unsupported_empty += int(not dsep and not z)
            for source, other in ((i, j), (j, i)):
                requests[source, v].append(dict(source=source, center=v, other=other, separator=json.dumps(z),
                                                 order=len(z), p=p, d_separated=dsep, local_skeleton=local,
                                                 true_collider=true_collider, true_arrow=(source, v) in dag))
    require(sorted(triples) == sorted(map(tuple, search["colliders"])), "different collider requests")
    witness, orders = [], Counter()
    correct = 0
    # An edge is contradictory by order k if each direction has at least one
    # request whose endpoint separator has size <= k. Keep the final skeleton.
    for i, j in sorted(skeleton):
        directions = requests.get((i, j)), requests.get((j, i))
        if not all(directions):
            continue
        correct += int(all(any(r["local_skeleton"] for r in group) for group in directions))
        pair = [min(group, key=lambda r: (r["order"], r["other"])) for group in directions]
        orders[max(r["order"] for r in pair)] += 1
        witness.extend(dict(edge_i=i, edge_j=j, **r) for r in pair)
    row = dict(exact=int(actual == skeleton), declarations=len(triples), d_connected=unsupported,
               d_connected_empty=unsupported_empty, conflicts=sum(orders.values()), empty=orders[0],
               through_1=orders[0]+orders[1], through_2=orders[0]+orders[1]+orders[2],
               correct_triples=correct)
    return row, witness


def load(archives):
    receipt = json.loads((ORIENTATION/"summary.json").read_bytes())
    table = ORIENTATION/"trials.csv"
    require(digest(table) == receipt["tables"][table.name], "changed orientation trials")
    with table.open(newline="") as f:
        expected = {(int(r["n"]), float(r["omega"]), float(r["alpha"]), r["method"], int(r["graph_id"])): r
                    for r in csv.DictReader(f)}
    rows, witness, targets, pins = [], [], {}, {}
    for name, version, directory, module, order in study.ARCHIVES:
        path = archives/f"{name}-v{version}.tar.gz"
        pins[path.name] = digest(path)
        parent = json.loads((ROOT/directory/"summary.json").read_bytes())
        require(pins[path.name] == parent["archive_sha256"] == receipt["archives"][path.name], "wrong archive")
        tasks = sorted(enumerate(module.schedule()), key=lambda it: tuple(
            it[1][k] for k in ("graph_id", "omega", *order)))

        def extract(read, emit, *, results=None):
            for index, task in tasks:
                member = f"{name}/{index:04d}.json.gz"
                payload = read(member)
                if task["split"] != PLAN["split"] or task["omega"] not in PLAN["omega"]:
                    continue
                record = paired_archive.graph_payload(payload, index)
                require(record["shard"] == index and all(record[k] == v for k, v in task.items()),
                        "unexpected search")
                g = task["graph_id"]
                if g not in targets:
                    targets[g] = record["arcs"], truth(task["nodes"], record["arcs"])
                arcs, target = targets[g]
                require(arcs == record["arcs"], "changed weighted graph")
                for result in record["searches"] if "searches" in record else [record["search"]]:
                    if result["alpha"] not in PLAN["alpha"]:
                        continue
                    key = task.get("n", PLAN["prefix"]), task["omega"], result["alpha"], task["method"], g
                    previous = expected.pop(key)
                    require(result["status"] == "ok" and task["density"] == previous["density"], "bad search")
                    meta = dict(zip(FIELDS, key, strict=True), density=task["density"])
                    c, pairs = inspect(result, target)
                    require(bool(c["conflicts"]) == bool(int(previous["collider_conflict"]))
                            and c["exact"] == int(int(previous["skeleton_shd"]) == 0)
                            and c["conflicts"] <= int(previous["conflicts"])
                            and (int(previous["meek_conflict"]) or c["conflicts"] == int(previous["conflicts"])),
                            "different initial conflicts or skeleton")
                    rows.append(dict(**meta, **c))
                    if key == EXAMPLE:
                        witness.extend(dict(**meta, member=member, **w) for w in pairs)

        paired_archive.verify_archive(path, extract)
    require(len(rows) == 1344 and len(targets) == 48 and not expected and witness,
            "missing conflict records or witness")
    return rows, witness, pins


def counts(rows):
    """Count searches and conflicting edges separately. Order thresholds are cumulative."""
    total = Counter()
    for r in rows:
        for field in ("declarations", "d_connected", "d_connected_empty"):
            total[field] += r[field]
        for field in ("conflicts", "empty", "through_1", "through_2", "correct_triples"):
            total[field+"_searches"] += int(r[field] > 0)
            total[field+"_edges"] += r[field]
        total["exact_skeletons"] += r["exact"]
        total["exact_with_conflict"] += int(r["exact"] and r["conflicts"] > 0)
    return dict(searches=len(rows), **total)


def main(archives, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output")
    rows, witness, pins = load(archives)
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in FIELDS[:-1])].append(r)
    fixed = [dict(zip(FIELDS[:-1], key, strict=True), **counts(group)) for key, group in sorted(groups.items())]
    require(len(fixed) == 28 and all(r["searches"] == 48 for r in fixed), "incomplete graph groups")
    output.mkdir(parents=True)
    for key, table in dict(trials=rows, fixed=fixed, witness=witness).items():
        write(output/f"{key}.csv", table)
    files = (study, old, paired_archive, checks, checks.ng.layers, study.graph)
    report = dict(archives=pins, analysis=digest(Path(__file__)), new_ci_calls=0,
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in files},
                  orientation_trials=digest(ORIENTATION/"trials.csv"), **counts(rows),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing conflict outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
