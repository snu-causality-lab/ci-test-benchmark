"""Checks for the retrospective GFCM–KCI graph comparison."""

import numpy as np
import pytest

from ci_benchmark.runner import data_digest
from extension import gfcm_graph_summary as study


def test_matching_curved_evaluation_examples_and_archived_kci_counts():
    shards, trials = study.inputs()
    tasks = study.schedule()
    assert len(tasks) == len(trials) == 48
    assert {t["graph_id"] for _, t in tasks} == set(trials)
    assert [t["density"] for _, t in tasks] == ["sparse"] * 24 + ["dense"] * 24
    i, task = tasks[0]
    arcs, data, _ = study.ng.population(task)
    assert shards[i]["data_sha256"] == data_digest(data)
    target = study.independent.targets(task["nodes"], arcs)
    original = trials[task["graph_id"]]
    row = study.archived(task, target, original)
    assert row["adj_correct"] == 28 and row["collider_correct"] == 12
    with pytest.raises(ValueError, match="unpaired"):
        study.archived(task, target, dict(original, split="training"))
    with pytest.raises(ValueError, match="bad KCI score"):
        study.archived(task, target, dict(original, adj_f1="1"))


def collider():
    return dict(alpha=.1, status="ok", wall_s=.3, cpu_s=.2, rss_mib=125., warning_count=0,
                trace=[[0, 1, [], .1], [0, 2, [], .11], [1, 2, [], .01],
                       [0, 1, [2], .1], [1, 2, [0], .02]],
                queries_by_order=[3, 2, 0, 0], edges=[[0, 1], [1, 2]], separators=[[0, 2, []]],
                colliders=[[0, 1, 2]])


TARGET = ({(0, 1), (1, 2)}, {(0, 1, 2)})


def test_replay_disallows_wrong_decisions_extra_metadata_and_invalid_costs():
    row = study.replay(collider(), {"nodes": 3}, TARGET)
    assert row["adj_f1"] == row["collider_f1"] == 1.
    bad = collider()
    bad["trace"][0][-1] = .101
    with pytest.raises(ValueError):
        study.replay(bad, {"nodes": 3}, TARGET)
    for change in (dict(alpha=.05), dict(colliders=[]), dict(trace=collider()["trace"][:-1]),
                   dict(host="private"), dict(cpu_s=-.5), dict(warning_count=1.5)):
        with pytest.raises(ValueError):
            study.replay(dict(collider(), **change), {"nodes": 3}, TARGET)


def test_failed_search_remains_in_paired_means():
    failed = dict(alpha=.1, status="method_error", error="ValueError", wall_s=.01,
                  cpu_s=.01, rss_mib=85., warning_count=0, trace=[[0, 1, [], None]])
    rows = []
    for gid in (5, 8):
        task = dict(graph_id=gid, density="sparse", nodes=3)
        rows.append(study.replay(collider(), dict(task, method=study.KCI), TARGET))
        rows.append(study.replay(collider() if gid == 5 else failed, dict(task, method=study.GFCM), TARGET))
    ix = np.array([[0, 0], [0, 1], [1, 1]])
    scores, differences = study.aggregate(rows, "all", ix)
    assert scores[1]["scheduled"] == 2 and scores[1]["completed"] == 1
    assert scores[1]["collider_f1"] == scores[1]["adj_f1"] == .5
    assert differences[0]["diff"] == .5 and differences[0]["tied"] == 1
    assert differences[0]["higher"] == 1 and differences[0]["lower"] == 0
    with pytest.raises(ValueError, match="unpaired"):
        study.aggregate(rows[:-1], "all", ix)


def test_archive_requires_pinned_bytes_when_replaying(tmp_path):
    archive = tmp_path / "gfcm-graph.tar.gz"
    archive.write_bytes(b"untrusted")
    (tmp_path / "summary.json").write_text('{"archive_sha256":"0000"}')
    with pytest.raises(ValueError, match="wrong archive"):
        study.run(archive, tmp_path / "out", verify=tmp_path)
    assert not (tmp_path / "out").exists()
