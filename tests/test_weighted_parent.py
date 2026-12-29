from collections import Counter

from extension import direct_parent_summary as old, weighted_parent as study


def test_weighted_schedule_and_data():
    schedule = study.schedule()
    assert len(set(schedule)) == len(schedule) == 40
    assert Counter(s for _, s, _ in schedule) == dict(reference=10, null=10, positive=10, negative=10)
    assert len({study.seed(s, start) for _, s, start in schedule}) == 30
    for mode, split, i in schedule:
        expected = (old.reconstruct(split, i) if mode == "direct"
                    else old.prior.reconstruct(split, i, 1.6, 3))
        assert study.data_digest(*expected) == study.data_digest(*study.draw(mode, split, i))


def test_weighted_trial(monkeypatch):
    def fake(method, x, y, z, rng):
        assert method == "wgcm_gam_author" and z.shape == (256, 3)
        assert not x.flags.writeable
        return .04

    monkeypatch.setattr(study.methods, "run", fake)
    trial = study.trial("direct", "negative", 10)
    assert trial["status"] == "ok" and trial["p"] == .04
    monkeypatch.setattr(study.methods, "run", lambda *args: float("nan"))
    trial = study.trial("null", "null", 10)
    assert trial["status"] == "ArithmeticError" and trial["p"] is None


def test_weighted_pairing(monkeypatch):
    import pytest
    from extension import weighted_parent_summary as report

    monkeypatch.setattr(study.methods, "run", lambda *args: .04)
    row = study.trial("direct", "negative", 10)
    h = row["data_sha256"]
    report.validate(row, 10, "negative", h)
    for change in (dict(seed=45), dict(data_sha256="0"*64), dict(rep=0), dict(p=1.1)):
        with pytest.raises(ValueError):
            report.validate({**row, **change}, 10, "negative", h)


def test_reported_weighted_power_and_costs():
    import csv
    import pytest

    root = study.parent.ROOT
    path = root/"results/shared-parent/weighted"
    with (path/"rates.csv").open(newline="") as f:
        rows = {(r["mechanism"], r["split"], r["rule"]): r for r in csv.DictReader(f) if r["method"] == "wgcm"}
    assert len(rows) == 10
    assert int(rows["null", "null", "native"]["rejections"]) == 63
    matched = rows["null", "null", "matched"]
    assert (int(matched["rejections"]), float(matched["cutoff"])) == (66, .054)
    with (path/"contrasts.csv").open(newline="") as f:
        pairs = {(r["right"], r["split"]): r for r in csv.DictReader(f)
                 if r["mechanism"] == "direct" and r["rule"] == "matched"}
    assert len(pairs) == 4
    for split, gap in (("positive", -.406), ("negative", -.426)):
        row = pairs["gcm_krr_0.0001", split]
        assert float(row["simultaneous_lo"]) < 0 < float(row["simultaneous_hi"])
        row = pairs["kci_median", split]
        assert float(row["diff"]) == pytest.approx(gap)
        assert float(row["simultaneous_hi"]) < -.30
    with (path/"costs.csv").open(newline="") as f:
        costs = list(csv.DictReader(f))
    assert sum(int(r["scheduled"]) for r in costs) == 4000 and all(r["failed"] == "0" for r in costs)
    page = (root/"EVIDENCE.md").read_text()
    for mode in ("direct", "correlation"):
        rates = [float(rows[mode, s, "matched"]["rate"]) for s in ("positive", "negative")]
        assert f"{rates[0]:.1%} and {rates[1]:.1%}" in page
