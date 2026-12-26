# CI test selection at a shared recorded training-time limit

We replayed test selection for PC-Stable on all nine fitted networks, five sample sizes, and both training splits. The pilot retained an average adjacency F1 advantage over fixed queries in both splits. Its advantage over the type-specific default was smaller, with an interval spanning zero in the primary split. [Cell-level results](contrasts.csv) · [All means and intervals](overview.csv)

| Mean adjacency F1 difference in points | Primary split | Reverse split |
| --- | ---: | ---: |
| Capped pilot − fixed queries | +1.45 [1.07, 1.80] | +2.03 [1.72, 2.35] |
| Capped pilot − type-specific default | +0.35 [−0.03, 0.71] | +1.07 [0.79, 1.36] |
| Full pilot − capped pilot | +0.99 [0.75, 1.24] | +0.12 [−0.04, 0.29] |
| Capped pilot − type-specific default, seven oracle-exact networks | −1.17 [−1.58, −0.79] | −0.84 [−1.15, −0.52] |

The type-specific defaults are Fisher Z for continuous data, asymptotic stratified G² for categorical data, and GFCM for mixed data. The first three rows weight all 45 network and sample-size settings equally. The last row includes the 35 settings where the depth-two oracle recovers the generating skeleton. Intervals resample paired target draws, conditional on the chosen methods and networks. They describe evaluation-sample variation within these models. The pilot used a median of four rounds per source in the primary split and two in the reverse split. It fell back to the type-specific default in one and six of the 45 settings, respectively. [Choices, completion, and costs](choices.csv)

## MEHRA with 100 observations

In the primary split, the capped pilot selected the same test as the full pilot. Its nine training rounds per source used 89.54 of the 95.74 available worker-seconds. The full pilot used 235.03 worker-seconds. The capped pilot selected MXM MM and achieved 30.11 adjacency F1 points on the held-out draws. Fixed queries selected FFCI and achieved 7.12 points. The 22.99-point gain in this previously highlighted example survived the replay. [Choice table](choices.csv)

A second comparison drew the fixed queries from the oracle PC-Stable traces on the same source search variables. Under the recorded ceiling, both fixed rules selected FFCI and the pilot difference stayed at 22.99 points. [Matched query banks and equal-round results](../matched-bank/README.md) With the choices fixed, [test-specific cutoffs on MEHRA](../mehra-cutoffs/README.md) reduced the difference to 18.98 points.

## How the replay works

For each target and split, the ceiling is the recorded total worker wall time for fixed queries on the two other networks of the same data type. A round attempts every candidate on one draw from each source. The replay takes the longest ascending replicate prefix within the ceiling for each rule and retains failures in training scores and recorded time. If the first round exceeds the ceiling, the pilot uses the type-specific default. It evaluates the chosen test on the same archived target draws. An unsuccessful target search receives zero F1. The capped and full pilot both select by source adjacency F1. The fixed rule selects by balanced accuracy on the source query banks. Tied winners share equal weight.

This is a retrospective replay using the archived phase times. The recorded warm and cold histories differ by phase and split. The cost of the next whole round is known from the archive, and unused time is retained in the budget record. The replay isolates the choices supported by completed rounds at this ceiling. A live deadline would also need to account for time spent on unfinished work. The two rules use different source workloads, and the target analysis stays within the same nine fitted networks.

No CI calls or graph searches were rerun. Every original fixed-query, full-pilot, and baseline choice and its target F1 matched the published tables. [Archive and output hashes](receipt.json) · [Reproduce](../../../docs/reproduction.md#replay-selection-with-a-shared-training-time-limit) · [External network results](../README.md)
