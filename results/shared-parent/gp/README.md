# GP fitting when both endpoints share a nonlinear parent

**GP KCI rejected 5.2% of evaluation nulls. Its calibrated power was 73.8% for positive and 65.4% for negative correlation.** On these same draws, GP fitting gained 23.4 and 20.8 percentage points of calibrated power over empirical KCI. Kernel ridge GCM with penalty .0001 gained 13.8 and 18.6 points over GP KCI. These comparisons are specific to this nonlinear mechanism.

We ran the [registered causal-learn GP configuration](../../../docs/ci-tests/kci.md#kci-causal-learn-gp) on the same 3,000 samples as the [earlier settings](../README.md). Both endpoints depend on the same sine and cosine of a common parent. Each sample has 256 rows, three conditioning variables and sine frequency 1.6. We chose this comparison after seeing the other settings and [specified the GP analysis](../../../docs/gp-parent-plan.md) before fitting it.

## Size and power at 5%

The primary endpoint was the native null rejection rate of GP KCI. It rejected 52 of 1,000 evaluation nulls, with an exact 95% interval of [3.9, 6.8]%. The upper limit was below the planned 10% warning threshold. This leaves uncertainty about control at the nominal 5% level.

Entries below are percentages with pointwise 95% intervals. Native rates use Wilson intervals. The calibrated rates use percentile intervals from 2,000 paired resamples. Each method has a separate bank of 1,000 reference null p-values computed on the same reference samples. A calibrated rejection requires a p-value strictly below the 50th smallest reference p-value. The evaluation nulls and the 500 alternatives at each sign use independent draws.

| Setting | Native Type I | Calibrated Type I | Calibrated power +.20 | Calibrated power −.20 |
| --- | ---: | ---: | ---: | ---: |
| KCI, GP fit | 5.2 [4.0, 6.8] | 6.4 [3.5, 9.0] | 73.8 [68.0, 78.6] | 65.4 [58.6, 71.8] |
| KCI, empirical | 14.5 [12.5, 16.8] | 6.1 [3.6, 7.9] | 50.4 [41.4, 56.0] | 44.6 [37.0, 51.2] |
| KCI, balanced | 67.0 [64.0, 69.8] | 5.5 [4.0, 7.4] | 74.2 [69.6, 80.6] | 0.0 [0.0, 0.0] |
| Kernel ridge GCM, .0001 | 6.0 [4.7, 7.6] | 5.8 [4.1, 7.6] | 87.6 [84.4, 90.4] | 84.0 [79.6, 87.6] |
| Kernel ridge GCM, .001 | 9.0 [7.4, 10.9] | 6.6 [4.2, 8.4] | 91.4 [88.4, 93.8] | 70.0 [62.0, 75.0] |
| Kernel ridge GCM, CV | 9.7 [8.0, 11.7] | 5.6 [4.2, 8.7] | 90.8 [87.6, 93.4] | 63.6 [58.6, 71.6] |

The 0.0–0.0% bootstrap interval for balanced KCI reflects no observed detections in 500 trials. It cannot exclude positive power in the population.

## Paired differences

Entries subtract the comparator from GP KCI in percentage points. For the five native Type I error differences, the 95% intervals cover all ten discordance probabilities simultaneously. For power the intervals are pointwise. Each bootstrap draw resamples the reference bank and evaluation splits independently, sharing indices across settings. An interval crossing zero leaves the ordering uncertain.

| Comparator | Native Type I | Calibrated power +.20 | Calibrated power −.20 |
| --- | ---: | ---: | ---: |
| KCI, empirical | -9.3 [-13.1, -5.4] | 23.4 [18.2, 32.0] | 20.8 [13.6, 28.6] |
| KCI, balanced | -61.8 [-66.9, -56.0] | -0.4 [-7.6, 4.8] | 65.4 [58.6, 71.8] |
| Kernel ridge GCM, .0001 | -0.8 [-4.2, 2.6] | -13.8 [-19.4, -9.2] | -18.6 [-24.8, -12.6] |
| Kernel ridge GCM, .001 | -3.8 [-7.6, 0.0] | -17.6 [-23.2, -12.8] | -4.6 [-10.8, 3.6] |
| Kernel ridge GCM, CV | -4.5 [-8.4, -0.5] | -17.0 [-22.4, -12.2] | 1.8 [-6.2, 7.8] |

[All rates, including native power](rates.csv) · [Discordant decisions and intervals](paired.csv) · [Time, memory and warnings](costs.csv) · [Verification](summary.json)

## What these comparisons cover

All 3,000 GP calls returned a p-value within 60 process CPU seconds per call. Convergence warnings occurred on 2,416 calls. We retained them. Median process CPU time was 2.54 seconds, median elapsed time was 2.57 seconds and peak worker RSS was 177.8 MiB. The comparator timings come from a different batch.

GP fitting uses empirical endpoint widths and learns the conditioning kernels and regularization. [The linear study](../../gp-sign/README.md) used the same fitting rule. The results here cover one nonlinear equation and one sample size. At n = 192 with three covariates, a [different tail experiment](../../sensitivity/README.md) gave GP KCI only 5% and 4% calibrated power. Matched calibration requires independent samples from the appropriate null. We did not run this GP configuration inside the [matched graph comparison](../../frequency/README.md).

## Reproduction

Use the [paired archive replay](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) to recover all tables from [v2.14.0](SHA256SUMS) and [v2.13.0](../../frequency/nulls/SHA256SUMS). In the [single-CPU environment](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies), the following command also compares the first p-value of each split with a direct call to causal-learn. The summary reconstructs all sample hashes and checks them against both archives.

```bash
archives="$PWD/.runs/paired-replay/archives"
ci_trial extension.gp_parent_summary "$archives/gp-parent-v2.14.0.tar.gz" \
    "$archives/shared-parent-v2.13.0.tar.gz" "$work/gp-replay" \
    --verify-dir results/shared-parent/gp --probe
```

For fresh trials, run the first command once per index from 0 to 119. Run the second command once after all blocks complete. Timing and memory will vary.

```bash
ci_trial extension.gp_parent "$work/gp-raw" "$index"
ci_trial extension.gp_parent_summary "$work/gp-raw" \
    "$archives/shared-parent-v2.13.0.tar.gz" "$work/gp-table" \
    --pack "$work/gp-parent.tar.gz" --probe
```
