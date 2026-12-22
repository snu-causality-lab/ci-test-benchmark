# Why did FFCI return zero on every GFCM CC query?

The mixed-data path of FFCI in [Tetrad 7.6.11-SNAPSHOT](https://github.com/cmu-phil/py-tetrad/blob/acd876e87223452709516bc9037a04087e92244b/pytetrad/resources/tetrad-current.jar) computes `1 − CDF`. The fitted Gamma CDF rounded to one on all 1,100 datasets. **Computing the upper tail directly recovered 1,100 distinct positive p-values. Both calculations still rejected every evaluation null at 5%.**

We ran the [Fourier Feature Conditional Independence test (FFCI)](https://arxiv.org/abs/2605.05743) on the continuous–continuous (CC) design from [GFCM §5.7 and Appendix D](https://arxiv.org/html/2608.15332v1#S5.SS7). Each dataset has 2,000 observations. Under the null, X and Y are independent given one Gaussian and one three-level categorical variable. Under the spread alternative, the conditional standard deviation of Y varies with X. We reused the [original replay](../README.md#published-generators) with 100 reference nulls, 500 evaluation nulls and 500 alternatives.

## Decisions at nominal 5%

| Decision rule | Null rejections | Spread-alternative rejections |
| --- | ---: | ---: |
| Native p-value ≤ 0.05 | 500/500 (100%) | 500/500 (100%) |
| Direct Gamma upper tail ≤ 0.05 | 500/500 (100%) | 500/500 (100%) |
| Rank of native p-value | 0/500 (0%) | 0/500 (0%) |
| Rank of direct Gamma upper tail | 39/500 (7.8%) | 217/500 (43.4%) |
| Rank of raw statistic | 30/500 (6.0%) | 500/500 (100%) |

All ranks use the same 100 independent reference nulls. Count reference values at least as extreme as the observation, add one and divide by 101. Smaller p-values and larger statistics are more extreme. Rejection requires at most four such references. All native p-values tied at zero, so every native rank p-value was one.

These ranks require a known null generator. The [95% Wilson intervals](gamma-metrics.csv) for Type I error were 5.76%–10.49% for the direct-tail rank and 4.23%–8.44% for the statistic rank, conditional on the fixed reference set. The observed error rates differ, so the alternative rejection rates do not establish a power difference at matched size.

## What the numerical change explains

The direct tails ranged from 2.66 × 10⁻⁵² to 6.54 × 10⁻¹⁸. They all fit in binary64, but even the largest was below 2⁻⁵⁴, half the spacing immediately below one. Subtracting the rounded CDF from one therefore lost the entire tail. On evaluation nulls, the median statistic was 623.8 and the median fitted Gamma mean was 34.1. A [paired comparison of residual regression and the reference distribution](../gfcm-cc-ffci-factors/README.md) examines why null rejection remained high.

With fixed Gamma parameters, ranking upper tails gives the same ordering by extremeness as ranking the raw statistic. FFCI estimates the parameters separately for each dataset. Median scale was 7.80 under the evaluation null and 11.84 under the alternative. The two rank rules disagreed on 15 nulls and 283 alternatives. The fifth-largest reference statistic was 779.77, below the smallest alternative statistic of 848.47.

## Verification

The captured score file matched the [earlier replay](verification.json) byte for byte. The observer checked the fitted moments against each call’s eigenvalues. Direct Gamma Q in the same Java library and high-precision evaluation at 80 decimal digits agreed on every nominal and rank decision. Repeating at 120 digits changed the tails by at most 7.1 × 10⁻⁸⁰ in relative terms. A separate R calculation reproduced all 14 rows of rejection counts and paired differences.

- [Gamma tail metrics](gamma-metrics.csv) · [Numerical checks and source hashes](gamma-verification.json) · [Independent R check](gamma-independent-check.csv)
- [Original rank metrics](metrics.csv) · [Reference thresholds and statistic ranges](independent-check.json)
- [Rank manifest](../../../suites/gfcm-cc-ffci-rank.json) · [Tail manifest](../../../suites/gfcm-cc-ffci-tail.json) · [Reproduction](../../../docs/reproduction.md#inspect-ffci-gamma-tails)
