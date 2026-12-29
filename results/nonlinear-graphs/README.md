# PC-Stable with nonlinear structural equations

[Collider decisions on common triples](../collider-baselines/README.md) · [Additional GFCM comparison](../gfcm-graph/README.md)

[Follow-up study · Same marginal test for all six configurations](../common-hsic/README.md)

**The relative performance of empirical KCI and normal-score Fisher Z reversed across two models.** With nonlinear parent functions, KCI recovered more adjacencies at each of the three tested thresholds. After choosing a threshold for each test on separate training graphs, KCI had mean adjacency F1 **0.906** versus **0.504** for normal-score Fisher Z. With linear equations the same selection rule gave **0.750** and **0.802**, respectively.

[Design fixed before generation](../../docs/nonlinear-graphs-plan.md) · [Threshold choices and costs](selection.csv) · [All thresholds](fixed.csv) · [Per-search results](trials.csv) · [Reproduce](../../docs/paired-replay.md)

## Six tests on the same graphs

We paired each linear model with a model that replaces every parent value x by sin(1.6x) + 0.7(cos(x) − exp(−0.5)) inside the structural equations. Graphs, coefficients and innovations stayed fixed within a pair. This changes the effective signal as well as the functional form. The earlier [monotone observation experiment](../large-graphs/README.md) instead transformed the measurements after sampling.

Each 20-variable DAG has 256 observations. Within each equation type, we chose α per method on 24 training graphs by mean adjacency F1. We evaluated those choices on 48 other graphs, equally split across two densities. Collider F1 uses unshielded triples and the same selected α. The entries below are means over held-out graphs. Times are median elapsed seconds per complete single-CPU search.

| CI test | Linear α | Adjacency F1 | Collider F1 | Seconds | Curved α | Adjacency F1 | Collider F1 | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal-score Fisher Z | .05 | .802 | .388 | 0.50 | .10 | .504 | .133 | 0.27 |
| [Fisher Z](../../docs/ci-tests/fisher-z.md) | .05 | .802 | .396 | 0.49 | .10 | .514 | .134 | 0.28 |
| [OLS GCM](../../docs/ci-tests/gcm.md#gcm-linear) | .05 | .803 | .400 | 0.51 | .10 | .509 | .128 | 0.28 |
| [Kernel ridge GCM](../../docs/ci-tests/gcm.md#gcm-krr) | .05 | .803 | .394 | 3.18 | .10 | .563 | .202 | 0.77 |
| [RCoT](../../docs/ci-tests/rcot.md) | .10 | .767 | .332 | 24.48 | .10 | .725 | .296 | 13.28 |
| [Empirical causal-learn KCI](../../docs/ci-tests/kci.md#kci-causal-learn) | .10 | .750 | .301 | 48.72 | .10 | .906 | .377 | 35.83 |

The primary comparison uses normal-score Fisher Z as the reference on the curved graphs. Its difference from raw Fisher Z was small. Moving to empirical KCI added **0.403** adjacency F1 [0.382, 0.423] compared with normal-score Fisher Z. RCoT added **0.221** [0.198, 0.243] and kernel ridge GCM added **0.059** [0.046, 0.073]. KCI took about 36 seconds per search. Even with high adjacency F1 its collider F1 was only 0.377.

For curved KCI the 48 evaluation graphs yielded 2,456 declared unshielded colliders. Only 637 were correct. This pooled precision of 25.9% and the mean per-graph collider F1 of 0.377 address different questions. [Error sources and a second separator rule](../collider-rules/README.md)

## Did threshold choice explain the difference?

A [separate comparison](../frequency/README.md) expands this grid through .50 for empirical KCI and kernel ridge GCM with a common marginal test. It uses the same graphs and changes only the sine frequency in the structural equation.

| Fixed α on curved graphs | Normal-score Fisher Z | Empirical KCI |
| --- | ---: | ---: |
| .01 | .431 | .855 |
| .05 | .495 | .897 |
| .10 | .504 | .906 |

Every method selected .10 on the curved training graphs. This is the top of the tested grid. The experiment does not identify the optimal threshold outside the grid. Comparing equal nominal thresholds still allows differences in achieved Type I error. Selection requires labeled training DAGs from the same class. With no such graphs, the fixed-threshold results are more relevant.

Pointwise intervals use 4,000 paired resamples of evaluation DAGs within density, holding the training choices fixed. An additional sensitivity check resamples the training DAGs separately and repeats selection. For KCI versus normal-score Fisher Z the resulting interval was [0.383, 0.426]. The [selection table](selection.csv) gives both intervals and the frequency of selecting each original choice again. The comparisons describe two specific additive models, one sample size, and one search depth.

## Verification and limits

All 2,592 searches completed. The [structural oracle](oracles.csv) recovered the generating skeleton and unshielded colliders at depth three on all 72 DAGs. This checks graph structure, while finite samples can still contain weak or nearly cancelling paths. The [independent replay](independent.json) reconstructs the 2,475,956 ordered queries, first separating sets, F1 scores and 12 threshold choices from recorded p-values. It checks the search separately from the numerical CI routines.

We [rechecked 364 individual answers](probes.json) from 48 searches at α = .05 using separate calculations or direct backend calls. The sample includes the first and last answered query at each reached conditioning order on the first training and evaluation graph of each density, in both models. No decision changed. All 480 warnings from the 60 sampled RCoT calls were NumPy deprecation warnings involving `numpy.math`. This classification applies to the rerun sample only. [Numerical check](../../extension/nonlinear_probes.py)

The [trial records](trials.csv) contain 2,775,800 warning events, all from the 346,975 RCoT calls. A warning count is distinct from a failed search. The runner captured counts per search and did not retain individual messages. Worker memory includes imports and accumulated warnings. Timing includes the CI adapters and recording query traces. It excludes worker startup and graph simulation.

[Input hashes](shards.csv) · [Run summary](summary.json) · [Archive digest](SHA256SUMS) · [Independent search implementation](../../extension/check_nonlinear_graphs.py)
