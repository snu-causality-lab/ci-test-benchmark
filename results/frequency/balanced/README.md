# Does changing the KCI configuration reverse the comparison with GCM?

**At the lower sine frequency and n = 256, balanced KCI led kernel ridge GCM in PC-Stable adjacency F1 at both thresholds. Empirical KCI trailed GCM at both.** At n = 1,024, GCM led both KCI configurations. At the higher frequency, both KCI configurations led GCM in F1. Yet balanced KCI rejected 52 of the 55 true nulls that all three searches reached at order two with n = 1,024 and α = .05. [Why F1 alone can mislead](#high-frequency-null-rejections-and-precision)

## Adjacency recovery

We kept the [same 48 evaluation DAGs](../size/README.md), 20 nodes, weights and innovations. Each larger sample includes the first 256 observations. At a given threshold the three searches made the same HSIC marginal decisions. Only the conditional test varied at orders one through three.

**Balanced KCI** is the benchmark's dense implementation, `balanced_wide_1_gamma`. It scales standardized Z by 1/√d in the joint kernel for d conditioning variables, doubles the median bandwidth in the conditioning kernel, adds ridge 1 to the Gram diagonal and uses a Gamma reference. **Empirical KCI** uses causal-learn 0.1.4.8 with its empirical width rule. Several implementation choices change together. We make no claim that either configuration matches the KCI authors' preferred settings. GCM uses kernel ridge regression with penalty .001.

Each F1 is the mean over graphs. The last column uses simultaneous 95% intervals across the eight balanced KCI minus GCM differences.

| n | ω | α | Balanced KCI | Empirical KCI | GCM | Balanced KCI minus GCM [95% interval] |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 256 | 0.4 | .05 | .872 | .808 | .824 | +.047 [+.031, +.064] |
| 256 | 0.4 | .10 | .888 | .832 | .861 | +.027 [+.010, +.044] |
| 256 | 1.6 | .05 | .854 | .897 | .561 | +.293 [+.259, +.328] |
| 256 | 1.6 | .10 | .849 | .906 | .609 | +.239 [+.210, +.269] |
| 1,024 | 0.4 | .05 | .975 | .975 | .985 | −.010 [−.017, −.003] |
| 1,024 | 0.4 | .10 | .952 | .955 | .973 | −.021 [−.033, −.009] |
| 1,024 | 1.6 | .05 | .909 | .979 | .767 | +.142 [+.121, +.162] |
| 1,024 | 1.6 | .10 | .889 | .968 | .778 | +.111 [+.092, +.130] |

The [planned comparison](../../../docs/balanced-graph-plan.md) therefore rules out a consistent GCM lead at ω = 0.4 on this grid. At n = 256 and α = .10, empirical KCI trailed GCM by .029 while balanced KCI led by .027. This comparison varies KCI while holding the regression penalty fixed. See the [matched comparison with cross-validated GCM](../cv/README.md) for the effect of varying the regression fit. At n = 1,024, ω = 1.6 and α = .10, balanced KCI led GCM in adjacency F1 but trailed by .049 in unshielded collider F1 [pointwise 95% interval −.070, −.027].

The [paired intervals](contrasts.csv) use 4,000 resamples of whole graphs within density, with common draws across all cells. We used the [maximum absolute standardized deviation](../shared-alpha/README.md) over the eight comparisons and separately over all 24 pairwise adjacency comparisons. All eight signs persisted with the wider adjustment. The intervals condition on the retrospective choice of configurations, frequencies and thresholds.

## High-frequency null rejections and precision

At ω = 1.6 and α = .05, balanced KCI's mean adjacency F1 rose from .854 to .909 as n increased. Its pooled recall rose from 1,172/1,418 to 1,382/1,418 while precision fell from .866 to .840. At n = 1,024 it retained 464 more true edges than GCM and 162 more false edges. **Higher graph F1 cannot establish that a CI test controls Type I error.**

Each fraction gives [rejections divided by queries tested](nulls.csv) where the conditioning set d-separates the endpoints in the generating DAG. Order is the number of conditioning variables. **Own** counts every such query reached by that search. **Common** counts only those reached by all three searches on the same graph, observations, endpoints and conditioning set. [Precision](fixed.csv) pools TP / (TP + FP) over 48 graphs.

| n | Conditional test | Own order 2 | Common order 2 | Own order 3 | Common order 3 | Precision |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 256 | Balanced KCI | 239/245 | 16/16 | 156/157 | — | .866 |
| 256 | Empirical KCI | 64/111 | 2/16 | 10/13 | — | .969 |
| 256 | GCM | 14/38 | 3/16 | 2/2 | — | .866 |
| 1,024 | Balanced KCI | 468/484 | 52/55 | 574/576 | 5/5 | .840 |
| 1,024 | Empirical KCI | 104/203 | 9/55 | 19/36 | 1/5 | .977 |
| 1,024 | GCM | 68/108 | 19/55 | 20/22 | 4/5 | .901 |

At n = 256 there were no common order-three nulls. At n = 1,024, the [55 common order-two nulls came from 34 graphs](paths.csv) and the five common order-three nulls came from five graphs. The methods disagreed even on identical queries. Earlier decisions on the same data selected that intersection, and queries within a graph can be dependent. These counts raise a concern about adjustment for Z. They cannot estimate unconditional Type I error or establish how much of the F1 difference arose from rejecting true nulls. The [matched fixed queries](../nulls/README.md) remove selection by the search path.

## Which false edges survived?

At ω = 0.4 and α = .05, balanced KCI retained 125 more true edges than GCM at n = 256 while adding 23 more false edges. At n = 1,024 its advantage in true edges fell to 17 and its excess false edges rose to 43. The table pools the [edge counts](fixed.csv) across 48 graphs. Each setting has 1,418 true adjacencies.

| n | Conditional test | True edges retained | False edges | False edges with a valid separator tested | No valid separator tested |
| ---: | --- | ---: | ---: | ---: | ---: |
| 256 | Balanced KCI | 1,131 | 49 | 42 | 7 |
| 256 | Empirical KCI | 998 | 55 | 46 | 9 |
| 256 | GCM | 1,006 | 26 | 19 | 7 |
| 1,024 | Balanced KCI | 1,410 | 62 | 61 | 1 |
| 1,024 | Empirical KCI | 1,407 | 55 | 54 | 1 |
| 1,024 | GCM | 1,393 | 19 | 19 | 0 |

For each false edge we checked whether PC-Stable ever tested a set that d-separated its endpoints in the generating DAG, including the empty set. If so, the search rejected independence for every such query. Other false edges survived without a valid separator being tested. At ω = 1.6, n = 1,024 and α = .05, the latter group accounted for 60 of GCM's 101 false edges and only 4 of balanced KCI's 263. [False edges by separator type](false.csv)

At ω = 0.4, n = 1,024 and α = .05, all three searches reached 504 identical d-separated queries with nonempty conditioning sets. Balanced KCI rejected 130 of them, empirical KCI 167 and GCM 75. Across each method's own path the counts were 460/974, 670/1,149 and 134/648, respectively. [Counts by order](nulls.csv) · [Per-graph counts](paths.csv) · [Separate fixed queries](../queries/README.md)

## Cost and verification

At ω = 0.4 and α = .05, balanced KCI used a median 7.04 CPU seconds and 81.26 elapsed seconds per search at n = 256. Empirical KCI used 17.61 and 21.98 seconds, respectively. The procedures ran in separate batches under varying load. The ordering by elapsed time differed from that by process CPU time. At n = 1,024 the corresponding CPU and elapsed times were 497 and 576 seconds for balanced KCI, 2,017 and 2,043 for empirical KCI and 81 and 81 for GCM. [All times, query counts and peak memory](fixed.csv)

All [384 new searches](trials.csv) completed with 470,018 calls. Two n = 256 jobs reached the initial 10-minute scheduler limit. We reran those two unchanged with longer limits. Timings cover completed attempts. The [replay](../../../extension/balanced_graph_summary.py) checked 768 earlier searches, 72,960 marginal answers per procedure and 48 balanced KCI answers using a separate eigendecomposition. Bayes-ball and ancestral moralization agreed on 149,838 distinct graph queries. [Run record](summary.json)

## Reproduction

[Replay the archives](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) using [balanced-graph-v2.12.0.tar.gz](SHA256SUMS), [frequency-v2.9.0.tar.gz](../SHA256SUMS) and [size-graph-v2.11.0.tar.gz](../../paired-grid/cv/SHA256SUMS). For fresh measurements follow the [trial setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies). Run the first command once per index from 0 through 383 and the summary once after all tasks finish.

```bash
ci_trial extension.balanced_graph "$work/balanced-raw" "$index"
archives="$PWD/.runs/paired-replay/archives"
ci_trial extension.balanced_graph_summary "$work/balanced-raw" "$work/balanced" \
  --reference "$archives/frequency-v2.9.0.tar.gz" \
  --size-archive "$archives/size-graph-v2.11.0.tar.gz" --pack "$work/balanced-graph.tar.gz"
```
