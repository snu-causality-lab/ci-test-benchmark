# GFCM

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Try GFCM when a mixed query may involve conditional scale or category-probability changes. Check native Type I error and search time on a comparable setting.

**Working model or statistic.** Typed residual features and cross-fitted conditional models.

## Evidence from the benchmark

**Strengths.** On the continuous–nominal quadratic alternative with rare conditioning categories, native power reached 93.8% with Type I error of 6.9%.

**Limitations.** On ALARM at n = 500, fixed-query Type I error was 28.3% and median warm PC-Stable wall time was 2.82 seconds. These results use the original author defaults.

[Rare conditioning categories](../../results/typed-mixed/accuracy/README.md#rare-categories-in-z) · [External-network methods and timings](../../results/networks/methods.csv) · [Implementation and pinned source](../../docs/implementation.md#what-the-packages-run)

**Tuning.** The GFCM benchmark arm fixes the published settings. The FFCI residualization and calibration replay does not vary the GFCM defaults.

**Small mixed networks.** At n = 100 and 250, MXM MM recovered more true edges than GFCM on SANGIOVESE and MEHRA. On MEHRA, MXM MM rejected 10.6% of completed fixed null queries at both sizes. At n = 2,000 it completed only 18 of 48 searches there. [Recall, null rejection and completion](../../results/networks/by-size/README.md#what-changed-on-these-mixed-networks)

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

Network rates include order 0 where available. For nonempty conditioning sets, compare [orders 1–2](README.md#compare-configurations) with [marginally d-connected pairs](../../results/networks/adjustment/README.md). Network power summaries use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="gfcm-author"></a>

### GFCM (author)

`gfcm_author` · GFCM author Python source at 87ef91def09b683b52ab04ddf505f2b407f41e53 · Minimum conditioning variables 0.

Published unified_test defaults: five-fold spline nuisance fit, rank-transformed Z, absolute scale residuals, quantiles .1/.5/.9, chi-square block calibration and p3 combination. declared column types and per-query seed.

**Native Type I error in separate follow-ups.** [Binary signs 5.45–5.70%](../../results/binary-sign/README.md) [2]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

**Original shared panel with 240 nulls per setting.** Native Type I error was [2.5–3.8% across 2 categorical settings](README.md#categorical-inputs) and [7.9–10.0% across 3 mixed settings](README.md#mixed-covariates). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

**Paired linear nulls.** The observed range of native Type I error was 7.90–20.90% across both signs and five conditioning dimensions. This separate study used 2,000 pairs of datasets at n = 256 per dimension. [Compare configurations](README.md#linear-nulls-under-both-signs) · [Counts and intervals](../../results/sign-defaults/rates.csv)

| Design | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | --- | --- | --- | --- | --- |
| Near cancellation | 8.00% | 9.85% | 19.25% | 12.65% | 13.00% |
| Reinforcement | 7.90% | 9.90% | 20.90% | 12.75% | 13.20% |

Native Type I error on designed-graph fixed queries was 2.8–8.5% across 50 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 6.2–14.4% [12]<br>Network 4.7–28.3% [45] | × [57]<br>100.00% repeat | **Unstable grade** · With screen · Variable [51]<br>82.00% repeat<br>1/14 changed<br>No screen · Variable [60] · Stability untested | 42.9% | -1.7 |
| Continuous | Standalone 8.1–14.4% [3]<br>Network 4.9–8.7% [15] | × [18]<br>98.95% repeat | **Passed both checks** · With screen · Standard [18]<br>99.75% repeat<br>5/5 same<br>No screen · Standard [20] · Stability untested | 28.9% | -1.8 |
| Categorical | Standalone 6.2–11.2% [3]<br>Network 4.7–28.3% [15] | × [18]<br>100.00% repeat | **Passed both checks** · With screen · Standard [17]<br>87.10% repeat<br>4/4 same<br>**No screen · Variable [18]** · Stability untested | 56.8% | -2.9 |
| Mixed | Standalone 6.9–13.1% [6]<br>Network 5.9–20.7% [15] | × [21]<br>100.00% repeat | **Unstable grade** · With screen · Variable [16] †<br>79.10% repeat<br>2/5 changed<br>No screen · Variable [22] · Stability untested | 50.3% | +0.0 |

**Power by design.** Omitting `mixed_cont_nominal` changes the overall grade from Variable to Standard. Omitting `healthcare` or `mixed_cont_nominal` changes the mixed grade from Variable to Standard.

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
