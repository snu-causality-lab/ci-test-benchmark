"""Replay three procedures on the same graphs and check their adaptive CI queries."""
import argparse
from collections import Counter, defaultdict
import csv
from functools import lru_cache, partial
from hashlib import sha256
import json
from pathlib import Path

from ci_benchmark.graph import _d_separated
from extension import balanced_graph as study, balanced_graph_scores as scores
from extension import check_kci_dimension as independent, size_graph_summary as prior
from extension.frequency_summary import archive, original, write
from extension.replay_selection import compare
from extension.size_graph import base, ng
from extension.summarize_networks import digest, require


PLAN = study.PLAN
PRIOR = base.ROOT / "results/frequency/size"


def oracle(nodes, edges):
    """Check Bayes-ball against ancestral moralization once per distinct query and graph."""
    separate = ng.layers.d_separation(nodes, edges)

    @lru_cache(maxsize=None)
    def checked(i, j, z):
        answer = separate(i, j, z)
        require(answer == _d_separated(edges, i, j, z), "different d-separation answers")
        return answer

    return checked


class Checks:
    def __init__(self):
        self.structure = {}
        self.oracles = {}
        self.digests = {}
        self.marginal = defaultdict(dict)
        self.paths = defaultdict(dict)
        self.checked = Counter()

    def inspect(self, n, task, arcs, fingerprint, r):
        g, w, method = task["graph_id"], task["omega"], task["method"]
        if task["split"] != PLAN["split"] or w not in PLAN["omega"] or r["alpha"] not in PLAN["alpha"]:
            return
        edges = frozenset((i, j) for i, j, _ in arcs)
        if g not in self.structure:
            self.structure[g] = arcs
            self.oracles[g] = oracle(task["nodes"], edges)
        require(self.structure[g] == arcs, "changed weighted graph")
        key = n, w, g
        require(self.digests.setdefault(key, fingerprint) == fingerprint, "changed sample")
        screen = self.marginal[key]
        if method == scores.BALANCED:
            require(len(screen) == 190, "incomplete prior marginal reference")
        self.checked[method] += prior.check_marginal(screen, r)
        panel = self.paths[n, w, r["alpha"], g]
        require(method not in panel, "duplicate search path")
        skeleton = {tuple(sorted(e)) for e in edges}
        panel[method] = scores.classify(r, skeleton, self.oracles[g])

    def report(self):
        require(len(self.paths) == 384 and len(self.oracles) == 48 and len(set(self.digests.values())) == 192,
                "missing graph checks")
        return dict(marginal_answers=self.checked,
                    distinct_structural_queries=sum(o.cache_info().misses for o in self.oracles.values()))


def references(reference, size_archive, checks):
    """Verify both release archives and retain only the matched evaluation rows."""
    require(digest(reference) == PLAN["reference_archive_sha256"] and digest(size_archive) == PLAN["size_archive_sha256"],
            "wrong graph archive")
    small_tasks = base.schedule()
    large_tasks = prior.study.schedule()

    def small(read, emit, **kwargs):
        def capture(name, payload):
            i = int(Path(name).name.split(".")[0])
            t = small_tasks[i]
            if (t["split"] != PLAN["split"] or t["omega"] not in PLAN["omega"]
                    or not set(t["thresholds"]).intersection(PLAN["alpha"])):
                return
            record = archive.graph_payload(payload, i)
            for r in record["searches"]:
                checks.inspect(PLAN["prefix"], t, record["arcs"], record["data_sha256"], r)

        rows, _ = prior.previous.transfer(read, capture)
        return [dict(r, n=PLAN["prefix"]) for r in rows if r["split"] == PLAN["split"]
                and r["omega"] in PLAN["omega"] and r["alpha"] in PLAN["alpha"]]

    def large(read, emit, **kwargs):
        def capture(name, payload):
            i = int(Path(name).name.split(".")[0])
            task = large_tasks[i]
            record = archive.graph_payload(payload, i)
            checks.inspect(task["n"], task, record["arcs"], record["data_sha256"], record["search"])

        prefixes = {(g, w): v for (n, w, g), v in checks.digests.items() if n == PLAN["prefix"]}
        rows, _, _ = prior.transfer(read, capture, prefixes=prefixes, selected=prior.diagnostic.queries())
        return rows

    rows = archive.verify_archive(reference, small) + archive.verify_archive(size_archive, large)
    require(len(rows) == 768 and all(r["status"] == "ok" for r in rows), "incomplete reference traces")
    return rows


def probes(task, data, search):
    """Check the first answer at each positive order on graph zero within each density."""
    seen = set()
    if task["rep"] == 0:
        for i, j, z, p in search["trace"]:
            if not z or len(z) in seen or p is None:
                continue
            args = data[:, i], data[:, j], data[:, z]
            expected = independent.gamma_tail(*independent.reference_product(args, 1., len(z)**-.5, 2.))
            independent.compare(p, expected, search["alpha"], 1e-7, (task["graph_id"], i, j, z))
            seen.add(len(z))
    return len(seen)


def transfer(read, emit, *, checks, packing=False, results=None):
    code, manifest = study.source(), digest(study.MANIFEST)
    rows, count = [], 0
    current = None
    tasks = sorted(enumerate(study.schedule()), key=lambda it: tuple(
        it[1][k] for k in ("graph_id", "omega", "n", "alpha")))
    for i, task in tasks:
        name = f"balanced-graph/{i:04d}.json.gz"
        payload = read(name)
        record = archive.graph_payload(payload, i)
        r = record.pop("search")
        require(archive.version(record.pop("python")), "wrong interpreter")
        g, w, n = task["graph_id"], task["omega"], task["n"]
        if current != (g, w, n):
            current, shared = (g, w, n), {}
            arcs, full = prior.regenerate(task)
            data = full[:n]
            fingerprint = ng.data_digest(data)
            prefix = ng.data_digest(data[:PLAN["prefix"]])
            require(fingerprint == checks.digests[n, w, g] and prefix == checks.digests[PLAN["prefix"], w, g],
                    "sample differs from the reference")
            truth = original.independent.targets(task["nodes"], arcs)
        expected = dict(shard=i, **task, arcs=arcs, data_sha256=fingerprint, prefix_sha256=prefix,
                        source=code, manifest=manifest, versions=ng.PINS)
        require(record == expected and r["alpha"] == task["alpha"], "changed sample, code or schedule")
        prior.previous.validate_search(r)
        row = original.trial({k: v for k, v in task.items() if k != "alpha"}, r, truth, shared)
        row["fp"] = len(r["edges"]) - row["retained"] if r["status"] == "ok" else None
        row.update(data_sha256=fingerprint, prefix_sha256=prefix)
        rows.append(row)
        checks.inspect(n, task, arcs, fingerprint, r)
        count += probes(task, data, r)
        emit(name, payload)
    require(len(rows) == 384, "incomplete balanced panel")
    return rows, count


def check_previous(tables):
    """Verify all 16 archived fixed rows and paired intervals at both sample sizes."""
    receipt = json.loads((PRIOR / "summary.json").read_bytes())

    def read(name):
        path = PRIOR / name
        require(receipt["tables"][name] == digest(path), "changed original comparison")
        with path.open(newline="") as stream:
            return list(csv.DictReader(stream))

    fixed = {(int(r["n"]), float(r["omega"]), float(r["alpha"]), r["method"]): r for r in read("fixed.csv")}
    prior_contrasts = {(n, float(r["omega"]), float(r["alpha"]), r["metric"]): r
                       for r in read("contrasts.csv") for n in PLAN["n"]}
    for r in tables["fixed"]:
        if r["method"] != scores.BALANCED:
            base_row = fixed.pop((r["n"], r["omega"], r["alpha"], r["method"]))
            require(all(str(r[k]) == v for k, v in base_row.items()), "changed archived scores")
    for r in tables["contrasts"]:
        if r["left"] == scores.EMPIRICAL:
            ref = prior_contrasts.pop((r["n"], r["omega"], r["alpha"], r["metric"]))
            require(all(abs(r["difference"+s] - float(ref[f"difference_{r['n']}"+s])) <= 1e-12
                        for s in ("", "_lo", "_hi")), "changed archived comparison")
    require(not fixed and not prior_contrasts, "missing reference results")


def main(raw, output, reference, size_archive, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a new output directory")
    checks = Checks()
    archived = references(reference, size_archive, checks)
    replay = partial(transfer, checks=checks)
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(study.schedule()), "wrong raw directory")
        rows, count = archive.pack_archive({"balanced-graph": raw}, pack, replay)
    else:
        if verify_dir is not None:
            receipt = json.loads((verify_dir / "summary.json").read_bytes())
            require(digest(raw) == receipt["archive_sha256"], "wrong balanced KCI archive")
        rows, count = archive.verify_archive(raw, replay)
        pack = raw
    tables = dict(trials=rows, **scores.analyze(archived, rows))
    check_previous(tables)
    tables.update(scores.diagnostics(checks.paths, tables["fixed"]))
    output.mkdir(parents=True)
    for k, table in tables.items():
        write(output / f"{k}.csv", table)
    deps = (scores, scores.prior, scores.prior.fixed_alpha, scores.prior.base, prior, prior.previous,
            prior.previous.scores, prior.diagnostic, prior.diagnostic.probes, independent, original,
            original.independent, archive)
    analysis = sha256((digest(Path(__file__)) + "".join(digest(Path(m.__file__)) for m in deps)).encode())
    report = dict(archive_sha256=digest(pack), reference_sha256=digest(reference), size_sha256=digest(size_archive),
                  source=study.source(), manifest=digest(study.MANIFEST), analysis=analysis.hexdigest(),
                  datasets=192, searches=len(rows), reference_searches=len(archived), kci_probes=count, **checks.report(),
                  calls=sum(r["queries"] for r in rows), status=Counter(r["status"] for r in rows),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output / "summary.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 7, "incomplete balanced KCI replay")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--size-archive", type=Path, required=True)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
