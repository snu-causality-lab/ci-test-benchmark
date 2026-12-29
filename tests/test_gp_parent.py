"""Check the matched GP follow-up without timing a full experiment."""
import json
import signal
import warnings

import numpy as np
import pytest

from ci_benchmark.runner import data_digest, seed_for
from extension import gp_parent as study, shared_parent as parent


def test_schedule_and_seeds_match_the_shared_parent_kci_grid(monkeypatch):
    jobs = study.schedule()
    assert jobs == parent.schedule() and len(jobs) == 120
    assert [(s, i) for s, start in jobs for i in range(start, start + 25)] == [
        (s, i) for s, n in (("reference", 1000), ("null", 1000), ("positive", 500), ("negative", 500))
        for i in range(n)]
    for split in parent.PLAN["counts"]:
        assert study.seed(split, 4) == seed_for("test", "kci", parent.PLAN["seed"], split, 4)
    for key, value in (("omega", .4), ("dz", 2), ("block", 50), ("sha256", "x"),
                       ("method", "kci_causal_learn"), ("cpu_limit_s", 30)):
        with monkeypatch.context() as patch, pytest.raises(ValueError):
            patch.setitem(study.PLAN, key, value)
            study.schedule()


def test_registered_gp_call_preserves_data_and_counts_notices(monkeypatch):
    convergence = pytest.importorskip("sklearn.exceptions").ConvergenceWarning
    sample = parent.draw("positive", 3, 1.6, 3)
    expected = study.seed("positive", 3)

    def fit(method, x, y, z, rng):
        assert method == "kci_causal_learn_gp"
        assert data_digest(x, y, z) == data_digest(*sample)
        assert all(not a.flags.writeable for a in (x, y, z))
        assert rng.random() == np.random.default_rng(expected).random()
        assert np.random.random() == np.random.RandomState(expected % 2**32).random_sample()
        assert 0 < signal.getitimer(signal.ITIMER_PROF)[0] <= 61
        for category in (convergence, convergence, RuntimeWarning):
            warnings.warn("discard this message", category)
        return .023

    monkeypatch.setattr(study.gp.study, "run", fit)
    handler = signal.getsignal(signal.SIGPROF)
    result = study.trial("positive", 3)
    assert signal.getsignal(signal.SIGPROF) == handler and signal.getitimer(signal.ITIMER_PROF) == (0., 0.)
    assert result["data_sha256"] == data_digest(*sample)
    row, = result["calls"]
    assert (row["method"], row["setting"], row["status"], row["p"], row["seed"]) == (
        "kci", "gp", "ok", .023, expected)
    assert row["warnings"] == 3 and row["convergence"] == 2
    assert row["warning_counts"] == {"ConvergenceWarning": 2, "RuntimeWarning": 1}
    assert row["cpu_s"] >= 0 and row["wall_s"] >= 0 and row["rss_mib"] > 0
    assert "discard this message" not in json.dumps(result)


def test_timeout_and_mutation_handling(monkeypatch):
    pytest.importorskip("sklearn")
    monkeypatch.setattr(study.gp.study, "run", study.gp.expire)
    row, = study.trial("reference", 1)["calls"]
    assert row["status"] == "TimeoutError" and row["p"] is None
    assert signal.getitimer(signal.ITIMER_PROF) == (0., 0.)

    def mutate(method, x, y, z, rng):
        x.setflags(write=True)
        x[0] = 1e6
        return .8

    monkeypatch.setattr(study.gp.study, "run", mutate)
    with pytest.raises(ValueError, match="mutated"):
        study.trial("null", 2)


def test_block_metadata_and_no_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "check_runtime", lambda: None)
    monkeypatch.setattr(study, "trial", lambda split, rep: {"rep": rep})
    study.run(tmp_path, 119)
    block = json.loads((tmp_path / "0119.json").read_bytes())
    expected = study.payload("negative", 475, study.source())
    expected["datasets"] = [{"rep": i} for i in range(475, 500)]
    assert block == expected
    with pytest.raises(ValueError, match="existing"):
        study.run(tmp_path, 119)
    with pytest.raises(ValueError, match="index"):
        study.run(tmp_path, 120)
