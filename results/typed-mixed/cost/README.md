# Time and memory for typed queries

Each typed cost condition has five evaluation nulls, five alternatives, and one reference null. A call starts a cold worker on one logical CPU. Configuration wall time includes backend loading and conversion. Isolation wall time includes process setup as well. Peak RSS is for the worker. Accuracy-table timings use reusable workers.

The example uses the five mixed evaluation nulls, with continuous X, nominal Y and one continuous and one nominal covariate. The full table also covers the Gaussian case at n = 200 and binary case at n = 320. Timings summarize completed calls.

| Configuration | n | Median wall (s) | 95th pct. wall (s) | Median peak RSS (MiB) | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| GFCM | 160 | 0.514 | 0.532 | 108.5 | 5/5 |
| Tetrad FFCI | 160 | 1.443 | 1.471 | 150.9 | 5/5 |
| MRCIT | 160 | 1.661 | 1.728 | 175.6 | 5/5 |
| MixCIT §4.2 analytic reference | 160 | 0.026 | 0.026 | 56.5 | 3/5 |

[Full wall time, CPU time, RSS, and completion](metrics.csv) · [Resource verification](../cost-verification.json) · [Input hash verification](../cost-splits.json) · [Frozen cost settings](../../../suites/typed-mixed-cost.json) · [Typed comparison](../README.md)
