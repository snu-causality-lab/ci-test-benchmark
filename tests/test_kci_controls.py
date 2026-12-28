"""The two linear arms differ by one coefficient on a paired draw."""

import numpy as np
import pytest

from extension import challenge, kci_controls as study
from extension.kci_controls_summary import difference


def test_paired_linear_controls():
    tasks = study.schedule()
    assert len(set(tasks)) == len(tasks) == 300
    for split in ("null", "local_3"):
        x, y, z = study.draw(0, split, 0)
        x2, y2, z2 = study.draw(1, split, 0)
        np.testing.assert_array_equal(x, x2)
        np.testing.assert_array_equal(z, z2)
        np.testing.assert_allclose(y - y2, z[:, 1], atol=2e-15, rtol=0)
        for j, case in [(0, 3), (2, 7)]:
            original = challenge.draw(challenge.PLAN["cases"][case], split, 0, seed=study.PLAN["seed"])
            for a, b in zip(study.draw(j, split, 0), original[:3], strict=True):
                np.testing.assert_array_equal(a, b)
        for method in ("fisher_active", "fisher_all"):
            assert study.evaluate(method, x, y, z, 0) == pytest.approx(study.evaluate(method, x2, y2, z2, 0))
        assert study.evaluate("fisher_none", x, y, z, 0) != study.evaluate("fisher_none", x2, y2, z2, 0)


def test_paired_contrast_counts_and_failure():
    ix = np.array([[0, 0, 0], [1, 1, 1]])
    p, q = np.array([.05, .1, .03]), np.array([1., .05, .2])
    d = difference(p, q, ix)
    assert d["left_only"] == 2 and d["right_only"] == 1
    assert d["diff"] == pytest.approx(1 / 3)
    assert d["diff_lo"] == pytest.approx(-.95) and d["diff_hi"] == pytest.approx(.95)
    q[0] = np.nan
    assert all(x is None for x in difference(p, q, ix).values())


def test_invalid_schedules(monkeypatch):
    monkeypatch.setitem(study.PLAN, "seed", study.replica.PLAN["seed"])
    with pytest.raises(ValueError, match="fresh"):
        study.schedule()


def test_changed_archive_rejected_before_extraction(tmp_path):
    from extension.replay_kci_controls import unpack

    path = tmp_path / "raw.tar.gz"
    path.write_bytes(b"unverified")
    with pytest.raises(ValueError, match="unexpected archive"):
        unpack(path, "f" * 64, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()


def test_replayed_indices_match_json_arrays_but_reject_changed_probes():
    import json
    from extension.check_kci_controls import PROBES
    from extension.replay_kci_controls import compare_verification

    fresh = dict(kci_replicate_indices=PROBES, numerical={"base": dict(calls=18, max_abs_difference=1e-14)})
    restored = json.loads(json.dumps(fresh))
    restored["numerical"]["base"]["max_abs_difference"] = 2e-14
    compare_verification(fresh, restored)
    restored["kci_replicate_indices"][0] = 3
    with pytest.raises(ValueError, match="verification"):
        compare_verification(fresh, restored)


def test_figure_matches_every_null_row():
    from xml.etree import ElementTree
    from extension.plot_kci_controls import render

    folder = study.MANIFEST.parents[1] / "results/kci-controls"
    svg = render(folder)
    assert (folder / "controls.svg").read_text() == svg
    assert len(ElementTree.fromstring(svg).findall(".//{*}rect")) == 1 + 24 + 1 + 5


def test_public_tables_follow_trial_and_reselection_rates():
    import csv
    import re

    folder = study.MANIFEST.parents[1] / "results/kci-controls"
    tables = [block.splitlines()[2:] for block in (folder / "README.md").read_text().split("\n\n")
              if block.startswith("| ")]
    with (folder / "controls.csv").open() as f:
        rates = {(r["method"], r["design"], r["split"]): float(r["rate"]) for r in csv.DictReader(f)}
    with (folder / "reselection.csv").open() as f:
        summaries = {(int(r["case"]), r["split"]): r for r in csv.DictReader(f)}

    def entries(line):
        return [float(v) / 100 for v in re.findall(r"[0-9]+(?:[.][0-9]+)?", line)]

    for method, row in zip(study.PLAN["methods"], tables[1], strict=True):
        expected = [rates[method, design, split] for design in study.PLAN["cases"] for split in study.PLAN["counts"]]
        assert entries(row.split("|", 2)[2]) == pytest.approx(expected, abs=1e-10)
    for case, row in zip(range(8), tables[2], strict=True):
        values = summaries[case, "null"]
        assert row.startswith(f'| {values["family"].capitalize()} | {values["dz"]} |')
        expected = [float(values[k]) for k in ("repeat_rate", "fallback_rate", "joint_mean",
                                                "joint_p025", "joint_p975", "joint_band")]
        expected.append(float(summaries[case, "dev_mix"]["joint_mean"]))
        assert entries(row.split("|", 3)[3]) == pytest.approx(expected, abs=.000050001)
