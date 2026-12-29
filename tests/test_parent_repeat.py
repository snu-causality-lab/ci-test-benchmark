import numpy as np

from extension import parent_repeat as study


def test_fresh_and_paired():
    jobs = study.schedule()
    assert len(set(jobs)) == len(jobs) == 40
    keys = {study.seed_for(study.SEED, "data", split, j) for _, split, i in jobs for j in range(i, i+100)}
    assert len(keys) == 3000
    assert keys.isdisjoint({study.seed_for(study.parent.PLAN["seed"], "data", s, j)
                            for s, n in study.parent.PLAN["counts"].items() for j in range(n)})
    for s, sign in (("positive", 1), ("negative", -1)):
        x, y, z = study.draw("direct", s, 11)
        a, b, c = study.draw("correlation", s, 11)
        assert np.array_equal(x, a) and np.array_equal(c, z)
        mu = .85*study.old.g(z[:, 0])
        v = y-mu-sign*.55*study.old.g(x)
        np.testing.assert_allclose(b, mu+.2*sign*(x-mu)+np.sqrt(.96)*v, atol=1e-14, rtol=0)


def test_all_four_adjusted_intervals_required():
    from extension import parent_repeat_summary as result
    rows = []
    for m, s, start in study.schedule():
        assert study.data_digest(*study.draw(m, s, 2)) == study.data_digest(*result.reconstruct(m, s, 2))
        if m != "null" and start == 0:
            d = 1 if m == "correlation" else -1
            rows.append(dict(mechanism=m, split=s, rule="matched", diff=d,
                             simultaneous_lo=d-.5, simultaneous_hi=d+.5))
    assert result.verdict(rows) is True
    rows[0]["simultaneous_lo"] = rows[0]["simultaneous_hi"] = 0
    assert result.verdict(rows) is False
    rows[0]["diff"] = None
    assert result.verdict(rows) is None
