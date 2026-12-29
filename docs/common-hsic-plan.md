# Does the first step of PC-Stable explain the KCI advantage?

The [original paired graphs](nonlinear-graphs-plan.md) compared complete test implementations. Their marginal tests differed. We planned this diagnostic after seeing the results and before running the modified searches. It reuses all 72 DAGs and both sets of observations. The 48 evaluation DAGs are a holdout for threshold selection but have already informed this question.

## Intervention

Use the [existing KCI marginal test](../ci_benchmark/methods.py) from causal-learn 0.1.4.8 on the original two columns for all 190 pairs, even for normal-score Fisher Z. Keep each adapter and random seed for all queries with nonempty conditioning sets. Repeat the five other methods at each original threshold. Reuse the KCI searches, which already used this rule. Verify the data and all marginal decisions against those records. Compare overlapping conditional answers between the new and original traces. Keep failures at zero F1.

## Comparison

The primary comparison is adjacency F1 on the curved model at α = 0.10, the original training choice for all six methods. Compare kernel ridge GCM with and without the common marginal step, holding KCI fixed. Report the remaining KCI advantage and whether more than half the original advantage disappears. Use a paired interval for the improvement minus half that original difference. This descriptive benchmark was suggested after the original comparison.

Report fixed thresholds, newly selected thresholds using only training graphs, and results on linear equations. Count the order at which true edges disappear. Reuse the density-stratified paired bootstrap with 4,000 resamples of DAGs, repeating training in the selected comparison. Include collider F1, completed searches, query counts and costs. The marginal step changes which conditional queries become reachable. A difference between searches measures the effect of that entire change.
