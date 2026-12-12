"""Bind a Slurm benchmark process and its descendants to one allocated CPU."""

import os
import sys


if __name__ == "__main__":
    if not os.environ.get("SLURM_JOB_ID") or not sys.argv[1:]:
        raise SystemExit("Pass a Python command inside a Slurm compute allocation")
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    if os.sched_getaffinity(0) != {cpu}:
        raise RuntimeError("benchmark process did not bind to one CPU")
    os.execv(sys.executable, [sys.executable, "-u", *sys.argv[1:]])
