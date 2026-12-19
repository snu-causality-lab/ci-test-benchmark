# Results

Open the workload matching your question. [Measurement and uncertainty](../docs/protocol.md#measurement-and-uncertainty) defines the reported estimates.

## Test accuracy and cost

| Workload | Start here |
| --- | --- |
| Original holdout with separate generators | [Frozen holdout](holdout-frozen/README.md) |
| Expansion across existing generators | [Original extension run](extension-accuracy/README.md) · [Corrected categorical accuracy](extension-categorical/accuracy/README.md) |
| GFCM and FFCI | [Paired accuracy, cold cost, and PC-Stable](gfcm-ffci/README.md) |
| Typed continuous, categorical, and mixed comparison | [Paired accuracy, cold cost, and method failures](typed-mixed/README.md) |
| Published mixed generators and paired sawtooth | [Generator replay and same-statistic conditional randomization](mixed-replay/README.md) |
| Single-CPU timing and memory | [Original cost profile](extension-cost/README.md) · [Corrected categorical cost](extension-categorical/cost/README.md) |
| Direction of resampling | [Endpoint-order comparison](endpoint-order/README.md) |

## Causal discovery

- PC-Stable on [Gaussian](graph-gaussian/README.md), [matched Gaussian](graph-gaussian-matched/README.md), and [monotone-transformed](graph-monotone/README.md) data.
- PC-Stable on [binary](graph-binary/README.md) and [mixed](graph-mixed/README.md) data, with the [corrected binary permutation G² replay](extension-categorical/binary-corrected/README.md).
- FCI on latent models under [identity](fci-identity/README.md) and [monotone](fci-monotone/README.md) observations.

## Configurations and evidence

[Configuration catalog](typed-mixed/catalog/README.md) · [Tuning record](tuning-budget/README.md) · [Verification records](verification/README.md) · [Original artifact checksums](checksums.sha256) · [Project overview](../README.md)
