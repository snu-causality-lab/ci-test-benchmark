# How much does the collider rule matter in PC-Stable?

[Collider decisions on common triples](../collider-baselines/README.md) · [Additional GFCM comparison](../gfcm-graph/README.md)

**On the curved graphs, empirical KCI achieved mean adjacency F1 of 0.906, yet only 637 of 2,456 declared colliders were correct.** Majority voting raised pooled precision from **25.9% to 33.6%** and lowered recall from **65.5% to 49.7%**. It improved mean collider F1 for KCI on these graphs. The other five tests had lower mean collider F1 under majority voting.

[Original graph study](../nonlinear-graphs/README.md) · [Scores and intervals](scores.csv) · [Per-graph results](trials.csv) · [Reproduce](../../docs/robustness-replay.md)

## Where did KCI make errors?

For an unshielded triple A–B–C, a collider has both arrows pointing into B. We count a local skeleton error if the fitted and true graphs disagree on any of the three adjacencies. Otherwise, a wrong collider call reflects the orientation decision on that triple.

| Curved graphs, KCI at α = 0.10 | Original first separator | Majority |
| --- | ---: | ---: |
| Correct collider calls | 637 | 484 |
| False calls with a local skeleton error | 184 | 92 |
| False calls with all three adjacencies correct | 1,635 | 863 |
| Missed because the triple was no longer unshielded | 325 | 325 |
| Missed by a noncollider decision | 11 | 59 |
| Missed by abstention | 0 | 105 |

Most original false calls occurred on correctly recovered triples. The fitted skeleton already ruled out 325 of the 973 true colliders. Changing the orientation rule alone cannot recover those 325. [Error counts by test and threshold](checks/decomposition.csv) · [Counts by graph](checks/by-graph.csv)

## Mean collider F1 across 48 held-out graphs

This retrospective comparison keeps each fitted skeleton and its training-selected threshold fixed. The original search used the first separating set it found. We then considered all distinct subsets of up to three final neighbors of either endpoint, including the empty set. A separating set has p > α. Majority voting declares a collider if fewer than half the separating sets contain the middle vertex. It abstains on ties or when no set separates the endpoints.

| CI test | Linear original | Linear majority | Curved original | Curved majority | Extra seconds, curved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal-score Fisher Z | .388 | .422 | .133 | .079 | 0.29 |
| Fisher Z | .396 | .434 | .134 | .073 | 0.29 |
| OLS GCM | .400 | .431 | .128 | .082 | 0.34 |
| Kernel ridge GCM | .394 | .432 | .202 | .116 | 0.48 |
| RCoT | .332 | .361 | .296 | .273 | 3.75 |
| Empirical causal-learn KCI | .301 | .325 | .377 | .423 | 36.91 |

On curved graphs, KCI gained **0.047** mean F1 [0.027, 0.066] over the original rule. To isolate voting from the change in candidate sets, we also used the first separator from the same final neighborhoods. Its mean F1 was 0.372, giving majority voting a gain of **0.051** [0.033, 0.069]. These pointwise 95% intervals use 4,000 paired bootstrap resamples of graphs within density, conditional on the selected thresholds. Precision and recall pool counts across graphs.

Extra seconds are median wall time per graph after reusing cached CI answers. All 576 orientations completed with 281,063 additional CI calls. [Design](../../suites/collider-rules.json) · [Run summary](summary.json) · [Independent checks](checks/summary.json)
