# Choosing a CI test by pilot PC-Stable searches

Does choosing by training adjacency F1 improve on [fixed conditional queries](graph-selector-plan.md)? This is a retrospective comparison. The evaluation scores, the original choices and some training searches were already public when we chose this analysis. Both rules require labeled pilot DAGs from the target mechanism.

## Matched comparison

Keep the original 20-node DAGs, n = 256, graph IDs and splits. Compare the [two sine frequencies](frequency-plan.md) ω = .4 and 1.6 and the [additive tanh model](monotone-plan.md) separately. The sine settings share graphs and innovations. The tanh study changed both graphs and equations. Retain the original query seeds and fold assignments, including the offset of 1,000,000 for tanh.

For each mechanism rerun all ten [configurations in the original tie order](graph-selector-plan.md) on the **24 training graphs** (12 per density). Fix α = .05, raw HSIC at order zero, PC-Stable through order three and the 25,000-query limit. Assign zero adjacency F1 to a failed search. Choose the largest mean training adjacency F1, weighting each graph equally. Compare to the original choice by mean balanced accuracy on the fixed questions. Hold the threshold and candidate list fixed for both rules.

Use the recorded adjacency F1 on the **48 separate evaluation graphs** per mechanism. Report the chosen mean, its shortfall from the highest observed mean over the same ten settings and its paired difference from the fixed-query choice. Use 4,000 paired whole-graph bootstrap resamples within density, independently by split. Repeat both choices and the evaluation maximum in each draw. Report pointwise 95% percentile intervals and the frequency of selecting the original choice. Retain the descriptive checks of a point shortfall at most .01 and at least 80% reselection. Evaluate each mechanism separately. The observed maximum is optimistic and a shortfall can have mass at zero. These checks cannot validate a general selection rule.

## Verification and resources

The [runner](../extension/pilot_search.py) schedules 72 single-CPU tasks with ten settings per task in a seeded execution order. Keep source and data digests, per-query traces, failures, warnings, CPU and elapsed times and cumulative worker peak memory. Replay each search, check the shared marginal answers, probe conditional calculations and compare the 120 overlapping training searches with the original [sine](../results/frequency/trials.csv) and [common HSIC](../results/common-hsic/trials.csv) results. Check that resampling the original fixed-query scores reproduces their published choices. Pilot search requires a full set of searches on labeled graphs. Report its cost separately.
