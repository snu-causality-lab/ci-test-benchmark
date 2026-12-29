# Does the sign change matter with few conditioning variables?

**The largest absolute change in observed Type I error was 0.80 percentage points with two or three covariates.** At 100 covariates it reached 52.85 points. This comparison holds the endpoints fixed as we add irrelevant columns. It does not establish how a method will behave when the additional variables also affect the endpoints.

[All rates, counts and costs](rates.csv) · [Paired differences and intervals](contrasts.csv) · [Design](../../docs/sign-dimensions-plan.md) · [Reproduction](../../docs/comparison-replay.md)

[![Native null rejection in the two designs at each of five dimensions](rates.svg)](rates.csv)

[Rebuild the figure](../../extension/plot_sign_dimensions.py) with `python -m extension.plot_sign_dimensions "$work/rates.svg"`.

The [expanded comparison](../sign-defaults/README.md) adds default GFCM and FFCI at all five dimensions. [GP KCI](../gp-sign/README.md) uses the same three-covariate pairs.

## Reinforcement minus near cancellation

Each entry is a difference in native null rejection rates in percentage points at nominal 5%. The two active covariates are always present. The other columns are independent standard normal draws. Each configuration used 2,000 pairs of datasets with 256 observations.

| Test | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fisher Z | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Balanced KCI, Z width ×2 and ridge 1 | −0.40 | −0.10 | +6.70 | +27.35 | +52.85 |
| OLS GCM | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Kernel ridge GCM, ridge 0.001 | +0.05 | +0.10 | +0.25 | +1.40 | +5.45 |
| RCoT | +0.65 | −0.10 | +0.70 | +8.50 | +28.15 |
| Empirical causal-learn KCI | −0.20 | +0.55 | +0.65 | +3.15 | +6.50 |
| Causal-learn KCI, median XY | +0.20 | −0.80 | +0.90 | +2.35 | +2.50 |

## How high were the rates with three covariates?

| Configuration | Near cancellation | Reinforcement |
| --- | ---: | ---: |
| Fisher Z | 4.90% [4.04, 5.94] | 4.90% [4.04, 5.94] |
| Kernel ridge GCM | 5.85% [4.90, 6.97] | 5.95% [5.00, 7.07] |
| RCoT | 10.85% [9.56, 12.29] | 10.75% [9.47, 12.18] |
| Empirical KCI | 12.40% [11.03, 13.92] | 12.95% [11.55, 14.49] |

The brackets give pointwise 95% Wilson intervals. Empirical KCI rejected 248 and 259 of the 2,000 nulls. Both interval lower endpoints exceed 7.5%. The [full table](rates.csv) gives intervals for every test. These are unconditional Monte Carlo estimates on fixed linear queries. PC-Stable chooses which queries to run adaptively and uses other data here.

A small difference need not mean both rates were close to 5%. For example, at 100 covariates OLS GCM rejected 13.10% in both designs. Fisher Z and OLS GCM had no discordant pairs. The [paired table](contrasts.csv) gives a one-sided upper bound on discordance in that case.

For the balanced kernel the two rates were 4.90% and 4.50% at d = 2, then 4.05% and 10.75% at d = 20. At d = 50 they reached 3.95% and 31.30%. The paired 95% intervals for the differences at these three dimensions were [−1.45, 0.65], [5.25, 8.15] and [25.20, 29.40] points. Intervals are pointwise. The table also reports each new change relative to d = 2.

## Which study answers which question?

The data come from the earlier [KCI controls](../kci-controls/README.md) and [sign comparison](../sign-extension/README.md). After seeing the d = 100 results we repeated the tests on nested subsets of the original columns. We verified all 112,000 additional answers against the schedule and repeated 56 numerical probes. [Run record](summary.json)

The comparison concerns a fixed pair of endpoints under a linear conditional null. It cannot explain missed edges or collider errors during an adaptive search through order three. See the [paired graph study](../nonlinear-graphs/README.md) for that question.
