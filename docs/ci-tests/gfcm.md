# GFCM

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Try GFCM when a mixed query may involve conditional scale or category-probability changes. Check native Type I error and search time on a comparable setting.

**Working model or statistic.** Typed residual features and cross-fitted conditional models.

## Evidence from the benchmark

**Strengths.** On the continuous–nominal quadratic alternative with rare conditioning categories, native power reached 93.8% with Type I error of 6.9%.

**Limitations.** On ALARM at n = 500, fixed-query Type I error was 28.3% and median warm PC-Stable wall time was 2.82 seconds. These results use the original author defaults.

[Rare conditioning categories](../../results/typed-mixed/accuracy/README.md#rare-categories-in-z) · [External-network methods and timings](../../results/networks/methods.csv) · [Implementation and pinned source](../../docs/implementation.md#what-the-packages-run)

**Tuning.** The GFCM benchmark arm fixes the published settings. The FFCI residualization and calibration replay does not vary the GFCM defaults.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

For external networks, the power summaries below use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="gfcm-author"></a>

### GFCM (author)

`gfcm_author` · GFCM author Python source at 87ef91def09b683b52ab04ddf505f2b407f41e53 · Minimum conditioning variables 0.

Published unified_test defaults: five-fold spline nuisance fit, rank-transformed Z, absolute scale residuals, quantiles .1/.5/.9, chi-square block calibration and p3 combination. declared column types and per-query seed.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | × [18]<br>98.95% repeat | 4.9–14.4% | Standard [18]<br>99.75% repeat<br>5/5 same | 28.9% | -1.8 |
| Categorical | × [18]<br>100.00% repeat | 4.7–28.3% | Standard [17]<br>87.10% repeat<br>4/4 same | 56.8% | -2.9 |
| Mixed | × [21]<br>100.00% repeat | 5.9–20.7% | Variable [16] †<br>79.10% repeat<br>2/5 changed | 50.3% | +0.0 |

**Power by design.** Omitting `mixed_cont_nominal` changes the overall grade from Variable to Standard. Omitting `healthcare` or `mixed_cont_nominal` changes the mixed grade from Variable to Standard.

**New evaluation, excluded from the ratings.** Native Type I error was 2.5–3.8% across 2 categorical settings and 7.9–10.0% across 3 mixed settings. [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

Native Type I error on designed-graph fixed queries was 2.8–8.5% across 50 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
