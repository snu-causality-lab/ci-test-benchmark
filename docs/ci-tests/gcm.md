# Generalised covariance measure (GCM)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Compare OLS GCM when both conditional means are plausibly linear. For smooth nonlinear means and a directional residual association, try the KRR fits and check their null rates at the relevant conditioning dimension.

**Working model or statistic.** Studentized residual covariance with conditional mean fits.

## Evidence from the benchmark

**Strengths.** OLS GCM gave adjacency F1 of 96.7 out of 100 on ECOLI70 at n = 500, with 48 of 48 searches complete. At n = 288 with seven conditioners, the 0.0001 KRR ridge gave 96.5% calibrated power for the directional copula alternative.

**Limitations.** Median-RBF GCM-KRR with ridge 0.001 had calibrated power of 2.5% on each of the two n = 192 tail alternatives, which have zero conditional covariance.

[ECOLI70 per-method results](../../results/networks/methods.csv) · [Kernel-ridge sensitivity study](../../results/sensitivity/README.md) · [Tail-dependence comparison](../../results/extension-accuracy/accuracy/README.md#continuous-tail-dependence) · [GCM and its assumptions](../../docs/journal-methods.md)

**Tuning.** At n = 288 with seven conditioners, changing KRR ridge from 0.001 to 0.01 moved native Type I error from 8.5% to 91.25% in the copula design. The OLS configuration has no ridge or bandwidth.

**Shared nonlinear parent.** Compare [native Type I error and power in both directions](../../results/shared-parent/README.md) for four settings on the same samples. Compare those results with [nonlinear direct effects](../../results/shared-parent/direct/README.md) on the same covariates. Check the attained null rejection after calibration. The [tuning overview](../../results/sensitivity/coverage.md) covers four other designs.

**Larger graph samples.** At n = 1,024 compare [RCoT with 25 and 100 features](../../results/frequency/large-rcot/README.md) with empirical KCI, kernel ridge GCM and stopping after marginal HSIC. All used the same 48 graphs.

**When does weighted GCM help?** Compare [WGCM, unweighted GCM and median KCI](../../results/shared-parent/weighted/README.md) on the same samples. WGCM uses additive regression and GCM uses kernel ridge regression here. Both the regression and the statistic change.

**What does conditioning add?** Compare with stopping at HSIC on [sine and cosine](../../results/frequency/baseline/README.md) and [tanh graphs](../../results/frequency/monotone/screen/README.md). The [pilot comparison](../../results/frequency/pilot/README.md) selects a setting on separate labeled graphs.

**Settings in graph search.** Compare [direct edge recall and fixed nulls](../../results/frequency/selector/README.md), [orientation errors](../../results/frequency/settings/orientation/README.md) and [new monotone graphs](../../results/frequency/monotone/README.md). The RCIT and RCoT comparisons use 25 and 100 conditioning features.

**PC-Stable on nonmonotone additive equations.** The [paired searches](../../results/frequency/README.md) compare empirical KCI and kernel ridge GCM with the same marginal test. Compare [n = 256 and 1,024](../../results/frequency/size/README.md) at the same search threshold and parent function. At n = 256 and frequency .4, [changing KCI configuration](../../results/frequency/balanced/README.md) changed the sign of the difference at α = .10. Check [fixed nulls by conditioning order](../../results/frequency/nulls/README.md) and [penalty selection in PC-Stable](../../results/frequency/cv/README.md). The [collider comparison](../../results/collider-baselines/README.md) addresses a separate decision.

**Choosing a regression penalty.** At n = 256 and 100 covariates, [five-fold cross-validation](../../results/paired-grid/cv/README.md) gave 6.00% and 39.40% rejection under two linear Gaussian nulls. On the second null, [also choosing width](../../results/paired-grid/model/README.md) gave 34.35% and adding lasso to the candidate set gave 8.05%. The [larger samples](../../results/paired-grid/size/README.md) compare two fixed penalties only.

**What dependence remains?** Kernel ridge GCM had high power for [correlated innovations](../../results/direction/README.md) after nonlinear adjustment. Even direct edges can have [weak residual covariance](../../results/residual-signal/README.md) when parent values enter through sine and cosine. [Four ridge penalties in PC-Stable](../../results/graph-penalty/README.md)

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

[`gcm_linear`](#gcm-linear) · [`gcm_krr`](#gcm-krr) · [`gcm_krr_low_ridge`](#gcm-krr-low-ridge)

Network rates include order 0 where available. For nonempty conditioning sets, compare [orders 1–2](README.md#compare-configurations) with [marginally d-connected pairs](../../results/networks/adjustment/README.md). Network power summaries use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="gcm-linear"></a>

### GCM with OLS

`gcm_linear` · NumPy/SciPy · Minimum conditioning variables 0.

in-sample conditional means using OLS, studentized residual covariance, normal reference.

**Original shared panel with 240 nulls per setting.** Native Type I error was [7.1–100.0% across 12 continuous settings](README.md#continuous-inputs). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

**Paired linear nulls.** The observed range of native Type I error was 5.15–13.10% across both signs and five conditioning dimensions. This separate study used 2,000 pairs of datasets at n = 256 per dimension. [Compare configurations](README.md#linear-nulls-under-both-signs) · [Counts and intervals](../../results/sign-dimensions/rates.csv)

| Design | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | --- | --- | --- | --- | --- |
| Near cancellation | 5.25% | 5.15% | 6.00% | 7.70% | 13.10% |
| Reinforcement | 5.25% | 5.15% | 6.00% | 7.70% | 13.10% |

For power against opposite directions of dependence, see the [separate comparison of positive and negative alternatives](../../results/direction/README.md).

Native Type I error on designed-graph fixed queries was 1.7–28.7% across 30 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Network 3.8–7.3% [15] | ○ [15] †<br>31.60% repeat | **Passed both checks** · With screen · Standard [15]<br>100.00% repeat<br>3/3 same<br>No screen · Standard [15] · Stability untested | 33.3% | +1.6 |

**Measured time and memory.** [External warm query and search phases](../../results/networks/methods.csv)

The ridge sensitivity evidence on this page concerns kernel-ridge nuisance fits. The OLS configuration has no ridge or bandwidth.

<a name="gcm-krr"></a>

### GCM with Gaussian kernel ridge

`gcm_krr` · NumPy/SciPy · Minimum conditioning variables 0.

in-sample conditional means, centered RBF on standardized Z, nonzero median distance width, ridge 0.001 in the average-loss objective, normal reference.

**Native Type I error in separate follow-ups.** [Four designs 6.88–10.00%](../../results/budget-scale/README.md) [4] · [Shared parent 6.00–9.00%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

**Original shared panel with 240 nulls per setting.** Native Type I error was [5.4–36.7% across 12 continuous settings](README.md#continuous-inputs). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

**Paired linear nulls.** The observed range of native Type I error was 5.85–14.65% across both signs and five conditioning dimensions. This separate study used 2,000 pairs of datasets at n = 256 per dimension. [Compare configurations](README.md#linear-nulls-under-both-signs) · [Counts and intervals](../../results/sign-dimensions/rates.csv)

| Design | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | --- | --- | --- | --- | --- |
| Near cancellation | 6.00% | 5.85% | 7.30% | 7.05% | 9.20% |
| Reinforcement | 6.05% | 5.95% | 7.55% | 8.45% | 14.65% |

For power against opposite directions of dependence, see the [separate comparison of positive and negative alternatives](../../results/direction/README.md).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 3.8–11.8% [8] | × [8]<br>98.95% repeat | **Unstable grade** · With screen · Variable [10]<br>97.30% repeat<br>1/2 changed<br>No screen · Variable [16] · Stability untested | 3.8% | -0.4 |

**Power by design.** Omitting `gaussian_copula` changes the continuous grade from Variable to Standard.

<a name="gcm-krr-low-ridge"></a>

### GCM with Gaussian kernel ridge, lower penalty

`gcm_krr_low_ridge` · NumPy/SciPy · Minimum conditioning variables 0.

GCM-KRR with average-loss ridge 0.0001. otherwise identical to gcm_krr.

**Native Type I error in separate follow-ups.** [Linear d ≥ 20 10.35–14.50%](../../results/paired-grid/README.md) [6] · [Four designs 6.25–11.25%](../../results/budget-scale/README.md) [4] · [Shared parent 6.00–6.60%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 5.2–10.5% [4] | × [4] †<br>72.10% repeat | **Unstable grade** · With screen · Variable [8]<br>93.25% repeat<br>1/2 changed<br>No screen · Variable [8] · Stability untested | 5.5% | -0.9 |

**Power by design.** Omitting `gaussian_copula` changes the continuous grade from Variable to Standard.
