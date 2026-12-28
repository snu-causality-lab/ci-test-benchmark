# Fourier Feature Conditional Independence (FFCI)

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Compare as a Tetrad candidate for typed queries, especially when categories are present. Include matched null and failure checks for continuous endpoints given mixed Z.

**Working model or statistic.** Fourier feature residual cross-covariance with a Gamma reference. Tetrad uses a continuous delegate for all-continuous queries.

## Evidence from the benchmark

**Strengths.** On the typed nominal-endpoint pair with mixed Z at n = 192, native Type I error was 5.6% and power was 91.2%. All 240 calls completed.

**Limitations.** The typed sawtooth run rejected 160 of 160 nulls at nominal 5%. On ALARM at n = 500, the default FFCI search completed 37 of 48 runs.

[Typed nominal endpoints and sawtooth](../../results/typed-mixed/accuracy/README.md) · [ALARM completion and other network results](../../results/networks/README.md) · [Regression and ridge diagnostic on fresh GFCM CC draws](../../results/mixed-replay/gfcm-cc-ffci-factors/README.md)

**Tuning.** On fresh GFCM CC draws, adding stratum-specific slopes and reducing the ridge multiplier together lowered native null rejection from 100% to 5.4%. Each change alone left it at 100%.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

For external networks, the power summaries below use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="ffci-tetrad"></a>

### FFCI (Tetrad)

`ffci_tetrad` · Tetrad FfCi 7.6.11-SNAPSHOT via py-tetrad acd876e87223452709516bc9037a04087e92244b, JPype1 1.6.0 · Minimum conditioning variables 0.

Native FfCi defaults using declared column types, including its continuous-only delegate. one-hot categorical features, 10 XY and 100 Z features, ridge 1, gamma null, native seed. new test and dataset per query.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | × [3] †<br>68.55% repeat | 4.4–10.6% | — [1] | 81.2% | +0.0 |
| Categorical | × [17]<br>100.00% repeat | 4.2–51.9% | Standard [12]<br>100.00% repeat<br>4/4 same | 68.1% | -0.1 |
| Mixed | × [21]<br>100.00% repeat | 0.6–100.0% | Standard [17]<br>81.30% repeat<br>5/5 same | 57.3% | +2.9 |

**New evaluation, excluded from the ratings.** Native Type I error was 3.8–5.4% across 3 mixed settings. [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

Native Type I error on designed-graph fixed queries was 2.4–40.3% across 20 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
