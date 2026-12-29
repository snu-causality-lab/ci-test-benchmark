"""Reconstruct the v2.3 paired comparisons from the checked trial archives."""

import argparse
import json
from pathlib import Path

from extension import check_nonlinear_graphs, nonlinear_graphs_summary, paired_archive
from extension import sign_extension_check, sign_extension_summary
from extension.replay_kci_controls import EXPECTED, unpack
from extension.summarize_networks import digest, require


ROOT = EXPECTED.parent


def replay(paired, controls, work):
    pin = (ROOT / "nonlinear-graphs/SHA256SUMS").read_text().split()[0]
    require(digest(paired) == pin, "wrong paired archive")
    work.mkdir(exist_ok=False, parents=True)
    unpack(controls, (EXPECTED / "SHA256SUMS").read_text().split()[0], work / "original")
    raw = work / "raw"
    paired_archive.verify(paired, raw, results=ROOT)
    sign_raw, graph_raw = raw / "sign-raw", raw / "graph-raw"
    sign, graph = work / "sign-extension", work / "nonlinear-graphs"
    sign_extension_summary.summarize(sign_raw, work / "original/controls", sign)
    nonlinear_graphs_summary.run(graph_raw, graph)
    checks = (sign_extension_check.verify(sign_raw, sign), check_nonlinear_graphs.verify(graph_raw, graph))
    for folder, check in zip((sign, graph), checks, strict=True):
        original = ROOT / folder.name
        summary = json.loads((original / "summary.json").read_text())
        for name in (*summary["tables"], "summary.json"):
            require((folder / name).read_bytes() == (original / name).read_bytes(), f"mismatch {folder.name}/{name}")
        (folder / "independent.json").write_text(json.dumps(check, indent=2, sort_keys=True) + "\n")
        expected = json.loads((original / "independent.json").read_text())
        # The checker applies numerical tolerances to direct probes. Maxima can vary by BLAS.
        if folder == sign:
            for record in (expected, check):
                for test in record["numerical"].values():
                    test.pop("max_abs_difference")
        require(check == expected, f"verification mismatch {folder.name}")
    print("Verified all paired tables and both independent checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("paired", "controls", "work"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    replay(args.paired, args.controls, args.work)
