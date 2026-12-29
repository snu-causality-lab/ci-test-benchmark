# What did kernel ridge GCM miss?

**Most lost edges carried little residual covariance at the stopping query.** With a common HSIC first step, PC-Stable removed 694 true adjacencies at order one on the 48 curved evaluation graphs. In fresh samples, 547 of those queries (78.8%) had estimated standardized signal below 2. Among 714 first queries on true edges that survived order one, 100 (14.0%) did.

The [standalone alternatives](../direction/README.md) put the nonlinearity in the conditional means and correlate the innovations. A residual covariance test directly targets that association. On the [curved graphs](../nonlinear-graphs/README.md) the effect of a parent itself involves sine and cosine. Dependence can remain strong even when positive and negative contributions to covariance nearly cancel.

| Selected query | Count | Median absolute signal | Below 2 | 2 to below 3 | At least 3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stopping query on an edge lost at order one | 694 | 1.33 | 547 | 110 | 37 |
| First query at order one on an edge surviving it | 714 | 3.44 | 100 | 161 | 453 |

**What the signal means.** For residuals U and V after removing the population conditional means given a single observed Z, the quantity is 16 E[UV] / sd(UV). The factor 16 corresponds to n = 256. We approximate both moments by matching observations with nearby Z in independent draws from the same weighted graphs. Each graph contributes 1,048,576 fresh observations. We keep the original queries fixed, including any conditioning on descendants.

**Precision.** With blocks of eight adjacent observations, the median Monte Carlo standard error of the signed signal for removed edges was .017. Eighteen estimates were within two standard errors of 2 in absolute value and four were that close to 3. With blocks of 64 the count below 2 stayed at 547 and the count at least 3 rose to 38. In a linear Gaussian control with the same weights, the root mean square error against the exact signal for those triples was .016 and .013 respectively. This check cannot rule out smoothing bias on nonlinear data.

**Selection matters.** The groups depend on the original search. For 457 of the 694 removals, the first order-one query was decisive. A further 237 pairs had earlier opportunities to fail. One true edge survived without an order-one query and nine were lost at order zero. These counts describe selected queries, with arbitrary signal cutoffs. They do not measure power or establish why a particular fitted test failed. [Changing the ridge penalty](../graph-penalty/README.md) barely changed mean adjacency F1.

Of the 694 stopping p-values at α = .10, 242 were below .20, 349 below .30 and 472 below .50. These cumulative counts tell us which individual decisions would change if that very query arose again. A new α changes the first HSIC decisions, the neighborhoods, the later queries and the number of opportunities to delete an edge. See the [full reruns](../frequency/README.md).

[Per-query estimates and original p-values](signals.csv) · [Block sizes and Gaussian checks](counts.csv) · [Run record](summary.json) · [Estimator and design](../../docs/residual-signal-plan.md)

## Reproduction

Follow the [graph comparison instructions](../../docs/graph-penalty-plan.md#reproduction) through extraction of the verified archive. Use indices 0 through 47 with one CPU per task, then summarize once.

```bash
python -m extension.residual_signal "$work/extracted/hsic" "$work/moments" "$index"
# After all tasks finish
python -m extension.residual_signal_summary "$work/extracted/hsic" "$work/moments" "$work/signal"
```

The [estimator](../../extension/residual_signal.py) regenerates each graph and checks the sample digest before selecting the queries. The [summary](../../extension/residual_signal_summary.py) checks all selected triples and links each graph's count to the published trials. Floating point estimates can vary slightly across platforms.
