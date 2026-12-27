# Fisher Z

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Start here for continuous data when joint Gaussianity is plausible and you need a fast sensitivity-analysis baseline for graph search.

**Working model or statistic.** Partial correlation under joint Gaussianity.

## Evidence from the benchmark

**Strengths.** In the continuous Gaussian control at n = 200, native Type I error was 2.5%, power was 95.0%, and all 240 calls completed.

**Limitations.** On the monotone-transformed continuous discovery design at n = 2,000, Type I error reached 30.4% on the fixed CI queries. Calibrated power for the sign-changing copula at n = 144 was 8.8%.

[Gaussian control](../../results/typed-mixed/accuracy/README.md#continuous-gaussian) · [Monotone-transformed discovery results](../../results/discovery/recovery.csv) · [Sign-changing copula](../../results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association)

**Tuning.** The registered test fits OLS with an intercept and has no bandwidth, feature count, or resampling budget to choose.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

The percentage beside a rating shows how often it repeated in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection. [Design counts, changes and unrated samples](../../results/rating-stability/README.md)

For external networks, the power summaries below use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="fisher-z"></a>

### Fisher Z partial correlation

`fisher_z` · NumPy/SciPy · Minimum conditioning variables 0.

OLS on Z with intercept, normal-reference Fisher transform under joint Gaussianity.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | ○ [22] †<br>7.75% repeat | 2.5–7.2% | Variable [26]<br>91.85% repeat | 31.7% | +1.4 |

**New evaluation, excluded from the ratings.** Native Type I error was 6.7–100.0% across 12 continuous settings. [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

Native Type I error on designed-graph fixed queries was 2.0–30.4% across 30 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
