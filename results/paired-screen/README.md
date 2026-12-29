# Is a large change hidden by a near-nominal first rate?

**Three of 45 comparisons passed the descriptive rule.** Of nine configurations at five dimensions, 22 had native null rejection between 2.5% and 7.5% inclusive under near cancellation. Three of those exceeded 10% under reinforcement. All three were the same implementation of balanced KCI at 20, 50 and 100 covariates.

**What happened in the remaining eight configurations?** Six contributed 17 eligible pairs. None of the 17 exceeded 10% under reinforcement. The largest rate was 9.60% for causal-learn KCI with median XY at d = 50. Empirical KCI and GFCM contributed no eligible pairs. A configuration that always misses the first range cannot demonstrate a hidden increase under this rule.

At d = 2 or 3 the largest absolute change across all nine configurations was 0.80 percentage points. The [frequency comparison](../frequency/README.md) conditions on at most three variables. The high-dimensional examples support testing a method on paired nulls. These examples do not establish a loss in graph recovery.

**The largest observed increase was outside that rule.** At 100 covariates, Tetrad FFCI rose from 9.20% to 71.10%. Near cancellation had already exposed excess rejection. Causal-learn RCoT rose from 20.40% to 48.55%. The [full heat map](../sign-defaults/README.md) shows the levels as well as the changes.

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
