# Is a large change hidden by a near-nominal first rate?

**The screen misses the largest increase.** At 100 covariates, Tetrad FFCI rose from 9.20% to 71.10% and causal-learn RCoT from 20.40% to 48.55%. In both cases near cancellation already exposed excess rejection. [Full heat map](../sign-defaults/README.md)

Changing one coefficient raises the [marginal covariance](../../docs/sign-dimensions-plan.md#design) from 0.03 to 0.33 while preserving conditional independence. In [22 of 45 configuration and dimension pairs](pairs.csv), native null rejection was 2.5–7.5% under near cancellation. Five were balanced KCI. Of these, three exceeded 10% under reinforcement, at 20, 50 and 100 covariates.

## Which other comparisons qualified?

Six of the other eight configurations contributed 17 eligible pairs. Empirical KCI and GFCM contributed none.

| Eligible pairs | Configurations | What happened under reinforcement |
| ---: | --- | --- |
| 8 | Fisher Z at all five dimensions and OLS GCM at 2, 3 and 20 | [No decisions changed](../sign-dimensions/contrasts.csv). Changing Y by a column of Z [leaves the linear residuals unchanged](../sign-extension/README.md#what-changed) up to rounding. |
| 6 | Kernel ridge GCM and FFCI at 2 and 3, RCoT and median XY KCI at 2 | The largest absolute change was 0.65 percentage points. |
| 3 | Kernel ridge GCM at 20 and 50, median XY KCI at 50 | All three exceeded 7.5%. Rates rose from 7.30% to 7.55%, 7.05% to 8.45% and 7.25% to 9.60%, respectively. |

Of these 17 pairs, only the last three could reveal a sign effect at 20 or more covariates. None exceeded 10%. The panel also mixes selection procedures. [Two KCI configurations](../../docs/kci-replication-plan.md) drew attention after 12 rejections in 240 earlier nulls, balanced KCI on the linear design and median XY on the curved design. We used [fixed settings for GCM and RCoT](../../docs/sign-extension-plan.md) and [defaults for GFCM and FFCI](../sign-defaults/README.md). These counts cannot establish which method is safer after tuning. The [matched four-setting study](../paired-grid/README.md) shows the same pattern for a selected GCM setting at d = 20.

At two or three covariates the largest absolute change across all nine configurations was 0.80 percentage points. The [frequency comparison](../frequency/README.md) conditions on at most three variables. The high-dimensional examples do not establish a loss in graph recovery there.

## Sensitivity to the cutoffs

Each count describes configuration and dimension pairs. Every row reuses the same samples. No frequency here estimates the prevalence of a problem among CI tests. We chose the central rule after reviewing the first seven configurations and before running GFCM and FFCI. The remaining cutoffs are exploratory.

| Rejection near cancellation | Eligible out of 45 | Reinforcement above 7.5% | Above 10% | Above 15% |
| --- | ---: | ---: | ---: | ---: |
| 2.5%–7.5% | 22 | 6 | **3** | 2 |
| 2%–8% | 25 | 9 | 4 | 2 |
| 1%–9% | 28 | 12 | 6 | 4 |

The 2%–8% range adds empirical causal-learn KCI at d = 50 to the middle column of thresholds (7.65% → 10.80%). The 1%–9% range also adds FFCI at d = 20 and 50. These changes illustrate why a binary classification can conceal the severity of a problem.

## Monte Carlo uncertainty

For the 90 reported rates we computed two-sided exact binomial intervals using an error probability of .05/90 per interval. This Bonferroni calculation allows dependence between estimates. For a fixed list of comparisons it targets simultaneous coverage of at least 95%. It does not account for selecting this panel from earlier studies. Two comparisons, both balanced KCI, have the entire cancellation interval in 2.5%–7.5% and the lower bound under reinforcement above 10%.

| Conditioning dimension | Balanced KCI cancellation interval | Lower limit under reinforcement |
| --- | ---: | ---: |
| 20 | 2.69%–5.79% | 8.50% |
| 50 | 2.61%–5.68% | 27.78% |
| 100 | 3.10%–6.38% | 53.53% |

[All decisions and bounds](pairs.csv) · [Cutoffs and configurations](thresholds.csv) · [Plan for additional defaults](../../docs/sign-defaults-plan.md) · [GP KCI at one dimension only](../gp-sign/README.md)

## Reproduction

First check the [seven original configurations](../../docs/comparison-replay.md) and [two defaults](../sign-defaults/README.md). The [screening script](../../extension/paired_screen.py) checks the published rate tables and plans. From the repository root run

```bash
python -m extension.paired_screen "$work/screen"
cmp "$work/screen/pairs.csv" results/paired-screen/pairs.csv
cmp "$work/screen/thresholds.csv" results/paired-screen/thresholds.csv
```

The [release checksums](SHA256SUMS) cover the additional GFCM, FFCI and GP trials and the [graph searches](../frequency/README.md). GP fitting was studied only at d = 3 here and is outside the 45 comparisons.
