"""Check the published v2 trial archive and reproduce the benchmark tables."""

import argparse
from hashlib import file_digest
from pathlib import Path
import subprocess
import sys
import tarfile

PIN = "722d543598eeec657e7a94df648dc8805db93da58023d3ed7f0f792e4576238e"


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def run(module, *args):
    subprocess.run([sys.executable, "-m", "extension." + module, *args], check=True)


def replay(archive, work, full):
    if digest(archive) != PIN:
        raise ValueError("unrecognized trial archive")
    work.mkdir(parents=True, exist_ok=False)
    raw = work / "raw"
    with tarfile.open(archive) as data:
        data.extractall(raw, filter="data")
    run("participate", "compare", raw / "entry-full")
    run("challenge_summary", raw / "challenge-raw", work / "challenge-v2")
    run("check_challenge", raw / "challenge-raw", work / "challenge-v2", work / "independent.json")
    run("plot_challenge", work / "challenge-v2/rates.csv", work / "challenge-v2/size.svg")
    run("budget_scale", "summarize", raw / "grid", raw / "scale", work / "budget-scale")
    run("rating_stability", "suites/rating-stability.json", work / "rating-stability",
        "--replay", raw / "queries.json.gz")
    graph = Path("results/large-graphs")
    names = ["challenge-v2", "budget-scale", "rating-stability"]
    if full:
        run("check_nulls", raw / "challenge-raw", work / "nulls.json")
        graph = work / "large-graphs"
        run("large_graphs", "summarize", "suites/large-graphs.json", raw / "lg-raw", graph)
        names.append("large-graphs")
    run("large_graphs_summary", "suites/large-graphs.json", graph)
    for name in names:
        for expected in sorted((Path("results") / name).glob("*.csv")):
            if digest(expected) != digest(work / name / expected.name):
                raise ValueError(f"comparison did not reproduce: {expected}")
    if digest(Path("results/challenge-v2/size.svg")) != digest(work / "challenge-v2/size.svg"):
        raise ValueError("figure did not reproduce")
    print("Verified the public tables and figure. Raw graph replay:", full)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--full", action="store_true", help="recheck KCI/G² and all graph traces")
    args = parser.parse_args()
    replay(args.archive, args.work, args.full)
