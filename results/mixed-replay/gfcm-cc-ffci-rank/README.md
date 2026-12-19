# FFCI p-value and statistic ranks on GFCM CC

In GFCM CC, X and Y are continuous, with one Gaussian and one three-level categorical conditioning variable. At `n = 2,000`, the spread alternative lets X affect the conditional standard deviation of Y given X and Z. All 1,100 native FFCI p-values were zero, including the reference nulls. [GFCM §5.7 and Appendix D](https://arxiv.org/html/2608.15332v1#S5.SS7) · [Mixed-data results](../README.md) · [Manifest](../../../suites/gfcm-cc-ffci-rank.json)

The two ranks use the same 100 independent reference nulls. The p-value rank counts reference values at or below the observed p-value, so every rank p-value is one. The statistic rank counts reference values at or above the observed statistic. With the add-one rule at nominal 5%, rejection requires a score strictly larger than the fifth-largest reference score, 779.77. The smallest alternative score was 848.47.

| Quantity ranked | Type I error | Power against the spread alternative |
| --- | ---: | ---: |
| Native p-value | 0/500, 0% [0%, 0.76%] | 0/500, 0% [0%, 0.76%] |
| Raw statistic | 30/500, 6.0% [4.23%, 8.44%] | 500/500, 100% [99.24%, 100%] |

The 95% Wilson intervals quantify evaluation-sample uncertainty for the fixed reference set. The score retains power on this specified pair of generating laws. The cause of native p-value saturation remains open.

All 1,100 data hashes and native p-values match the archived calls. A separate scalar calculation reproduced the four rejection counts and Wilson intervals. [Metrics](metrics.csv) · [Execution verification](verification.json) · [Independent check](independent-check.json) · [Reproduction](../../../docs/reproduction.md#compare-ffci-ranks-on-gfcm-cc)
