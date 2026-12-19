# Results

The [measurement protocol](../docs/protocol.md#measurement-and-uncertainty) defines error rates, uncertainty, time, memory, and failure reporting.

## Test accuracy and cost

| Workload | Results |
| --- | --- |
| Holdout with distinct generators | [Accuracy results](holdout-frozen/README.md) · [Run verification](holdout-frozen/verification.json) |
| Six-method extension | [Accuracy results](extension-accuracy/README.md) · [Run verification](extension-accuracy/verification.json) · [Corrected categorical accuracy](extension-categorical/accuracy/README.md) |
| GFCM and Tetrad FFCI | [Paired accuracy and cold cost](gfcm-ffci/README.md) |
| Typed continuous, categorical, and mixed data | [Accuracy, cold cost, and failures](typed-mixed/README.md) |
| Single-CPU time and memory | [Cold resource profiles](extension-cost/README.md) · [Categorical permutation cost](extension-categorical/cost/README.md) |

## Calibration

| Question | Results |
| --- | --- |
| How do mixed-data tests behave on published generators and sawtooth? | [GFCM and Popescu replays, sawtooth factorial, and oracle conditional randomization](mixed-replay/README.md) |
| How much power remains in the FFCI statistic when native p-values tie? | [Independent null ranks on the GFCM spread alternative](mixed-replay/gfcm-cc-ffci-rank/README.md) |
| Does the choice of resampled endpoint affect results? | [Endpoint-order comparison](endpoint-order/README.md) |

## Causal discovery

- PC-Stable on [Gaussian](graph-gaussian/README.md), [matched Gaussian](graph-gaussian-matched/README.md), and [monotone-transformed](graph-monotone/README.md) data.
- PC-Stable on [binary](graph-binary/README.md) and [mixed](graph-mixed/README.md) data. [Binary permutation G² replay](extension-categorical/binary-corrected/README.md) · [GFCM and FFCI comparisons](gfcm-ffci/graphs/README.md)
- FCI on latent models under [identity](fci-identity/README.md) and [monotone](fci-monotone/README.md) observations.

[Configuration catalog](typed-mixed/catalog/README.md) · [Tuning results](tuning-budget/README.md) · [Verification records](verification/README.md) · [Artifact checksums](checksums.sha256) · [Project overview](../README.md)
