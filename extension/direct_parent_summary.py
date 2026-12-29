"""Replay the paired alternatives and recompute calibration on every bootstrap draw."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

import numpy as np

from extension import direct_parent as study, gp_parent_summary as previous
from extension.gp_parent_summary import PLAN, ROOT, archive, compare, prior, scores, write, GP
from extension.summarize_networks import digest, require

LEFT, RIGHT = ("gcm_krr", "0.0001"), ("kci", "median")
OLD = ROOT / "results/shared-parent"


def baseline(archives):
    values = {(key, s): np.full(n, np.nan) for key in study.METHODS for s, n in PLAN["counts"].items()}
    published, pins, seen = {}, {}, set()
    for folder, name, version in (("", "shared-parent", "2.13.0"), ("gp", "gp-parent", "2.14.0")):
        path = archives/f"{name}-v{version}.tar.gz"
        receipt = json.loads((OLD/folder/"summary.json").read_bytes())
        rates = OLD/folder/"rates.csv"
        pins[path.name] = digest(path)
        require(pins[path.name] == receipt["archive_sha256"] and digest(rates) == receipt["tables"]["rates.csv"],
                "wrong previous results")
        with rates.open(newline="") as f:
            for r in csv.DictReader(f):
                key = (r["method"], r["setting"])
                if ((folder and key == GP) or
                        (not folder and (r["omega"], r["dz"]) == ("1.6", "3"))):
                    published[key, r["split"], r["rule"]] = int(r["rejections"]), float(r["cutoff"])

        def transfer(read, emit, **kwargs):
            for i, (split, start) in enumerate(study.gp.schedule()):
                payload = json.loads(read(f"{name}/{i:04d}.json"))
                require(payload["split"] == split and payload["start"] == start, "different split")
                for data in payload["datasets"]:
                    if data["omega"] != 1.6 or data["dz"] != 3:
                        continue
                    j = data["rep"]
                    fingerprint = study.data_digest(*prior.reconstruct(split, j, 1.6, 3))
                    require(start <= j < start+25 and data["data_sha256"] == fingerprint,
                            "different baseline draws")
                    if folder:
                        require(fingerprint in seen, "different GP data")
                    else:
                        require(fingerprint not in seen, "duplicate baseline")
                        seen.add(fingerprint)
                    for row in data["calls"]:
                        key = row["method"], row["setting"]
                        p = values[key, split]
                        require(np.isnan(p[j]) and row["status"] == "ok", "missing previous test")
                        p[j] = row["p"]
        archive.verify_archive(path, transfer)
    require(len(seen) == 3000 and len(published) == 144 and all(np.isfinite(p).all() for p in values.values()),
            "missing previous data")
    return values, published, pins, seen


def reconstruct(split, rep):
    x, y, z = prior.reconstruct(split, rep, 1.6, 3)
    a = z[:, 0]
    mu = .85*(np.sin(1.6*a)+.7*(np.cos(a)-np.exp(-.5)))
    v = np.random.default_rng(study.seed_for(PLAN["seed"], "data", split, rep)).standard_normal((5, 256))[-1]
    sign = 1 if split == "positive" else -1
    require(np.allclose(y, mu+sign*.2*(x-mu)+np.sqrt(.96)*v, atol=3e-15, rtol=0), "unmatched innovations")
    direct = mu+sign*.55*(np.sin(1.6*x)+.7*(np.cos(x)-np.exp(-.5)))+v
    return x, direct, z


def validate(r, key, split, rep):
    r = r.copy()
    counts = r["warning_counts"]
    require(r["warnings"] == sum(counts.values()) and all(
        k.isidentifier() and type(n) is int and n > 0 for k, n in counts.items()), "invalid warnings")
    if key == GP:
        previous.validate(dict(r, seed=study.gp.seed(split, rep),
                               convergence=counts.get("ConvergenceWarning", 0)), split, rep)
    else:
        del r["warning_counts"]
        prior.validate(r, *key)


def analyze(values, new, published):
    rng = np.random.default_rng(PLAN["bootstrap_seed"])
    draws = {s: rng.integers(n, size=(PLAN["bootstrap"], n)) for s, n in PLAN["counts"].items()}
    rates, panel, contrasts = [], {}, []
    for key in study.METHODS:
        ref = values[key, "reference"]
        calibration = scores.calibration(ref, draws["reference"])
        for split in scores.EVALUATION:
            for rule in ("native", "matched"):
                modes = ("null",) if split == "null" else ("correlation", "direct")
                for mode in modes:
                    p = (new if mode == "direct" else values)[key, split]
                    meta = dict(method=key[0], setting=key[1], mechanism=mode, split=split, rule=rule)
                    result = scores.rate(meta, p, draws[split], ref, calibration, 24)
                    row = result[0]
                    if mode != "direct":
                        require((row["rejections"], row["cutoff"]) == published[key, split, rule],
                                "different original rate or threshold")
                    rates.append(row)
                    panel[mode, split, rule, key] = result
    for mode in ("correlation", "direct"):
        for split in study.EFFECTS:
            for rule in ("native", "matched"):
                a, b = (panel[mode, split, rule, m] for m in (LEFT, RIGHT))
                meta = dict(mechanism=mode, split=split, rule=rule, left="_".join(LEFT), right="_".join(RIGHT))
                row = scores.contrast(meta, a, b, 4)
                if rule == "matched" and row["diff"] is not None:
                    draws_diff = (a[1][1]-b[1][1])/row["scheduled"]
                    row["simultaneous_lo"], row["simultaneous_hi"] = np.quantile(draws_diff, [.00625, .99375])
                contrasts.append(row)
    return rates, contrasts


def costs(key, rows):
    (method, setting), split = key
    c = dict(method=method, setting=setting, split=split, scheduled=len(rows),
             failed=sum(r["status"] != "ok" for r in rows), warned=sum(bool(r["warnings"]) for r in rows),
             convergence=sum("ConvergenceWarning" in r["warning_counts"] for r in rows),
             peak_worker_mib=max(r["rss_mib"] for r in rows))
    for col in ("cpu_s", "wall_s"):
        c["median_"+col] = np.median([r[col] for r in rows])
        c["total_"+col] = sum(r[col] for r in rows)
    return c


def probe(key, data, split, rep, p):
    if key == GP:
        check = study.trial(key, data, split, rep)
        require(check["status"] == "ok" and abs(check["p"]-p) <= 1e-7
                and (check["p"] <= .05) == (p <= .05), "GP probe failed")
    else:
        prior.probe(*key, data, split, rep, p)


def summarize(raw, output, archives, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "use a fresh output")
    values, published, pins, seen = baseline(archives)
    calls, failures, warnings, probes = defaultdict(list), Counter(), Counter(), Counter()
    code = study.source()

    def transfer(read, emit, *, packing=False, results=None):
        for i, (split, start) in enumerate(study.schedule()):
            name = f"direct-parent/{i:04d}.json"
            payload = read(name)
            record = json.loads(payload)
            samples = record.pop("datasets")
            require(record == dict(split=split, start=start, source=code, versions=study.gp.gp.study.PLAN["packages"]),
                    "changed trial code or setting")
            for j, sample in zip(range(start, start+study.BLOCK), samples, strict=True):
                data = reconstruct(split, j)
                fingerprint = study.data_digest(*data)
                rows = sample.pop("calls")
                require(sample == dict(rep=j, data_sha256=fingerprint) and fingerprint not in seen,
                        "unexpected sample")
                seen.add(fingerprint)
                for key, r in zip(study.order(split, j), rows, strict=True):
                    validate(r, key, split, j)
                    warnings.update(r["warning_counts"])
                    entries = calls[key, split]
                    require(len(entries) == j, "different trial order")
                    entries.append(r)
                    if r["status"] != "ok":
                        failures[r["status"]] += 1
                    elif j == 0:
                        probe(key, data, split, j, r["p"])
                        probes["independent" if key[1] in ("balanced_wide_1_gamma", "cv") else "repeat"] += 1
            emit(name, payload)

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == 100, "wrong raw files")
        archive.pack_archive({"direct-parent": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            require(digest(raw) == json.loads((verify_dir/"summary.json").read_bytes())["archive_sha256"],
                    "wrong trial archive")
        archive.verify_archive(raw, transfer)
        pack = raw
    require(len(seen) == 4000 and len(calls) == 48 and all(len(v) == 500 for v in calls.values()), "missing calls")
    new = {key: np.array([r["p"] for r in rows], float) for key, rows in calls.items()}
    rates, contrasts = analyze(values, new, published)
    output.mkdir(parents=True)
    write(output/"rates.csv", rates)
    write(output/"contrasts.csv", contrasts)
    write(output/"costs.csv", [costs(k, rows) for k, rows in sorted(calls.items())])
    report = dict(source=code, analysis=digest(Path(__file__)), archive_sha256=digest(pack), inputs=pins,
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in (previous, archive, prior, scores)},
                  checks=probes, previous_rates=len(published), calls=24000, bootstrap=PLAN["bootstrap"],
                  failures=failures, warnings=warnings, tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing direct outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("archives", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
