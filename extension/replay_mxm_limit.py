"""Replay one MEHRA query with the packaged and increased nnet fit limits."""
import json
from pathlib import Path
import sys
import tarfile
from time import perf_counter

import numpy as np

from ci_benchmark.column_types import encoded_columns
from ci_benchmark.mixed_backends import _mxm, _source_path
from extension.networks import read_draw, read_schema

data_dir, truth_file = map(Path, sys.argv[1:])
truth = json.loads(truth_file.read_text())
data, _, _ = read_draw(data_dir / "n2000-r03.bin", 2000, read_schema(data_dir / "schema.tsv", truth))
cols = [truth["names"].index(name) for name in ("Zone", "Year", "Hour")]
types = tuple(truth["types"][i] for i in cols)
ro, default = _mxm()
with tarfile.open(_source_path("MXM_1.5.5.tar.gz"), "r:gz") as source:
    text = source.extractfile("MXM/R/ci.mm.R").read().decode()
# Same pinned procedure. Pass the alternate resource limit only to multinom.
environment = ro.r["environment"](default)
ro.r["eval"](
    ro.r["parse"](text=ro.StrVector(["multinom_expanded <- function(...) nnet::multinom(..., MaxNWts=5000)"])),
    envir=environment,
)
patched = text.replace("MXM::ordinal.reg", "ordinal.reg").replace("nnet::multinom(", "multinom_expanded(")
ro.r["eval"](ro.r["parse"](text=ro.StrVector(patched.splitlines())), envir=environment)
modified = environment["ci.mm"]

x, y, z = data[:, cols[0]], data[:, cols[1]], data[:, cols[2:]]
frame = ro.DataFrame({
    f"V{k}": ro.r["factor"](ro.IntVector(values), ordered=False)
    for k, (values, levels) in enumerate(encoded_columns(x, y, z, types))
    if levels is not None
})
assert len(frame) == 3
out = dict(case="mehra", n=2000, replicate=3, query=["Zone", "Year", ["Hour"]], fits=[])
for limit, fit in ((1000, default), (5000, modified)):
    ro.r["set.seed"](20261223)
    t0 = perf_counter()
    row = {"max_nnet_weights": limit}
    try:
        test_statistic, log_p, _ = fit(1, 2, ro.IntVector([3]), frame)
        row.update(status="ok", p=float(np.exp(np.asarray(log_p).item())), statistic=float(np.asarray(test_statistic).item()))
    except Exception as exc:
        row.update(status="error", error=str(exc).strip())
    row["wall_s"] = perf_counter() - t0
    out["fits"].append(row)
assert out["fits"][0]["status"] == "error" and "1364" in out["fits"][0]["error"]
print(json.dumps(out, indent=2, allow_nan=False))
