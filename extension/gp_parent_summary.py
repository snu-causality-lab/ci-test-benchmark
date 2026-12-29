"""Replay GP fitting with the previously released common-parent samples."""
import argparse
from collections import Counter
from itertools import product
import json
import math
from pathlib import Path

import numpy as np

from ci_benchmark.runner import data_digest
from extension import gp_parent as study, paired_archive as archive
from extension import shared_parent_summary as prior, shared_parent_scores as scores
from extension.frequency_summary import write
from extension.replay_selection import compare
from extension.shared_parent import PLAN, ROOT
from extension.summarize_networks import digest, require

GP = ("kci", "gp")
SETTINGS = [GP, ("kci", "empirical"), ("kci", "balanced_wide_1_gamma"),
            ("gcm_krr", "0.0001"), ("gcm_krr", "0.001"), ("gcm_krr", "cv")]


def validate(row, split, rep):
    fields = {"method", "setting", "seed", "status", "p", "cpu_s", "wall_s", "rss_mib",
              "warnings", "convergence", "warning_counts"}
    require(set(row) == fields and (row["method"], row["setting"]) == GP
            and row["seed"] == study.seed(split, rep), "wrong call or seed")
    p = row["p"]
    require((row["status"] == "ok" and type(p) is float and 0 <= p <= 1)
            or (row["status"] in study.gp.ERRORS and p is None), "wrong result")
    counts = row["warning_counts"]
    require(isinstance(counts, dict) and all(k.isidentifier() and type(v) is int and v > 0
                                             for k, v in counts.items())
            and row["warnings"] == sum(counts.values())
            and row["convergence"] == counts.get("ConvergenceWarning", 0), "inconsistent warnings")
    require(all(math.isfinite(row[k]) and row[k] >= 0 for k in ("wall_s", "cpu_s", "rss_mib"))
            and row["rss_mib"] > 0, "invalid cost")


def analyze(values):
    rng = np.random.default_rng(PLAN["bootstrap_seed"])
    indices = {s: rng.integers(n, size=(PLAN["bootstrap"], n)) for s, n in PLAN["counts"].items()}
    rates, contrasts, panel = [], [], {}
    for key in SETTINGS:
        ref = values[key]["reference"]
        calibration = scores.calibration(ref, indices["reference"])
        for split, rule in product(scores.EVALUATION, ("native", "matched")):
            meta = dict(method=key[0], setting=key[1], split=split, rule=rule)
            result = scores.rate(meta, values[key][split], indices[split], ref, calibration, 1)
            row = result[0]
            # The exact interval is pointwise. The GP native null is the primary endpoint.
            for side in ("lo", "hi"):
                row["exact_"+side] = row.pop("simultaneous_"+side)
            rates.append(row)
            panel[key, split, rule] = result
    for key, split, rule in product(SETTINGS[1:], scores.EVALUATION, ("native", "matched")):
        meta = dict(left="kci_gp", right="_".join(key), split=split, rule=rule)
        contrasts.append(scores.contrast(meta, panel[GP, split, rule], panel[key, split, rule],
                                         len(SETTINGS)-1))
    return rates, contrasts


def baseline(previous):
    pin = json.loads((ROOT/"results/shared-parent/summary.json").read_text())
    require(digest(previous) == pin["archive_sha256"], "wrong shared-parent archive")
    hashes = {}

    def transfer(read, emit, results=None):
        values = {key: {s: [] for s in PLAN["counts"]} for key in SETTINGS[1:]}
        for i, (split, start) in enumerate(study.schedule()):
            record = json.loads(read(f"shared-parent/{i:04d}.json"))
            for data in record["datasets"]:
                if (data["omega"], data["dz"]) != (1.6, 3):
                    continue
                rep = data["rep"]
                require((split, rep) not in hashes and start <= rep < start+25, "duplicate sample")
                hashes[split, rep] = data["data_sha256"]
                for call in data["calls"]:
                    key = (call["method"], call["setting"])
                    if key in values:
                        entries = values[key][split]
                        require(len(entries) == rep and call["status"] == "ok", "bad comparator")
                        entries.append(call["p"])
        require(len(hashes) == 3000 and len(set(hashes.values())) == 3000, "missing or reused samples")
        return {k: {s: np.array(v) for s, v in bank.items()} for k, bank in values.items()}

    return hashes, archive.verify_archive(previous, transfer)


def summarize(raw, previous, output, pack=None, verify_dir=None, probe=False):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output")
    hashes, values = baseline(previous)
    values[GP] = {s: np.full(n, np.nan) for s, n in PLAN["counts"].items()}
    rows, errors, notices = [], Counter(), Counter()
    code = study.source()

    def transfer(read, emit, *, packing=False, results=None):
        for i, (split, start) in enumerate(study.schedule()):
            name = f"gp-parent/{i:04d}.json"
            block = read(name)
            record = json.loads(block)
            datasets = record.pop("datasets")
            meta = study.payload(split, start, code)
            del meta["datasets"]
            require(record == meta, "unexpected environment or source")
            for rep, data in zip(range(start, start+25), datasets, strict=True):
                row, = data.pop("calls")
                sample = prior.reconstruct(split, rep, 1.6, 3)
                h = data_digest(*sample)
                require(data == dict(rep=rep, omega=1.6, dz=3, data_sha256=h)
                        and h == hashes.pop((split, rep)), "sample mismatch")
                validate(row, split, rep)
                if row["status"] == "ok":
                    values[GP][split][rep] = row["p"]
                else:
                    errors[row["status"]] += 1
                notices.update(row["warning_counts"])
                rows.append(dict(split=split, **row))
            emit(name, block)
        require(not hashes and len(rows) == 3000, "incomplete GP data")

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == 120, "unexpected input")
        archive.pack_archive({"gp-parent": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            pin = json.loads((verify_dir/"summary.json").read_text())
            require(digest(raw) == pin["archive_sha256"], "incorrect published GP archive")
        archive.verify_archive(raw, transfer)
        pack = raw

    if probe:
        from causallearn.utils.KCI.KCI import KCI_CInd
        for split in PLAN["counts"]:
            x, y, z = prior.reconstruct(split, 0, 1.6, 3)
            np.random.seed(study.seed(split, 0) % 2**32)
            fit = KCI_CInd(est_width="empirical", use_gp=True, approx=True)
            p = fit.compute_pvalue(x[:, None], y[:, None], z)[0]
            prior.independent.compare(values[GP][split][0], p, .05, 1e-6, (split, 0))
        print("Matched a direct GP fit for each of four splits")

    rates, paired = analyze(values)
    costs = []
    for split in [*PLAN["counts"], "all"]:
        entries = [r for r in rows if split == "all" or split == r["split"]]
        cost = dict(split=split, scheduled=len(entries), completed=sum(r["status"] == "ok" for r in entries),
                    warned=sum(r["warnings"] > 0 for r in entries),
                    convergence=sum(r["convergence"] > 0 for r in entries),
                    max_worker_mib=max(r["rss_mib"] for r in entries))
        for key in ("cpu_s", "wall_s"):
            seconds = [r[key] for r in entries]
            cost["median_"+key] = np.median(seconds)
            cost["total_"+key] = sum(seconds)
        costs.append(cost)
    output.mkdir(parents=True)
    for key, table in (("rates", rates), ("paired", paired), ("costs", costs)):
        write(output/f"{key}.csv", table)
    report = dict(archive_sha256=digest(pack), shared_parent_sha256=digest(previous), source=code,
                  analysis=digest(Path(__file__)), dependencies={m.__name__: digest(Path(m.__file__))
                  for m in (prior, scores, archive)}, failures=errors, warnings=notices, calls=len(rows),
                  bootstrap=PLAN["bootstrap"], tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing GP table")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    parser.add_argument("--probe", action="store_true")
    summarize(**vars(parser.parse_args()))
