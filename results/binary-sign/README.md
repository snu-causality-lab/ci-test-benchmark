# Binary nulls with cancellation and reinforcement

**A marginal test looked close to nominal under cancellation.** On the same 2,000 draws, changing the sign of one coefficient raised its rejection rate from 6.65% to 76.20%. Three conditional procedures stayed between 4.65% and 5.75%. Asymptotic stratified G² rejected more than 78% under both signs.

| Procedure at nominal 5% | Near cancellation | Reinforcement | Change in percentage points [95% interval] |
| --- | ---: | ---: | ---: |
| [Asymptotic G²](../../docs/ci-tests/g2.md#g2-stratified-asymptotic) | 78.70% | 78.20% | −0.50 [−3.00, 1.95] |
| [Permutation G²](../../docs/ci-tests/g2.md#g2-stratified-perm) | 5.45% | 4.65% | −0.80 [−2.15, 0.50] |
| [DG LRT](../../docs/ci-tests/dg-lrt.md#dg-lrt-tetrad) | 5.05% | 5.75% | +0.70 [−0.65, 2.05] |
| [GFCM](../../docs/ci-tests/gfcm.md#gfcm-author) | 5.70% | 5.45% | −0.25 [−1.65, 1.10] |
| Fisher Z ignoring Z, marginal control | 6.65% | 76.20% | +69.55 [67.40, 71.55] |

[Counts, Wilson intervals and costs](rates.csv) · [Discordant pairs and bootstrap intervals](contrasts.csv) · [Plan](../../docs/binary-sign-plan.md) · [Reproduce](../../docs/selection-replay.md)

## What changes?

Each dataset has 256 observations and six independent binary covariates. Only the first two, coded as A and B in {−1, +1}, enter the conditional means before thresholding. X indicates whether 0.6A − 0.3B plus standard normal noise exceeds zero. Y uses independent noise and 0.3A + 0.5B or 0.3A − 0.5B. Both designs satisfy conditional independence. Marginal independence need not hold, so the control's rejections measure how often ignoring Z would lead to a false CI decision.

There are 64 possible strata and four observations per stratum on average. The two G² procedures use the same statistic. Their different null references matter even when changing the sign has little effect. See the [comparison by stratum size](../challenge-v2/README.md) for the original two- and six-covariate cases.

## What carries over?

These endpoints have a special symmetry. Reversing both covariates complements each conditional probability. In the binary expansion with terms 1, A, B and AB, the constant is therefore ½ and the AB coefficient vanishes. This check preserves additive conditional means. A good result here gives little information about interactions, unequal category frequencies or more than two levels. For example, [fixed queries on ALARM](../networks/methods.csv) gave GFCM 163 rejections in 576 null calls at n = 500. Those queries differ in several ways.

We chose this comparison after seeing the original panel and used fresh simulations. All 20,000 calls completed. [Checks](summary.json) cover every dataset hash and independent numerical comparisons for all 4,000 marginal and 4,000 asymptotic G² p-values. The intervals for differences use 2,000 paired bootstrap samples without multiplicity adjustment. The results address null rejection only.
