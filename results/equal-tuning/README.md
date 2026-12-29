# KCI, RCoT and kernel ridge GCM with the same tuning budget in datasets

**In 11 of 24 method–design combinations, no candidate qualified on development data.** Using the prescribed fallback in those cases, seven of the 24 resulting choices had a native evaluation null rate in the 2.5–7.5% band. The choice among these three tests depends on the design, the allowed settings and the availability of labeled simulations.

[Four choices per test](../../docs/equal-tuning-plan.md) · [Development choices](selection.csv) · [All 12 configurations](rates.csv) · [Paired differences](contrasts.csv) · [Costs by phase](costs.csv) · [Reproduction](../../docs/comparison-replay.md)

## Native Type I error of the selected configuration

Entries are **rejections out of 240 separate evaluation nulls** at nominal 5%. The development band corresponds to 6–18 evaluation rejections. A dagger indicates a fallback to the first setting because no candidate qualified. Each design uses 256 observations with two active conditioning variables.

| Model | d | KCI | RCoT | Kernel ridge GCM |
| --- | ---: | ---: | ---: | ---: |
| Linear | 2 | 15 | 19 | 21 |
| Linear | 20 | 57† | 21 | 16 |
| Linear | 50 | 17 | 24 | 25 |
| Linear | 100 | 3† | 45† | 33 |
| Curved | 2 | 11 | 11 | 14 |
| Curved | 20 | 52† | 66† | 48† |
| Curved | 50 | 59† | 77† | 80† |
| Curved | 100 | 12 | 87† | 88† |

These counts are descriptive. Development used 160 nulls and 160 alternatives per candidate, equally split between correlated innovations and a localized effect. Each candidate needed 4–12 null rejections and complete responses. We then maximized pooled native power, breaking ties in the order in the [manifest](../../suites/equal-tuning.json). The [40-setting KCI grid](../kci-dimension/README.md) did not enter the choice.

## When all three selected tests met the observed band

Only the curved model with two covariates met this condition. For innovation correlation +3/16, kernel ridge GCM had 12.50 points more native power than KCI [7.50, 33.75] and 26.67 points more than RCoT [20.42, 32.50]. The pointwise 95% intervals resample training and evaluation data and repeat selection. This example was chosen after seeing the null rates. We include every condition, both weaker and localized alternatives and the effect of a separate 240-draw rank calibration in the [full table](contrasts.csv).

| Selected configuration | Native null | Native power | Rank null | Rank power | Development CPU seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| KCI, median widths | 11/240 | 178/240 | 5/240 | 143/240 | 52.78 |
| RCoT, 50 conditioning features | 11/240 | 144/240 | 10/240 | 140/240 | 22.73 |
| Kernel ridge GCM, penalty 0.01 | 14/240 | 208/240 | 11/240 | 198/240 | 2.72 |

CPU costs include all four candidates and exclude data generation. Although each test received 1,280 development calls per design, their CPU budgets differed. Equal counts also leave the range of possible bandwidths, random features or penalties specific to each method. The [separate time-limited study](../budget-scale/README.md) addresses a different constraint.

We chose the design after inspecting the earlier comparisons and reused their observations. Development, reference and evaluation draws are distinct within this analysis. All 145,920 calls completed. We checked 192 overlapping historical result rows and 288 numerical probes. [Run record](summary.json)
