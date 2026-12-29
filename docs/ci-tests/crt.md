# Conditional randomization test

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use the oracle only when the conditional law of the resampled endpoint is known, as in a benchmark simulation or a known assignment mechanism. For empirical data, consider a fitted variant when you can justify or validate the linear Gaussian, local continuous, or local binary conditional model.

**Working model or statistic.** Resample X from its conditional law given Z, with known or fitted conditional samplers.

## Evidence from the benchmark

**Strengths.** In the short copula holdout at n = 144, the fitted linear Gaussian variant had 4.25% native Type I error and 50.5% native directional power. On the paired binary-dispersion design at n = 240, fitted binary and continuous local variants had native Type I errors of 4.7% and 5.9% and powers of 18.7% and 25.2%, respectively.

**Limitations.** For the short tail-coupling null at n = 192, native Type I error was 10.75% for the Gaussian fit and 12.0% for local KDE, compared with 6.25% for the known-law oracle. The power of each variant also depends on the chosen statistic, including with a known conditional law.

[Fitted and known-law holdout comparisons](../../results/holdout-frozen/summary/metrics.csv) · [Paired change of resampled endpoint](../../results/endpoint-order/summary.csv) · [Binary-dispersion design and assumptions](../../results/endpoint-order/manifest.json) · [Conditional sampler and statistic](../../ci_benchmark/flexible_crt.py)

**Tuning.** The [local KDE comparison](../../results/sensitivity/coverage.md) varied the neighborhood exponent from 0.3 to 0.9. The endpoint-order study changed the resampled endpoint and the fitted conditional model together. Both used 199 resamples.

**Shared nonlinear parent.** Compare [native Type I error and power in both directions](../../results/shared-parent/README.md) for four settings on the same samples. Compare those results with [nonlinear direct effects](../../results/shared-parent/direct/README.md) on the same covariates. Check the attained null rejection after calibration. The [tuning overview](../../results/sensitivity/coverage.md) covers four other designs.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

[`crt_gaussian`](#crt-gaussian) · [`crt_local_kde`](#crt-local-kde) · [`crt_local_binary`](#crt-local-binary) · [`crt_oracle`](#crt-oracle)

<a name="crt-gaussian"></a>

### CRT with fitted linear Gaussian X|Z

`crt_gaussian` · NumPy · Minimum conditioning variables 0.

199 resamples, half-split fit, homoskedastic Gaussian X|Z, maximum weighted cross-moment of linear score residuals and their squares. Requires continuous X and numeric Z design.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 4.2–11.0% [6] | × [6]<br>94.45% repeat | **Unstable grade** · With screen · Standard [8] †<br>45.00% repeat<br>3/3 same<br>**No screen · Variable [10]** · Stability untested | 26.0% | +3.2 |
| Continuous | Standalone 4.2–11.0% [4] | × [4]<br>92.65% repeat | **Unstable grade** · With screen · Standard [6] †<br>45.10% repeat<br>2/2 same<br>**No screen · Variable [8]** · Stability untested | 26.0% | +1.6 |
| Mixed | Standalone 6.2–9.0% [2] | △ [2] †<br>57.35% repeat | **Unstable grade** · With screen · Standard [2] †<br>12.55% repeat<br>1/1 unrated<br>No screen · Standard [2] · Stability untested | 29.4% | +4.7 |

**Power by design.** Omitting `continuous_binary` leaves too few comparisons to assign the mixed grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)

<a name="crt-local-kde"></a>

### CRT with locally estimated continuous conditional density

`crt_local_kde` · NumPy/SciPy · Minimum conditioning variables 0.

199 resamples. same half split and statistic as Gaussian CRT. training-half OLS shift with uniform nearest-neighbor residual weights, k=max(2,ceil(n_train**0.5)) on training-standardized Z, Gaussian response bandwidth k**(-1/5)*max(local residual sample SD, 0.05*global residual sample SD), unconditional KDE for empty or constant Z, same held-out statistic and 199 resamples as Gaussian CRT. continuous X.

**Native Type I error in separate follow-ups.** [Four designs 8.13–15.63%](../../results/budget-scale/README.md) [4] · [Shared parent 8.00–46.70%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 4.5–12.0% [7] | × [7]<br>98.90% repeat | **Unstable grade** · With screen · Standard [4] †<br>57.05% repeat<br>2/2 same<br>**No screen · Variable [12]** · Stability untested | 12.2% | -1.1 |
| Continuous | Standalone 4.5–12.0% [4] | × [4]<br>98.75% repeat | **Unstable grade** · With screen · Standard [2] †<br>55.15% repeat<br>1/1 unrated<br>**No screen · Variable [8]** · Stability untested | 5.0% | -1.1 |
| Mixed | Standalone 6.2–8.2% [3] | △ [3] †<br>59.65% repeat | **Unstable grade** · With screen · Standard [2] †<br>25.95% repeat<br>1/1 unrated<br>No screen · Standard [4] · Stability untested | 24.4% | -0.3 |

**Power by design.** Omitting `tail_coupling` leaves too few comparisons to assign the continuous grade. Omitting `continuous_binary` leaves too few comparisons to assign the mixed grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv)

<a name="crt-local-binary"></a>

### CRT with locally estimated binary conditional law

`crt_local_binary` · NumPy/SciPy · Minimum conditioning variables 0.

199 resamples. same half split and statistic as Gaussian CRT. training-half nearest-neighbor Bernoulli probabilities with 0.5 pseudocount per label, k=max(2,ceil(n_train**0.5)) on training-standardized Z, pooled Bernoulli for empty or constant Z, same held-out statistic and 199 resamples as Gaussian CRT. binary X coded 0/1.

**Separate endpoint-order study.** At n = 240 the fitted binary CRT rejected [47 of 1,000 nulls and 112 of 600 alternatives](../../results/endpoint-order/summary.csv) at nominal 5%. These results do not enter the historical grades.

See the [paired endpoint-order comparison](../../results/endpoint-order/README.md) for this fitted binary resampling law.

<a name="crt-oracle"></a>

### CRT with known X|Z

`crt_oracle` · NumPy / DGP sampler · Minimum conditioning variables 0.

199 resamples, known X|Z, same split and score as fitted CRT.

This oracle comparison requires a known conditional law for X given Z.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 1.9–6.2% [10] | △ [10]<br>88.05% repeat | With screen · Unrated [0]<br>No screen · Unrated [0] | — | — |
| Continuous | Standalone 3.0–6.2% [4] | ○ [4] †<br>49.00% repeat | With screen · Unrated [0]<br>No screen · Unrated [0] | — | — |
| Mixed | Standalone 1.9–5.8% [6] | △ [6]<br>80.00% repeat | With screen · Unrated [0]<br>No screen · Unrated [0] | — | — |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)
