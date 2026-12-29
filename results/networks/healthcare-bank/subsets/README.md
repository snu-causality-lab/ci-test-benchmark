# HEALTHCARE selection with 16 queries per set

**Changing which 16 queries we used often improved adjacency F1.** Even when we matched the original counts of nulls, alternatives and conditioning variables, the new sets beat the original set in 1,942 of 2,000 samples on the primary split and 1,964 on the reverse split. The extra 182 queries in the [full oracle comparison](../README.md) are therefore unnecessary for much of the observed improvement.

The fixed-query selection rule still lost to the GFCM default on average. The table gives mean differences in adjacency F1 points over the five sample sizes, then over 2,000 sets. The two numbers in each cell swap the training and evaluation halves.

| Sampling rule for 16 queries | Minus original 16 | Minus GFCM | Minus all 165 eligible queries |
| --- | ---: | ---: | ---: |
| Match class and conditioning order | +6.14 / +8.12 | −2.96 / −3.78 | −1.57 / −1.30 |
| Match class, allow marginal queries | +6.24 / +8.16 | −2.85 / −3.74 | −1.47 / −1.26 |

For the first row, the central 95% of differences from the original selection ran from −0.21 to +9.10 points with even training draws, and from +0.64 to +11.90 with odd training draws. These percentiles describe variation across query sets with the data fixed. They do not estimate uncertainty over new data or networks.

## How we drew the sets

We used 12 graph nulls and 153 alternatives with evidence of conditional dependence in the fitted distribution. The first rule draws four nulls and four alternatives at each of orders one and two. The second draws eight of each class across all available orders, including zero. Each set is sampled without replacement and reused across all tests, sample sizes and splits. Distinct draws can overlap.

We made this comparison after seeing the preliminary result for the full oracle search. We held the data, candidate tests, selection criterion and evaluation searches fixed. The original 16 came from a different sampling procedure. This analysis shows sensitivity to the choice of queries on one fitted network.

[Differences, counts and percentiles](contrasts.csv) · [Selection frequencies](weights.csv) · [Sampling plan](../../../../docs/healthcare-subsets-plan.md) · [Run record](summary.json) · [Replay instructions](../../../../docs/diagnostics-replay.md)
