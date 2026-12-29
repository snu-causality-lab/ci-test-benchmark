# Fourier Feature Conditional Independence (FFCI)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Compare as a Tetrad candidate for typed queries, especially when categories are present. Include matched null and failure checks for continuous endpoints given mixed Z.

**Working model or statistic.** Fourier feature residual cross-covariance with a Gamma reference. Tetrad uses a continuous delegate for all-continuous queries.

## Evidence from the benchmark

**Strengths.** On the typed nominal-endpoint pair with mixed Z at n = 192, native Type I error was 5.6% and power was 91.2%. All 240 calls completed.

**Limitations.** The typed sawtooth run rejected 160 of 160 nulls at nominal 5%. On ALARM at n = 500, the default FFCI search completed 37 of 48 runs.

[Typed nominal endpoints and sawtooth](../../results/typed-mixed/accuracy/README.md) · [ALARM completion and other network results](../../results/networks/README.md) · [Regression and ridge diagnostic on fresh GFCM CC draws](../../results/mixed-replay/gfcm-cc-ffci-factors/README.md)

**Tuning.** On fresh GFCM CC draws, adding stratum-specific slopes and reducing the ridge multiplier together lowered native null rejection from 100% to 5.4%. Each change alone left it at 100%.

**Continuous inputs.** The pinned Tetrad delegate used seed 1729. [Permuting the 100 conditioning columns](../../results/sign-defaults/permutation/README.md) changed 396 of 2,000 decisions under reinforcement. The intervals condition on that seed.

**Search completion.** On ALARM, FFCI completed 15, 17, 37, 47 and 48 of 48 PC-Stable searches at n = 100, 250, 500, 1,000 and 2,000. At n = 100 it returned 544 of 576 fixed null answers (94.4%). This falls below the 95% completion threshold for the network range. [All search and fixed-query counts](../../results/networks/methods.csv)

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

Network rates include order 0 where available. For nonempty conditioning sets, compare [orders 1–2](README.md#compare-configurations) with [marginally d-connected pairs](../../results/networks/adjustment/README.md). Network power summaries use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="ffci-tetrad"></a>

### FFCI (Tetrad)

`ffci_tetrad` · Tetrad FfCi 7.6.11-SNAPSHOT via py-tetrad acd876e87223452709516bc9037a04087e92244b, JPype1 1.6.0 · Minimum conditioning variables 0.

Native FfCi defaults using declared column types, including its continuous-only delegate. one-hot categorical features, 10 XY and 100 Z features, ridge 1, gamma null, native seed. new test and dataset per query.

**Original shared panel with 240 nulls per setting.** Native Type I error was [3.8–5.4% across 3 mixed settings](README.md#mixed-covariates). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

**Paired linear nulls.** The observed range of native Type I error was 5.90–71.10% across both signs and five conditioning dimensions. This separate study used 2,000 pairs of datasets at n = 256 per dimension. [Compare configurations](README.md#linear-nulls-under-both-signs) · [Counts and intervals](../../results/sign-defaults/rates.csv)

| Design | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | --- | --- | --- | --- | --- |
| Near cancellation | 5.90% | 6.20% | 8.20% | 8.90% | 9.20% |
| Reinforcement | 6.20% | 6.05% | 17.70% | 56.70% | 71.10% |

Native Type I error on designed-graph fixed queries was 2.4–40.3% across 20 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 0.6–100.0% [12]<br>Network 2.6–67.2% [29/30 eligible] | × [41]<br>100.00% repeat | **Unstable grade** · With screen · Standard [30] †<br>31.10% repeat<br>10/10 same<br>**No screen · Variable [40]** · Stability untested | 63.3% | +0.0 |
| Continuous | Standalone 4.4–10.6% [3] | × [3] †<br>68.55% repeat | With screen · Unrated [1]<br>No screen · Variable [5] · Stability untested | 81.2% | +0.0 |
| Categorical | Standalone 5.0–51.9% [3]<br>Network 4.2–9.9% [14/15 eligible] | × [17]<br>100.00% repeat | **Passed both checks** · With screen · Standard [12]<br>100.00% repeat<br>4/4 same<br>No screen · Standard [13] · Stability untested | 68.1% | -0.1 |
| Mixed | Standalone 0.6–100.0% [6]<br>Network 2.6–67.2% [15] | × [21]<br>100.00% repeat | **Passed both checks** · With screen · Standard [17]<br>81.30% repeat<br>5/5 same<br>**No screen · Variable [22]** · Stability untested | 57.3% | +2.9 |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
