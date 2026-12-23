# Fixed queries and PC-Stable

The fixed banks contain population-labeled null and alternative queries up to conditioning order two. PC-Stable uses nominal .05 and the same maximum order. Metrics cover skeleton and unshielded collider recovery, actual query counts, time, and completion. The paired Monte Carlo standard errors use datasets as the unit.

| Graph model | Summary | Paired differences |
| --- | --- | --- |
| Monotone-transformed fork–diamond and chain–collider | [Metrics](monotone-metrics.csv) | [Differences](monotone-paired-differences.csv) |
| Binary fork | [Metrics](binary-metrics.csv) | [Differences](binary-paired-differences.csv) |
| Mixed sinks | [Metrics](mixed-metrics.csv) | [Differences](mixed-paired-differences.csv) |

The [mixed-sinks diagnosis](../../discovery/old/README.md) identifies which missing edges prevented orientation. See also the [comparison across sample sizes](../../discovery/README.md).

The [verification record](verification.json) counts 104 paired datasets and 424 method-by-dataset evaluations. It records the independent query-label check, fixed rejection counts, and skeleton error and query count checks. [Comparison overview](../README.md)
