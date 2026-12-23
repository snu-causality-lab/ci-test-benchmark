# How well does a CI test choice transfer to another population?

**Both selection rules improved average adjacency F1 over uniform choice. Their relative order changed when we swapped the samples used for selection and evaluation.** The largest loss for the fixed-query rule occurred when it transferred a linear test from Gaussian data to a nonlinear observation model.

We reused [10,560 PC-Stable and FCI searches](../discovery/README.md). Within each input panel, search algorithm and sample size, we used labelled simulations from a different generator to choose one CI test. The **fixed-query rule** maximized balanced accuracy on a shared list of CI queries. The **pilot rule** maximized adjacency F1 in graph searches. Both used 24 training datasets per source view. Evaluation used 24 separate target datasets. This is a retrospective study of known simulations.

[Which test was chosen?](choices.csv) · [Paired differences](comparisons.csv) · [Means by scenario group and sample size](summary.csv) · [Protocol](../../docs/protocol.md#choosing-a-test-across-generators) · [Reproduce](../../docs/reproduction.md#check-test-selection-across-generators)

![Paired differences in target adjacency F1 by scenario and sample size. Blue favors the first rule, orange favors the second.](transfer.png)

The figure and tables below use **F1 points on a 0–100 scale**. The CSV files use 0–1. A figure entry of 0.0 can include small differences after rounding.

## What did each rule gain?

We give each of the ten target scenarios and five sample sizes equal weight. Uniform choice gives each eligible method equal probability. GFCM is the one configuration shared by all panels. A positive difference favors the first rule.

| Comparison | Mean difference | 95% interval, choices held fixed | Central 95% range with reselection | Higher / tied / lower |
| --- | ---: | ---: | ---: | ---: |
| Fixed queries − pilot search | −0.11 | [−0.26, +0.04] | [−0.48, +0.38] | 14 / 24 / 12 |
| Fixed queries − uniform | +0.99 | [+0.80, +1.17] | [+0.60, +1.27] | 37 / 2 / 11 |
| Pilot search − uniform | +1.09 | [+0.90, +1.28] | [+0.68, +1.29] | 33 / 3 / 14 |
| Fixed queries − GFCM | +0.79 | [+0.46, +1.12] | [+0.32, +1.15] | 29 / 12 / 9 |
| Pilot search − GFCM | +0.90 | [+0.57, +1.23] | [+0.40, +1.19] | 24 / 11 / 15 |

The primary difference was **−0.11** points. With [training and evaluation halves swapped](reversed.csv), it was **+0.46**. Both rules still beat uniform choice on average in that split, by 1.13 and 0.67 points respectively. Giving each underlying target stream within a panel equal weight reduced the primary difference to −0.02. These results establish neither superiority nor equivalence. [All comparisons and uncertainty](aggregate.csv)

The intervals condition on the graphs, query banks and observed choices. Reselection repeats the choice on each training resample. Its range describes instability near ties. The counts share data and methods. The 50 settings use 40 distinct source selection tasks per rule because transformed and original views can share a source.

## What did a wrong choice cost?

Regret is the difference from the highest observed mean F1 among eligible methods on the evaluation half. This hindsight reference is optimistic. The local controls choose on a separate training half of the target scenario and require knowledge of its population.

| Rule | Mean F1 | Mean regret | Worst regret | Native Type I | Power | Warm search | Max RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed queries | 94.04 | 0.99 | 10.93 | 5.48% | 89.08% | 443 ms | 224 MiB |
| Pilot search | 94.15 | 0.89 | 7.80 | 5.10% | 88.96% | 647 ms | 228 MiB |
| Uniform | 93.05 | 1.98 | 8.26 | 5.82% | 88.36% | 619 ms | 251 MiB |
| Local fixed queries | 94.64 | 0.40 | 4.11 | 4.66% | 89.85% | 398 ms | 228 MiB |
| Local pilot search | 94.70 | 0.33 | 2.02 | 4.61% | 88.96% | 670 ms | 224 MiB |
| Hindsight best | 95.03 | 0.00 | 0.00 | 4.81% | 89.66% | 391 ms | 228 MiB |

**Check the individual target before using a mean.** Native Type I error at nominal 5% reached 33.68% for the fixed-query rule and 17.48% for the pilot rule in the primary split. We measured error and power on fixed target queries. The selection rules never saw these outcomes. For FCI, use the endpoint F1 and exact PAG columns as well. A correct skeleton can have incorrect endpoint marks.

All scheduled searches and fixed workloads completed. The source scores tied for first place in 9 fixed-query and 11 pilot settings. Tied tests share equal weight. Timing averages warm target searches and excludes training and fixed-query costs. RSS is the maximum worker high-water mark across the selected methods and can include earlier diagnostics. These measures cannot establish which selection procedure is faster overall. [Results by rule](summary.csv) · [Cost definitions](../../docs/protocol.md#rules-and-outcomes)

## Two examples

**Continuous PC-Stable, n = 2,000.** With preferential attachment as the source and a monotone transformation of random-order DAG data as the target, fixed queries selected linear GCM. Its target F1 was 83.26 and its native Type I error was 33.68%. The pilot selected RCoT, with F1 92.94 and Type I error 8.91%. When we swapped halves, the rules exchanged choices. The difference moved from −9.68 to +9.10 points. This is a model-restricted linear control on transformed observations. [Primary choices](choices.csv) · [Reversed choices](reversed_choices.csv)

**Mixed PC-Stable, n = 100.** On mixed sinks, the fixed queries selected FFCI and the pilot selected DG-LRT. On the mixed collider, their F1 scores were 91.32 and 86.59. Both local rules selected MXM, which scored 94.39. The fixed-query advantage of 4.73 points had a conditional interval of [1.19, 8.62]. With reselection, the central range was [−5.66, 12.00]. The examples were chosen after inspecting the results.

## How to inspect a choice

1. Find the target `case` and `n` in [choices.csv](choices.csv). Read the source names, winners, native errors and regret. A vertical bar separates multiple entries. For uniform choice, the winners column lists every eligible test.
2. Compare every eligible method in [methods.csv](methods.csv). The source scores and bootstrap weights show how consistently each method was selected. [Configuration definitions](../../docs/methods.md)
3. Use [comparisons.csv](comparisons.csv) for paired differences and [reversed.csv](reversed.csv) to see whether they persist when the split changes.

Each panel and learner offers one alternative source. Some views share observations, and the Gaussian graph generators share initial seeded colliders. Only small graphs and conditioning sets of size at most two were studied. The comparison cannot establish performance on independent external networks.

[Input and code hashes](verification.json) · [Independent table checks](checks.json) · [Bootstrap replay](replay.json) · [Back to all results](../README.md)
