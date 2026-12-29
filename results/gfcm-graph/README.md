# GFCM and KCI on the same nonlinear graphs

**Empirical KCI had higher adjacency F1 than GFCM on 47 of the 48 evaluation graphs.** The mean paired difference was +.179 [.159, .198]. This comparison used the curved structural equations, α = .10, PC-Stable through conditioning order three and 256 observations per graph. We added GFCM after examining the [original six tests](../nonlinear-graphs/README.md).

[Prior design](../../docs/gfcm-graph-plan.md) · [All trials](trials.csv) · [Costs and scores](scores.csv) · [Paired differences](contrasts.csv) · [Checks](summary.json) · [Replay](../../docs/graph-comparisons.md)

| Procedure | Mean adjacency F1 | True / false edges | Mean collider F1 | Correct / declared colliders | Median wall time | Median CPU time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GFCM | .728 | 820 / 56 | .330 | 314 / 958 | 17.17 s | 7.34 s |
| Empirical KCI | .906 | 1,224 / 70 | .377 | 637 / 2,456 | 35.83 s | 29.20 s |

Counts pool 1,418 true edges and 973 true unshielded colliders. F1 averages give each graph equal weight. KCI found more true edges and also made more false edge calls. KCI's higher end-to-end collider F1 came with lower pooled collider precision. See the [orientation analysis of the original six tests](../collider-baselines/README.md) for the role of the estimated skeleton.

Each procedure used its own marginal and conditional tests. GFCM used its published defaults. The six original methods all selected α = .10 on curved training graphs. We used this one threshold for GFCM without tuning. Both procedures completed all searches. KCI's timings come from the original batch. CPU and wall times can vary with software startup, hardware and node load.

The intervals use 4,000 paired bootstrap samples of DAGs within density. Both procedures saw exactly the same observations. The [summary code](../../extension/gfcm_graph_summary.py) checks graph and dataset identity and independently replays the recorded search decisions. No claims about other conditional mechanisms, larger sample sizes or other thresholds follow from this single comparison.
