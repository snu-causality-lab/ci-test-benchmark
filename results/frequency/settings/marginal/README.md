# How much marginal association did the fixed nulls show?

**Ignoring the conditioning variables, HSIC rejected 562 of 5,141 pairs at ω = .4 and 743 at 1.6.** All 5,141 pairs had an open path in the generating graph before conditioning and none after conditioning. An open path can produce weak association. These counts measure detection by HSIC at n = 256 and α = .05.

We took the marginal p-values from the [matched PC-Stable searches](../README.md). Each pair has a fixed nonempty separator determined by the generating graph. We compared two bandwidth rules for KCI on those questions, including questions that the search never reached.

| ω | Marginal HSIC at .05 | Pairs | Empirical KCI rejections | Median KCI rejections | Median minus empirical in percentage points [simultaneous 95% interval] |
| ---: | --- | ---: | ---: | ---: | ---: |
| .4 | All | 5,141 | 381 | 241 | −2.72 [−3.98, −1.46] |
| .4 | Rejected | 562 | 168 | 81 | −15.48 [−22.12, −8.85] |
| 1.6 | All | 5,141 | 396 | 256 | −2.72 [−3.94, −1.51] |
| 1.6 | Rejected | 743 | 152 | 74 | −10.50 [−15.21, −5.78] |

**Selection matters.** The full set measures fixed-query Type I error. The two subsets with a marginal rejection were selected using the same observations as the conditional tests. This can change rejection rates even when the marginal association is weak. Neither a nominal 5% comparison in those subsets nor a causal explanation of search errors follows from these counts. See [direct edges and selection](../../selector/README.md) for the other side of the comparison.

## Counts after the marginal rejection

The denominators are identical within each column. Holding the selected pairs fixed, moving from 25 to 100 conditioning features increased the RCIT count at .4 and decreased it at 1.6. Changing the GCM penalty from .001 to .0001 moved the count by one at .4 and by 30 at 1.6.

| Conditional test | ω = .4, out of 562 | ω = 1.6, out of 743 |
| --- | ---: | ---: |
| GCM .0001 | 49 | 44 |
| GCM .001 | 48 | 74 |
| GCM with CV | 49 | 57 |
| RCIT 25 | 61 | 82 |
| RCIT 100 | 78 | 75 |
| RCoT 25 | 83 | 93 |
| RCoT 100 | 90 | 94 |
| Empirical KCI | 168 | 152 |
| Median KCI | 81 | 74 |
| Balanced KCI | 104 | 290 |

[Rates for all ten settings and the marginal control](rates.csv) · [Paired differences and discordant counts](contrasts.csv) · [Counts by graph](graphs.csv) · [Verification](summary.json)

## Reproduction

The [analysis](../../../../extension/graph_marginal.py) verifies the original marginal tests from 1,920 searches and the graph labels. It uses no new test calls. We resampled the 48 graphs within density 4,000 times, paired across methods and frequencies. The intervals above use the maximum absolute standardized deviation across five contrasts, two frequencies, both thresholds (.05 and .10), and three sets of questions (all, marginal rejection and no marginal rejection). The intervals for individual rates are pointwise. The [replay script](../../../../docs/reproduction.md#replay-the-ten-setting-selection) checks the six source archives and all four outputs.
