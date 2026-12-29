# Does zero calibrated power mean no discrimination?

**All four local KDE CRT settings had zero calibrated size and power under inclusive ranks.** With 199 resamples, the smallest p-value is .005. This value fills at least 146 of the 1,000 reference positions in each setting. Randomizing the rank at ties reveals some discrimination for the positive alternatives. Negative alternatives still have lower estimated rejection than the null.

The table shows the expected percentage of rejections under random tie breaking at n = 256, frequency 1.6 and three covariates. Native null rejection ranges from 42.7% to 60.5%. The comparison needs independent null simulations matched to the design.

| CRT exponent | Reference at .005 | Null | Corr. +.20 | Corr. −.20 | Direct +.55 | Direct −.55 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| .3 | 146 | 5.54 | 21.63 | 2.11 | 15.51 | 3.47 |
| .5 | 158 | 5.72 | 20.25 | 2.01 | 14.09 | 3.02 |
| .7 | 180 | 5.36 | 19.01 | 2.15 | 13.81 | 3.37 |
| .9 | 227 | 4.96 | 15.66 | 2.06 | 12.46 | 2.59 |

Across [all 25 settings](rates.csv), 20 had no ties between evaluation values and the cutoff. For [WGCM](../weighted/README.md), expected rejection changed by at most 0.54 percentage points. We retain inclusive ranks for the [primary analysis](../direct/README.md).

## How ties change a rejection

With 1,000 independent reference nulls, the original rule rejects if the new p-value falls strictly below the 50th smallest reference value. That rule gives every tie the last possible rank. As a sensitivity analysis, insert a tied observation uniformly among the possible ranks. At the boundary, let $L$ count reference p-values strictly below it and $E$ count those equal to it. The new observation occupies one of ranks $L+1$ through $L+E+1$. The fraction of positions that reject is $(50-L)/(E+1)$. Values strictly below or above the boundary retain their decisions.

With exchangeable null scores, averaging over new reference sets and a new evaluation observation gives a rejection probability of 50/1,001. The realized null rate using one reference set can differ. This calculation differs from [matching exactly 5% within a reference sample](../../networks/rank-calibration/README.md).

For the CRT with exponent .5, each p-value of .005 receives weight 50/159. On the positive correlation alternative, 322 of 500 evaluations hit the minimum. The conditional expected rejection rate is therefore $(322/500)(50/159)$. The [intervals](rates.csv) multiply exact Clopper–Pearson limits for the chance of hitting the minimum by the fixed weight, with a Bonferroni correction across 20 CRT cells. They cover the expected rates conditional on the observed reference set. They omit variation from estimating another reference set or actually drawing random ranks.

## Reproduce the comparison

The [analysis](../../../extension/parent_ties.py) checks the original 250 rejection counts and the boundary counts for all 125 calibrated estimates. Use [the trial environment](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies). Put the four archives in one directory and compare their hashes to the [record](summary.json).

```bash
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
mkdir -p "$archives"
for name in shared-parent-v2.13.0 gp-parent-v2.14.0 direct-parent-v2.17.0 weighted-parent-v2.18.0
do
    curl -fL "$base/v${name##*-v}/$name.tar.gz" -o "$archives/$name.tar.gz"
done
ci_trial extension.parent_ties "$archives" "$work/ties" --verify-dir results/shared-parent/ties
```
