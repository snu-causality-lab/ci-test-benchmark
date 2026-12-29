# How much did the marginal test matter in PC-Stable?

[Collider decisions on common triples](../collider-baselines/README.md) · [Additional GFCM comparison](../gfcm-graph/README.md)

**Using the same marginal test removed about 14% of KCI's adjacency F1 advantage over kernel ridge GCM in the curved model.** Most of the difference remained when the two searches started from exactly the same edges. The [earlier comparison](../nonlinear-graphs/README.md) used each implementation's own marginal test.

[Plan](../../docs/common-hsic-plan.md) · [Paired comparisons](contrasts.csv) · [Edge removal by order](edge-losses.csv) · [Threshold selection](selection.csv) · [Fixed thresholds](fixed.csv) · [Individual searches](trials.csv) · [Reproduction](../../docs/comparison-replay.md)

## Same first step, different subsequent tests

We used causal-learn's HSIC test on each pair of raw variables when the conditioning set was empty. For nonempty sets we kept the original test and seeds. The table gives mean adjacency F1 over the same 48 evaluation DAGs at α = 0.10. All six methods selected that threshold on the 24 training DAGs under both rules in the curved model. Brackets show paired 95% bootstrap intervals over DAGs, stratified by density.

| Conditional test | Original first step | With HSIC | Change |
| --- | ---: | ---: | ---: |
| Normal-score Fisher Z | .504 | .566 | +.063 [.053, .072] |
| Fisher Z | .514 | .574 | +.060 [.051, .068] |
| OLS GCM | .509 | .569 | +.060 [.052, .068] |
| Kernel ridge GCM | .563 | .609 | +.047 [.038, .056] |
| RCoT | .725 | .731 | +.006 [.001, .011] |
| Empirical KCI | .906 | .906 | Already used HSIC |

The difference between KCI and kernel ridge GCM narrowed from .343 to **.297 [.275, .320]**. The improvement for GCM fell .125 [.112, .139] short of half the original difference. At α = .01 and .05 the remaining differences were .400 and .336, respectively. Under **linear** equations and separately selected thresholds, kernel ridge GCM with HSIC led KCI by .052 [.040, .069]. The ordering depends on the structural equations.

The difference fell as α increased. Between .05 and .10 GCM gained .048 in adjacency F1 and KCI gained .009. Both selected the upper boundary. [Extending the grid through .50](../frequency/README.md) reduced the difference to .277 with training selection. Reducing the frequency of the sine term to .4 reversed the ordering.

## When did the searches lose true edges?

Of the 1,418 true edges across the curved evaluation graphs, kernel ridge GCM lost 417 fewer at order zero with HSIC but finished with only three more true edges. An order is the number of variables in the conditioning set. Each edge contributes once. The table pools counts across graphs, whereas the F1 table weights each graph equally and also reflects false positives.

| Procedure | Lost at 0 | Lost at 1 | Lost at 2 | Lost at 3 | Retained |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kernel ridge GCM | 426 | 264 | 62 | 9 | 657 |
| HSIC then kernel ridge GCM | 9 | 694 | 51 | 4 | 660 |
| HSIC then RCoT | 9 | 431 | 135 | 9 | 834 |
| HSIC then empirical KCI | 9 | 59 | 72 | 54 | 1,224 |

## Which edges changed?

**None of the 426 true edges originally lost at order zero survived to the end after the switch.** Six still failed the marginal test and the other 420 disappeared at order one. All 13 true edges that the modified search recovered came from later original removal stages. It also lost ten edges that the original search had kept.

The larger change was in false positives. Of 300 false edges in the original output, HSIC removed 124 immediately. The modified search removed another 54 at order one and added seven new false edges. The final count fell to 129.

| Conditional test | True edges before → after | False edges before → after |
| --- | ---: | ---: |
| Normal-score Fisher Z | 684 → 704 | 660 → 417 |
| Fisher Z | 699 → 719 | 654 → 424 |
| OLS GCM | 697 → 712 | 672 → 425 |
| Kernel ridge GCM | 657 → 660 | 300 → 129 |
| RCoT | 827 → 834 | 75 → 67 |
| Empirical KCI | 1,224 → 1,224 | 70 → 70 |

To see how the counts enter F1, substitute the new true-positive count in each graph while retaining its original false-positive count. For kernel ridge GCM this added .0012 [−.0044, .0064] to mean F1. Substituting the new false-positive count next added .0453 [.0387, .0526]. Reversing the order gave .0453 for false positives and .0013 for true positives. This is arithmetic on the observed counts. The intermediate counts need not describe an attainable search.

[Individual edge transitions pooled by stage](transitions.csv) · [Both substitution orders and paired intervals](changes.csv) · [Rebuild the tables](../../docs/comparison-replay.md#follow-individual-edges)

Changing the first step changes the candidate conditioning sets, the number of opportunities to remove an edge and the separating sets used to orient colliders. The comparison evaluates whole searches. It does not isolate a per-query power difference.

[Residual covariance at the stopping queries](../residual-signal/README.md) · [Selection among four ridge penalties](../graph-penalty/README.md)

## Cost and scope

For kernel ridge GCM, median elapsed time per curved search rose from 0.77 to 5.17 seconds and mean unshielded collider F1 rose from .202 to .251. KCI used 35.83 seconds with collider F1 .377. These times come from separate batches. Node load and import costs can vary. The normal-score lookup for the marginal substitution is built outside the search timer. [CPU, wall time, memory and counts](selection.csv)

All 2,160 new searches completed. We replayed the 2,592 original traces, reused KCI and checked all 410,400 marginal answers against KCI. We also compared 1,324,685 nonempty queries shared between original and modified searches at the same threshold. All checked p-values agreed within 10⁻¹² and all decisions agreed. [Run record](summary.json)

This is a retrospective comparison on one paired simulation design. The high-dimensional linear null result addresses a different question. For these searches the maximum conditioning order was three.
