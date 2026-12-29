# Do the GFCM and FFCI defaults show a similar change?

**At d = 100, FFCI rose from 9.20% to 71.10% under the sign change.** The increase was 61.90 percentage points [59.50, 64.20]. GFCM stayed near 13% under both signs. Neither default met the narrower criterion of 2.5–7.5% under cancellation followed by more than 10% under reinforcement at any dimension. [How the cutoffs matter](../paired-screen/README.md)

[![Native rejection under both signs at five conditioning dimensions](rates.svg)](rates.csv)

The original [seven configurations](../sign-dimensions/README.md) and the two additions use the same 2,000 pairs at each dimension. The endpoints depend on only two covariates. Every extra column is irrelevant. Within each pair we change one coefficient sign. All datasets have n = 256 and satisfy conditional independence. These are single queries on continuous data. Neither the mixed-data performance nor the error rate of an adaptive search follows from these numbers.

**Column order and seed.** The continuous delegate uses seed 1729. The intervals condition on that seed. [Permuting the covariates](permutation/README.md) across the same 2,000 pairs changed 19.8% of decisions under reinforcement at d = 100. The net increase was 2.30 points.

## Added configurations

The difference is reinforcement minus near cancellation in percentage points. Brackets give pointwise 95% paired bootstrap intervals. The last column counts rejections under reinforcement alone and near cancellation alone. Under an unchanged rejection count a pair of tests can still disagree.

| Test | d | Near cancellation | Reinforcement | Difference [95% interval] | Discordant pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| GFCM | 2 | 8.00% | 7.90% | -0.10 [-0.35, +0.15] | 2 / 4 |
| FFCI | 2 | 5.90% | 6.20% | +0.30 [-0.90, +1.50] | 78 / 72 |
| GFCM | 3 | 9.85% | 9.90% | +0.05 [-0.35, +0.40] | 8 / 7 |
| FFCI | 3 | 6.20% | 6.05% | -0.15 [-1.40, +1.10] | 76 / 79 |
| GFCM | 20 | 19.25% | 20.90% | +1.65 [+0.15, +3.25] | 134 / 101 |
| FFCI | 20 | 8.20% | 17.70% | +9.50 [+7.90, +11.20] | 247 / 57 |
| GFCM | 50 | 12.65% | 12.75% | +0.10 [-0.75, +0.90] | 36 / 34 |
| FFCI | 50 | 8.90% | 56.70% | +47.80 [+45.30, +50.05] | 1005 / 49 |
| GFCM | 100 | 13.00% | 13.20% | +0.20 [-1.00, +1.35] | 74 / 70 |
| FFCI | 100 | 9.20% | 71.10% | +61.90 [+59.50, +64.20] | 1281 / 43 |

[Counts, Wilson intervals, costs and warnings](rates.csv) · [Paired results](contrasts.csv) · [All 45 comparisons and other cutoffs](../paired-screen/README.md) · [Plan](../../docs/sign-defaults-plan.md) · [Run record](summary.json)

All 40,000 calls returned p-values. We matched the sample identifiers in the earlier 112,000 calls, verified the 20,000 datasets and repeated the first call for each method, sign and dimension with explicit continuous flags. At d = 100 median GFCM wall time was about 19.4 s per call and median process CPU time about 11.7 s, with peak worker memory of 1,133 MiB. For FFCI the corresponding values were 44 ms, 30 ms and 224 MiB.

We use the GFCM authors' implementation and Tetrad FFCI with the registered defaults. The latter uses its continuous delegate. At d = 100 the initial 50 blocks exceeded a ten-minute scheduler limit. We kept the first 200 completed blocks from lower dimensions and reran all 50 high-dimensional blocks unchanged with 50 minutes each. Twenty-eight completed. The other 22, all on one node, hit the second limit. We scheduled only those blocks again, with two independent one-CPU tasks per node and a two-hour allowance. Fifteen finished. Slurm ended the remaining seven 30 seconds after the first task finished. We reran those seven as individual jobs on separate nodes. Every retry preserved the entire block, library versions, method order and seeds.

**Timing caveat.** The cost table describes completed blocks. The incomplete attempts used about 1,785 additional allocated CPU minutes (50 × 10 + 22 × 50 + 7 × 26.4). This is approximate elapsed allocation time, separate from measured process CPU time. The 15 blocks from the multi-node job shared hardware with other processes. Compare CPU and wall time separately. The table does not estimate a speed ratio on matched hardware.

## Reproduction

[Replay the archived trials](../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) to reconstruct the 20,000 datasets, check identifiers against all 112,000 earlier calls, compare three files with this directory and rebuild the heat map.

For new measurements, [install GFCM and FFCI](../../docs/reproduction.md#run-the-gfcm-and-ffci-comparison) once. In each task, including the summary, use the [fresh trial setup](../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and add the following exports.

```bash
ci_typed_runtime="$PWD/.runs/gfcm-ffci-runtime"
export JAVA_HOME="$ci_typed_runtime/java" CI_BENCHMARK_FFCI_JAR="$ci_typed_runtime/tetrad.jar"
export PYTHONPATH="$ci_typed_runtime/python${PYTHONPATH:+:$PYTHONPATH}"
```

Run the first command for each index from 0 through 249. Run the second once after every task completes. The optional `--probe` repeats successful calls from replicate zero for each sign, dimension and method with explicit continuous flags.

```bash
ci_trial extension.sign_defaults "$work/defaults-raw" "$index"
# After all 250 tasks finish
ci_trial extension.sign_defaults_summary "$work/defaults-raw" "$work/sign-defaults" \
    --archive "$work/sign-defaults.tar.gz" --prior "$prior" --probe
```

The first call in each worker includes backend initialization. Peak resident memory is the worker's high-water mark. Checks on data, seeds and p-values are separate from timing measurements.
