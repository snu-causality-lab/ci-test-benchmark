"""Pair published R routines with the Python results on identical large-sample inputs."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ci_benchmark.runner import data_digest, seed_for
from extension.feature_sensitivity import SPEC, digest, sample, schedule
from extension.summarize_sensitivity import require, write


REVISION = "7a7fb2be17ca6d8c657c750d435032824d1111a9"
FILES = {
    "RCIT.R": "c4fe18fda0be7a85c379cb9ef1a3ebdb450b79ddec8f74baf711cbe56f9feb0e",
    "RCoT.R": "2aea202d12c47be9b90462cb96c9f490678425718d6252165d981c7b0373e0a1",
    "matrix2.R": "02f3c0342223622774c7077db7f0c711b653e8ceef6f79178e574167e4218494",
    "normalize.R": "624e9ebd26fd25d87fb34b6bacc75047d88a33f417f7863007103b8e601f8b4c",
    "random_fourier_features.R": "d4251cf63c941831558eba55f1aa351143efad3cea951df3710cc790b03cd0a5",
    "repmat.R": "488dcd6e1e50e947921c1fe1c93c447af7a507c2716d9fcf295f8e10bd766332"
}
R_SCRIPT = Path(__file__).with_name("feature_port.R")
FEATURES = (25, 100)


def identity():
    return sha256(digest().encode() + Path(__file__).read_bytes() + R_SCRIPT.read_bytes()).hexdigest()


def run_block(author, python_raw, output, index):
    for name, expected in FILES.items():
        require(sha256((author / name).read_bytes()).hexdigest() == expected, "author source hash mismatch")
    case, split, start = schedule()[index]
    prior = json.loads((python_raw / f"{index:04d}.json").read_bytes())
    require(prior["index"] == index and prior["source"] == digest(), "Python source mismatch")
    references = {}
    with TemporaryDirectory() as scratch:
        base = Path(scratch)
        with (base / "data.bin").open("wb") as stream, (base / "seeds.txt").open("w") as seeds:
            for rep, row in enumerate(prior["rows"], start):
                data, _ = sample(case, split, rep)
                require(row["rep"] == rep and row["data_sha256"] == data_digest(*data), "data mismatch")
                np.asarray(np.column_stack(data).T, dtype="<f8", order="C").tofile(stream)
                print(seed_for("author-r", SPEC["seed"], case["id"], split, rep) % (2**31 - 1), file=seeds)
                for r in row["results"]:
                    if r["setting"] in FEATURES:
                        references[rep, r["method"], r["setting"]] = row["data_sha256"], r["p"]
        subprocess.run(["Rscript", "--vanilla", str(R_SCRIPT), str(author.resolve()), str(base),
                        str(SPEC["n"]), str(case["dz"]), str(start)], check=True)
        with (base / "results.csv").open() as source:
            rows = list(csv.DictReader(source))
        runtime = (base / "versions.txt").read_text().strip()
    for row in rows:
        key = int(row["rep"]), row["method"], int(row["features"])
        row["input"], row["python_p"] = references.pop(key)
        require(row["status"] == "ok" and 0 <= float(row["p"]) <= 1, "invalid or failed R result")
    require(not references and len(rows) == SPEC["block"] * 4, "paired calls missing")
    output.mkdir(parents=True, exist_ok=True)
    with (output / f"{index:04d}.json").open("x") as out:
        json.dump(dict(index=index, source=identity(), runtime=runtime, results=rows), out, allow_nan=False)


def collect(directory, target):
    groups, checksum, versions = defaultdict(list), sha256(), set()
    source = identity()
    for index, (case, split, start) in enumerate(schedule()):
        raw = (directory / f"{index:04d}.json").read_bytes()
        payload = json.loads(raw)
        checksum.update(sha256(raw).digest())
        require(payload["source"] == source and payload["index"] == index, "port block mismatch")
        versions.add(payload["runtime"])
        for row in payload["results"]:
            k = case["id"], split, row["method"], int(row["features"])
            require(int(row["rep"]) == len(groups[k]), "unpaired repeat")
            groups[k].append((float(row["p"]), row["python_p"], row["input"]))
    table = []
    for (case, split, method, features), rows in sorted(groups.items()):
        require(len(rows) == SPEC[split] == len({item[2] for item in rows}), "incomplete dataset group")
        r, py = np.array([item[:2] for item in rows]).T <= .05
        delta = r.astype(int) - py
        table.append(dict(case=case, split=split, method=method, features=features, paired=len(rows),
                          author_r=r.mean(), python=py.mean(), difference=delta.mean(),
                          paired_mcse=delta.std(ddof=1)/np.sqrt(len(rows)),
                          r_only=int((r & ~py).sum()), python_only=int((~r & py).sum())))
    require(len(versions) == 1 and len(table) == 24, "incomplete or mixed runtime")
    target.mkdir(parents=True, exist_ok=False)
    out = target / "author-r.csv"
    write(out, table)
    result = dict(revision=REVISION, runtime=versions.pop(), source_sha256=source,
                  ordered_block_digests_sha256=checksum.hexdigest(), table_sha256=sha256(out.read_bytes()).hexdigest(),
                  paired_calls=sum(row["paired"] for row in table))
    (target / "author-r.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--index", type=int, choices=range(len(schedule())))
    parser.add_argument("--author", type=Path)
    parser.add_argument("--python-raw", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args()
    if args.summary:
        collect(args.directory, args.summary)
    elif args.index is not None and args.author and args.python_raw:
        run_block(args.author, args.python_raw, args.directory, args.index)
    else:
        parser.error("provide --summary or --index, --author and --python-raw")
