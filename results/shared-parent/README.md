# When both endpoints share a nonlinear parent

**With three conditioning variables, balanced KCI rejected 5.9% of true nulls at frequency 0.4 and 67.0% at 1.6.** At the higher frequency, calibration against independent null draws brought the observed rejection rate to 5.5%. The calibrated test detected 371 of 500 positive associations and none of 500 equally strong negative associations.

The [PC-Stable results](../frequency/balanced/README.md#high-frequency-null-rejections-and-precision) motivated this check. Here every test faced the same fixed question on fresh data, so earlier search decisions cannot explain the excess rejections in this experiment. The generator isolates one common cause. It cannot determine how much this mechanism contributed to graph recovery.

[GP fitting on the same draws](gp/README.md) gave 5.2% native null rejection and calibrated power of 73.8% and 65.4% at frequency 1.6 with three covariates. This later comparison has its own uncertainty estimates.

[Compare WGCM with kernel ridge GCM and median KCI](weighted/README.md) on the same 4,000 samples at ω = 1.6 with three covariates.

[Compare correlated innovations with nonlinear direct effects](direct/README.md) on the same covariate and noise draws at ω = 1.6 with three covariates.

## Native Type I error

Each entry is the percentage of 1,000 evaluation nulls with a reported p-value at or below .05. Each dataset has 256 rows. The frequency ω controls the shared sine term and d counts all conditioning variables, including the common parent. **Bold** marks the 58 of 92 cells whose simultaneous 95% interval lies above 5%. An unmarked cell gives no guarantee of error control.

| Test | Setting | ω = 0.4, d = 2 | ω = 0.4, d = 3 | ω = 1.6, d = 2 | ω = 1.6, d = 3 |
| --- | --- | ---: | ---: | ---: | ---: |
| KCI | Empirical | **9.3** | **14.1** | **10.4** | **14.5** |
| KCI | Median on all kernels | 6.2 | 7.1 | 6.8 | 7.1 |
| KCI | Median on (X, 0.5Z) and Y | **8.2** | **11.6** | 7.3 | **11.6** |
| KCI | Median on Z | 6.4 | 6.9 | **7.8** | **8.4** |
| KCI | Balanced | 5.1 | 5.9 | **50.4** | **67.0** |
| RCIT | 25 features | 5.0 | 5.4 | 5.3 | **9.1** |
| RCIT | 50 features | 7.1 | **8.7** | 6.4 | **7.8** |
| RCIT | 100 features | **8.7** | **10.1** | 7.2 | **10.0** |
| RCIT | 200 features | **8.5** | **12.2** | **7.6** | **12.5** |
| RCoT | 25 features | 7.0 | 7.1 | 6.8 | **10.0** |
| RCoT | 50 features | **7.7** | **9.0** | 6.9 | **7.6** |
| RCoT | 100 features | 7.3 | **7.8** | 7.5 | **9.7** |
| RCoT | 200 features | **8.1** | **12.8** | 7.2 | **11.7** |
| Kernel ridge GCM | .0001 | 6.0 | 6.6 | 6.0 | 6.0 |
| Kernel ridge GCM | .001 | 6.0 | 6.4 | 6.0 | **9.0** |
| Kernel ridge GCM | .01 | 6.5 | 6.6 | **15.3** | **40.7** |
| Kernel ridge GCM | .1 | **14.2** | **20.4** | **71.6** | **91.7** |
| Kernel ridge GCM | Five-fold CV | 6.1 | 6.7 | 6.0 | **9.7** |
| Local KDE CRT | .3 | **8.5** | **10.4** | **35.3** | **42.7** |
| Local KDE CRT | .5 | **8.0** | **9.2** | **39.7** | **46.7** |
| Local KDE CRT | .7 | **8.8** | **8.9** | **50.7** | **54.7** |
| Local KDE CRT | .9 | **9.6** | **9.5** | **59.4** | **60.5** |
| Fisher Z | Raw partial correlation | **18.2** | **18.5** | **93.4** | **93.0** |

At d = 3 the [paired difference](paired.csv) in native null rejection for balanced minus empirical KCI was −8.2 percentage points at ω = 0.4 and +52.5 points at ω = 1.6. Their simultaneous 95% intervals were [−12.95, −3.32] and [+44.87, +59.35] points. At the higher frequency, the simultaneous interval for balanced KCI alone was 61.7% to 72.0%.

The [four settings per method](../budget-scale/README.md#choosing-a-setting) vary KCI bandwidths, RCIT and RCoT features for Z, the GCM ridge penalty or the exponent for the fitted CRT neighborhood size. [Balanced KCI](../frequency/balanced/README.md#adjacency-recovery) changes several kernel and regularization choices together. [Cross-validated GCM](../paired-grid/cv/README.md) selects the penalty separately for each endpoint and refits on all rows. The nonlinear means violate the linear regression assumptions behind the Fisher Z baseline.

## Attained size and power after calibration

For each design and setting, we ranked each p-value against an independent bank of 1,000 null p-values. At 5% the [inclusive rank rule](../../ci_benchmark/metrics.py) rejects strictly below the 50th smallest reference value. Ties at that cutoff never reject. This comparison requires access to matched null draws. It does not supply a cutoff for an unfamiliar dataset.

The examples below use ω = 1.6 and d = 3. All entries are percentages. The first column of rates gives the attained size on independent evaluation nulls. The other two give power on 500 separate datasets for each conditional correlation ρ. [All native and calibrated rates, cutoffs and intervals](rates.csv)

| Test | Setting | Null | ρ = +.20 | ρ = −.20 |
| --- | --- | ---: | ---: | ---: |
| KCI | Empirical | 6.1 | 50.4 | 44.6 |
| KCI | Median on all kernels | 5.6 | 78.0 | 66.8 |
| KCI | Balanced | 5.5 | 74.2 | 0.0 |
| RCIT | 25 features | 6.3 | 68.2 | 32.2 |
| RCIT | 100 features | 5.7 | 52.4 | 49.0 |
| RCoT | 25 features | 6.0 | 69.8 | 36.8 |
| RCoT | 100 features | 5.7 | 51.8 | 48.4 |
| Kernel ridge GCM | .0001 | 5.8 | 87.6 | 84.0 |
| Kernel ridge GCM | .001 | 6.6 | 91.4 | 70.0 |
| Kernel ridge GCM | Five-fold CV | 5.6 | 90.8 | 63.6 |
| Local KDE CRT | .5 | 0.0 | 0.0 | 0.0 |
| Fisher Z | Raw partial correlation | 4.8 | 83.4 | 0.0 |

**Direction matters.** With balanced KCI, native rejection was 99.8% for positive correlation and 7.4% for negative correlation, alongside 67.0% under the null. After calibration, the difference in power from empirical KCI was +23.8 points for positive correlation and −44.6 points for negative correlation. The paired pointwise 95% intervals were [+18.0, +34.4] and [−51.2, −37.0] points. Incomplete adjustment for a shared mean can leave a positive association that masks negative dependence. These results alone cannot isolate the cause. Zero observed rejections in 500 trials also leaves uncertainty about rare rejections.

**The CRT reached its minimum p-value.** With 199 resamples the smallest possible p-value is .005. For exponent .5, 158 reference draws attained that value. The 50th smallest value was therefore .005, leaving no possible rejection under the strict rule. This happened for all four CRT settings at ω = 1.6 in both dimensions. The zero power here accompanies zero attained size. [Randomizing the ranks of tied p-values](ties/README.md) gives 5.72% expected null rejection and 20.25% power for positive correlation at exponent .5.

## Design and uncertainty

The [study plan](../../docs/shared-parent-plan.md) uses independent standard Gaussian variables A, B, C, U and V. The tests condition on (A, B) or (A, B, C). Of these covariates, only A affects the endpoints.

$$
m(A) = 0.85\{\sin(\omega A) + 0.7[\cos(A)-\exp(-1/2)]\}, \qquad
X=m(A)+U, \qquad Y=m(A)+\rho U+\sqrt{1-\rho^2}V .
$$

At ρ = 0 the two endpoints are independent given the covariates. The alternatives change their conditional correlation while preserving each conditional margin. Each split uses fresh random draws. Within a split, replicate IDs pair the same covariates and innovations across frequencies, dimensions and settings. The design follows the graph results and covers one coefficient, two frequencies and one sample size. We used no outcomes here to select a setting.

The [rate estimates](rates.csv) include pointwise 95% Wilson intervals for native decisions. For native null rates we also give exact Clopper–Pearson intervals with a Bonferroni correction across 92 cells. For the 20 [paired native null differences](paired.csv), we simultaneously bound the 40 probabilities that just one of two tests rejects, then subtract the opposing bounds. These two corrections apply separately.

Calibrated rates and paired differences have pointwise 95% percentile intervals from 2,000 paired bootstrap draws. Each draw resamples the four splits independently, shares indices across settings and designs, and recomputes each cutoff once for all evaluation splits. The cutoff columns give the 2.5th and 97.5th bootstrap percentiles. Intervals can collapse at a boundary when no observed dataset rejects.

## Costs and checks

All [276,000 calls on 12,000 datasets](summary.json) returned p-values. Four of the 120 Slurm blocks reached the initial 36-minute wall limit. We reran only those four blocks with the same code and seeds. [Costs](costs.csv) cover the completed attempts. They total 7,165 process CPU seconds and 56,753 elapsed seconds summed across calls. Each worker used one logical CPU and one numerical thread. Peak RSS reached 132.8 MiB for a worker that ran several methods.

[Replay](../../extension/shared_parent_summary.py) checks every dataset hash and call order. It independently recomputes 32 balanced KCI and cross-validated GCM answers and reruns 336 other calls through the original implementations.

### Random feature warnings

The archive records one distinct warning category on every RCIT and RCoT call and none on any other call. It preserves only the number of categories. In a [separate replay](../../extension/shared_parent_warnings.py) of all 48,000 calls per method, every p-value matched exactly. The replay produced 768,000 instances of `DeprecationWarning` at `utilities.py` line 61. This identifies the warnings in the replay. It cannot recover the original messages or establish calibration of the [Python approximation](../../ci_benchmark/rcit.py).

To repeat this check, use the one-CPU setup below. Run the following command for each index from 0 to 23, using the unmodified shared-parent archive. Each output JSON records the two counts of exact matches, the warning sites and the number of occurrences.

```bash
ci_trial extension.shared_parent_warnings "$archives/shared-parent-v2.13.0.tar.gz" "$work/warnings" "$index"
```

## Reproduction

Follow the [archive replay instructions](../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) for [shared-parent-v2.13.0.tar.gz](../frequency/nulls/SHA256SUMS). For fresh measurements, use the [trial setup](../../docs/reproduction.md#fresh-trials-for-the-paired-studies) with the [frozen settings](../../suites/shared-parent.json). Run the first command once per index from 0 through 119 and the second once after all blocks finish.

```bash
ci_trial extension.shared_parent "$work/shared-parent-raw" "$index"
ci_trial extension.shared_parent_summary "$work/shared-parent-raw" "$work/shared-parent" \
  --pack "$work/shared-parent.tar.gz"
```
