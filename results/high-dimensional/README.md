# Which tests kept null rejection low across two designs?

**No general recommendation emerged.** At 20 and 50 covariates, none of the seven configurations below met both limits. At 100, only causal-learn KCI with median XY widths met them. Many other KCI settings rarely rejected even under an alternative.

## Seven configurations at three dimensions

Each entry gives **reinforcement / curved** native rejection percentages at nominal 5%. The linear model has two reinforcing common causes. The curved model has nonlinear conditional means and a shared interaction. Both satisfy conditional independence. Each sample has 256 observations, two active covariates and d − 2 irrelevant ones.

| Configuration | d = 20 | d = 50 | d = 100 |
| --- | ---: | ---: | ---: |
| Fisher Z with all covariates | 5.15 / 40.00 | 4.95 / 34.17 | 5.40 / 27.08 |
| OLS GCM | 6.00 / 42.50 | 7.70 / 37.92 | 13.10 / 39.17 |
| Kernel ridge GCM | 7.55 / 20.00 | 8.45 / 33.33 | 14.65 / 36.67 |
| RCoT | 18.70 / 27.50 | 27.55 / 32.08 | 48.55 / 36.25 |
| Balanced KCI, Z width ×2, ridge 1, Gamma | 10.75 / 19.58 | 31.30 / 17.50 | 57.40 / 16.67 |
| Empirical causal-learn KCI | 20.05 / 21.67 | 10.80 / 24.58 | 7.15 / 12.08 |
| Causal-learn KCI, median XY | 21.55 / 21.67 | 9.60 / 20.00 | **2.90 / 5.00** |

Bold requires the upper endpoint of each two-sided 95% Wilson interval to be at most 10%. This retrospective rule tolerates twice the nominal size and has no lower limit. The intervals are pointwise and do not adjust for selection.

The [counts and limits](bounds.csv) use 2,000 [reinforcement draws](../sign-dimensions/rates.csv) and 240 separate curved draws per dimension. The [original panel](../challenge-v2/rates.csv) and [KCI comparison](../kci-dimension/rates.csv) share the same curved draws. We computed a Wilson interval for each design separately.

**Why dimension matters.** Median XY sets median widths for (X, Z) and Y and uses an empirical width for Z. At d = 100 the upper endpoints were 3.73% and 8.53%. In a [separate 2,000-draw curved replication](../kci-controls/controls.csv), it rejected 113 nulls (5.65%, upper endpoint 6.75%). At d = 20 it rejected more than one in five under both designs.

**Missing comparisons.** We kept the seven configurations shared across all three dimensions in these studies. The [GFCM and FFCI follow-up](../sign-defaults/README.md) lacks the corresponding curved rates. Dense median KCI with ridge .001 lacks reinforcement results at d = 20 and 50 here. Its [curved rates](../challenge-v2/rates.csv) alone were 51.67%, 96.25% and 100%. At d = 100, [all 2,000 reinforcement draws](../kci-controls/controls.csv) also led to rejection. Across the [four settings per method](../paired-grid/README.md), only median XY at d = 100 met both limits in the 36 comparisons. The configurations overlap with this table. The rows labeled `equal_grid` in the CSV use curved draws from the [equal tuning comparison](../equal-tuning/rates.csv).

## Why low rejection alone is insufficient

At d = 100 we also checked the [22 KCI settings](../kci-conservative/overview.csv) selected for at most 7.5% observed rejection in an earlier near-cancellation study. This set overlaps the seven above. Thirteen met both upper limits. Twelve of the thirteen had at most 0.30% native power under either sign with innovation correlation +3/16. Median XY had 25.10% power under near cancellation and 61.55% under reinforcement. These linear alternatives say little about power after nonlinear adjustment.

## Reproduction

From the repository root, write the [comparison](../../extension/high_dimensional.py) to a new file in a working directory. The script checks the source table digests and uses published rejection counts or the corresponding unrounded rates. It runs no CI tests.

```bash
python -m extension.high_dimensional "$work/bounds.csv"
cmp "$work/bounds.csv" results/high-dimensional/bounds.csv
```
