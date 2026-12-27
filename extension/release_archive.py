"""Package the public trials from a staging directory using the committed receipts."""

import argparse
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def checked(source, expected):
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"inconsistent trial data: {source.name}")
    readable = gzip.decompress(raw) if source.suffix == ".gz" else raw
    for marker in (b"/shared/", b"/Users/", b"/home/", b"/mnt/", b"/tmp/", b"ghp_",
                   b"github_pat_", b"PRIVATE KEY", b"@"):
        if marker in readable:
            raise ValueError(f"unexpected private metadata in {source.name}")
    return raw


def records(source):
    def summary(path):
        return json.loads((ROOT / "results" / path).read_text())

    ratings = summary("rating-stability/summary.json")
    yield "queries.json.gz", checked(source / "queries.json.gz", ratings["compact_archive_sha256"])
    challenge = summary("challenge-v2/summary.json")
    for name, digest in sorted(challenge["shards"].items()):
        path = source / "challenge-raw" / name
        yield f"challenge-raw/{name}", checked(path, digest)
        meta = path.with_suffix(".json")
        expected = dict(source=challenge["runner"], sha256=digest, python="3.11.18", numpy="1.26.4")
        if json.loads(meta.read_bytes()) != expected:
            raise ValueError(f"inconsistent metadata: {name}")
        yield f"challenge-raw/{meta.name}", json.dumps(expected).encode()
    for name, digest in sorted(summary("large-graphs/receipt.json")["shards_sha256"].items()):
        yield f"lg-raw/{name}", checked(source / "lg-raw" / name, digest)
    budget = summary("budget-scale/summary.json")
    for mode, count in (("grid", 84), ("scale", 6)):
        ordered = sha256()
        for i in range(count):
            path = source / mode / f"{i:04d}.json"
            checksum = sha256(path.read_bytes())
            ordered.update(checksum.digest())
            yield f"{mode}/{path.name}", checked(path, checksum.hexdigest())
        if ordered.hexdigest() != budget[mode + "_ordered_sha256"]:
            raise ValueError(f"inconsistent {mode} measurements")
    demo = source / "entry-full"
    run = json.loads((demo / "run.json").read_text())
    if set(run["files"]) != {"trials.csv", "comparison.csv", "README.md"}:
        raise ValueError("unexpected example files")
    if run["benchmark_sha256"] != challenge["runner"] or run["manifest_sha256"] != challenge["manifest"]:
        raise ValueError("inconsistent example metadata")
    for key, name in (("driver_sha256", "extension/participate.py"), ("plugin_sha256", "examples/normal_scores.py")):
        if run[key] != sha256((ROOT / name).read_bytes()).hexdigest():
            raise ValueError("example implementation changed")
    for name, digest in sorted(run["files"].items()):
        yield f"entry-full/{name}", checked(demo / name, digest)
    yield "entry-full/run.json", checked(demo / "run.json", sha256((demo / "run.json").read_bytes()).hexdigest())


def package(source, destination):
    destination.mkdir(parents=True, exist_ok=False)
    path = destination / "ci-test-benchmark-v2.0.0.tar.gz"
    partial = path.with_suffix(".partial")
    with partial.open("xb") as stream, gzip.GzipFile("", "wb", fileobj=stream, mtime=0) as out:
        with tarfile.open(fileobj=out, mode="w|") as archive:
            for name, data in records(source):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
    partial.rename(path)
    with path.open("rb") as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(2**20), b""):
            digest.update(block)
    (destination / "SHA256SUMS").write_text(f"{digest.hexdigest()}  {path.name}\n")
    print(path.name, digest.hexdigest(), path.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    package(args.source, args.destination)
