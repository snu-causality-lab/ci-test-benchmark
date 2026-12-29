from hashlib import sha256
import json

import pytest

from extension.compare_followup import compare


def example(folder, value, seconds):
    folder.mkdir(exist_ok=True)
    table = folder/"rates.csv"
    table.write_text(f"method,p,wall_s\nci,{value},{seconds}\n")
    record = dict(archive_sha256=sha256(str(seconds).encode()).hexdigest(),
                  tables={table.name: sha256(table.read_bytes()).hexdigest()})
    (folder/"summary.json").write_text(json.dumps(record))


def test_resource_variation_and_changed_tail(tmp_path):
    x, y = tmp_path/"original", tmp_path/"new"
    example(x, 1e-40, 2)
    example(y, 1e-40, 4)
    assert compare(x, y) == (1, 1)
    example(y, 0, 4)
    with pytest.raises(ValueError, match="different p"):
        compare(x, y)
    with pytest.raises(ValueError, match="separate"):
        compare(x, x)
    (y/"rates.csv").write_text("")
    with pytest.raises(ValueError, match="fingerprint"):
        compare(x, y)
