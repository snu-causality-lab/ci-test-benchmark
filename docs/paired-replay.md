# Reproduce the sign comparison and nonlinear graph searches

The [sign comparison](../results/sign-extension/README.md) reuses two linear models from the earlier controls. The [graph study](../results/nonlinear-graphs/README.md) uses new paired structural equations. The [design commit](https://github.com/snu-causality-lab/ci-test-benchmark/commit/a7d6e595c6afd2e12bf733c717b1b402751cb66d) contains the two plans, schedules and runners. Run from the repository root on a Linux compute host in the [recorded environment](reproduction.md#install-the-recorded-backends).

## Replay the archived calls

Use the [paired archive](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.3.0) and the [original controls](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.2.0). Set `work` to a fresh directory on the compute host.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
url=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
mkdir "$work"
curl -fL "$url/v2.3.0/ci-paired-v2.3.0.tar.gz" -o "$work/paired.tar.gz"
curl -fL "$url/v2.2.0/kci-controls-v2.2.0.tar.gz" -o "$work/controls.tar.gz"
python -m extension.replay_paired "$work/paired.tar.gz" "$work/controls.tar.gz" "$work/replay"
python -m extension.nonlinear_probes "$work/replay/raw/graph-raw" > "$work/probes.json"
```

[Replay code](../extension/replay_paired.py) checks the [paired archive digest](../results/nonlinear-graphs/SHA256SUMS) and the [original digest](../results/kci-controls/SHA256SUMS), then verifies shard identities and input hashes. It rebuilds the CSVs and run summaries byte for byte. The independent checks verify the ordered graph decisions and selection rule, and compare numerical probes against stated tolerances. Floating-point differences in the maximum discrepancy across probes can depend on the host. The [packaging code](../extension/paired_archive.py) removes machine names from the new archive.

## Run fresh trials

Use two Slurm arrays with a single CPU per task, no GPU and the thread limits above. Run each command in its own array. Use indices 0–99 for [sign controls](sign-extension-plan.md) and 0–863 for the [graph experiment](nonlinear-graphs-plan.md). Use fresh output directories.

```bash
python extension/one_cpu.py -m extension.sign_extension "$work/sign" "$SLURM_ARRAY_TASK_ID"
python extension/one_cpu.py -m extension.nonlinear_graphs "$work/graph" "$SLURM_ARRAY_TASK_ID"
```

The original sign comparison requires the same data hashes as the archive. Use the replay's original controls directory below. Run each command once after the arrays finish. Timing, memory, compression metadata and output file hashes may change across executions.

```bash
python -m extension.sign_extension_summary "$work/sign" "$work/replay/original/controls" "$work/sign-tables"
python -m extension.sign_extension_check "$work/sign" "$work/sign-tables"
python -m extension.nonlinear_graphs_summary "$work/graph" "$work/graph-tables"
python -m extension.check_nonlinear_graphs "$work/graph" "$work/graph-tables"
```
