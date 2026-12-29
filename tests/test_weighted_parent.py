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
