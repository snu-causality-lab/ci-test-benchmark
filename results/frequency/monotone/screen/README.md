# What did conditional testing add on the tanh graphs?

**All ten configurations improved mean adjacency F1 over stopping after marginal HSIC at α = .05.** Across 48 evaluation graphs, HSIC retained 1,341 of 1,390 true edges and 1,414 false edges. The conditional steps of PC-Stable removed 1,366–1,403 false edges and lost another 94–403 true edges. Cross-validated GCM had the highest mean F1. GCM .0001 recovered nine skeletons exactly, the highest count.

| Setting | Fixed recall (%) | Search recall (%) | Mean F1 | F1 gain over HSIC [95% simultaneous interval] | Exact / 48 |
| --- | ---: | ---: | ---: | ---: | ---: |
| HSIC only | — | 96.8 | .656 | — | 0 |
| Balanced KCI | 98.3 | 89.1 | .923 | +.267 [.246, .288] | 2 |
| GCM with cross-validation | 98.8 | 91.1 | .945 | +.289 [.268, .311] | 8 |
| Empirical KCI | 96.7 | 83.2 | .889 | +.233 [.210, .256] | 1 |
| GCM .001 | 98.8 | 90.5 | .943 | +.287 [.265, .308] | 6 |
| Median KCI | 98.9 | 89.9 | .932 | +.276 [.254, .298] | 5 |
| GCM .0001 | 98.8 | 90.4 | .943 | +.287 [.266, .308] | 9 |
| RCIT 25 | 96.6 | 72.1 | .826 | +.170 [.146, .194] | 0 |
| RCIT 100 | 96.5 | 69.9 | .812 | +.156 [.131, .181] | 0 |
| RCoT 25 | 97.9 | 79.3 | .873 | +.217 [.194, .240] | 1 |
| RCoT 100 | 98.1 | 76.8 | .860 | +.204 [.178, .229] | 1 |

**Why the recall columns differ.** Fixed recall measures rejection on one predetermined conditional question per direct edge across 24 training graphs (691 edges). Search recall measures the fraction of true edges still present after all adaptive decisions on 48 separate evaluation graphs. One nonrejection can remove an edge. Fixed recall clustered at 96.5–98.9%, while full search recall ranged from 69.9% to 91.1%. Subtracting these columns would confound the change in questions with the change in samples. The F1 comparison pairs each full search with its own marginal step on the same data.

Each graph has equal weight in the reported means. The [comparison table](comparison.csv) also gives pooled edge recall. Exact recovery counts [graphs](graphs.csv) with every true adjacency present and zero false adjacencies. It says nothing about arrow directions.

## Scope and reproduction

This retrospective comparison uses the [original threshold](../../../../docs/monotone-plan.md). The original archive contains no order-zero training calls. This comparison keeps α fixed for every procedure. The later [pilot searches](../../pilot/README.md) used α = .05 on training graphs. On each evaluation graph the [replay](../../../../extension/monotone_screen.py) checks the 190 marginal p-values across all ten searches, retains pairs with p ≤ .05 and verifies the final search traces. It runs no new tests.

The intervals use 4,000 paired graph resamples within density and the maximum absolute standardized deviation across the ten F1 differences. The CSV also gives pointwise percentile intervals. These results cover one additive tanh mechanism, 20 nodes and 256 observations per graph. See the [selection results](../README.md), [checks](summary.json), [archive checksum](../SHA256SUMS) and [reproduction instructions](../../../../docs/reproduction.md#replay-the-marginal-baselines-and-wgcm).
