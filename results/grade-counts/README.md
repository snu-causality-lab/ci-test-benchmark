# Do power grades change simply because more comparisons enter?

**Holding the count fixed still gave 10.26 expected grade changes among 29 configurations.** Removing the Type I error screen changed 13 observed grades. More opportunities to see extreme differences explain only part of the sensitivity under this sampling rule.

The [historical rule](../../docs/ci-tests/README.md#historical-power-grades) gives a Variable grade whenever the test both gains and loses at least ten percentage points relative to the comparison median on different alternatives. Adding comparisons makes this outcome more likely. Removing the screen also changes which alternatives and competitors qualify.

| Comparison with the original grades | Different grade | Changed to Variable |
| --- | ---: | ---: |
| Original alternatives, updated competitor medians | 6 | 4 |
| Original count, uniformly sampled alternatives from the expanded set | 10.26 expected | 7.00 expected |
| All alternatives in the expanded set | 13 | 10 |

## What the middle row measures

For each configuration with an original grade, take the alternatives eligible without the screen. Keep the expanded comparison medians fixed and give equal probability to every subset of the original size. Count subsets by whether both extremes occur and, otherwise, by their median. The probabilities are exact under uniform sampling without replacement. We sum the probabilities of a changed grade over the 29 configurations. There are no Monte Carlo draws.

These are descriptive comparisons conditional on the observed data. Alternative settings can share data and some designs contribute many more settings than others. An application-specific mix might give quite different probabilities. Subtracting these rows does not give separate causal effects. We retain the historical grades and recommend [paired comparisons on the same designs](../common-panel-power/README.md) for choosing a test.

[Exact counts and probabilities](grades.csv) · [Inputs and totals](summary.json) · [Original analysis](../size-selection/README.md) · [Reproduction](../../docs/comparison-replay.md)
