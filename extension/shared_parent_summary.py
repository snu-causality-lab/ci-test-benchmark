"""Check the scheduled shared-parent calls, then replay counts, costs and uncertainty."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

import numpy as np

from ci_benchmark.runner import data_digest, seed_for
from extension import check_kci_dimension as independent, cv_graph_summary as cvcheck
from extension import shared_parent as study, shared_parent_scores as scores
from extension.frequency_summary import archive, write
from extension.replay_selection import compare
from extension.shared_parent import PLAN, SETTINGS
from extension.summarize_networks import digest, require


def reconstruct(split, rep, omega, dz):
    rng = np.random.default_rng(seed_for(PLAN["seed"], "data", split, rep))
    z = rng.standard_normal((3, PLAN["n"])).T
    u = rng.standard_normal(PLAN["n"])
    v = rng.standard_normal(PLAN["n"])
    a = z[:, 0]
    mu = .85 * (np.sin(omega*a) + .7*(np.cos(a)-np.exp(-.5)))
    rho = {"positive": .2, "negative": -.2, "reference": 0., "null": 0.}[split]
    return mu + u, mu + (rho*u + np.sqrt(1.-rho*rho)*v), z[:, :dz].copy()


def probe(method, setting, data, split, rep, p):
    key = (method, setting, split, rep)
    x, y, z = data
    if setting == "balanced_wide_1_gamma":
        alt = independent.reference_product(data, 1., z.shape[1]**-.5, 2.)
        expected = independent.gamma_tail(*alt)
    elif setting == "cv":
        expected = cvcheck.cv_probe(x, y, z, seed_for(PLAN["seed"], split, rep, "folds"))
    else:
        expected = study.evaluate(method, setting, data, split, rep)
    independent.compare(p, expected, .05, 1e-7 if setting == "balanced_wide_1_gamma" else 1e-10, key)


def validate(r, method, setting):
    require(set(r) == {"method", "setting", "status", "p", "wall_s", "cpu_s", "rss_mib", "warnings"}
            and (r["method"], r["setting"]) == (method, setting), "wrong method or setting")
    p = r["p"]
    require((r["status"] == "ok" and type(p) is float and 0 <= p <= 1)
            or (r["status"] in archive.ERRORS and p is None), "bad response")
    require(type(r["warnings"]) is int and r["warnings"] >= 0 and r["rss_mib"] > 0 and all(
        type(r[k]) is float and math.isfinite(r[k]) and r[k] >= 0 for k in ("cpu_s", "wall_s", "rss_mib")),
        "invalid resources")


def transfer(read, emit, *, packing=False, results=None):
    rows, hashes, probes = [], set(), Counter()
    code = study.source()
    for i, (split, start) in enumerate(study.schedule()):
        name = f"shared-parent/{i:04d}.json"
        raw = read(name)
        record = json.loads(raw)
        datasets = record.pop("datasets")
        meta = study.payload(split, start, code)
        del meta["datasets"]
        require(record == meta and archive.version(record["python"]), "changed source, split or environment")
        for (rep, (w, d)), dataset in zip(product(range(start, start+PLAN["block"]), study.CASES),
                                          datasets, strict=True):
            data = reconstruct(split, rep, w, d)
            h = data_digest(*data)
            calls = dataset.pop("calls")
            require(dataset == dict(rep=rep, omega=w, dz=d, data_sha256=h) and h not in hashes,
                    "incorrect or reused draw")
            hashes.add(h)
            order = np.random.default_rng(seed_for(PLAN["seed"], "order", split, rep, w, d))
            for j, r in zip(order.permutation(len(SETTINGS)), calls, strict=True):
                method, setting = SETTINGS[j]
                validate(r, method, setting)
                if rep == 0 and r["status"] == "ok":
                    probe(method, setting, data, split, rep, r["p"])
                    probes["independent" if setting in ("balanced_wide_1_gamma", "cv") else "repeat"] += 1
                rows.append(dict(split=split, rep=rep, omega=w, dz=d, **r))
        emit(name, raw)
    require(len(hashes) == 12000 and len(rows) == 276000, "incorrect schedule")
    return rows, probes


def summarize(raw, output, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output directory")
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(study.schedule()), "unexpected raw directory")
        rows, checks = archive.pack_archive({"shared-parent": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            pin = json.loads((verify_dir / "summary.json").read_bytes())
            require(digest(raw) == pin["archive_sha256"], "wrong archive")
        rows, checks = archive.verify_archive(raw, transfer)
        pack = raw
    tables = scores.analyze(rows)
    output.mkdir(parents=True)
    for key, table in tables.items():
        write(output/f"{key}.csv", table)
    inputs = [Path(__file__), *(Path(m.__file__) for m in (scores, archive, independent, cvcheck))]
    code = sha256("".join(map(digest, inputs)).encode()).hexdigest()
    report = dict(archive_sha256=digest(pack), source=study.source(), analysis=code,
                  manifest=digest(study.MANIFEST), datasets=12000, calls=len(rows), probes=checks,
                  failures=Counter(r["status"] for r in rows if r["status"] != "ok"),
                  warnings=sum(r["warnings"] > 0 for r in rows), bootstrap=PLAN["bootstrap"],
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing shared-parent output")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    summarize(**vars(parser.parse_args()))
