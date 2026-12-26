# Fixed queries from the PC-Stable search on MEHRA

With 100 observations, the original fixed-query rule chose FFCI for MEHRA. The two source query banks omitted the marginal queries that PC-Stable uses at its first step. We built new fixed banks from oracle PC-Stable queries on the same source search variables. **At the nominal 5% cutoff, the pilot's 22.99-point adjacency F1 advantage persisted at the recorded training-time limit.** A separate [cutoff comparison](../mehra-cutoffs/README.md) kept the choices fixed and found a difference of 18.98 points with target-specific reference nulls.

| Training condition | Original fixed bank | Matched fixed bank |
| --- | --- | --- |
| Same first nine rounds | FFCI, 7.12 | FFCI and basis-function LRT, 9.50 |
| Same 24 rounds | FFCI, 7.12 | FFCI, 7.12 |
| Recorded 95.74 worker-second limit | FFCI, 7.12 | FFCI, 7.12 |

The numbers are held-out adjacency F1 points. At nine rounds, the two matched winners tied in training balanced accuracy and receive equal weight. The matched minus original difference was **+2.37 points** (paired 95% interval −0.25 to 5.16). At the recorded time limit, the pilot chose MXM MM after nine rounds and scored **30.11 points**, a difference of **+22.99 points** (17.49 to 28.28) from each fixed rule. The original and matched fixed phases took 95.74 and 90.66 worker-seconds, respectively. All selected configurations completed the 24 target searches. [Choices and costs](choices.csv) · [Paired contrasts](contrasts.csv) · [Training scores](training.csv)

## How we matched the banks

We chose this MEHRA setting after seeing its large pilot advantage. The two training models are HEALTHCARE and SANGIOVESE. We recorded their oracle PC-Stable queries through conditioning order two, reproduced the archived oracle skeletons and query counts, and checked d-separation using two implementations. Before scoring any CI test, we froze one bank per source by cycling over conditioning orders within each truth class. Dependence labels also required a numerical witness in the fitted population. The original and matched banks contain 16 queries for HEALTHCARE and eight for SANGIOVESE, with equal numbers of nulls and alternatives in each bank. The matched banks include three and two marginal alternatives, respectively. [Query banks and truth checks](banks.json)

Both fixed rules use the same five configurations, nominal 5% cutoff, source draws and balanced accuracy, with failures counted against their truth class. We evaluated both choices against the original held-out target searches. The paired intervals resample those target draws with the fitted network and choices held fixed. The recorded ceiling reuses the original phase times and measures the matched bank in source-only workers. Those workers have a different history because the original workers also ran searches. The nine-round comparison aligns the training draws and provides the direct comparison of the two fixed banks. The result applies to this bank construction and selected target setting.

The run made 2,880 new source CI attempts across 240 phases and reused the archived target searches. Separate code reproduced the choices, affordable prefixes, and target F1 scores from the raw queries and skeletons. [Execution record](receipt.json) · [Independent check](independent-check.json) · [Frozen settings](../../../suites/network-matched-bank.json) · [Reproduce](../../../docs/reproduction.md#compare-fixed-banks-on-the-same-source-search-variables)
