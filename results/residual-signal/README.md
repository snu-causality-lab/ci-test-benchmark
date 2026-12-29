# What did kernel ridge GCM miss?

**Most stopping queries showed weak standardized residual covariance.** With HSIC at order zero and kernel ridge GCM at higher orders, PC-Stable removed 694 true adjacencies at order one on the 48 curved evaluation graphs (ω = 1.6, α = .10). On fresh draws, the estimated standardized signal was below 2 in absolute value for 547 of these stopping queries (78.8%). Among 714 first queries on true edges that survived order one, 100 (14.0%) met the same criterion.

The [standalone alternatives](../direction/README.md) put the nonlinearity in the conditional means and correlate the innovations. A residual covariance test directly targets that association. On the [curved graphs](../nonlinear-graphs/README.md) the effect of a parent itself involves sine and cosine. Dependence can remain strong even when positive and negative contributions to covariance nearly cancel.

**What the signal means.** Let U and V be the residuals after subtracting each endpoint's population conditional mean given a single observed Z. The signed signal is S = 16 E[UV] / sd(UV), where 16 is the square root of the original sample size of 256. We estimate E[UV] and E[(UV)²] in fresh samples from each weighted graph by grouping observations with similar Z. Each graph contributes 1,048,576 new observations. We keep the original queries fixed, including any conditioning on descendants.

The table uses blocks of eight observations sorted by Z. The median and all three counts refer to the **absolute value** of the estimated signal.

| Selected query | Count | Median absolute signal | Below 2 | 2 to below 3 | At least 3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stopping query on an edge lost at order one | 694 | 1.33 | 547 | 110 | 37 |
| First query at order one on an edge surviving it | 714 | 3.44 | 100 | 161 | 453 |

**Precision.** For removed edges, the median Monte Carlo standard error of the signed signal was .017. Eighteen absolute estimates were within two such standard errors of 2 and four were that close to 3. With blocks of 64, the number of absolute estimates below 2 stayed at 547 and the count at or above 3 rose to 38. In a linear Gaussian control with the same weights, the root mean square errors against the exact signed signal for those triples were .016 and .013 for blocks of 8 and 64, respectively. This check cannot rule out smoothing bias on nonlinear data.

**Selection matters.** The groups depend on the original search. For 457 of the 694 removals, the first order-one query was decisive. A further 237 pairs had earlier opportunities to fail. One true edge survived without an order-one query and nine were lost at order zero. These counts describe selected queries, with arbitrary signal cutoffs. They do not measure power or establish why a particular fitted test failed. [Changing the ridge penalty](../graph-penalty/README.md) barely changed mean adjacency F1.

Of the 694 stopping p-values at α = .10, 242 were at or below .20, 349 at or below .30 and 472 at or below .50. These cumulative counts describe decisions on the same individual queries. A new α changes the first HSIC decisions, the neighborhoods, the later queries and the number of opportunities to delete an edge. See the [full reruns](../frequency/README.md).

[Per-query estimates and original p-values](signals.csv) · [Block sizes and Gaussian checks](counts.csv) · [Run record](summary.json) · [Estimator and design](../../docs/residual-signal-plan.md)

## Reproduction

Follow the [graph comparison instructions](../../docs/graph-penalty-plan.md#reproduction) through extraction of the verified archive. Use indices 0 through 47 with one CPU per task, then summarize once.

```bash
python -m extension.residual_signal "$work/extracted/hsic" "$work/moments" "$index"
# After all tasks finish
python -m extension.residual_signal_summary "$work/extracted/hsic" "$work/moments" "$work/signal"
```

The [estimator](../../extension/residual_signal.py) regenerates each graph and checks the sample digest before selecting the queries. The [summary](../../extension/residual_signal_summary.py) checks all selected triples and links each graph's count to the published trials. Floating point estimates can vary slightly across platforms.
