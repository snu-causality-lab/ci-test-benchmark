"""Protect split separation, pairing and the recorded shared-parent calls."""
from itertools import product

import numpy as np
import pytest

from extension import shared_parent as study, shared_parent_summary as replay


def test_common_cause_pairs_and_disjoint_samples():
    assert len(study.schedule()) == 120
    hashes = set()
    for split, (w, d) in product(study.PLAN["counts"], study.CASES):
        x, y, z = study.draw(split, 0, w, d)
        xs, ys, zs = study.draw(split, 0, w, 3)
        assert z.shape == (256, d)
        assert np.array_equal(x, xs) and np.array_equal(y, ys) and np.array_equal(z, zs[:, :d])
        for a, b in zip((x, y, z), replay.reconstruct(split, 0, w, d), strict=True):
            np.testing.assert_array_equal(a, b)
        hashes.add(study.data_digest(x, y, z))
        assert sorted(study.ordered(split, 0, w, d)) == sorted(study.SETTINGS)
    assert len(hashes) == 16


def test_shared_parent_changes_only_signal_with_frequency():
    a = study.draw("positive", 4, .4, 2)
    b = study.draw("positive", 4, 1.6, 2)
    z = a[-1][:, 0]
    shift = .85 * (np.sin(1.6*z) - np.sin(.4*z))
    for u, v in zip(a[:2], b[:2], strict=True):
        np.testing.assert_allclose(v-u, shift, atol=1e-14)


def test_paired_probes():
    data = study.draw("null", 3, 1.6, 3)
    for method, setting in study.PLAN["extra"]:
        p = study.evaluate(method, setting, data, "null", 3)
        replay.probe(method, setting, data, "null", 3, p)
        with pytest.raises(ValueError):
            replay.probe(method, setting, data, "null", 3, (p+.5) % 1.)


def test_bad_calls_rejected():
    row = dict(method="kci", setting="empirical", status="ok", p=.4, wall_s=.2, cpu_s=.1, rss_mib=48., warnings=0)
    replay.validate(row, "kci", "empirical")
    for change in (dict(method="rcit"), dict(status="error"), dict(warnings=-1), dict(p=None),
                   dict(wall_s=-.2), dict(p=float("nan")), dict(rss_mib=0), dict(extra=0)):
        with pytest.raises(ValueError):
            replay.validate({**row, **change}, "kci", "empirical")


def test_overview_reports_matched_power_and_achieved_size():
    import csv

    root = study.ROOT
    with (root / "results/shared-parent/rates.csv").open(newline="") as f:
        lookup = {(r["method"], r["setting"], r["rule"], r["split"]): r for r in csv.DictReader(f)
                  if (r["omega"], r["dz"]) == ("1.6", "3")}
    table = (root / "README.md").read_text().split("| Calibrated power −.20 |\n")[1]
    rows = table.split("\n\n")[0].splitlines()[1:]
    methods = [("rcit", "100"), ("rcot", "100"), ("gcm_krr", "0.0001"),
               ("gcm_krr", "0.001"), ("gcm_krr", "cv"),
               ("crt_local_kde", "0.5"), ("kci", "empirical"), ("kci", "balanced_wide_1_gamma")]
    for line, (m, setting) in zip(rows, methods, strict=True):
        sequence = [("native", "null"), ("matched", "null"), ("matched", "positive"), ("matched", "negative")]
        for col, (rule, split) in zip(line.strip("|").split("|")[1:], sequence, strict=True):
            cell = lookup[m, setting, rule, split]
            assert cell["completed"] == cell["scheduled"]
            assert col.strip() == f"{int(cell['rejections']) * 100 / int(cell['scheduled']):.1f}"
