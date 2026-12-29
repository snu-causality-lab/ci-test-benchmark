"""Paired evaluation graphs and query seeds for the RCoT extension."""
from itertools import product

from extension import large_rcot as study


def test_same_graphs_and_complete_crossing():
    tasks = study.schedule()
    assert [r["graph_id"] for r in tasks] == [*range(12, 36), *range(48, 72)]
    assert {r["density"] for r in tasks} == {"sparse", "dense"}
    for task in tasks:
        assert task["n"] == 1024 and task["omega"] == 1.6 and task["split"] == "evaluation"
        jobs = study.order(task["graph_id"])
        assert len(jobs) == 4 and set(jobs) == set(product(("rcot_25", "rcot_100"), (.05, .10)))
        assert jobs == study.order(task["graph_id"])
    assert {study.settings.adapter(m) for m in study.METHODS} == {"rcot_causal_learn"}
    assert len(study.source()) == 64


def test_input_fingerprints_include_prefix():
    task = study.schedule()[0]
    _, data = study.size.population(task)
    assert data.shape == (1024, 20)
    assert study.sample(task, data) == (study.ng.data_digest(data), study.ng.data_digest(data[:256]))


def test_marginal_only_and_graph_recall_preserve_threshold_boundary():
    from itertools import combinations
    from extension import large_rcot_summary as report

    task = study.schedule()[0]
    values = {p: 1. for p in combinations(range(20), 2)}
    values[0, 1], values[0, 2] = .05, .08
    ref = dict(truth=({(0, 1)}, set()), marginal=values, sample="full", prefix="small")
    first, second = (report.baseline(task, ref, a) for a in study.ALPHAS)
    assert first["adj_f1"] == 1. and first["fp"] == 0 and first["cpu_s"] is None
    assert second["adj_f1"] == 2/3 and second["fp"] == 1 and second["queries"] == 190


def test_joint_contrasts_and_failed_search_cost():
    from extension import large_rcot_summary as report

    rows = []
    for t in study.schedule():
        for alpha in study.ALPHAS:
            for j, method in enumerate(report.ALL):
                failed = j == 0 and t["graph_id"] == 12
                timed = method != report.HSIC
                rows.append(dict(**t, alpha=alpha, method=method, status="method_error" if failed else "ok",
                                 adj_f1=0. if failed else 1.-j/8, retained=0 if failed else 2,
                                 true_edges=2, fp=None if failed else j, queries=190,
                                 cpu_s=3 if timed else None, wall_s=4 if timed else None,
                                 warning_count=1 if timed else None, rss_mib=70 if timed else None))
    tables = report.analyze(rows)
    first = tables["comparison"][0]
    assert first["completed"] == 47 and first["failures"] == 1 and first["total_cpu_s"] == 144
    assert first["adj_f1"] == 47/48
    assert len(tables["contrasts"]) == 20
    diff = tables["contrasts"][0]
    assert (diff["left"], diff["right"]) == study.METHODS
    assert abs(diff["difference"]-(47/48-.875)) < 1e-12
    assert diff["simultaneous_lo"] < diff["difference"] < diff["simultaneous_hi"]


def test_reject_another_large_graph_archive(tmp_path):
    import pytest
    from extension import large_rcot_summary as report

    path = tmp_path/"wrong.tar.gz"
    path.write_bytes(b"invalid archive")
    with pytest.raises(ValueError, match="reference archive"):
        report.references(path)


def test_published_large_graph_table_and_contrasts():
    import csv
    import numpy as np
    import pytest
    from extension import large_rcot_summary as report

    root = study.base.ROOT
    folder = root/"results/frequency/large-rcot"

    def rows(name):
        with (folder/name).open(newline="") as stream:
            return list(csv.DictReader(stream))

    trials = rows("trials.csv")
    summaries = rows("comparison.csv")
    contrasts = rows("contrasts.csv")
    assert (len(trials), len(summaries), len(contrasts)) == (480, 10, 20)
    means = {}
    for cell in summaries:
        alpha, m = float(cell["alpha"]), cell["method"]
        subset = [r for r in trials if float(r["alpha"]) == alpha and r["method"] == m]
        assert len({r["graph_id"] for r in subset}) == len(subset) == 48
        assert all(r["status"] == "ok" for r in subset)
        f1 = [2*int(r["retained"])/(int(r["true_edges"])+int(r["retained"])+int(r["fp"])) for r in subset]
        means[alpha, m] = np.mean(f1)
        assert float(cell["adj_f1"]) == pytest.approx(means[alpha, m])
        if m in study.METHODS:
            assert all(int(r["warning_count"]) == 8*(int(r["queries"])-190) for r in subset)
    for row in contrasts:
        a, left, right = float(row["alpha"]), row["left"], row["right"]
        assert float(row["difference"]) == pytest.approx(means[a, left]-means[a, right])
        if left in study.METHODS:
            lo, hi = float(row["simultaneous_lo"]), float(row["simultaneous_hi"])
            if right in study.METHODS:
                assert lo < 0 < hi
            elif right == "kci_causal_learn":
                assert hi < 0
            else:
                assert lo > 0
    order = [report.HSIC, *study.METHODS, "gcm_krr", "kci_causal_learn"]
    line = " | ".join(f"{means[.05, m]:.3f}"[1:] for m in order)
    assert line in (root/"EVIDENCE.md").read_text()
