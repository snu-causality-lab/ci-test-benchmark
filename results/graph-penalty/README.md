# Does the GCM ridge penalty explain the difference in graph recovery?

**Mean adjacency F1 ranged from .605 to .613 across four penalties.** The training graphs selected .01. On the 48 evaluation graphs the selected setting recovered 16 more true edges and added 25 false positives relative to .001. Empirical KCI recovered 548 more true edges than the selected GCM and added 84 fewer false positives.

| Method | Training F1 | Evaluation F1 | True positives | False positives |
| --- | ---: | ---: | ---: | ---: |
| Kernel ridge GCM .001 | .608 | .609 | 660 | 129 |
| Kernel ridge GCM .0001 | .602 | .608 | 654 | 124 |
| **Kernel ridge GCM .01** | **.611** | **.613** | **676** | **154** |
| Kernel ridge GCM .1 | .607 | .605 | 723 | 299 |
| Empirical causal-learn KCI | .893 | .906 | 1,224 | 70 |

We held the original [HSIC marginal tests](../common-hsic/README.md), sample size (256), maximum order (three) and α (.10) fixed. We reran all conditional steps for each GCM penalty and reused the original KCI results. F1 averages whole graphs. Counts pool all evaluation graphs.

The training choice repeated in 60.3% of 4,000 stratified bootstrap samples of 24 training graphs. With reselection, the 95% paired percentile interval for its difference from .001 was [−.010, +.010]. The corresponding difference from KCI was −.293 [−.320, −.272]. All 288 GCM searches completed and the original penalty reproduced all 72 ordered traces within the [specified tolerance](../../docs/graph-penalty-plan.md).

This retrospective analysis only varies the penalty. The earlier results on the evaluation graphs were known when we specified this comparison. Other widths, features, models and search rules could change the result. See [estimated residual covariance on the missed edges](../residual-signal/README.md).

[Per-graph scores](trials.csv) · [Selection frequencies and intervals](summary.json) · [Reproduction](../../docs/graph-penalty-plan.md#reproduction)
