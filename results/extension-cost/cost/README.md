# Time and memory for continuous, categorical, and mixed queries

The extension profiles include a continuous case at n = 144, a mixed case at n = 160, and sparse binary strata at n = 320. The continuous scaling comparison uses five conditioning variables and n = 384, 768, or 1,536. The example below shows the five null calls per scaling condition.

Each call starts a cold worker on one logical CPU. Wall time for the configuration includes backend loading and conversion. Isolation wall time in the full table also includes process setup. Peak RSS measures the worker. Compare rows on the same input condition and platform. [Scaling figure](../timing.pdf) · [Measurement protocol](../../../docs/protocol.md#measurement-and-uncertainty)

| Configuration | n | Median wall (s) | 95th pct. wall (s) | Median peak RSS (MiB) | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| causal-learn RBF KCI | 384 | 1.160 | 1.317 | 115.4 | 5/5 |
| FastKCI | 384 | 2.418 | 2.612 | 108.6 | 5/5 |
| causal-learn RBF KCI | 768 | 1.335 | 1.387 | 156.4 | 5/5 |
| FastKCI | 768 | 3.720 | 3.863 | 116.6 | 5/5 |
| causal-learn RBF KCI | 1,536 | 5.412 | 5.688 | 317.0 | 5/5 |
| FastKCI | 1,536 | 10.031 | 10.121 | 155.5 | 5/5 |

The [corrected categorical timings](../../extension-categorical/cost/README.md) supersede the archived permutation G² timings here.

[Full wall time, CPU time, RSS, and completion](metrics.csv) · [Paired rejection differences](paired-differences.csv) · [Runtime verification](../runtime-verification.json) · [Frozen cost settings](../../../suites/extension-cost.json) · [Cost overview](../README.md)
