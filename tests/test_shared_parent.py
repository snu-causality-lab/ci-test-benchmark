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
    with (root / "results/shared-parent/gp/rates.csv").open(newline="") as f:
        lookup.update({("kci", "gp", r["rule"], r["split"]): r for r in csv.DictReader(f)
                       if r["setting"] == "gp"})
    with (root / "results/shared-parent/costs.csv").open(newline="") as f:
        cpu = {(r["method"], r["setting"]): r["median_cpu_s"] for r in csv.DictReader(f)
               if (r["omega"], r["dz"], r["split"]) == ("1.6", "3", "null")}
    with (root / "results/shared-parent/gp/costs.csv").open(newline="") as f:
        cpu["kci", "gp"] = next(r["median_cpu_s"] for r in csv.DictReader(f) if r["split"] == "null")
    with (root / "results/shared-parent/direct/rates.csv").open(newline="") as f:
        direct = {(r["method"], r["setting"], r["split"]): r for r in csv.DictReader(f)
                  if r["mechanism"] == "direct" and r["rule"] == "matched"}
    assert len(direct) == 48
    table = (root / "EVIDENCE.md").read_text().split("| Direct +.55 | Direct −.55 | CPU (ms) |\n")[1]
    rows = table.split("\n\n")[0].splitlines()[1:]
    labels = {
        "RCIT, 25 features": ("rcit", "25"),
        "RCIT, 50 features": ("rcit", "50"),
        "RCIT, 100 features": ("rcit", "100"),
        "RCIT, 200 features": ("rcit", "200"),
        "RCoT, 25 features": ("rcot", "25"),
        "RCoT, 50 features": ("rcot", "50"),
        "RCoT, 100 features": ("rcot", "100"),
        "RCoT, 200 features": ("rcot", "200"),
        "Kernel ridge GCM, .0001": ("gcm_krr", "0.0001"),
        "Kernel ridge GCM, .001": ("gcm_krr", "0.001"),
        "Kernel ridge GCM, .01": ("gcm_krr", "0.01"),
        "Kernel ridge GCM, .1": ("gcm_krr", "0.1"),
        "Kernel ridge GCM, penalty by CV": ("gcm_krr", "cv"),
        "Local KDE CRT, exponent .3": ("crt_local_kde", "0.3"),
        "Local KDE CRT, exponent .5": ("crt_local_kde", "0.5"),
        "Local KDE CRT, exponent .7": ("crt_local_kde", "0.7"),
        "Local KDE CRT, exponent .9": ("crt_local_kde", "0.9"),
        "KCI, empirical": ("kci", "empirical"),
        "KCI, median on all kernels": ("kci", "median"),
        "KCI, median on (X, 0.5Z) and Y": ("kci", "median_xy"),
        "KCI, median on Z": ("kci", "median_z"),
        "KCI, balanced": ("kci", "balanced_wide_1_gamma"),
        "KCI, GP fit": ("kci", "gp"),
        "Fisher Z, raw": ("fisher_z", "ols"),
    }
    assert set(labels.values()) == set(cpu) == set(study.SETTINGS) | {("kci", "gp")}
    for line in rows:
        label, *values, positive, negative, cost = [v.strip() for v in line.strip("|").split("|")]
        m, setting = labels.pop(label)
        assert cost == f"{float(cpu[m, setting])*1000:.2f}"
        for split, col in (("positive", positive), ("negative", negative)):
            cell = direct[m, setting, split]
            assert cell["completed"] == cell["scheduled"] == "500"
            assert col == f"{int(cell['rejections']) / 5:.1f}"
        sequence = [("native", "null"), ("matched", "null"), ("matched", "positive"), ("matched", "negative")]
        for col, (rule, split) in zip(values, sequence, strict=True):
            cell = lookup[m, setting, rule, split]
            assert cell["completed"] == cell["scheduled"]
            assert col == f"{int(cell['rejections']) * 100 / int(cell['scheduled']):.1f}"
    assert not labels
