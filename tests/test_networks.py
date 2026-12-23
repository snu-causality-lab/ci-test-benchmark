"""Checks for mixed-input translation and failure accounting in network runs."""

from time import sleep

import numpy as np
import pytest

from extension import networks


def draw(tmp_path):
    x = np.array([[1.0, 2, 0], [2, 2, 0], [3, 2, 1], [5, 2, 1]], dtype="<f8")
    file = tmp_path / "draw.bin"
    x.tofile(file)
    data, constant, missing = networks.read_draw(file, 4, (0, 0, 3))
    np.testing.assert_array_equal(data, x)
    assert list(constant) == [False, True, False]
    assert list(missing) == [0, 0, 1]
    return networks.Draw(data, constant, missing, ["continuous", "continuous", "nominal"], [4])


def test_constant_policy_and_types(tmp_path, monkeypatch):
    observed = []

    def fake_test(method, x, y, z, rng, column_types):
        observed.append((z.copy(), column_types, rng.integers(2**32)))
        return 0.03

    monkeypatch.setattr(networks, "run", fake_test)
    data = draw(tmp_path)
    assert data.flags(0, 2, (1,)) == dict(constant_endpoint=False, constant_z=1, absent_levels=1)
    assert data.evaluate("gfcm_author", 0, 1, (2,)) == 1.0
    assert data.evaluate("gfcm_author", 0, 2, (1,)) == data.evaluate("gfcm_author", 0, 2, ()) == 0.03
    assert len(observed) == 2
    assert observed[0][0].shape == (4, 0)
    assert observed[0][1] == ("continuous", "nominal")
    assert observed[0][2] == observed[1][2]


def test_live_query_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(networks, "run", lambda *args, **kwargs: 0.02)
    result = networks.live(lambda *args: None, "gfcm_author", draw(tmp_path), [0, 1, 2], 0.05, 2, 2)
    assert result["status"] == "query_budget"
    assert result["requests"] == 2 and result["constant_endpoint_requests"] == 1
    assert "edges" not in result


@pytest.mark.skipif("fork" not in networks.multiprocessing.get_all_start_methods(), reason="fork required")
def test_deadline_keeps_fixed_answers_and_restarts_worker(tmp_path, monkeypatch):
    def fake_test(*args, **kwargs):
        sleep(5)

    monkeypatch.setattr(networks, "run", fake_test)
    queries = [dict(i=0, j=1, z=[], is_null=True), dict(i=0, j=2, z=[], is_null=False)]
    worker = networks.Worker("gfcm_author", {"bank": queries}, {"wall_seconds": 4, "call_seconds": 0.1}, 10)
    try:
        result = worker.execute("fixed", draw(tmp_path), queries)
        assert [q["status"] for q in result["queries"]] == ["ok", "wall_budget"]
        assert result["queries"][0]["p"] == 1.0
        assert result["cpu_s"] is None and worker.process is None
        monkeypatch.setattr(networks, "run", lambda *args, **kwargs: 0.02)
        result = worker.execute("fixed", draw(tmp_path), queries)
        assert [q["status"] for q in result["queries"]] == ["ok", "ok"]
        assert result["queries"][1]["p"] == 0.02 and not result["warm"]
    finally:
        worker.close(graceful=True)
