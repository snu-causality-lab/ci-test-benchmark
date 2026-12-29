# Randomized Conditional Independence Test (RCIT)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider for repeated continuous CI queries when random features and short per-query times are useful. Check Type I error across the conditioning dimensions you expect to reach.

**Working model or statistic.** Random Fourier features for a kernel CI statistic with residualization.

## Evidence from the benchmark

**Strengths.** The 100-feature Python port had 54.0% calibrated sign-switch power and 3.75% attained Type I error in the n = 144 short copula holdout. Median warm time for that alternative was 7.5 ms.

**Limitations.** At n = 1,000 with seven conditioners in the transformed-copula null, the 100-feature Python port still rejected 22.7% at nominal 5%. The authors' R version rejected 24.7% on the same draws.

[Short-copula holdout estimates and warm timing](../../results/holdout-frozen/summary/metrics.csv) · [25 to 200 Fourier features](../../results/sensitivity/rates.csv) · [Paired R and Python null results at n = 1,000](../../results/sensitivity/README.md#random-features-at-1000-observations)

**Tuning.** At n = 288 and seven conditioners, increasing Z features from 25 to 100 raised calibrated sign-switch power from 6.0% to 49.0% in the sensitivity grid.

**Shared nonlinear parent.** Compare [native Type I error and power in both directions](../../results/shared-parent/README.md) for four settings on the same samples. Compare those results with [nonlinear direct effects](../../results/shared-parent/direct/README.md) on the same covariates. Check the attained null rejection after calibration. The [tuning overview](../../results/sensitivity/coverage.md) covers four other designs.

**What does conditioning add?** Compare with stopping at HSIC on [sine and cosine](../../results/frequency/baseline/README.md) and [tanh graphs](../../results/frequency/monotone/screen/README.md). The [pilot comparison](../../results/frequency/pilot/README.md) selects a setting on separate labeled graphs.

**Settings in graph search.** Compare [direct edge recall and fixed nulls](../../results/frequency/selector/README.md), [orientation errors](../../results/frequency/settings/orientation/README.md) and [new monotone graphs](../../results/frequency/monotone/README.md). The RCIT and RCoT comparisons use 25 and 100 conditioning features.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="rcit-causal-learn"></a>

### RCIT (causal-learn Python port)

`rcit_causal_learn` · causal-learn==0.1.4.8 + momentchi2==0.1.8 · Minimum conditioning variables 0.

causal-learn Python port, standardized Gaussian random Fourier features (100 for Z, 5 for each other map), nonzero median distance on first 500 rows, ridge 1e-10, LPB4 null (upstream HBE fallback), RIT for empty Z. With NumPy 2, momentchi2 0.1.8's LPB4 implementation falls back to HBE because it uses the removed numpy.math API. This port's random features differ from the authors' seeded R implementation.

**Native Type I error in separate follow-ups.** [Four designs 13.13–26.88%](../../results/budget-scale/README.md) [4] · [Shared parent 7.20–10.10%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 6.5–21.8% [4] | × [4]<br>100.00% repeat | **Unstable grade** · With screen · Standard [8] †<br>65.10% repeat<br>2/2 same<br>No screen · Standard [8] · Stability untested | 25.5% | -0.7 |
