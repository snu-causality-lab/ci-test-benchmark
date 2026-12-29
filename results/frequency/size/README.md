# Does the PC-Stable ordering persist at 1,024 observations?

[Compare two RCoT settings with empirical KCI, GCM and stopping after HSIC](../large-rcot/README.md) at ω = 1.6 on these same 1,024-row samples.

**At both tested thresholds, kernel ridge GCM led at sine frequency 0.4 and empirical KCI led at 1.6.** KCI's advantage at 1.6 shrank as the sample grew, but remained above .15 in mean adjacency F1. Across the four settings, median elapsed time per search ranged from about 33 to 40 minutes for KCI and 1 to 2 minutes for GCM.

The [balanced KCI follow-up](../balanced/README.md) shows that the low-frequency result depends on the configuration at n = 256. At n = 1,024 GCM retained fewer true edges and fewer false edges than both KCI configurations at ω = 0.4.

## Adjacency recovery

Each larger sample starts with the original 256 observations. We kept the same 48 evaluation DAGs, 20 nodes, weights and innovation streams. Each parent contributes through [a sine and a cosine](../README.md). Both searches use the same HSIC marginal decisions within each sample and threshold. They then use empirical causal-learn KCI or kernel ridge GCM with penalty .001 through conditioning order three. We fixed α for each comparison.

Differences are KCI minus GCM. The last column gives approximate simultaneous 95% intervals across the four adjacency comparisons at n = 1,024.

| ω | α | Difference at 256 | KCI at 1,024 | GCM at 1,024 | Difference at 1,024 [95% interval] |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.4 | .05 | −.0159 | .9754 | .9851 | −.0097 [−.0171, −.0022] |
| 0.4 | .10 | −.0291 | .9549 | .9730 | −.0181 [−.0275, −.0086] |
| 1.6 | .05 | +.3359 | .9794 | .7671 | +.2124 [+.1920, +.2328] |
| 1.6 | .10 | +.2969 | .9679 | .7782 | +.1897 [+.1700, +.2095] |

At ω = 0.4 and α = .05, KCI retained 1,407 true edges and GCM retained 1,393 out of 1,418. GCM had fewer false positives, 19 versus 55. GCM led on 18 graphs, KCI on 15, with 15 ties. At ω = 1.6 KCI led on all 48 graphs at each α. Its lead exceeded half the corresponding earlier lead by .044 [95% interval .028, .061] at .05 and .041 [.026, .057] at .10.

We resampled whole graphs within density 4,000 times, preserving the pairing across both sample sizes, methods, thresholds and frequencies. The simultaneous intervals use the [maximum absolute standardized deviation](../shared-alpha/README.md). The [other intervals](contrasts.csv) are pointwise percentile intervals. We chose the [follow-up design](../../../docs/size-graph-plan.md) after seeing the earlier results. The intervals do not account for that selection. At n = 256 and ω = 0.4, KCI led by .018 at α = .01, with a simultaneous interval spanning zero. We did not test .01 at n = 1,024.

## What happened to the 694 lost edges?

At ω = 1.6 and α = .10, GCM originally removed 694 true edges while conditioning on one variable. Retesting the same queries at n = 1,024 rejected independence in **485** cases. The new search actually reached **585** of the original queries and rejected independence on **441** of them. Other conditioning sets could still remove an edge. Only **284** of the 694 appeared in the final skeleton.

For a fixed query, the [standardized population signal](../../residual-signal/README.md) scales with √n. Quadrupling n doubles the signal, so an original magnitude of 1 corresponds to 2 in the larger sample. The groups below use the earlier estimates and condition on the original deletion. These are descriptive counts.

| Original absolute signal | Edges | Fixed query rejected CI | Same query reached | Reached and rejected CI | Survived order one | In final skeleton |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Below 1 | 236 | 71 | 177 | 64 | 40 | 19 |
| At least 1 | 458 | 414 | 408 | 377 | 332 | 265 |

[Counts](transitions.csv) · [Individual queries and edge outcomes](stopping.csv). The recalculated p-values at n = 1,024 are rounded to six decimal places after the decisions.

## Costs and collider recovery

Each pair lists KCI first and GCM second at n = 1,024. Collider F1 averages graphs. Times are medians per single-CPU search, including the marginal tests. Memory is the maximum peak worker RSS. The methods ran in separate processes at different times, so node load can affect elapsed time.

| ω | α | Unshielded collider F1 | Wall seconds | CPU seconds | Peak MiB |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.4 | .05 | .458 / .459 | 2,042.58 / 81.29 | 2,017.33 / 80.62 | 215 / 166 |
| 0.4 | .10 | .448 / .467 | 2,377.61 / 113.17 | 2,330.29 / 109.01 | 215 / 165 |
| 1.6 | .05 | .497 / .398 | 1,969.24 / 56.64 | 1,942.86 / 53.99 | 215 / 165 |
| 1.6 | .10 | .490 / .394 | 2,152.07 / 71.64 | 2,110.41 / 66.38 | 215 / 166 |

## Reproduction

All [384 new searches](trials.csv) completed with 465,158 CI calls. The [replay](../../../extension/size_graph_summary.py) regenerates the 96 datasets, checks both sample hashes, reconstructs PC-Stable from ordered answers and checks the 72,960 marginal answers for consistency. It reproduces the eight original paired estimates and intervals. The [separate GCM check](../../../extension/size_graph_diagnostic.py) recomputes all 694 original queries at both sample sizes and checks every available recorded answer. These checks are outside the search timers. [Scores and costs](fixed.csv) · [Run record](summary.json)

[Replay the archives](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) using [size-graph-v2.11.0.tar.gz](../../paired-grid/cv/SHA256SUMS) and [frequency-v2.9.0.tar.gz](../SHA256SUMS). For fresh measurements use the [trial setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies). Run the first command once per index from 0 through 383 and the second after all tasks finish.

```bash
ci_trial extension.size_graph "$work/size-raw" "$index"
ci_trial extension.size_graph_summary "$work/size-raw" "$work/size" \
  --reference "$PWD/.runs/paired-replay/archives/frequency-v2.9.0.tar.gz" --pack "$work/size-graph.tar.gz"
```
