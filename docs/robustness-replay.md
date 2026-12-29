# Reproduce the direction, collider and OLS comparisons

The [direction study](../results/direction/README.md) reverses the innovation correlation. The [collider study](../results/collider-rules/README.md) reuses each selected PC-Stable skeleton. We chose these questions after seeing the original studies, then published the [designs and schedules](https://github.com/snu-causality-lab/ci-test-benchmark/commit/cbf4ce510fad695c4960f57c69ac1e049ef20040) before running the new comparisons. The [OLS diagnostic](../results/sign-extension/ols.md) uses the earlier paired data.

## Replay the published trials

Use the v2.4.0 checkout and the [recorded environment](reproduction.md#install-the-recorded-backends) on a Linux compute host. Run from the repository root. Set `work` to a new directory on that host.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
url=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
mkdir "$work"
curl -fL "$url/v2.4.0/ci-robustness-v2.4.0.tar.gz" -o "$work/followup.tar.gz"
curl -fL "$url/v2.3.0/ci-paired-v2.3.0.tar.gz" -o "$work/paired.tar.gz"
python -m extension.replay_robustness "$work/followup.tar.gz" "$work/paired.tar.gz" "$work/replay"
```

The [replay](../extension/replay_robustness.py) verifies both [new](../results/direction/SHA256SUMS) and [previous](../results/nonlinear-graphs/SHA256SUMS) archive hashes. It checks shard identities, reconstructs the data, recomputes decisions and compares 12 output files byte for byte. It retains the measured times. The independent checks cover [both rejection rules and intervals](../extension/direction_check.py) and [collider errors and contrasts](../extension/collider_checks.py). The archived trial records omit machine names.

The replay checks 96 earlier aggregate rows. A separate [historical comparison](../results/direction/historical.json) also used the original challenge and KCI grid shards. To repeat that check, add `--challenge-raw` and `--grid-raw` with the respective shard directories to the [direction summary](../extension/direction_summary.py) command. This adds two fields to its JSON output.

## Recompute CI calls

Use one CPU per task, the thread limits above and fresh output paths. For [direction](direction-plan.md) run array indices 0–127. For [colliders](collider-rules-plan.md) run indices 0–575 with the original v2.3.0 searches extracted above. Each collider task saves the original shard number, which can differ from the new array index.

```bash
# Run each line in its own array.
python -m extension.direction "$work/directions" "$SLURM_ARRAY_TASK_ID"
python -m extension.collider_rules "$work/replay/paired/graph-raw" "$work/majority" "$SLURM_ARRAY_TASK_ID"
```

Once all tasks finish, run the following commands once. Compare rates, differences, completion and error counts. Resource measurements can vary across machines.

```bash
graphs="$work/replay/paired/graph-raw"
python -m extension.direction_summary "$work/directions" "$work/dr"
python -m extension.direction_check "$work/directions" "$work/dr"
python -m extension.collider_summary "$graphs" "$work/majority" "$work/scores"
python -m extension.collider_checks "$graphs" "$work/majority" "$work/checks" --scores "$work/scores"
python -m extension.ols_sensitivity "$work/replay/paired/sign-raw" "$work/ols"
```
