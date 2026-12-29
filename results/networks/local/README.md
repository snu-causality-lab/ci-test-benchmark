# Does the source of the CI queries matter for PC-Stable?

**HEALTHCARE accounted for most of the average loss from choosing a test on two other networks.** Relative to the type-specific default, selection by fixed-query balanced accuracy lost 1.10 adjacency F1 points on the primary split and 0.96 on the reverse split. Omitting HEALTHCARE as an evaluation target changed those differences to −0.17 and +0.26 points.

Choosing on labeled draws from the target network improved the mean over choosing on the other networks. Both intervals included zero when we repeated selection in each bootstrap sample. The target-based rule also fell below the default at all five sample sizes on HEALTHCARE in both splits.

[HEALTHCARE with different queries](../healthcare-bank/README.md) · [All networks and omissions](overview.csv) · [Selected tests](choices.csv) · [Paired differences by sample size](contrasts.csv) · [Analysis plan](../../../docs/network-local-plan.md)

## Which data were available for selection?

For each network and sample size, **local** selection used balanced accuracy on fixed CI queries from 24 labeled simulations of the target. **Peer** selection used the same criterion on 24 simulations from each of the two other networks of the same data type. The **pilot** used adjacency F1 from PC-Stable searches on those peers. The defaults were Fisher Z for continuous data, stratified G² for categorical data and GFCM for mixed data.

| Mean adjacency F1 difference in points | Even draws train, odd evaluate | Odd draws train, even evaluate |
| --- | ---: | ---: |
| Local − peer | +1.25 [−0.65, +2.28] | +0.63 [−0.73, +1.61] |
| Local − default | +0.15 [−1.70, +0.32] | −0.33 [−1.84, +0.01] |
| Local − pilot | −1.19 [−2.89, −0.81] | −1.53 [−3.32, −1.23] |
| Peer − default | −1.10 [−2.71, −0.12] | −0.96 [−2.38, −0.26] |
| Peer − default, omitting HEALTHCARE | −0.17 [−1.80, +0.80] | +0.26 [−1.22, +0.85] |
| Local − default, omitting HEALTHCARE | +1.31 [−0.66, +1.53] | +1.11 [−0.62, +1.42] |
| Peer − default, HEALTHCARE only | −8.54 [−13.43, −3.50] | −10.73 [−13.79, −5.77] |
| Local − default, HEALTHCARE only | −9.10 [−12.63, −7.03] | −11.90 [−13.80, −8.95] |

Each of the 45 settings receives equal weight. Omission removes five evaluation settings and leaves the training sources unchanged. In the remaining 40 settings, peer selection scored higher than, tied with or fell below the default in 17/9/14 cases on the primary split and 18/6/16 on the reverse.

The pointwise 95% intervals use 2,000 paired resamples within each network, sample size and split half, repeating selection. Holding the choices fixed gives narrower intervals for local minus peer, [+0.81, +1.66] and [+0.25, +0.99]. Both splits reuse the same simulations. Neither interval estimates variability across new networks.

## Why local selection can still miss

On HEALTHCARE at 1,000 observations, the local rule, peer rule and default chose three different tests. These are the primary split's **evaluation** scores.

| Rule | Test | Fixed-query balanced accuracy | PC-Stable adjacency F1 |
| --- | --- | ---: | ---: |
| Local | DG-LRT | .878 | .567 |
| Peer | FFCI | .604 | .535 |
| Default | GFCM | .792 | .761 |

DG-LRT answered the fixed queries more accurately than GFCM, yet GFCM achieved higher adjacency F1. Network transfer alone cannot explain this example. Local selection also requires labeled simulations of the target and uses half as many training draws as peer selection. The comparison changes both the source and the amount of training data.

The [original study](../README.md) also locked choices on earlier development simulations. That separate comparison gave fixed-query selection **+0.25 points [−0.12, +0.61]** over the default across all 45 settings, with choices held fixed. [Development results](../transfer_overview.csv) · [Training costs](../budget-replay/README.md)

This retrospective analysis reused 10,080 archived trials without new CI calls. The [replay instructions](../../../docs/selection-replay.md) use the compact per-draw scores and the [published checksums](summary.json).
