"""Verify query identities and summarize residual signal estimates."""
import argparse
import json
from pathlib import Path

import numpy as np

from extension import residual_signal as study
from extension.kci_dimension_summary import write
from extension.summarize_networks import digest, require


def summarize(rows, group, width):
    sub = [r for r in rows if r["group"] == group]
    a = np.abs([r[f"signal_{width}"] for r in sub])
    err = np.array([r[f"mcse_{width}"] for r in sub])
    check = np.array([r[f"gaussian_{width}"] - r["gaussian_exact"] for r in sub])
    require(np.isfinite([a, err, check]).all() and (err >= 0).all(), "invalid estimates")
    return dict(group=group, block=width, queries=len(sub), median=np.median(a),
                below_2=int(sum(a < 2)), from_2_to_3=int(sum((a >= 2) & (a < 3))),
                at_least_3=int(sum(a >= 3)), mcse_median=np.median(err),
                near_2=int(sum(abs(a-2) <= 2*err)), near_3=int(sum(abs(a-3) <= 2*err)),
                gaussian_rmse=np.sqrt(np.mean(check**2)), gaussian_max=np.max(abs(check)),
                first=sum(r["prior_queries"] == 0 for r in sub))


def main(raw, work, output):
    code = digest(Path(study.__file__))
    rows = []
    for i in range(48):
        doc = json.loads((work/f"{i:02d}.json").read_text())
        require(doc["source"] == code, "inconsistent source")
        for row, target in zip(doc["rows"], study.selection(raw, i)[2], strict=True):
            require(target.items() <= row.items(), "wrong query")
            rows.append(row)
    require(sum(r["group"] == "removed" for r in rows) == 694, "missing stopping queries")
    summary = [summarize(rows, g, w) for g in ("removed", "survived") for w in study.WIDTHS]
    output.mkdir(parents=True)
    write(output/"signals.csv", rows)
    write(output/"counts.csv", summary)
    report = dict(source=code, analysis=digest(Path(__file__)), seed=study.SEED, graphs=48,
                  batch_size=study.SIZE, batches=study.BATCHES, model_pairs=48*study.SIZE*study.BATCHES,
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "work", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    main(args.raw, args.work, args.output)
