# Does standalone CI performance predict graph recovery?

On fresh samples from the same graphs, fixed-query balanced accuracy predicted which test would give higher adjacency F1 in **217 of 289** comparisons. Using adjacency F1 from a separate discovery run got **218 of 289** right. The two approaches differed by scenario. Neither count establishes equivalence or performance on unseen graphs.

[Compare all methods](recovery.csv) · [Paired differences and intervals](paired.csv) · [Mixed collider](#why-did-pc-stable-miss-the-collider) · [Design](../../docs/protocol.md#discovery-across-sample-sizes) · [Reproduce](../../docs/reproduction.md#repeat-discovery-across-sample-sizes)

## Choosing a test for discovery

The experiment covers seven PC-Stable and three FCI scenarios, with 48 paired datasets per scenario at each of five sample sizes. Each method uses its registered settings at nominal 5%. The following examples at **n = 500** show why the observation model and target metric matter.

| Scenario | Methods | Fixed Type I error | Mean adjacency F1 | Additional outcome |
| --- | --- | ---: | ---: | --- |
| Gaussian random-order DAGs | Fisher Z / GFCM | 4.1% / 6.6% | .927 / .920 | Median warm search time 42 ms / 1.68 s |
| Same draws after monotone transformations | Fisher Z / GFCM | 15.9% / 5.7% | .862 / .917 | Collider recall 72.6% / 70.8% |
| Ordinal colliders | G² / MXM | 6.1% / 3.3% | .991 / .988 | Both have collider recall above 95% |
| Binary fork | G² / GFCM | 6.6% / 6.8% | .993 / .989 | Median warm search time 33 ms / 613 ms |
| Mixed colliders | DG-LRT / GFCM | 4.2% / 6.6% | .988 / .993 | Collider recall 95.8% / 97.9% |
| FCI, latent double collider | Fisher Z / RCoT | 5.0% / 5.3% | .997 / 1.000 | Exact PAG recovery on 45 and 47 of 48 draws |

For a particular data type, filter [recovery.csv](recovery.csv) by `case` and `n`. Check Type I error before comparing power, then read the graph metric that matches your objective. The [pairwise table](paired.csv) reports left minus right and pointwise 95% paired bootstrap intervals. Timing used one CPU per worker across multiple hosts. Small differences in these examples are descriptive.

## Can a fixed bank guide selection?

For the cost of choosing **one test** on a different population, see [selection across generators](../transfer/README.md). The comparison below concerns pairwise rankings on new data from the same graphs.

We compared every eligible method pair within each scenario and sample size. Both predictors used the same 24 even-numbered datasets. The first ranked methods by mean fixed-query balanced accuracy, (1 − Type I error + power) / 2. The second ranked them by mean adjacency F1 from actual searches. We checked both rankings against mean adjacency F1 on the other 24 datasets.

| Predictor | Correct | Incorrect | Tie in predictor or outcome | Correct when all three rankings are strict |
| --- | ---: | ---: | ---: | ---: |
| Fixed CI queries | 233 | 79 | 68 | 217/289 |
| Discovery on the first half | 223 | 74 | 83 | 218/289 |

Of 380 method-pair comparisons across settings, 91 had at least one tie within 10⁻¹². All 380 had complete data. On the common untied subset, fixed queries scored 24/28 for random-order Gaussian DAGs and 16/23 for the latent noncollider chain. The discovery predictor scored 19/28 and 22/23 respectively. The comparisons share methods and datasets. The paired transforms also share underlying draws. [Counts by scenario](prediction.csv) · [Split differences, intervals and leave-one-DAG-out sensitivity](paired.csv)

## Why did PC-Stable miss the collider?

The mixed-sinks graph has one unshielded collider, **0 → 2 ← 1**. At n = 120 all 144 earlier searches lost at least one incident edge before orientation. Edge 1–2 disappeared in 142 searches. [Earlier runs and separating sets](old/README.md)

In the new sample-size experiment, PC-Stable reached the test of 1 and 2 given their common child 3 in 1,143 of 1,200 mixed-sinks searches. It deleted the true edge at that step 598 times. We replaced just that decision with the population answer and let the search continue. **Only 87 of those 598 searches recovered the previously missed collider.** Other conditioning sets could still remove the same edge.

[![Fixed power, retention of edge 1–2 and collider recall for five tests at sample sizes 100 to 2,000. The three rates can differ sharply.](mixed-sinks.png)](mixed-sinks.csv)

At **n = 1,000**, GFCM detected dependence in the fixed query more often than FFCI. It recovered the collider less often. Of 22 GFCM deletions given 3, correcting that decision led to another deletion given 3 and 4 in 18 searches. For FFCI, the edge survived in 22 of 25 replays. [Separating sets before and after correction](edge-paths.csv)

| Method | Fixed power for 1 and 2 given 3 | Collider recovered | Mean false colliders | Mean adjacency F1 | Fixed Type I error |
| --- | ---: | ---: | ---: | ---: | ---: |
| FFCI | 23/48 | 23/48 | 1.33 | .833 | 22.2% |
| GFCM | 26/48 | 12/48 | 0.77 | .924 | 6.1% |

FFCI minus GFCM was **+22.9 percentage points** for collider recall (95% interval +12.5 to +35.4) and **−.091** for adjacency F1 (−.111 to −.068). The Type I error column averages the full fixed null bank on this graph. These results do not isolate the effect of calibration. [All sample sizes](mixed-sinks.csv) · [Paired intervals](paired.csv)

## How often did the first error change the graph?

Of 10,560 searches, 3,252 made no CI decision errors among the queries reached. The first error was a missed dependence in 6,007 searches and a false rejection in 1,301. Replacing just the first error with its population answer reduced skeleton structural Hamming distance in 694 searches, left the distance unchanged in 6,578 and increased it in 36. Equal distances can describe different graphs. The replay uses population information and can reach new queries. [Changes in skeleton, collider and endpoint recovery](first-error.csv)

## Reading the evidence

- [Recovery and resources](recovery.csv) includes means across datasets, query counts, first and warm search times, and worker peak RSS. PC-Stable scores the skeleton and unshielded colliders. FCI also scores endpoint marks, arrowheads and exact partial ancestral graph (PAG) recovery. Undefined values are blank.
- [Queries by conditioning order](by-order.csv) separates the fixed bank from unique adaptive calls. The adaptive rejection rates describe selected queries. They depend on earlier search decisions.
- [Checks](verification.json) cover 2,400 distinct dataset hashes, 4,550 independently checked population labels and 607,199 search requests. All 10,560 adaptive and fixed workloads completed. Every search and decision replay matched its saved trace or graph. [Fresh backend calls](repeat.json) also reproduced 5,630 answers across 88 searches at n = 250.
- The sample sizes are 100, 250, 500, 1,000 and 2,000. The results cover small graphs, conditioning orders up to two and nine test configurations across three panels. The mixed-collider graph preserves categories in disjoint continuous intervals. The two latent structures have only four observed nodes each. [Design and assumptions](../../docs/protocol.md#discovery-across-sample-sizes) · [Other benchmark results](../README.md)
