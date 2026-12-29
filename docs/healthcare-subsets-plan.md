# Does selection change when both HEALTHCARE banks contain 16 queries?

We added this sensitivity analysis after seeing preliminary results from the [full HEALTHCARE oracle bank](healthcare-plan.md). It uses the same recorded answers and PC-Stable outcomes. No new CI calls or data draws enter the comparison.

## Sampling the queries

Use the 12 d-separated queries and 153 d-connected queries with a fitted-population dependence witness of at least 10⁻⁷. Sample 2,000 banks for each design. Draw uniformly without replacement within each stratum. Banks are independent draws and may overlap.

| Design | Eight nulls | Eight alternatives |
| --- | --- | --- |
| `by_order` | Four each at orders one and two | Four each at orders one and two |
| `by_class` | Eight from all eligible orders | Eight from all eligible orders, including marginal queries |

The first design matches the original bank's size, class counts and conditioning orders. The second holds size and class counts fixed while allowing the distribution of orders to vary. In each design, use the **same sampled bank** for every test, sample size, draw and split. Use NumPy's default generator with seeds `[2026122937, 0]` and `[2026122937, 1]` in table order.

## Selection and comparison

Follow the [HEALTHCARE protocol](healthcare-plan.md) at each sample size. Select by mean balanced accuracy on 24 training draws, assign zero credit to failed answers and split ties within 10⁻¹² equally. Each class has eight queries, so the overall fraction correct equals balanced accuracy. Score the selected tests on the same 24 held-out PC-Stable searches, then reverse the split. Failed searches score zero.

Compare mean adjacency F1 against selection on the original 16 queries, default GFCM and selection on all 165 eligible oracle queries. For each bank, first compute the paired differences at each sample size, then average those differences across the five sizes with equal weight. Report means, counts of positive, tied and negative differences, and the 2.5th and 97.5th percentiles across sampled banks. These percentiles describe sensitivity to query composition with the data fixed. They are **not confidence intervals** for new samples or networks.

The original bank used a different query-generation procedure. This comparison cannot identify an isolated causal effect of query count or establish that any one sampled bank will transfer to another network.
