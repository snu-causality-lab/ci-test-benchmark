# Randomized Conditional Correlation Test (RCoT)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider for repeated continuous CI queries when dense KCI is expensive. Check the noise model and Type I error as conditioning sets grow, especially before using a small feature budget.

**Working model or statistic.** Conditional correlation of finite Fourier feature maps.

## Evidence from the benchmark

**Strengths.** The 100-feature configuration reached 57.5% calibrated power at 2.5% attained Type I error in the n = 144 sign-switch extension scenario. Median warm time for the alternative was 11.2 ms.

**Limitations.** At n = 1,000 with seven conditioners, Python RCoT with 25 features rejected 5.6% of Strobl post-nonlinear nulls and 99.8% of transformed-copula nulls at nominal 5%. The 100-feature port rejected 55.7% of the latter nulls.

[Short sign-switch calibrated results](../../results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Per-query time](../../results/extension-accuracy/accuracy/metrics.csv) · [Feature-count sensitivity and author R comparison](../../results/sensitivity/README.md#random-features-at-1000-observations) · [Main feature-count grid](../../results/sensitivity/rates.csv)

**Tuning.** At n = 288 with seven conditioners, calibrated sign-switch power rose from 8.0% at 25 features to 63.0% at 100 and fell to 42.0% at 200 in the sensitivity grid.

**Shared nonlinear parent.** Compare [native Type I error and power in both directions](../../results/shared-parent/README.md) for four settings on the same samples. Compare those results with [nonlinear direct effects](../../results/shared-parent/direct/README.md) on the same covariates. Check the attained null rejection after calibration. The [tuning overview](../../results/sensitivity/coverage.md) covers four other designs.

**Larger graph samples.** At n = 1,024 compare [RCoT with 25 and 100 features](../../results/frequency/large-rcot/README.md) with empirical KCI, kernel ridge GCM and stopping after marginal HSIC. All used the same 48 graphs.

**What does conditioning add?** Compare with stopping at HSIC on [sine and cosine](../../results/frequency/baseline/README.md) and [tanh graphs](../../results/frequency/monotone/screen/README.md). The [pilot comparison](../../results/frequency/pilot/README.md) selects a setting on separate labeled graphs.

**Settings in graph search.** Compare [direct edge recall and fixed nulls](../../results/frequency/selector/README.md), [orientation errors](../../results/frequency/settings/orientation/README.md) and [new monotone graphs](../../results/frequency/monotone/README.md). The RCIT and RCoT comparisons use 25 and 100 conditioning features.

**Conditioning features.** At n = 1,024 and 100 covariates, the causal-learn port rejected 99.75% of the reinforcement nulls with 25 features and 88.40% with 100. [Both signs and both sample sizes](../../results/paired-grid/size/README.md)

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

[`rcot_causal_learn`](#rcot-causal-learn) · [`rcot_causal_learn_rff25`](#rcot-causal-learn-rff25)

Network rates include order 0 where available. For nonempty conditioning sets, compare [orders 1–2](README.md#compare-configurations) with [marginally d-connected pairs](../../results/networks/adjustment/README.md). Network power summaries use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="rcot-causal-learn"></a>

### RCoT (causal-learn Python port)

`rcot_causal_learn` · causal-learn==0.1.4.8 + momentchi2==0.1.8 · Minimum conditioning variables 0.

causal-learn Python port, standardized Gaussian random Fourier features (100 for Z, 5 for each other map), nonzero median distance on first 500 rows, ridge 1e-10, LPB4 null (upstream HBE fallback), RIT for empty Z. With NumPy 2, momentchi2 0.1.8's LPB4 implementation falls back to HBE because it uses the removed numpy.math API. This port's random features differ from the authors' seeded R implementation.

**Native Type I error in separate follow-ups.** [Four designs 13.13–35.63%](../../results/budget-scale/README.md) [4] · [Shared parent 7.30–9.70%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

**Original shared panel with 240 nulls per setting.** Native Type I error was [5.0–36.2% across 12 continuous settings](README.md#continuous-inputs). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

**Paired linear nulls.** The observed range of native Type I error was 6.10–48.55% across both signs and five conditioning dimensions. This separate study used 2,000 pairs of datasets at n = 256 per dimension. [Compare configurations](README.md#linear-nulls-under-both-signs) · [Counts and intervals](../../results/sign-dimensions/rates.csv)

| Design | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | --- | --- | --- | --- | --- |
| Near cancellation | 6.10% | 10.85% | 18.00% | 19.05% | 20.40% |
| Reinforcement | 6.75% | 10.75% | 18.70% | 27.55% | 48.55% |

For power against opposite directions of dependence, see the [separate comparison of positive and negative alternatives](../../results/direction/README.md).

Native Type I error on designed-graph fixed queries was 3.6–9.5% across 30 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 5.0–27.0% [7]<br>Network 4.2–8.7% [15] | × [22]<br>100.00% repeat | **Unstable grade** · With screen · Variable [29] †<br>64.45% repeat<br>1/5 changed<br>No screen · Variable [29] · Stability untested | 28.3% | -0.3 |

**Power by design.** Omitting `gaussian_copula` changes the continuous grade from Variable to Standard.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)

<a name="rcot-causal-learn-rff25"></a>

### RCoT with 25 conditioning features (causal-learn Python port)

`rcot_causal_learn_rff25` · causal-learn==0.1.4.8 + momentchi2==0.1.8 · Minimum conditioning variables 0.

causal-learn Python port, standardized Gaussian random Fourier features (25 for Z, 5 for each other map), nonzero median distance on first 500 rows, ridge 1e-10, LPB4 null (upstream HBE fallback), RIT for empty Z. With NumPy 2, momentchi2 0.1.8's LPB4 implementation falls back to HBE because it uses the removed numpy.math API. This port's random features differ from the authors' seeded R implementation.

**Native Type I error in separate follow-ups.** [Linear d ≥ 20 7.15–76.80%](../../results/paired-grid/README.md) [6] · [Four designs 8.13–81.25%](../../results/budget-scale/README.md) [4] · [Shared parent 6.80–10.00%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 7.5–95.2% [4] | × [4]<br>100.00% repeat | **Unstable grade** · With screen · Standard [6] †<br>43.65% repeat<br>1/2 changed<br>**No screen · Variable [8]** · Stability untested | 7.3% | -2.1 |

**Power by design.** Omitting `tail_coupling` changes the continuous grade from Standard to Weak.
