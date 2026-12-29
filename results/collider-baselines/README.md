# Does a good skeleton imply accurate collider decisions?

**No.** On the curved graphs, empirical KCI recovered enough of the skeleton to make 648 of the 973 true colliders available for orientation. Calling every unshielded triple in that fitted skeleton a collider would already give mean F1 of .337. The first separating set raised it to .377. On the much smaller set of triples available to all six methods, KCI had high recall but low specificity.

[All thresholds and both models](baselines.csv) · [Common triples](common.csv) · [Stop after the marginal step](hsic.csv) · [Checks](summary.json) · [Code](../../extension/collider_baselines.py) · [Replay](../../docs/graph-comparisons.md)

## First separating set versus calling every candidate a collider

For an estimated unshielded triple A–B–C, the first rule declares a collider when B is absent from the first separating set for A and C. The baseline declares every estimated unshielded triple a collider. This diagnostic need not correspond to an orientable DAG. Scores include errors in the skeleton. We average F1 over the 48 curved evaluation graphs at α = .10, which all six original tests chose on their training graphs.

| Test | Candidates | True colliders among candidates | F1 declaring all | First-rule F1 | Paired increase [95% interval] |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal-score Fisher Z | 2,648 | 231 | .129 | .133 | .004 [−.0003, .009] |
| Fisher Z | 2,646 | 231 | .129 | .134 | .005 [.001, .010] |
| OLS GCM | 2,744 | 230 | .124 | .128 | .004 [−.0001, .008] |
| Kernel ridge GCM | 1,380 | 220 | .185 | .202 | .018 [.011, .025] |
| RCoT | 1,239 | 283 | .263 | .296 | .033 [.027, .040] |
| Empirical KCI | 2,898 | 648 | .337 | .377 | .040 [.035, .045] |

For KCI, the first rule correctly identified 637 of the 648 available true colliders. Of its 1,819 false calls, [1,635 were on triples with all three adjacencies correct](../collider-rules/README.md). Its improvement over declaring all is compatible with poor discrimination among true unshielded triples.

## Decisions on the same triples

We kept true unshielded triples that were also unshielded in **every** estimated skeleton. This retained 369 of 4,019 triples (9.2%), including 138 of 973 true colliders. All 48 graphs contributed. The following counts pool triples.

| Test or rule | True colliders identified out of 138 | Noncolliders correctly excluded out of 231 | Accuracy | Balanced accuracy |
| --- | ---: | ---: | ---: | ---: |
| Normal-score Fisher Z | 127 | 70 | 53.4% | 61.2% |
| Fisher Z | 128 | 71 | 53.9% | 61.7% |
| OLS GCM | 128 | 72 | 54.2% | 62.0% |
| Kernel ridge GCM | 132 | 70 | 54.7% | 63.0% |
| RCoT | 136 | 46 | 49.3% | 59.2% |
| Empirical KCI | 136 | 42 | 48.2% | 58.4% |
| Declare all | 138 | 0 | 37.4% | 50.0% |
| Declare none | 0 | 231 | 62.6% | 50.0% |

KCI minus kernel ridge GCM was −6.50 percentage points [−10.93, −2.31] in accuracy and −4.61 [−8.31, −1.10] in balanced accuracy. The latter gives equal weight to sensitivity and specificity. The common set depends on the six fitted skeletons. Its class distribution differs from the full set, and a seventh method could change it. This comparison gives no ranking for all triples.

## What if the search stops after HSIC?

Keeping every pair with HSIC p ≤ .10 in the curved model gave mean adjacency F1 of .677, with 1,409 true and 1,311 false edges. Continuing with KCI raised F1 by .230 [.217, .244] to .906. Continuing with kernel ridge GCM lowered F1 by .067 [.044, .091] to .609. The latter search [discarded 749 true and 1,182 false edges](../common-hsic/README.md). This marginal diagnostic does not seek a conditional independence graph.

## Scope and uncertainty

These retrospective analyses use the original recorded decisions. All intervals are pointwise and use 4,000 paired resamples of evaluation DAGs within density. We hold training choices fixed. For the curved model the selected and fixed .10 rows use identical searches. The additional [GFCM comparison](../gfcm-graph/README.md) stays separate from the original six-method intersection.
