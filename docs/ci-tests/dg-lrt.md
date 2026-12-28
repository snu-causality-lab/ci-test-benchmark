# Degenerate Gaussian likelihood-ratio test (DG-LRT)

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use as a fast model-based comparison for mixed or categorical discovery. Check whether the Gaussian reference controls Type I error for the indicators and continuous covariates in your setting.

**Working model or statistic.** Gaussian likelihood ratios on numeric and indicator columns.

## Evidence from the benchmark

**Strengths.** In the mixed sawtooth design at n = 1,000, native Type I error was 4.4% and all 80 direct-dependence alternatives were detected. At n = 500 on ALARM, adjacency F1 was 95.4 out of 100 with every search complete.

**Limitations.** On HEALTHCARE at n = 500, Type I error on fixed CI queries was 21.4%. On the continuous–nominal quadratic design at n = 160, only 1 of 80 alternatives was rejected with native p-values.

[Mixed sawtooth, quadratic and Gaussian controls](../../results/typed-mixed/accuracy/README.md) · [ALARM and HEALTHCARE per-method results](../../results/networks/methods.csv) · [Tetrad adapter and primary references](../../docs/implementation.md)

**Tuning.** The registered comparison uses Tetrad's native likelihood-ratio test without a fitted kernel, resamples, or basis truncation.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

For external networks, the power summaries below use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="dg-lrt-tetrad"></a>

### Degenerate Gaussian LRT (Tetrad)

`dg_lrt_tetrad` · Tetrad IndTestDegenerateGaussianLrt, JAR from py-tetrad acd876e87223452709516bc9037a04087e92244b · Minimum conditioning variables 0.

Tetrad default Gaussian likelihood-ratio reference with categorical indicator columns.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | ○ [1] †<br>84.70% repeat | 3.8% | — [1] | 95.0% | +13.7 |
| Categorical | △ [16] †<br>65.55% repeat | 1.9–8.8% | Standard [15]<br>100.00% repeat<br>3/3 same | 59.9% | +0.5 |
| Mixed | × [20]<br>100.00% repeat | 1.4–22.9% | Variable [18]<br>85.60% repeat<br>2/6 changed | 50.0% | +0.0 |

**Power by design.** Omitting `mehra` changes the overall grade from Variable to Standard. Omitting `healthcare` or `mehra` changes the mixed grade from Variable to Standard.

**New evaluation, excluded from the ratings.** Native Type I error was 3.8–4.2% across 2 categorical settings and 6.7% across 3 mixed settings. [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

Native Type I error on designed-graph fixed queries was 1.4–7.8% across 20 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
