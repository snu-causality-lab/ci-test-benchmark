"""Ensure that the accessible tables report the same rates as the verified outputs."""
import csv
from decimal import Decimal
from xml.etree import ElementTree

from extension import plot_sign_transfer as plot


def test_overview_matches_plotted_counts():
    folder = plot.ROOT / "results/paired-grid/cv"
    svg = plot.render()
    assert svg == (folder / "transfer.svg").read_text()
    assert ElementTree.fromstring(svg).tag.endswith("}svg")
    table = (plot.ROOT / "EVIDENCE.md").read_text().split("| Test and setting |")[1].split("\n\n", 1)[0]
    rows = table.splitlines()[2:]
    labels = ["Fisher Z, all covariates", "Kernel ridge GCM, .001", "Kernel ridge GCM, .01",
              "Kernel ridge GCM, separate cross-validation", "Empirical causal-learn KCI",
              "Causal-learn RCoT, 25 features", "Causal-learn RCoT, 100 features", "Tetrad FFCI, continuous"]
    for line, name, values in zip(rows, labels, plot.load(), strict=True):
        rates = [f"{a / 20:.2f} → {b / 20:.2f}" for a, b in zip(values[::2], values[1::2], strict=True)]
        assert line == "| " + " | ".join([name, *rates]) + " |"


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def test_nested_sample_table():
    grid = plot.ROOT / "results/paired-grid"
    page = (grid / "size/README.md").read_text()
    names = {"gcm_krr_0.001": "GCM .001", "gcm_krr_0.01": "GCM .01", "rcot_25": "RCoT 25", "rcot_100": "RCoT 100"}
    rates = {(p, r["dz"], r["method"], r["design"]): int(r["rejections"]) / 20
             for p in (grid, grid / "size") for r in read(p / "rates.csv")}
    changes = [r for r in read(grid / "size/contrasts.csv") if r["contrast"] == "change"]
    assert len(changes) == 12
    for row in changes:
        d, method = row["dz"], row["method"]
        rates_by_size = [" → ".join(f"{rates[p, d, method, s]:.2f}" for s in plot.ARMS)
                         for p in (grid, grid / "size")]
        diff, lo, hi = [f"{100 * Decimal(row[k]):+.2f}".replace("-", "−") for k in ("diff", "diff_lo", "diff_hi")]
        expected = [d, names[method], *rates_by_size, f"{diff} [{lo}, {hi}]"]
        assert "| " + " | ".join(expected) + " |" in page
