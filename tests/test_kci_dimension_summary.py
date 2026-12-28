import math

import pytest

from extension.kci_dimension_summary import read_trial, resources
from extension.plot_kci_dimension import read_rates


def test_trial_hash_failure_and_duplicate():
    task = (1, "null", 0)
    row = dict(rep=0, method="cl_gp", case="1", split="null", status="TimeoutError", p="",
               wall_s=61, cpu_s=60, peak_mib=221, warnings=2, convergence=1, data_sha256="h")
    hashes = {task: "h"}
    wanted = {("cl_gp", 0)}
    with pytest.raises(ValueError, match="unpaired"):
        read_trial(dict(row, data_sha256="other"), task, wanted.copy(), hashes)
    with pytest.raises(ValueError, match="failure"):
        read_trial(dict(row, p=0.1), task, wanted.copy(), hashes)
    p, cost = read_trial(row, task, wanted, hashes)
    assert math.isnan(p) and not wanted
    with pytest.raises(ValueError, match="duplicate"):
        read_trial(row, task, wanted, hashes)
    summary = resources([cost, [1, 1, 110, 0, 0]])
    assert summary["total_cpu_s"] == 61 and summary["median_wall_s"] == 31
    assert summary["convergence_calls"] == 1 and summary["peak_worker_mib"] == 221


def test_figure_requires_complete_panel(tmp_path):
    path = tmp_path / "rates.csv"
    path.write_text("case,method,split\n0,base,null\n")
    with pytest.raises(ValueError, match="incomplete"):
        read_rates(path)
