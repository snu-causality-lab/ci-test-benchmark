"""Package the three KCI trial directories after checking the table receipts."""

import argparse
import gzip
from hashlib import file_digest, sha256
import io
import json
from pathlib import Path
import tarfile

from extension.challenge import check


def assemble(source, tables, output):
    record = json.loads((tables / "receipt.json").read_bytes())
    counts = json.loads((tables / "counts.json").read_bytes())
    record["replication"] = json.loads((tables / "replication.json").read_bytes())
    check(record["replication"]["grid_ordered_sha256"] == record["grid"]["ordered_sha256"],
          "replication compared to another grid")
    numbers = json.loads((tables / "independent.json").read_bytes())
    check(numbers["raw_ordered_sha256"] == record["grid"]["ordered_sha256"], "probe inputs changed")
    output.mkdir(parents=True, exist_ok=False)
    path = output / "kci-dimension-v2.1.0.tar.gz"
    temp = path.with_suffix(".partial")
    with temp.open("xb") as f, gzip.GzipFile("", mode="wb", fileobj=f, mtime=0) as stream:
        with tarfile.open(fileobj=stream, mode="w|") as tar:
            for mode in ("grid", "gp", "replication"):
                meta = record[mode]
                if mode != "replication":
                    check(counts[mode + "_ordered_sha256"] == meta["ordered_sha256"], "different input records")
                for suffix, key in (("csv", "ordered_sha256"), ("json", "metadata_sha256")):
                    ordered = sha256()
                    for shard in range(meta["shards"]):
                        name = f"{mode}/{shard:04d}.{suffix}"
                        data = (source / name).read_bytes()
                        check(not any(marker in data for marker in
                                      (b"@", b"/home/", b"/Users/", b"/shared/", b"/mnt/",
                                       b"PRIVATE KEY", b"github_pat_", b"ghp_")), "unexpected metadata")
                        ordered.update(sha256(data).digest())
                        member = tarfile.TarInfo(name)
                        member.size = len(data)
                        tar.addfile(member, io.BytesIO(data))
                    check(ordered.hexdigest() == meta[key], f"different {mode} {suffix} files")
    temp.rename(path)
    with path.open("rb") as f:
        h = file_digest(f, "sha256").hexdigest()
    (output / "SHA256SUMS").write_text(f"{h}  {path.name}\n")
    print(h, path.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("tables", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    assemble(a.source, a.tables, a.output)
