# Results

[Standalone accuracy](#test-accuracy-and-cost) · [Time and memory](#time-and-memory) · [Calibration](#calibration) · [PC-Stable and FCI](#causal-discovery)

## Test accuracy and cost

| What you want to compare | Evidence |
| --- | --- |
| Continuous and approximately Gaussian | [Gaussian baseline](typed-mixed/accuracy/README.md#continuous-gaussian) |
| Continuous with nonlinear association or tail dependence | [Sign-changing association](extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Dense or sparse categorical strata | [Dense binary strata](extension-categorical/accuracy/README.md#dense-binary-strata) · [Sparse binary strata](extension-categorical/accuracy/README.md#sparse-binary-strata). The replay supplies the corrected permutation G² results for these cases. |
| Mixed endpoint and conditioning types | [Continuous–nominal](typed-mixed/accuracy/README.md#continuous-and-nominal-endpoints) · [Continuous–ordinal](typed-mixed/accuracy/README.md#continuous-and-ordinal-endpoints) · [Nominal pair](typed-mixed/accuracy/README.md#nominal-endpoints) · [Continuous endpoints with mixed Z](typed-mixed/accuracy/README.md#continuous-endpoints-with-mixed-conditioning) |

[Holdout with distinct generators](holdout-frozen/README.md) · [Extension run record](extension-accuracy/README.md) · [GFCM and FFCI comparison](gfcm-ffci/README.md) · [Measurement and uncertainty](../docs/protocol.md#measurement-and-uncertainty)

### Sensitivity to hyperparameters

The [paired sensitivity study](sensitivity/README.md) compares kernel widths, GP fitting, random-feature counts and ridge penalties. The [large-sample check](sensitivity/README.md#random-features-at-1000-observations) compares the authors' R code with the Python port on shared data. The [earlier tuning study](tuning-budget/README.md) evaluated a separate rule for choosing a configuration on development data.

### Time and memory

- [Typed cold profiles](typed-mixed/cost/README.md) cover continuous Gaussian, binary, and continuous–nominal inputs.
- [Extension cold profiles](extension-cost/cost/README.md) cover continuous, categorical, and mixed cases, plus a continuous scaling comparison at three measured sample sizes. [Corrected permutation G² timing](extension-categorical/cost/README.md)
- [GFCM and FFCI cold profiles](gfcm-ffci/cost/README.md) report resource measurements for those backends.

The cold tables use fresh workers and record isolation wall time, including process setup and cleanup. For latency in reusable workers, use the timing columns in the corresponding accuracy tables. [Resource measurement](../docs/protocol.md#measurement-and-uncertainty)

## Calibration

| Question | Results |
| --- | --- |
| How do mixed-data tests behave on published generators and sawtooth? | [GFCM and Popescu replays, sawtooth factorial, and oracle CRT](mixed-replay/README.md) |
| How much power remains in the FFCI statistic when native p-values tie? | [Independent null ranks on the GFCM spread alternative](mixed-replay/gfcm-cc-ffci-rank/README.md) |
| Why did FFCI reject every null on GFCM CC? | [Residual regression, ridge strength and the Gamma approximation](mixed-replay/gfcm-cc-ffci-factors/README.md) |
| Does the choice of resampled endpoint affect results? | [Endpoint-order comparison](endpoint-order/README.md) |

## Causal discovery

[Choosing a test across generators](transfer/README.md) compares choices based on fixed CI queries and pilot graph recovery on another population. The [heatmap](transfer/transfer.png) shows gains and losses relative to uniform choice and to each other.

[External fitted networks](networks/README.md) compares those selection rules on nine published sources and reports standalone accuracy, calibration, resource use and PC-Stable recovery.

Start with the [comparison across five sample sizes](discovery/README.md). It covers 10,560 PC-Stable and FCI searches, including paired predictions of graph recovery and a [mixed-data collider diagnostic](discovery/README.md#why-did-pc-stable-miss-the-collider).

Fixed queries compare Type I error and power at specified conditioning orders. Adaptive runs show the recovered graph and the queries reached by each algorithm.

### PC-Stable

- Continuous observations on [Gaussian data](graph-gaussian/README.md) and [Gaussian data matched to the monotone run](graph-gaussian-matched/README.md), with the [monotone-transformed comparison](graph-monotone/README.md).
- [Binary](graph-binary/README.md) and [mixed](graph-mixed/README.md) data. [Binary permutation G² replay](extension-categorical/binary-corrected/README.md)
- [GFCM and FFCI comparisons on monotone, binary, and mixed inputs](gfcm-ffci/graphs/README.md)

### FCI with latent variables

Compare adjacency, arrowhead and other endpoint marks, and exact partial ancestral graph (PAG) recovery under [untransformed observations](fci-identity/README.md) or [monotone transformations](fci-monotone/README.md).

[Configuration catalog](typed-mixed/catalog/README.md) · [Tuning results](tuning-budget/README.md) · [Verification records](verification/README.md) · [Artifact checksums](checksums.sha256) · [Project overview](../README.md)
