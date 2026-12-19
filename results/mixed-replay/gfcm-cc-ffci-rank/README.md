# FFCI p-value and statistic ranks on GFCM CC

The GFCM CC experiment has two continuous endpoints and conditions on one Gaussian and one three-level categorical variable. At `n = 2,000`, the alternative lets X change the conditional standard deviation of Y. The original replay returned zero native FFCI p-values on all 500 null and 500 alternative datasets. This follow-up captures the raw FFCI statistic on those inputs and on the same 100 independent reference nulls. [GFCM §5.7 and Appendix D](https://arxiv.org/html/2608.15332v1#S5.SS7) · [Original results](../README.md) · [Manifest](../../../suites/gfcm-cc-ffci-rank.json)

Both Monte Carlo ranks include the evaluated dataset and count ties against rejection. The p-value rank counts reference p-values at or below the evaluated p-value. The raw-statistic rank counts reference statistics at or above the evaluated statistic. At nominal 5% with 100 reference datasets, a rank rejects when at most four references are as extreme.

| Quantity ranked | Type I error | Power against the spread alternative |
| --- | ---: | ---: |
| Native p-value | 0/500, 0% [0%, 0.76%] | 0/500, 0% [0%, 0.76%] |
| Raw statistic | 30/500, 6.0% [4.23%, 8.44%] | 500/500, 100% [99.24%, 100%] |

FFCI returned zero native p-values on all 1,100 datasets, including the reference nulls. The raw-statistic cutoff was 779.77 and the smallest alternative statistic was 848.47. The statistic retained enough separation to detect this spread alternative at the observed Type I error of 6.0%.

The Wilson intervals quantify evaluation-sample uncertainty for this fixed reference set. The simulation supplies the matched null distribution, so the comparison measures discrimination on the specified pair of generating laws. It leaves open the contribution of the native p-value computation and individual nuisance or approximation choices.

The raw-statistic replay matched the archived data hash and native p-value on all 1,100 calls. A separate scalar calculation reproduced all four rejection counts and Wilson intervals.

[Metrics](metrics.csv) · [Runtime and input verification](verification.json) · [Independent rank and interval check](independent-check.json) · [Reproduction](../../../docs/reproduction.md#compare-ffci-ranks-on-gfcm-cc)
