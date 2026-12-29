# Do more observations reduce false positives under reinforcement?

**The answer depends on the setting.** With 50 conditioning variables, native rejection under reinforcement fell from 8.45% to 6.35% for kernel ridge GCM with penalty .001. With penalty .01, it rose from 48.75% to 96.55%. Both settings rejected fewer than 6% under near cancellation at the larger sample size.

The [RCoT preprint, Sections 4 and 4.1](https://arxiv.org/pdf/1702.03877#page=12) focused on n ≥ 500 and used 25 conditioning features. We tested the causal-learn 0.1.4.8 implementation at n = 1,024, including the setting with 100 features. The [comparison with the authors’ R code](../../sensitivity/README.md) uses other designs. This experiment cannot establish the R implementation’s rates here.

## Native Type I error at 5%

Each row uses the [original 2,000 pairs](../README.md) at n = 256 and appends 768 observations per dataset, retaining the two active covariates, their coefficients and the innovation distribution. Within each sample size the entries give near cancellation → reinforcement in percent. The last column reports how much the within-pair difference changed from the smaller to the larger sample in percentage points, with a pointwise 95% interval.

| d | Test and setting | n = 256 | n = 1,024 | Change in difference |
| ---: | --- | ---: | ---: | ---: |
| 20 | GCM .001 | 7.30 → 7.55 | 5.80 → 5.85 | −0.20 [−0.80, +0.40] |
| 20 | GCM .01 | 4.80 → 14.95 | 5.00 → 38.95 | +23.80 [+21.35, +26.15] |
| 20 | RCoT 25 | 8.85 → 30.05 | 11.55 → 72.85 | +40.10 [+37.35, +42.95] |
| 20 | RCoT 100 | 18.00 → 18.70 | 7.60 → 11.35 | +3.05 [+0.75, +5.40] |
| 50 | GCM .001 | 7.05 → 8.45 | 5.60 → 6.35 | −0.65 [−1.80, +0.50] |
| 50 | GCM .01 | 4.40 → 48.75 | 4.60 → 96.55 | +47.60 [+45.05, +50.20] |
| 50 | RCoT 25 | 7.15 → 64.70 | 9.50 → 98.45 | +31.40 [+28.75, +33.90] |
| 50 | RCoT 100 | 19.05 → 27.55 | 7.35 → 36.15 | +20.30 [+17.20, +23.20] |
| 100 | GCM .001 | 9.20 → 14.65 | 5.70 → 12.45 | +1.30 [−0.55, +3.20] |
| 100 | GCM .01 | 5.20 → 77.75 | 5.65 → 100.00 | +21.80 [+19.60, +24.05] |
| 100 | RCoT 25 | 7.75 → 76.80 | 8.95 → 99.75 | +21.75 [+19.55, +24.05] |
| 100 | RCoT 100 | 20.40 → 48.55 | 9.85 → 88.40 | +50.40 [+47.35, +53.50] |

[Counts, intervals and resources](rates.csv) · [Changes within and across sample sizes](contrasts.csv) · [Design](../../../docs/size-sign-plan.md)

**Uncertainty.** Each bootstrap draw resampled whole pairs, jointly across signs, sample sizes and settings. We used 2,000 draws. Separately, two-sided exact binomial intervals with Bonferroni adjustment across the 24 new rates had lower bounds above 10% under reinforcement in nine of twelve comparisons. For GCM .01 at d = 100 all 2,000 draws rejected. The simultaneous lower bound was 99.66%.

**What stayed fixed?** We kept the same feature counts, seed per replicate and penalty parameters. RCoT uses a new seed for each replicate. GCM adds n times the indicated penalty to the Gram diagonal, so the numerical penalty increases with n. The [cross-validated regressions](../cv/README.md) were evaluated only at n = 256. These two sample sizes give no asymptotic conclusion. Power and graph accuracy require separate experiments.

## Reproduction

The [combined replay](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) checks the smaller study, reconstructs the enlarged datasets, validates the original and enlarged hashes and probes one replicate per setting, sign and dimension. All 48,000 calls returned p-values. All 24,000 RCoT calls recorded warnings. No convergence warnings were recorded. [Run record](summary.json) · [Release checksums](../cv/SHA256SUMS)

For new measurements, use the [fresh trial setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) with one task per index from 0 to 149. Run the summary once after all tasks finish.

```bash
ci_trial extension.size_sign "$work/size-sign-raw" "$index"
ci_trial extension.size_sign_summary "$work/size-sign-raw" \
    "$PWD/.runs/paired-replay/archives/paired-grid-v2.10.0.tar.gz" "$work/size-sign" --pack "$work/size-sign.tar.gz"
```
