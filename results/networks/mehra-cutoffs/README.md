# How the CI cutoff affects PC-Stable on MEHRA

**MXM MM's adjacency F1 advantage over FFCI fell from 22.99 to 18.98 points** when we used a separate cutoff for each test. The paired change was −4.01 points, with a 95% bootstrap interval of [−7.82, −0.45]. The advantage persisted in this example. Its magnitude depended on the cutoff.

| Cutoff | FFCI F1 | MXM MM F1 | MXM MM minus FFCI, 95% interval |
| --- | ---: | ---: | ---: |
| Nominal 5% | 7.12 | 30.11 | +22.99 [17.49, 28.28] |
| Estimated from reference nulls | 7.12 | 26.10 | +18.98 [14.48, 23.82] |

Scores use the generating skeleton and a 0–100 scale. Against the depth-two oracle skeleton, the difference fell from 17.00 to 13.02 points. For MXM MM, mean precision rose from 57.17% to 61.32% and recall fell from 20.83% to 16.96%. [Search summaries](summary.csv) · [Paired differences](contrasts.csv) · [Edge counts by draw](paired.csv)

## What changed in the CI tests

We kept the choices from the [original comparison](../matched-bank/README.md) at n = 100. The fixed-query rule selected FFCI and the pilot selected MXM MM. We estimated each test's empirical fifth percentile from 288 fixed null queries on 24 even-numbered MEHRA draws. The table reports rates on the other 24 draws.

| Test | Reference cutoff | Native Type I error | Adjusted Type I error | Native power | Adjusted power |
| --- | ---: | ---: | ---: | ---: | ---: |
| FFCI | 0.049684 | 3.47% | 3.47% | 23.26% | 23.26% |
| MXM MM | 0.020754 | 11.81% | 4.51% | 28.57% | 24.39% |

The fixed-query power difference narrowed from 5.31 to 1.13 percentage points among valid answers. MXM MM returned 287 of 288 alternative answers. All other fixed-query answers were available. [Full-precision cutoffs, denominators, and bounds](boundaries.csv)

We reran PC-Stable on the same 24 evaluation datasets per test, allowing each cutoff to change later queries. The adjusted searches used `p < cutoff` at the 15th ordered reference value. This reproduces the original fixed-bank threshold with a deterministic tie rule. The [guide's inclusive rank rule](../rank-calibration/README.md) uses a different finite-sample threshold. No held-out fixed answer or recorded adaptive answer equaled its test's cutoff. All 48 new searches and 48 archived nominal searches completed. A separate implementation reproduced the new skeletons and request counts from 3,620 distinct within-search evaluations.

## What the comparison supports

We chose this example after seeing its large difference. The cutoffs require labeled target data. The observed rates describe fixed queries and cannot establish 5% Type I error control for adaptively selected queries. A residual difference in adjacency F1 does not identify its cause or establish an advantage for edge orientation.

We resampled the 24 evaluation draws as pairs across both tests and cutoffs 2,000 times. The intervals condition on the fitted network, selected methods and estimated cutoffs. A failed search would receive zero F1. Precision and recall use completed searches with defined values. In the summary CSV, `adaptive_searches_with_recorded_ties` counts searches with tie information, and `unique_adaptive_exact_ties` counts exact ties.

[Settings](../../../suites/mehra-cutoffs.json) · [Execution record](receipt.json) · [Independent calculation](../rank-calibration/independent-check.json) · [Reproduce from public tables](../../../docs/reproduction.md#replay-network-calibration-and-mehra-search-scores)
