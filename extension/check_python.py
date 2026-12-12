"""Check seeded reproducibility and size the slowest Python extension backends."""

import json
import os
from time import perf_counter, process_time

import numpy as np

from ci_benchmark.methods import run
from ci_benchmark.runner import installed_versions


def check():
    data = np.random.default_rng(82017)
    z = data.normal(size=(144, 3))
    x = .5 * z[:, 0] + data.normal(size=144)
    gaussian_y = .5 * z[:, 0] + data.normal(size=144)
    binary_y = (gaussian_y > 0).astype(int)
    results = {}
    for method, y, label in (
        ("fastkci_author", gaussian_y, "fastkci"),
        ("ciml_author", gaussian_y, "ciml_continuous"),
        ("ciml_author", binary_y, "ciml_mixed"),
    ):
        calls = []
        for _ in range(2):
            start_wall, start_cpu = perf_counter(), process_time()
            pvalue = run(method, x, y, z, np.random.default_rng(813))
            calls.append({
                "pvalue": pvalue,
                "wall_s": perf_counter() - start_wall,
                "cpu_s": process_time() - start_cpu,
            })
        if calls[0]["pvalue"] != calls[1]["pvalue"]:
            raise AssertionError(f"{label} produced different p-values with the same seed")
        results[label] = calls
    print(json.dumps({
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "versions": installed_versions(),
        "results": results,
    }, indent=2))


if __name__ == "__main__":
    check()
