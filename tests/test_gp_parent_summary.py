import copy

import numpy as np
import pytest

from extension import gp_parent as study, gp_parent_summary as summary


def test_record_identity_and_resource_checks():
    row = dict(method="kci", setting="gp", seed=study.seed("null", 0), status="ok", p=.05,
               convergence=2, warnings=2, warning_counts={"ConvergenceWarning": 2},
               wall_s=1., cpu_s=1., rss_mib=50.)
    summary.validate(row, "null", 0)
    for k, v in (("p", -1), ("seed", 0), ("status", "TimeoutError"), ("warnings", 1),
                 ("warning_counts", {"Other": 2}), ("cpu_s", np.nan), ("wall_s", -1)):
        with pytest.raises(ValueError):
            summary.validate(dict(row, **{k: v}), "null", 0)
    summary.validate(dict(row, p=None, status="TimeoutError"), "null", 0)


def test_paired_gp_replay_and_missing_bank(monkeypatch):
    monkeypatch.setitem(summary.PLAN, "bootstrap", 8)
    values = {key: {s: np.arange(n, dtype=float)/n for s, n in summary.PLAN["counts"].items()}
              for key in summary.SETTINGS}
    rates, contrasts = summary.analyze(values)
    assert len(rates) == 36 and len(contrasts) == 30
    assert rates[0]["rejections"] == 51 and rates[1]["rejections"] == 49
    assert all(row["diff"] == 0 for row in contrasts)
    assert contrasts[0]["simultaneous_lo"] < 0 < contrasts[0]["simultaneous_hi"]
    missing = copy.deepcopy(values)
    missing["kci", "gp"]["reference"][0] = np.nan
    rates, contrasts = summary.analyze(missing)
    assert rates[1]["rate"] is None and contrasts[1]["diff"] is None
    assert rates[1]["worst_low"] <= .049 <= rates[1]["worst_high"]
