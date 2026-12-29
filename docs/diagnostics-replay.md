# Reproduce the additional sensitivity analyses

| Question | Design | Results |
| --- | --- | --- |
| How much power do conservative KCI settings retain? | [Comparison without a lower size cutoff](kci-conservative-plan.md) | [22 KCI configurations](../results/kci-conservative/README.md) |
| Which direction comparisons change when we use kernel ridge GCM as the reference? | [Paired direction study](direction-plan.md) | [80 contrasts](../results/direction/pairs/README.md) |
| How much varies across sets of the same size? | [Sample 16 queries at a time](healthcare-subsets-plan.md) | [Two ways to match the counts](../results/networks/healthcare-bank/subsets/README.md) |
| Does the choice of fixed queries affect selection on HEALTHCARE? | [Oracle PC-Stable queries](healthcare-plan.md) | [Results on held-out searches](../results/networks/healthcare-bank/README.md) |

These retrospective analyses leave the previous results unchanged. The [KCI plan and runner](https://github.com/snu-causality-lab/ci-test-benchmark/commit/25683352eb80c78b8382dcc73580d7332294dc2f) and [HEALTHCARE plan and runner](https://github.com/snu-causality-lab/ci-test-benchmark/commit/6ad836ff11fd7f023ce26fa417e4bc09c3ec8a90) preceded their new trials. The direction contrasts reuse the v2.4.0 trials. We specified the [comparison at a fixed query count](https://github.com/snu-causality-lab/ci-test-benchmark/commit/53848efe7967407c81675180e82c4eab2ab12266) after inspecting the preliminary results for all 198 queries.

## Rebuild the published tables

Use the v2.6.0 checkout with the [recorded environment](reproduction.md#install-the-recorded-backends) on a Linux compute host. Run from the repository root with `work` set to a new directory.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
url=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
mkdir "$work"
for item in v2.2.0/kci-controls-v2.2.0.tar.gz v2.4.0/ci-robustness-v2.4.0.tar.gz \
            v2.5.0/network-scores-v2.5.0.csv.gz v2.5.0/kci-screen-v2.5.0.tar.gz \
            v2.6.0/kci-conservative-v2.6.0.tar.gz v2.6.0/healthcare-answers-v2.6.0.csv.gz
do
    curl -fL "$url/$item" -o "$work/${item##*/}"
done
python -m extension.replay_diagnostics "$work" "$work/replay"
```

The [replay script](../extension/replay_diagnostics.py) checks the archived hashes for [v2.2.0](../results/kci-controls/SHA256SUMS), [v2.4.0](../results/direction/SHA256SUMS), [v2.5.0](../results/kci-screen/SHA256SUMS) and [v2.6.0](../results/kci-conservative/SHA256SUMS). It compares the new CSV and JSON outputs byte for byte. The HEALTHCARE replay checks recorded answers against the published query list and uses the earlier PC-Stable scores. The direction check reconstructs all native and calibrated rates before computing new paired intervals. The KCI check compares 32,000 answers against v2.2.0 and 24,000 against v2.5.0. These counts overlap by 8,000.

## Recompute CI calls

For KCI, run the first command with array indices 0–99. For HEALTHCARE, run the second in a separate array with indices 0–99. Use one CPU per worker, the thread limits above and fresh output paths. The HEALTHCARE run needs the earlier [fitted models, truth records, datasets and original search shards](reproduction.md#external-fitted-networks) and the mixed backend environment. Use the same numerical libraries and runtime as the archived run.

```bash
python -m extension.kci_conservative "$work/kci" "$SLURM_ARRAY_TASK_ID"
python -m extension.healthcare_bank "$work/models" "$work/truth" "$work/data" \
  "$work/shards" "$work/new-answers" "$SLURM_ARRAY_TASK_ID"
```

After the arrays finish, run each summary once. The KCI command uses the earlier controls extracted during replay. Use a fresh directory for each output. Compare counts, rates, selection and failures. Timings and memory measurements depend on the host.

```bash
python -m extension.kci_conservative_summary "$work/kci" "$work/replay/original/controls" \
  "$work/kci-tables" --screen "$work/kci-screen-v2.5.0.tar.gz"
python -m extension.healthcare_summary "$work/models" "$work/truth" "$work/shards" \
  "$work/new-answers" "$work/network-scores-v2.5.0.csv.gz" "$work/network-tables"
```

## Additional comparisons

Use the current checkout and the same `work` directory as above. Both comparisons reuse public trials. The [KCI cutoff study](../results/kci-rank-transfer/README.md) needs the v2.2.0 and v2.6.0 KCI archives. The [HEALTHCARE comparison by class](../results/networks/healthcare-bank/classes/README.md) needs the v2.5.0 network scores and v2.6.0 HEALTHCARE answers. Pick fresh output directories for each run.

```bash
set -eu
python -m extension.kci_rank_transfer "$work" "$work/rank-transfer" --verify
python -m extension.healthcare_classes "$work/healthcare-answers-v2.6.0.csv.gz" \
    "$work/network-scores-v2.5.0.csv.gz" "$work/classes"
for f in rates.csv choices.csv contrasts.csv summary.json
do
    cmp "$work/classes/$f" "results/networks/healthcare-bank/classes/$f"
done
```
