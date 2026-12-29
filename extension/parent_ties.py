"""Replay shared-parent tests with uniform insertion among tied reference ranks."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np

from extension import direct_parent_summary as direct, weighted_parent_summary as weighted
from extension.summarize_networks import digest, require
from extension.weighted_parent_summary import PLAN, WG, archive, compare, prior, scores, study, write

RANK = 50
CRT_CELLS = 20


def score(ref, p, *, crt=False):
    """Average over tie randomization, conditioning on the observed reference bank."""
    require(len(ref) == 1000 and len(p) > 0 and all(np.all((0 <= x) & (x <= 1)) for x in (ref, p)),
            "invalid or missing p-values")
    cutoff = np.partition(ref, RANK-1)[RANK-1]
    below = np.count_nonzero(ref < cutoff)
    equal = np.count_nonzero(ref == cutoff)
    # The evaluation point itself occupies one of equal + 1 possible ranks.
    weight = (RANK-below)/(equal+1)
    strict = np.count_nonzero(p < cutoff)
    ties = np.count_nonzero(p == cutoff)
    native = np.count_nonzero(p <= PLAN["alpha"])
    lo = hi = None
    if crt:
        require(cutoff == .005 and below == strict == 0, "CRT cutoff is not the minimum")
        lower, upper = scores.simultaneous(ties, len(p), CRT_CELLS)
        lo, hi = lower*weight, upper*weight
    return dict(n=len(p), native_rejections=native, native_rate=native/len(p),
                reference_n=len(ref), cutoff=cutoff, reference_below=below, reference_at_cutoff=equal,
                strict_rejections=strict, inclusive_rate=strict/len(p), evaluation_at_cutoff=ties,
                tie_weight=weight, expected_rate=(strict+ties*weight)/len(p),
                conditional_lo=lo, conditional_hi=hi)


def load(archives):
    original, _, pins, seen = direct.baseline(archives)
    values = {(k, "null" if s in ("reference", "null") else "correlation", s): p
              for (k, s), p in original.items()}
    extra = defaultdict(list)

    def read_direct(read, emit, **kwargs):
        for i, (split, start) in enumerate(study.direct.schedule()):
            block = json.loads(read(f"direct-parent/{i:04d}.json"))
            require((block["split"], block["start"]) == (split, start), "wrong direct block")
            for j, sample in zip(range(start, start+study.direct.BLOCK), block["datasets"], strict=True):
                h = study.data_digest(*direct.reconstruct(split, j))
                require(sample["rep"] == j and sample["data_sha256"] == h and h not in seen,
                        "unexpected direct data")
                seen.add(h)
                for row in sample["calls"]:
                    key = row["method"], row["setting"]
                    stream = extra[key, "direct", split]
                    require(len(stream) == j and row["status"] == "ok", "missing direct call")
                    stream.append(row["p"])

    def read_weighted(read, emit, **kwargs):
        for i, (mode, split, start) in enumerate(study.schedule()):
            block = json.loads(read(f"weighted-parent/{i:04d}.json"))
            rows = block.pop("calls")
            require(block == study.metadata(mode, split, start), "wrong weighted block")
            stream = extra[WG, mode, split]
            for j, row in zip(range(start, start+study.BLOCK), rows, strict=True):
                data = direct.reconstruct(split, j) if mode == "direct" else prior.reconstruct(split, j, 1.6, 3)
                h = study.data_digest(*data)
                weighted.validate(row, j, split, h)
                require(h in seen and len(stream) == j and row["status"] == "ok", "unpaired weighted call")
                seen.remove(h)
                stream.append(row["p"])

    published, tables = {}, {}
    for name, version, reader in (("direct", "2.17.0", read_direct), ("weighted", "2.18.0", read_weighted)):
        folder = direct.OLD/name
        receipt = json.loads((folder/"summary.json").read_bytes())
        path = archives/f"{name}-parent-v{version}.tar.gz"
        pins[path.name] = digest(path)
        tables[name] = digest(folder/"rates.csv")
        require(pins[path.name] == receipt["archive_sha256"] and tables[name] == receipt["tables"]["rates.csv"],
                "changed shared-parent evidence")
        archive.verify_archive(path, reader)
        with (folder/"rates.csv").open(newline="") as f:
            for row in csv.DictReader(f):
                key = row["method"], row["setting"]
                if name == "weighted" and key != WG:
                    continue
                index = key, row["mechanism"], row["split"], row["rule"]
                require(index not in published, "duplicate published rate")
                published[index] = row
    values.update({k: np.array(v, float) for k, v in extra.items()})
    require(not seen and len(values) == 150 and len(published) == 250, "incomplete panel")
    return values, published, pins, tables


def analyze(values, published):
    rows = []
    for key in (*study.direct.METHODS, WG):
        ref = values[key, "null", "reference"]
        for split in scores.EVALUATION:
            for mode in (("null",) if split == "null" else ("correlation", "direct")):
                native = published[key, mode, split, "native"]
                matched = published[key, mode, split, "matched"]
                row = score(ref, values[key, mode, split], crt=key[0] == "crt_local_kde")
                require(row["n"] == PLAN["counts"][split] == int(matched["scheduled"])
                        and row["native_rejections"] == int(native["rejections"])
                        and row["strict_rejections"] == int(matched["rejections"])
                        and row["cutoff"] == float(matched["cutoff"])
                        and all(row[k] == int(matched[k]) for k in ("reference_at_cutoff", "evaluation_at_cutoff")),
                        "published rejection or cutoff counts differ")
                rows.append(dict(method=key[0], setting=key[1], mechanism=mode, split=split, **row))
    require(len(rows) == 125 and sum(r["conditional_lo"] is not None for r in rows) == CRT_CELLS,
            "unexpected comparison count")
    return rows


def summarize(archives, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "use a fresh output")
    values, published, pins, tables = load(archives)
    rows = analyze(values, published)
    output.mkdir(parents=True)
    write(output/"rates.csv", rows)
    report = dict(analysis=digest(Path(__file__)), inputs=pins, published_rates_sha256=tables,
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in (direct, weighted, archive, prior, scores)},
                  rank=RANK, rows=len(rows), checked_rates=len(published), crt_conditional_cells=CRT_CELLS,
                  tables={"rates.csv": digest(output/"rates.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 2, "missing outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    summarize(**vars(parser.parse_args()))
