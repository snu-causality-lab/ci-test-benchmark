"""Check the common draws, direct effect and randomized method order."""
import numpy as np

from extension import direct_parent as study


def test_paired_innovations_and_direct_means():
    assert len(study.schedule()) == 100
    for split, beta in (("negative", -.55), ("positive", .55)):
        x, y, z = study.draw(split, 3)
        x0, y0, z0 = study.parent.draw(split, 3, 1.6, 3)
        assert np.array_equal(x, x0) and np.array_equal(z, z0)
        mu = .85*study.g(z[:, 0])
        v = (y0-mu-np.sign(beta)*.2*(x-mu))/np.sqrt(.96)
        expected = mu+beta*(np.sin(1.6*x)+.7*(np.cos(x)-np.exp(-.5)))+v
        np.testing.assert_allclose(y, expected, rtol=0, atol=2e-15)
        assert set(study.order(split, 3)) == set(study.parent.SETTINGS) | {("kci", "gp")}
        assert study.order(split, 3) != study.order(split, 4)


def test_direct_reconstruction_and_warning_validation():
    import pytest

    from extension import direct_parent_summary as summary

    for split in study.EFFECTS:
        a = study.draw(split, 499)
        b = summary.reconstruct(split, 499)
        assert study.data_digest(*a) == study.data_digest(*b)
    row = dict(method="rcit", setting="25", status="ok", p=.5, wall_s=.1, cpu_s=.1, rss_mib=80.,
               warnings=1, warning_counts={"DeprecationWarning": 1})
    summary.validate(row, ("rcit", "25"), "negative", 1)
    with pytest.raises(ValueError, match="invalid warnings"):
        summary.validate(dict(row, warnings=0), ("rcit", "25"), "negative", 1)
    with pytest.raises(ValueError):
        summary.validate(row, ("rcot", "25"), "positive", 3)


def test_signed_contrasts_match_power_and_discordances():
    import csv

    from extension import direct_parent_summary as summary

    folder = summary.OLD/"direct"
    with (folder/"rates.csv").open(newline="") as f:
        rates = {((r["method"], r["setting"]), r["mechanism"], r["split"], r["rule"]): r
                 for r in csv.DictReader(f)}
    assert len(rates) == 240
    with (folder/"contrasts.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 8
    for r in rows:
        mode, split, rule = r["mechanism"], r["split"], r["rule"]
        x, y = (rates[m, mode, split, rule] for m in (summary.LEFT, summary.RIGHT))
        n = int(r["scheduled"])
        assert n == int(x["completed"]) == int(y["completed"]) == 500
        count = int(x["rejections"])-int(y["rejections"])
        assert count == int(r["left_only"])-int(r["right_only"])
        assert float(r["diff"]) == count/n
        if rule == "matched":
            assert float(r["simultaneous_lo"]) <= float(r["lo"]) <= float(r["hi"]) <= float(r["simultaneous_hi"])
        for item in (summary.LEFT, summary.RIGHT):
            other = rates[item, "null", "null", rule]
            assert rates[item, mode, split, rule]["cutoff"] == other["cutoff"]
