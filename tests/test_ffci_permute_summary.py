"""Check recorded outcomes, pairing and validation of the FFCI experiment."""
import json
import os

import numpy as np
import pytest

from extension import ffci_permute as study, ffci_permute_summary as summary
from extension.check_challenge import matrix_digest
from extension.check_kci_controls import observations


def test_replay_requires_the_same_active_column_positions_and_seed_fields():
    r = 23
    x, y, z = observations(study.old.prior.signs.PLAN, "reinforcement", "null", r)
    expected = summary.inputs(r)
    assert matrix_digest((x, y, z[:, study.permutation(r)])) == matrix_digest(expected[1, 1])
    row = dict(rep=r, case=1, order=1, data_sha256=matrix_digest(expected[1, 1]), seeds=[1729, 1729],
               p=.05, status="ok", wall_s=.04, cpu_s=.03, peak_mib=200., warnings=0)
    assert summary.validate(row, r, 1, 1, row["data_sha256"]) == .05
    for changed in (dict(seeds=[1729, 1]), dict(data_sha256=matrix_digest((x, y, z))),
                    dict(p=1.001), dict(cpu_s=-1), dict(status="RuntimeError"), dict(order=0)):
        with pytest.raises(ValueError):
            summary.validate(dict(row, **changed), r, 1, 1, row["data_sha256"])
    assert np.isnan(summary.validate(dict(row, status="RuntimeError", p=None), r, 1, 1, row["data_sha256"]))


def test_decision_changes_and_order_by_sign_interaction():
    values = np.ones((2, 2, 4))
    values[0, 1, 0] = .05
    values[1, 1, 1:] = .05
    values[1, 0, 1] = .04
    pairs = summary.contrasts(values)
    assert pairs[1]["left_only"] == 3 and pairs[1]["right_only"] == 1
    assert [row["diff"] for row in pairs] == [.25, .50, .25, .5, .25]
    values[1, 1, 0] = np.nan
    pairs = summary.contrasts(values)
    assert pairs[1]["complete_pairs"] == 3
    assert [row["diff"] for row in pairs] == [.25, None, .25, None, None]


def test_replay_rejects_archives_with_wrong_hash(tmp_path):
    bad = tmp_path/"wrong.tar.gz"
    bad.write_bytes(b"bad")
    with pytest.raises(ValueError, match="previous archive"):
        summary.summarize(bad, bad, tmp_path/"tables")
    (tmp_path/"summary.json").write_text(json.dumps(dict(archive_sha256="abc")))
    with pytest.raises(ValueError, match="permutation archive"):
        summary.summarize(bad, bad, tmp_path/"tables", verify_dir=tmp_path)


@pytest.mark.skipif(not os.environ.get("CI_BENCHMARK_FFCI_JAR"), reason="requires pinned Tetrad JAR")
def test_native_delegate_and_seed():
    data = summary.inputs(0)[1, 0]
    observed = study.query(data, 0, 0, 1)
    assert observed["seeds"] == [1729, 1729]
    assert observed["status"] == "ok"
    summary.probe(data, observed["p"], (1, 0, 0))
