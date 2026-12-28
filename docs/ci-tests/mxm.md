# MXM symmetric mixed regressions

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Try this model-based comparison for nominal or ordinal endpoints when the native regressions are credible. Check completion if a nominal variable has many levels.

**Working model or statistic.** Response-type-specific regressions and a two-direction likelihood-ratio merge.

## Evidence from the benchmark

**Strengths.** In the continuous–ordinal dispersion design at n = 240, native Type I error was 5.6% and power was 97.5%, with 240 of 240 complete calls.

**Limitations.** In the continuous–nominal quadratic design at n = 160, MXM had zero rejections on 80 alternatives. On MEHRA at n = 2,000, 18 of 48 PC-Stable searches completed, and the recorded failures include the native multinomial weight cap.

[Ordinal and nominal endpoint contrasts](../../results/typed-mixed/accuracy/README.md) · [MEHRA search completion](../../results/networks/methods.csv) · [Multinomial weight-limit replay](../../results/networks/README.md#a-resource-limit-in-mxm)

**Tuning.** One MEHRA replay succeeded after raising the multinomial weight cap from 1,000 to 5,000. This tested feasibility on one query, and coverage of fitting choices remains limited.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

For external networks, the power summaries below use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="mxm-mm"></a>

### MXM symmetric mixed regressions

`mxm_mm` · MXM 1.5.5 ci.mm and ordinal.reg sourced from the CRAN archive. Rfast 2.1.5.2, nnet 7.3-21 · Minimum conditioning variables 0.

Native symmetric directional p merge. linear, binomial, multinomial or ordinal fits.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | ○ [1] †<br>56.65% repeat | 2.5% | — [1] | 95.0% | +13.7 |
| Categorical | △ [16] †<br>65.55% repeat | 3.0–8.1% | Standard [15]<br>100.00% repeat<br>3/3 same | 57.5% | +0.7 |
| Mixed | × [20]<br>100.00% repeat | 3.8–21.6% | Standard [15]<br>82.70% repeat<br>5/5 same | 55.5% | +0.0 |

Native Type I error on designed-graph fixed queries was 2.8–7.6% across 20 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
