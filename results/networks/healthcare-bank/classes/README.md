# Which queries changed the choice of CI test on HEALTHCARE?

**Replacing only the d-connected queries recovered much of the increase in adjacency F1.** Replacing only the d-separated queries gave no observed improvement. We reused 1,200 sets of CI answers and the same evaluation searches as the [full comparison](../README.md). No additional searches or CI tests were run.

[Choices](choices.csv) · [Class accuracy and selection frequency](rates.csv) · [All comparisons](contrasts.csv) · [Run record](summary.json)

## Change one part of balanced accuracy at a time

The original set has eight queries per class. The oracle set comes from PC-Stable using the generating graph. It has 12 d-separated and 186 d-connected queries. At each sample size, we select a test by giving each class half the weight, regardless of its count. We use the same 24 training draws, 24 evaluation draws and five candidate tests across rows.

Each entry gives the change in mean adjacency F1 in points across five sample sizes. Brackets give paired 95% bootstrap intervals with reselection. We swap the same halves in the last column.

| Change | Even draws train | Odd draws train |
| --- | ---: | ---: |
| From the original set, replace only the 8 nulls | −2.15 [−3.08, 4.21] | −0.14 [−1.76, 2.08] |
| From the original set, replace only the 8 alternatives | +7.71 [1.28, 10.61] | +5.93 [2.50, 9.94] |
| From the original set, replace both | +7.71 [3.82, 11.30] | +9.22 [4.10, 12.09] |
| After replacing the nulls, also replace the alternatives | +9.87 [2.79, 11.65] | +9.36 [3.96, 11.94] |
| After replacing the alternatives, also replace the nulls | 0.00 [−1.64, 6.36] | +3.28 [−1.35, 6.26] |

The order matters because choosing the highest-scoring method is a discrete decision. These changes need not add up when measured separately against the same starting point. Always using GFCM still had higher average F1 than any of the four selection rules in both splits.

## What changed at 1,000 observations?

With even draws for training, the rule chose DG LRT with either set of null queries when it used the original alternatives. It chose GFCM with either set of null queries when it used the oracle alternatives. Held-out F1 rose from 56.7 to 76.1 points.

On the same held-out oracle queries DG LRT rejected 30.2% of graph nulls and GFCM rejected 24.3%. Both are well above 5%. Higher adjacency F1 here gives little assurance about Type I error. Queries within a draw share data. The resampling unit for the intervals is the simulated dataset.

## Scope

We chose this decomposition after seeing the loss on HEALTHCARE. Replacing one class changes both its size and composition. See the [separate comparison matching the number of queries](../subsets/README.md). The labels describe the graph. For 33 of the 186 d-connected queries a separate numerical check did not establish dependence under the fitted distribution. The [full comparison](../README.md#what-the-oracle-knows) also reports results without those queries.

The analysis uses the [completed repeat of the GFCM block](../README.md#completion-and-the-repeated-gfcm-block). The [code](../../../../extension/healthcare_classes.py) checks the two source archives, recovers the original choices and verifies 36 earlier comparisons, including their intervals. [Reproduction](../../../../docs/diagnostics-replay.md#additional-comparisons)
