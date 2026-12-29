"""Which archived network nulls need conditioning to block a marginal path?"""
import argparse
from collections import defaultdict
import csv
import gzip
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path

import numpy as np

from ci_benchmark import graph, runner
from extension import check_networks as check, network_truth, networks, summarize_networks as original
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require


ROOT = networks.ROOT / "results/networks"
MANIFEST = networks.ROOT / "suites/networks.json"
PLAN = json.loads(MANIFEST.read_bytes())
RECEIPT = json.loads((ROOT/"summary.json").read_bytes())
METHODS = sorted({m for panel in PLAN["panels"].values() for m in panel})
HEADER = ("case", "n", "rep", "index", "i", "j", "z", "types", "marginal_connected",
          "data_sha256", "constant_endpoint", "constant_z", "seed", "ignore_p", *METHODS)
REPEATS = 199
STREAM = "network-ignore-z-1"


def seed(name, n, rep, i, j):
    return runner.seed_for(PLAN["seed"], STREAM, name, n, rep, i, j)


def connected(edges, i, j, z):
    """Marginal d-connection means that the endpoints have a common ancestor, including themselves."""
    require(graph._d_separated(edges, i, j, z), "not a graph null")
    return not graph._d_separated(edges, i, j, ())


def statistics(x, shuffled, pair):
    """One fixed endpoint and rows of permuted second endpoints, observed first."""
    if pair == "cc":
        return np.abs((shuffled - shuffled[0].mean()) @ (x-x.mean()))
    _, codes, counts = np.unique(x, return_inverse=True, return_counts=True)
    k = len(counts)
    if pair == "nc":
        centered = shuffled - shuffled[0].mean()
        groups = codes + k*np.arange(len(shuffled))[:, None]
        sums = np.bincount(groups.ravel(), centered.ravel()).reshape(-1, k)
        return (sums**2/counts).sum(axis=1)
    require(pair == "nn", "bad endpoint types")
    _, values = np.unique(shuffled, return_inverse=True)
    levels = int(values.max())+1
    cells = levels*codes + values.reshape(shuffled.shape)
    # With both margins fixed this differs from G²/2 by a constant.
    offset = np.arange(len(shuffled))[:, None]*(k*levels)
    freq = np.bincount((cells+offset).ravel(), minlength=k*levels*len(shuffled))
    score = freq*np.log(np.maximum(freq, 1))
    return score.reshape(len(shuffled), -1).sum(axis=1)


def permutation(x, y, pair, key):
    if np.ptp(x) == 0 or np.ptp(y) == 0:
        return 1.
    if pair == "cn":
        x, y, pair = y, x, "nc"
    samples = np.empty((REPEATS+1, len(y)), float)
    samples[0] = y
    samples[1:] = np.random.default_rng(key).permuted(np.broadcast_to(y, samples[1:].shape), axis=1)
    scores = statistics(x, samples, pair)
    require(np.isfinite(scores).all(), "invalid marginal statistic")
    return (1+int(np.count_nonzero(scores[1:] >= scores[0]*(1-1e-12))))/(REPEATS+1)


def bank(name, models, design, truth):
    require((models/name).is_dir(), f"missing directed model for {name}")
    network = network_truth.Network(models/name)
    require([v.name for v in network.nodes] == truth["names"]
            and [v.kind for v in network.nodes] == truth["types"]
            and sorted(tuple(sorted(e)) for e in network.edges) == sorted(map(tuple, truth["graph"])),
            f"fitted model and archived skeleton differ for {name}")
    for k, (i, j, z, null) in enumerate(design["queries"]):
        if not null:
            continue
        flag = connected(network.edges, i, j, z)
        require(network.separated(i, j, z) and flag == (not network.separated(i, j, ()))
                and flag == bool(network.ancestor_sets[i] & network.ancestor_sets[j]), "inconsistent graph labels")
        types = "".join(truth["types"][v][0] for v in (i, j))
        yield k, i, j, z, types, int(flag)


def pack(truth, models, shards, data):
    """Validate original per-query responses, draw identities and input labels before adding marginal tests."""
    designs = check.load_designs(PLAN, truth, check.Tables(ROOT))
    trials, _, _, record = check.read_trials(PLAN, digest(MANIFEST), shards, designs)
    record["truth_hashes"] = {name: design["digest"] for name, design in designs.items()}
    require(all(RECEIPT[k] == v for k, v in record.items()), "wrong original archive")
    text = StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(HEADER)
    for case in PLAN["cases"]:
        name, methods = case["id"], PLAN["panels"][case["panel"]]
        metadata = check.read_json(truth/f"{name}.json")
        queries = list(bank(name, models, designs[name], metadata))
        schema = data/name/"schema.tsv"
        require(digest(schema) == RECEIPT["schema_sha256"][name], "schema mismatch")
        cards = networks.read_schema(schema, metadata)
        for n in PLAN["n"]:
            for rep in range(PLAN["replicates"]):
                x, constant, _ = networks.read_draw(data/name/f"n{n}-r{rep:02d}.bin", n, cards)
                fingerprint = runner.data_digest(x)
                rows = {m: trials[name, n, m][rep]["row"] for m in methods}
                require(all(r["data_sha256"] == fingerprint for r in rows.values()), "unmatched draw")
                controls = {}
                for k, i, j, z, types, flag in queries:
                    key = seed(name, n, rep, i, j)
                    if (i, j) not in controls:
                        controls[i, j] = permutation(x[:, i], x[:, j], types, key)
                    endpoint = int(constant[i] or constant[j])
                    dropped = sum(int(constant[v]) for v in z)
                    answers = {}
                    for m, r in rows.items():
                        q = r["fixed"]["queries"][k]
                        require(q["constant_endpoint"] == endpoint and q["constant_z"] == dropped,
                                "different constant columns")
                        answers[m] = q["p"] if q["status"] == "ok" else q["status"]
                    writer.writerow((name, n, rep, k, i, j, json.dumps(z), types, flag, fingerprint,
                                     endpoint, dropped, key, controls[i, j], *(answers.get(m, "") for m in METHODS)))
        print(name, "nulls", len(queries), "marginally connected", sum(q[-1] for q in queries), flush=True)
    out = BytesIO()
    with gzip.GzipFile("", "wb", fileobj=out, mtime=0) as f:
        f.write(text.getvalue().encode("ascii"))
    return out.getvalue()


def unpack(blob):
    rows = csv.DictReader(StringIO(gzip.decompress(blob).decode("ascii")))
    require(tuple(rows.fieldnames) == HEADER, "wrong adjustment archive header")
    banks, groups, fingerprints, controls = defaultdict(dict), {}, {}, {}
    panels = {c["id"]: PLAN["panels"][c["panel"]] for c in PLAN["cases"]}
    for row in rows:
        name = row["case"]
        n, rep, k, i, j, dropped, endpoint, flag = (int(row[field]) for field in
            ("n", "rep", "index", "i", "j", "constant_z", "constant_endpoint", "marginal_connected"))
        z = tuple(json.loads(row["z"]))
        types = row["types"]
        require(0 <= i < j and k >= 0 and tuple(sorted(set(z))) == z and 0 <= dropped <= len(z) <= 2
                and not set(z).intersection((i, j)) and flag in (0, 1) and (z or not flag)
                and endpoint in (0, 1) and types in ("cc", "cn", "nc", "nn"), "invalid null metadata")
        question = i, j, z, types, flag
        require(banks[name].setdefault(k, question) == question, "changed bank")
        sample = name, n, rep
        data_hash = row["data_sha256"]
        require(n in PLAN["n"] and rep in range(PLAN["replicates"]) and len(data_hash) == 64
                and fingerprints.setdefault(sample, data_hash) == data_hash, "wrong sample")
        p = float(row["ignore_p"])
        require(int(row["seed"]) == seed(*sample, i, j) and 0 < p <= 1 and (not endpoint or p == 1)
                and round(p*(REPEATS+1))/(REPEATS+1) == p
                and controls.setdefault((*sample, i, j), p) == p, "invalid or inconsistent control")
        key = *sample, k
        require(key not in groups, "repeated observation")
        answers = dict(ignore=p, constant_endpoint=endpoint, constant_z=int(dropped > 0))
        for m in METHODS:
            v = row[m]
            if m in panels[name]:
                answers[m] = np.nan if v in check.FAIL_FIXED else float(v)
                require(v in check.FAIL_FIXED or 0 <= answers[m] <= 1, "invalid CI p-value")
            else:
                require(not v, "unexpected method")
        groups[key] = answers
    expected = {(name, n, rep, k) for name in panels for n in PLAN["n"]
                for rep in range(PLAN["replicates"]) for k in banks[name]}
    require(set(banks) == set(panels) and set(groups) == expected and
            len(set(fingerprints.values())) == len(fingerprints) == RECEIPT["datasets"], "incomplete adjustment data")
    return banks, groups, len(controls)


def estimates(ci, ignored, draws):
    """Use the same whole-dataset resamples for numerator, denominator and control."""
    good = np.isfinite(ci)
    reject = ci <= PLAN["alpha"]
    marginal = ignored <= PLAN["alpha"]
    scheduled, valid = int(ci.size), int(good.sum())
    k, baseline = int(reject.sum()), int(marginal.sum())
    paired = int((good & marginal).sum())
    out = dict(scheduled=scheduled, valid=valid, rejected=k, ignore_rejected=baseline,
               ignore_paired=paired, ci_only=int((reject & ~marginal).sum()),
               ignore_only=int((good & marginal & ~reject).sum()),
               lower_bound=k/scheduled if scheduled else None,
               upper_bound=(k+scheduled-valid)/scheduled if scheduled else None)
    completed = good.sum(axis=1)
    for name, num, den in (("rate", reject.sum(axis=1), completed),
                           ("ignore_rate", marginal.sum(axis=1), np.full(len(ci), ci.shape[1])),
                           ("difference", reject.sum(axis=1)-(marginal & good).sum(axis=1), completed)):
        point = float(num.sum()/den.sum()) if den.sum() else None
        lo = hi = None
        if point is not None:
            totals = den[draws].sum(axis=1)
            if totals.min():
                values = num[draws].sum(axis=1)/totals
                if np.ptp(values) > 0:
                    lo, hi = np.quantile(values, [.025, .975])
        out.update({name: point, name+"_lo": lo, name+"_hi": hi})
    return out


def strata(bank):
    orders = np.array([len(q[2]) for q in bank])
    active = np.array([bool(q[4]) for q in bank])
    return dict(all=orders >= 0, nonempty=orders > 0, connected=active, separated=(orders > 0) & ~active,
                order_0=orders == 0, order_1=orders == 1, order_2=orders == 2,
                connected_1=active & (orders == 1), connected_2=active & (orders == 2))


def ranges(rows):
    by_method = defaultdict(list)
    for row in rows:
        for panel in (row["panel"], "all"):
            by_method[row["method"], panel, row["stratum"]].append(row)
    for (m, panel, group), values in sorted(by_method.items()):
        usable = [r for r in values if r["rate"] is not None]
        out = dict(method=m, panel=panel, stratum=group, cells=len(values), observed=len(usable),
                   networks=len({r["case"] for r in usable}), questions=sum(r["questions"] for r in values
                                                                        if r["n"] == PLAN["n"][0]))
        for col in ("scheduled", "valid", "rejected", "ignore_rejected", "ignore_paired"):
            out[col] = sum(r[col] for r in values)
        for field in ("rate", "ignore_rate"):
            for endpoint, order in (("min", min), ("max", max)):
                key = field+"_"+endpoint
                cell = order(usable, key=lambda r: r[field]) if usable else None
                out[key] = cell[field] if cell else None
                out[key+"_cell"] = f"{cell['case']}:{cell['n']}" if cell else None
        yield out


def analyze(blob):
    banks, groups, controls = unpack(blob)
    path = ROOT/"strata.csv"
    require(digest(path) == RECEIPT["tables"][path.name], "changed network strata")
    reference = {(r["case"], int(r["n"]), r["method"], int(r["value"])): r
                 for r in check.read_csv(path) if r["stratum"] == "order"}
    rows, questions = [], []
    reps = PLAN["replicates"]
    for case in PLAN["cases"]:
        name, panel = case["id"], case["panel"]
        bank = banks[name]
        for idx, (i, j, z, types, flag) in sorted(bank.items()):
            questions.append(dict(case=name, panel=panel, index=idx, i=i, j=j, z=json.dumps(z), order=len(z),
                                  types=types, marginal_connected=flag))
        masks = strata([bank[k] for k in sorted(bank)])
        for n in PLAN["n"]:
            sample = [[groups[name, n, rep, k] for k in sorted(bank)] for rep in range(reps)]
            rng = np.random.default_rng(runner.seed_for(PLAN["seed"], STREAM, "bootstrap", name, n))
            draws = rng.integers(reps, size=(PLAN["bootstrap"], reps))

            def matrix(field):
                return np.asarray([[r[field] for r in values] for values in sample], float)

            ignored, endpoint, dropped = map(matrix, ("ignore", "constant_endpoint", "constant_z"))
            for method in PLAN["panels"][panel]:
                ci = matrix(method)
                for label, mask in masks.items():
                    rates = estimates(ci[:, mask], ignored[:, mask], draws)
                    if label.startswith("order_") and mask.any():
                        old = reference.pop((name, n, method, int(label[-1])))
                        require(all(rates[a] == int(old[b]) for a, b in
                                    (("scheduled", "null_queries"), ("valid", "null_ok"),
                                     ("rejected", "null_rejections"))), "order counts changed")
                    rows.append(dict(case=name, panel=panel, n=n, method=method, stratum=label,
                                     questions=int(mask.sum()), constant_endpoint=int(endpoint[:, mask].sum()),
                                     constant_z=int(dropped[:, mask].sum()), **rates))
    require(not reference and sum(r["scheduled"] for r in rows if r["stratum"] == "all")*2
            == RECEIPT["scheduled_fixed_queries"], "incomplete fixed nulls")
    return dict(questions=questions, rates=rows, ranges=list(ranges(rows))), controls


def main(inputs, output, pack_path=None, replay=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output")
    require(digest(MANIFEST) == RECEIPT["plan_sha256"] and PLAN["alpha"] == .05 and PLAN["max_order"] == 2
            and digest(Path(original.__file__)) == RECEIPT["summary_code_sha256"], "network study changed")
    if replay is None:
        require(len(inputs) == 4 and pack_path is not None and not pack_path.exists() and verify_dir is None,
                "give truth, models, shards, data, output and a fresh --pack path")
        blob = pack(*inputs)
    else:
        require(not inputs and pack_path is None, "give --replay and a fresh output only")
        pin = check.read_json((verify_dir or ROOT/"adjustment")/"summary.json")
        require(digest(replay) == pin["archive_sha256"], "wrong adjustment archive")
        blob = replay.read_bytes()
    tables, controls = analyze(blob)
    output.mkdir(parents=True)
    for key, rows in tables.items():
        write(output/f"{key}.csv", rows)
    files = (graph, runner, networks, network_truth, check, original)
    report = dict(archive_sha256=sha256(blob).hexdigest(), original_summary=digest(ROOT/"summary.json"),
                  source=digest(Path(__file__)), manifest=digest(MANIFEST), queries=len(tables["questions"]),
                  marginal_connected=sum(r["marginal_connected"] for r in tables["questions"]),
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in files},
                  null_calls=RECEIPT["scheduled_fixed_queries"]//2, unique_controls=controls,
                  permutations=REPEATS, seed=PLAN["seed"], stream=STREAM, bootstrap=PLAN["bootstrap"],
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if pack_path is not None:
        with pack_path.open("xb") as f:
            f.write(blob)
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing network adjustment outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="*", help="original TRUTH MODELS SHARDS DATA")
    parser.add_argument("output", type=Path)
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    parser.add_argument("--pack", type=Path, dest="pack_path")
    main(**vars(parser.parse_args()))
