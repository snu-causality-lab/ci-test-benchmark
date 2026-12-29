"""Archive format and privacy checks with one synthetic shard per study."""

import gzip
from hashlib import sha256
import json
from pathlib import Path
import tarfile

import pytest

from extension import collider_rules as rules, direction, robustness_archive as bundle


@pytest.fixture
def orientation():
    task = dict(graph_id=12, model="curved", method="gcm_linear", nodes=20)
    spec = (147, task, "a" * 64, .05)
    record = dict(shard=147, graph_id=12, method="gcm_linear", model="curved", alpha=.05,
                  original=spec[2], source=bundle.digest(Path(rules.__file__)), manifest=bundle.digest(rules.MANIFEST),
                  status="ok", extra=1, trace=[[0, 2, [], .6]], colliders=[[0, 1, 2]], ambiguous=[],
                  cpu_s=.01, wall_s=.02, rss_mib=125., warning_count=0)
    return spec, record


def encoded(record):
    return gzip.compress(json.dumps(record, separators=(",", ":")).encode())


def test_majority_trace_has_no_free_text_or_extra_metadata(orientation):
    spec, row = orientation
    for change in (dict(original="b" * 64), dict(alpha=.1), dict(host="private"),
                   dict(trace=[[0, 2, [0], .2]]), dict(trace=[[0, 2, [], "private"]]),
                   dict(extra=2), dict(status="method_error"), dict(ambiguous=row["colliders"])):
        with pytest.raises(ValueError):
            bundle.validate_majority(encoded(dict(row, **change)), spec, row["source"], row["manifest"])


def test_archive_redacts_hosts_and_checks_both_summaries(tmp_path, monkeypatch, orientation):
    spec, row = orientation
    monkeypatch.setattr(rules, "inputs", lambda: [spec])
    monkeypatch.setattr(direction, "schedule", lambda: [(0, 0)])
    monkeypatch.setattr(direction, "source", lambda: "c" * 64)
    monkeypatch.setitem(direction.PLAN, "block", 1)
    monkeypatch.setitem(direction.PLAN, "methods", ["gcm_linear"])
    monkeypatch.setitem(direction.PLAN, "splits", ["negative_3"])
    trials = tmp_path / "first"
    traces = tmp_path / "second"
    trials.mkdir()
    traces.mkdir()
    seed = direction.method_seed(0, "gcm_linear", "negative_3", 0)
    csv = (",".join(direction.HEADER) + "\n"
           + f"0,gcm_linear,negative_3,0,{'d' * 64},.1,ok,1,1,100,0,0,{seed}\n").encode()
    (trials / "0000.csv").write_bytes(csv)
    meta = dict(mode="direction", task=[0, 0], source=direction.source(), host="private-host",
                packages={**direction.PLAN["packages"], "scikit-learn": "1.8.0"}, python="3.11.18",
                sha256=sha256(csv).hexdigest())
    (trials / "0000.json").write_text(json.dumps(meta))
    trace = encoded(row)
    (traces / "0147.json.gz").write_bytes(trace)
    # Names use original graph shard indices, including the gaps left by training graphs.
    archive = tmp_path / "trials.tar.gz"
    report = bundle.pack(trials, traces, archive)
    assert b"private-host" not in gzip.decompress(archive.read_bytes())
    with tarfile.open(archive) as tar:
        assert tar.getnames() == ["directions/0000.csv", "directions/0000.json", "majority/0147.json.gz"]
    out = tmp_path / "raw"
    assert bundle.verify(archive, out) == report
    sidecar = (out / "directions/0000.json").read_bytes()
    assert json.loads(sidecar) == dict(meta, host="redacted")
    assert (out / "majority/0147.json.gz").read_bytes() == trace
    for folder in ("collider-rules", "direction"):
        (tmp_path / folder).mkdir()
    direction_receipt = dict(ordered_sha256=sha256(sha256(csv).digest()).hexdigest(),
                             metadata_sha256=sha256(sha256(sidecar).digest()).hexdigest())
    (tmp_path / "direction/summary.json").write_text(json.dumps(direction_receipt))
    receipt = tmp_path / "collider-rules/summary.json"
    receipt.write_text(json.dumps(dict(ordered_sha256=sha256(sha256(trace).digest()).hexdigest())))
    assert bundle.verify(archive, results=tmp_path) == report
    receipt.write_text(json.dumps(dict(ordered_sha256="altered")))
    with pytest.raises(ValueError, match="receipt mismatch"):
        bundle.verify(archive, tmp_path / "bad", tmp_path)
    assert not (tmp_path / "bad").exists()
