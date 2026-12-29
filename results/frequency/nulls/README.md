# Do the high rejection rates persist on fixed graph nulls?

**Yes, especially when both endpoints share a direct parent.** At sine frequency ω = 1.6 and nominal 5%, balanced KCI rejected 146 of 290 such nulls with two conditioning variables (50.3%) and 58 of 90 with three (64.4%). Empirical KCI rejected 8.3% and 10.0%, respectively. The generating DAG alone determined which questions to ask. Selection by [PC-Stable's search path](../balanced/README.md) cannot explain this pattern on the fixed questions.

## Where the two KCI configurations disagree

All five procedures received the [same 5,141 true nulls](../queries/README.md) at each frequency. For each pair removed by PC-Stable with exact d-separation, we kept its first separator if nonempty. Order is the number of conditioning variables. Each of the 48 evaluation DAGs had 20 nodes and 256 observations. The common-parent subset includes pairs with at least one shared direct parent. The separator contains every such parent.

At ω = 1.6, the last column gives balanced minus empirical KCI in percentage points with simultaneous 95% intervals. The two “only” counts give the number of questions rejected by just that configuration.

| Pairs | Order | DAGs | Balanced | Empirical | Balanced only | Empirical only | Difference [95% interval] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 2 | 48 | 229/1,785 (12.8%) | 154/1,785 (8.6%) | 170 | 95 | +4.2 [+1.0, +7.4] |
| Common parent | 2 | 47 | 146/290 (50.3%) | 24/290 (8.3%) | 131 | 9 | +42.1 [+30.4, +53.7] |
| All | 3 | 48 | 95/916 (10.4%) | 98/916 (10.7%) | 75 | 78 | −0.3 [−4.6, +4.0] |
| Common parent | 3 | 27 | 58/90 (64.4%) | 9/90 (10.0%) | 52 | 3 | +54.4 [+38.4, +70.5] |

**The pooled order-three rates hide opposite patterns.** Balanced KCI rejected 49 more nulls among the 90 pairs with a common parent and 52 fewer among the remaining 826. Only four sparse DAGs and 23 dense DAGs contributed to that subgroup. The pairs can have other active paths before conditioning. The recorded separator blocks all paths between the endpoints in the generating DAG. The [separate shared-parent experiment](../../shared-parent/README.md) isolates a single common cause on fresh data.

## How much does the average conceal?

Each entry is the percentage of native p-values at or below .05, pooled over orders one through three. Graphs with more eligible queries carry more weight here than in the [graph-averaged selection scores](../queries/README.md).

| ω | Pairs | Queries | Balanced KCI | Empirical KCI | Fixed GCM | CV GCM | Fisher Z |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.4 | All | 5,141 | 4.49 | 7.41 | 4.80 | 4.63 | 6.91 |
| 0.4 | Common parent | 686 | 5.83 | 7.73 | 5.10 | 4.96 | 19.24 |
| 0.8 | All | 5,141 | 4.90 | 8.03 | 4.75 | 4.63 | 8.99 |
| 0.8 | Common parent | 686 | 7.58 | 7.00 | 4.23 | 4.66 | 31.92 |
| 1.6 | All | 5,141 | 8.99 | 7.70 | 5.60 | 5.12 | 13.79 |
| 1.6 | Common parent | 686 | 36.01 | 7.00 | 10.93 | 7.29 | 72.59 |

[Cross-validated GCM](../cv/README.md) selected a kernel ridge penalty for each endpoint by five-fold prediction error. Fixed GCM used .001 for both. At ω = 1.6 among pairs with a shared parent, cross-validation reduced rejections from 30 to 13 of 290 at order two and from 29 to 20 of 90 at order three. The paired differences were −5.9 [−10.7, −1.1] and −10.0 [−19.0, −1.0] percentage points. The latter rate still reached 22.2%.

## Uncertainty and scope

We resampled whole DAGs 4,000 times within density, using common draws across methods, orders, subsets and frequencies. Each draw recomputed the ratio of total rejections to total calls. [Rates](rates.csv) include pointwise percentile intervals. [Paired differences](contrasts.csv) also include simultaneous intervals based on the maximum absolute standardized deviation across 46 estimable differences. In two of the [48 planned comparisons](../../../docs/graph-nulls-plan.md), both GCM settings made identical decisions on every query (ω = 0.8, common parent, orders one and three). Their bootstrap standard errors vanished, so we report no intervals for them.

Coverage is conditional on the chosen procedures and comparisons. We designed this follow-up after seeing earlier graph results. The rates describe these fixed questions at n = 256. They cannot establish error control for each individual null, quantify how much of a graph F1 difference came from false rejections, or explain the n = 1,024 results.

## Verification and cost

All 30,846 new calls completed without warnings. Of 144 tasks, 23 reached the initial 28-minute scheduler limit. We repeated those tasks with the same code and seeds and longer limits. [Costs](costs.csv) cover completed attempts. Peak memory is shared by the two procedures in each worker.

The [replay](../../../extension/graph_nulls_summary.py) matched all 1,138 overlapping balanced KCI answers exactly at ω = 0.4 and 1.6 across the two search thresholds (459 at .05 and 679 at .10). Some questions occurred at both thresholds. Independent numerical checks of 18 answers per new procedure agreed within 2 × 10⁻¹⁴. [Graph counts](graphs.csv) · [Verification record](summary.json)

## Reproduction

The [paired replay](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) checks [graph-nulls-v2.13.0.tar.gz](SHA256SUMS) against the [two v2.12.0 archives](../balanced/SHA256SUMS) and reconstructs the four CSV files and JSON record. For fresh trials use the [single-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies), run the first command once per index from 0 through 143 and summarize after all tasks finish.

```bash
ci_trial extension.graph_nulls "$work/nulls-raw" "$index"
archives="$PWD/.runs/paired-replay/archives"
ci_trial extension.graph_nulls_summary "$work/nulls-raw" "$work/nulls" \
    --queries "$archives/graph-queries-v2.12.0.tar.gz" \
    --balanced "$archives/balanced-graph-v2.12.0.tar.gz" --pack "$work/graph-nulls.tar.gz"
```
