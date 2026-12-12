import csv
import hashlib
import json
from types import SimpleNamespace

import pytest

from ci_benchmark import accuracy, runner
from replay_splits import _merge, _run


def _stable_rows(raw):
    observed = []
    with (raw / "part-000.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            observed.append(
                tuple(
                    row[key]
                    for key in runner.FIELDS
                    if key not in {"cpu_s", "wall_s", "isolation_wall_s", "peak_rss_mib"}
                )
            )
    return observed


def test_chunks_preserve_inputs_rng_and_case_flags(tmp_path):
    methods = ["fisher_z", "crt_oracle"]
    case = {
        "id": "bounded-replay",
        "family": "gaussian_copula",
        "n": 20,
        "dz": 2,
        "swap_xy": True,
        "methods": methods,
        "alternatives": [["directional", 0.3], ["sign_switch", 0.5]],
    }
    suite = {
        "seed": 1241,
        "timeout_s": 20,
        "replicates": {"reference": 3, "null": 4, "alternative": 2},
        "methods": methods,
        "cases": [case],
    }
    suite_file = tmp_path / "suite.json"
    suite_file.write_text(json.dumps(suite))
    digest = hashlib.sha256(suite_file.read_bytes()).hexdigest()
    uncut = tmp_path / "uncut"
    accuracy.run_shard(suite_file, uncut, 0, 1)
    variants = tuple(runner.variants(case))
    args = SimpleNamespace(
        components=tmp_path / "components",
        raw=tmp_path / "rejoined",
        case_index=0,
        chunk_size=2,
    )
    for variant_index, variant in enumerate(variants):
        for first in range(0, suite["replicates"][variant[0]], args.chunk_size):
            args.variant_index = variant_index
            args.chunk_index = first // args.chunk_size
            _run(args, suite, case, variants, digest)

    sidecar = args.components / "variant-000/chunk-001/raw/part-000.json"
    original = sidecar.read_text()
    bad = dict(json.loads(original), host="different-host")
    sidecar.write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="component execution contexts differ"):
        _merge(args, suite, case, variants, digest)
    assert not list(args.raw.iterdir())
    sidecar.write_text(original)

    _merge(args, suite, case, variants, digest)
    assert _stable_rows(args.raw) == _stable_rows(uncut)
    metadata = json.loads((args.raw / "part-000.json").read_text())
    components = metadata["recovery"]["components"]
    assert len(components) == 6
    assert [component["replicate_offset"] for component in components] == [0, 2, 0, 2, 0, 0]
    assert sum(component["replicate_count"] for component in components) == 11
