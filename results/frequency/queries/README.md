# Can fixed CI queries predict which test will give higher adjacency F1?

**The choice fell within .01 of the highest observed adjacency F1 at two of three frequencies.** At ω = 0.4, fixed queries favored kernel ridge GCM. Fisher Z recovered the skeleton better on average. At ω = 0.8, the choice between empirical KCI and GCM was sensitive to which graphs were used for training.

The [ten-setting extension](../selector/README.md) compares all ten settings shared by the endpoint frequencies, including median and balanced KCI. The original comparison below includes empirical KCI, kernel ridge GCM and Fisher Z. Each has matching searches at all three frequencies. The [balanced KCI study](../balanced/README.md) covers only two frequencies and has no fixed-query training score here. At ω = 0.4 its mean adjacency F1 was .8715. The [fixed-null follow-up](../nulls/README.md) tested balanced KCI and cross-validated GCM on the evaluation nulls alone. The best observed score in the table below is specific to the three candidates.

We chose the test with the highest mean balanced accuracy on fixed queries from 24 training DAGs at each frequency. We evaluated PC-Stable on 48 different DAGs. Each search used HSIC for marginal tests and the selected CI test at orders one through three. We fixed α at .05 throughout. Each graph had 20 nodes and 256 observations.

| ω | Choice | Chosen again in resamples | Mean adjacency F1 | Highest observed mean | Shortfall [95% interval] |
| ---: | --- | ---: | ---: | --- | ---: |
| 0.4 | GCM | 92.25% | .8244 | Fisher Z .8425 | .0182 [0, .0294] |
| 0.8 | KCI | 55.70% | .9114 | KCI .9114 | 0 [0, .0293] |
| 1.6 | KCI | 100% | .8967 | KCI .8967 | 0 [0, 0] |

The [planned .01 check](../../../docs/graph-queries-plan.md) is descriptive. It failed at ω = 0.4. At ω = 0.8 the interval extends above .01. We calculated each shortfall before rounding. We designed this comparison after seeing the graph results. The choices require labeled simulations from the same mechanism, and the highest of three evaluation means is an optimistic reference.

**Why [0, 0]?** In each of 4,000 paired bootstrap samples we resampled whole graphs within density and split, then repeated both the selection and the evaluation maximum. Whenever the selected test also scores highest, the shortfall is exactly zero. At ω = 1.6, both percentiles fell at this point mass. The interval cannot establish zero loss on new graphs. The paired F1 difference against fixed GCM was +.336 [.310, .363]. Intervals are pointwise.

## How much did null rejection matter?

The training score gives equal weight to correct nonrejection on the null questions and rejection on questions about direct edges. Each graph carries equal weight in the table. At ω = 0.4, GCM's lower training null rejection than Fisher Z (6.06% versus 8.20%) offset its lower edge recall (93.27% versus 93.93%). Under this scoring rule a test can still win with excess rejection. At ω = 1.6, KCI's evaluation null rejection was 7.30% [6.63%, 8.06%] at nominal 5%.

| ω | Method | Training balanced accuracy | Evaluation null rejection | Evaluation edge recall | PC-Stable adjacency F1 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 0.4 | KCI | 92.19% | 7.25% | 92.90% | .808 |
| 0.4 | GCM | 93.61% | 4.88% | 93.21% | .824 |
| 0.4 | Fisher Z | 92.87% | 6.85% | 94.77% | .843 |
| 0.8 | KCI | 95.49% | 7.74% | 98.78% | .911 |
| 0.8 | GCM | 95.41% | 4.67% | 97.86% | .893 |
| 0.8 | Fisher Z | 93.39% | 8.68% | 98.46% | .887 |
| 1.6 | KCI | 95.17% | 7.30% | 97.73% | .897 |
| 1.6 | GCM | 77.92% | 5.63% | 63.47% | .561 |
| 1.6 | Fisher Z | 74.86% | 13.96% | 64.13% | .549 |

## Which questions did we ask?

Each DAG defined one fixed list shared by all methods and all three frequencies. PC-Stable with exact d-separation supplied the first valid separator for each pair removed at orders one through three. We left out marginal queries. For each true edge we sampled a conditioning order from the same graph's separator sizes and drew a uniform set of that many other nodes. Such a pair is d-connected. Rejection on these pairs measures edge recall in the fixed list. It does not establish sensitivity to every form of conditional dependence.

**The questions a search reaches are highly selected.** Pooling across the 48 evaluation graphs at ω = 0.4, KCI rejected 381 of 5,141 fixed nulls (7.41%). PC-Stable reached only 150 of those queries and KCI rejected 68 of them (45.33%). Among the other 4,991 it rejected 313 (6.27%). GCM reached 119 of the 5,141 and rejected 18 (15.13%). The searches can reach different subsets of the fixed list and ask additional questions. These conditional rates depend on earlier decisions on the same data, so they cannot estimate ordinary fixed-query Type I error or explain the difference in graph recovery by themselves.

All 88,785 fixed calls completed. The 6,646 p-values shared with the archived searches matched exactly. One of 648 batches reached a ten-minute Slurm wall limit. We repeated only that batch with the same code and seed and a longer allocation. Reported costs cover the completed batches and exclude the interrupted attempt.

[Selection](selection.csv) · [Method scores and paired intervals](candidates.csv) · [Graph-level counts and costs](graphs.csv) · [Pooled counts by order and reach](rates.csv) · [Verification](summary.json) · [Release checksums](../balanced/SHA256SUMS)

## Reproduction

Use the [paired replay](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches). The [summary](../../../extension/graph_queries_summary.py) matches the new archive `graph-queries-v2.12.0.tar.gz` to the [frequency](../README.md) and [Fisher Z](../fisher/README.md) archives, verifies the overlapping answers and reconstructs the four CSV files and JSON record.

For new measurements, use the [single-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and run the first command once per index from 0 through 647. The summary takes the two earlier archives from the replay directory.

```bash
ci_trial extension.graph_queries "$work/queries-raw" "$index"
# After all 648 tasks finish
archives="$PWD/.runs/paired-replay/archives"
ci_trial extension.graph_queries_summary "$work/queries-raw" "$work/queries" \
    --frequency "$archives/frequency-v2.9.0.tar.gz" \
    --fisher "$archives/fisher-v2.10.0.tar.gz" --pack "$work/queries.tar.gz"
```
