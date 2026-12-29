# Does a setting chosen under cancellation transfer to reinforcement?

**Kernel ridge GCM went from 4.80% to 14.95% at 20 covariates, and RCoT from 7.15% to 64.70% at 50.** Both settings came from the [same development protocol](../equal-tuning/README.md). Only the first example met both limits after accounting for uncertainty over all 72 rates. The [earlier KCI example](../paired-screen/README.md) used a different grid.

Each comparison holds the observations of the covariates and noise fixed and changes one sign in the conditional mean of Y. Conditional independence holds under both signs. The same two covariates are active at each dimension. Each percentage is the native rejection rate at nominal 5% on 2,000 datasets of 256 observations. Changing the sign increases marginal covariance from .03 to .33.

[Design](../../docs/paired-grid-plan.md) · [All rates, bounds and costs](rates.csv) · [Paired intervals and decisions](contrasts.csv) · [Development counts](../equal-tuning/selection.csv)

[Cross-validation for each GCM regression](cv/README.md) · [Extending the same pairs to 1,024 observations](size/README.md)

## Choices made on separate linear development draws

Each method received four settings, 160 development nulls and 160 alternatives per dimension. We took the choice with the most alternative rejections among those with 4–12 null rejections and complete responses. The first setting served as fallback if none qualified. We reused these choices without consulting the new paired outcomes. Some evaluation results at the default settings were already known.

| d | Method | Choice | Near cancellation | Reinforcement | Change in percentage points [95% interval] |
| ---: | --- | --- | ---: | ---: | ---: |
| 20 | KCI | Empirical, fallback | 19.40% | 20.05% | +0.65 [−0.45, +1.75] |
| 20 | RCoT | 25 features | 8.85% | 30.05% | +21.20 [+18.95, +23.40] |
| 20 | Kernel ridge GCM | .01 | 4.80% | 14.95% | +10.15 [+8.75, +11.65] |
| 50 | KCI | Median XY | 7.25% | 9.60% | +2.35 [+1.00, +3.75] |
| 50 | RCoT | 25 features | 7.15% | 64.70% | +57.55 [+55.35, +59.85] |
| 50 | Kernel ridge GCM | .001 | 7.05% | 8.45% | +1.40 [+0.55, +2.25] |
| 100 | KCI | Empirical, fallback | 0.65% | 7.15% | +6.50 [+5.45, +7.65] |
| 100 | RCoT | 100 features, fallback | 20.40% | 48.55% | +28.15 [+25.25, +30.80] |
| 100 | Kernel ridge GCM | .001 | 9.20% | 14.65% | +5.45 [+4.05, +6.80] |

The pointwise intervals resample the 2,000 pairs together 2,000 times, keeping the observed choices fixed. To assess the descriptive rule of 2.5–7.5% followed by more than 10%, we also used two-sided exact binomial intervals with Bonferroni adjustment across 72 rates. For GCM at d = 20 these were [3.34%, 6.63%] and [12.36%, 17.82%]. For RCoT at d = 50 the first interval [5.34%, 9.30%] extends above 7.5%, although the second [61.00%, 68.28%] is far above 10%. These intervals cover Monte Carlo variability conditional on the panel. The choice of generators and thresholds was retrospective.

## All settings, including those that lost on development data

Entries are near cancellation → reinforcement, in percent. A bold entry meets the descriptive rule by point estimates. A dagger means both simultaneous intervals also meet it.

| Setting | d = 20 | d = 50 | d = 100 |
| --- | ---: | ---: | ---: |
| KCI empirical | 19.40 → 20.05 | 7.65 → 10.80 | 0.65 → 7.15 |
| KCI median | 36.40 → 36.70 | 28.30 → 28.40 | 85.15 → 84.75 |
| KCI median XY | 20.65 → 21.55 | 7.25 → 9.60 | 0.40 → 2.90 |
| KCI median Z | 39.35 → 39.80 | 32.05 → 31.85 | 98.95 → 98.85 |
| RCoT 25 | 8.85 → 30.05 | **7.15 → 64.70** | 7.75 → 76.80 |
| RCoT 50 | 10.00 → 13.95 | 10.05 → 42.70 | 10.90 → 65.30 |
| RCoT 100 | 18.00 → 18.70 | 19.05 → 27.55 | 20.40 → 48.55 |
| RCoT 200 | 60.85 → 60.70 | 67.30 → 69.35 | 69.85 → 71.65 |
| Kernel ridge GCM .0001 | 14.20 → 14.50 | 10.40 → 10.35 | 11.95 → 12.70 |
| Kernel ridge GCM .001 | 7.30 → 7.55 | 7.05 → 8.45 | 9.20 → 14.65 |
| Kernel ridge GCM .01 | **4.80 → 14.95** † | **4.40 → 48.75** † | **5.20 → 77.75** † |
| Kernel ridge GCM .1 | **5.45 → 89.15** † | **6.30 → 95.15** | **6.85 → 96.55** |

The GCM penalty of .01 was chosen at d = 20 only. The two larger dimensions show transfer of that same penalty. The .1 setting was never selected here. The KCI width rules switch the kernels for (X, Z) and Y together. The conditioning kernel on Z varies separately. RCoT varies the conditioning feature count. The GCM solver adds n times the listed penalty to its Gram diagonal.

Seven of the 36 pairs met the descriptive rule and four met both simultaneous limits. A setting can miss this rule by rejecting too often in the first design. For example KCI median Z exceeded 98% in both designs at d = 100. The data show that one null can conceal high rejection under another. They do not establish that tuning caused the increase, how prevalent this is across methods, or which method has useful power on new alternatives.

**Warnings.** All 48,000 RCoT calls produced warnings. The trial files record counts. In a separate check of replicate zero for each feature count, sign and dimension, all 192 warnings across 24 calls concerned the deprecated NumPy alias `np.math`. We did not record the individual messages on other draws.

## Reproduction

[Replay the archives](../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) or use the [fresh trial setup](../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and run one task per index from 0 through 149. Run the summary once after all tasks finish.

```bash
ci_trial extension.paired_grid "$work/grid-raw" "$index"
ci_trial extension.paired_grid_summary "$work/grid-raw" "$work/paired-grid" --archive "$work/grid.tar.gz"
```

The [runner](../../extension/paired_grid.py) completed 144,000 calls in 150 blocks with one CPU per block. The [summary](../../extension/paired_grid_summary.py) regenerates the original 100-column samples and their nested subsets. It checks sample identifiers, validates 72 numerical answers by direct library calls or a separate spectral fit, and compares 24 overlapping rejection counts with the [earlier results](../sign-dimensions/README.md). [Verification record](summary.json) · [Release digests](SHA256SUMS)
