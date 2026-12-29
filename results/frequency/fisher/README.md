# How competitive is Fisher Z after HSIC screening?

**At ω = 0.4, the data leave the ordering of kernel ridge GCM and Fisher Z uncertain.** GCM led empirical KCI in the [original comparison](../README.md), but its mean adjacency F1 exceeded Fisher Z by only .004 [−.007, +.028]. At ω = 0.8 and 1.6, both GCM and KCI outscored Fisher Z.

## Adjacency recovery

We used the same 72 DAGs, coefficients and innovations across three sine frequencies, with 256 observations on 20 nodes. For each method and frequency we chose α from six values by mean adjacency F1 on 24 training graphs. The table reports mean adjacency F1 on the other 48 graphs. Pointwise 95% percentile intervals use 4,000 paired resamples of whole graphs within density, repeating selection.

| ω | Selected α, Fisher Z / GCM / KCI | Fisher Z | GCM | KCI | GCM minus Fisher Z | KCI minus Fisher Z |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.4 | .10 / .20 / .10 | .866 | .869 | .832 | +.004 [−.007, +.028] | −.033 [−.047, +.003] |
| 0.8 | .10 / .10 / .10 | .879 | .903 | .912 | +.024 [+.010, +.032] | +.034 [+.014, +.044] |
| 1.6 | .10 / .30 / .10 | .574 | .629 | .906 | +.056 [+.031, +.072] | +.333 [+.305, +.352] |

Different thresholds can change the initial HSIC decisions. With α fixed at .10 throughout, GCM minus Fisher Z at ω = 0.4 was −.004 [−.013, +.005]. The choice of outcome also matters. For unshielded collider F1 at the selected thresholds, GCM led Fisher Z by .024 [+.008, +.055] at this frequency.

[All fixed thresholds](fixed.csv) · [Selected thresholds and costs](selection.csv) · [Selection frequencies](frequencies.csv) · [All paired intervals](contrasts.csv)

## Interpretation and cost

All three procedures use HSIC for marginal tests. At positive orders through three, [raw Fisher Z](../../../docs/ci-tests/fisher-z.md) adjusts for every conditioning variable by linear regression with an intercept, without rank transformation or regularization. Partial correlation need not characterize conditional independence in these nonlinear models. Graph recovery alone cannot establish valid p-values. We knew the earlier KCI and GCM results when we [specified this comparison](../../../docs/frequency-fisher-plan.md).

At ω = 0.4, median CPU times per evaluation search were 2.48 seconds for Fisher Z, 3.25 for GCM and 26.27 for KCI. Median wall times were 13.65, 4.32 and 32.84 seconds, respectively. Fisher Z ran in a separate batch. Node load can affect elapsed times. All timings include HSIC screening.

## Reproduction

All [1,296 searches](trials.csv) completed. The [replay](../../../extension/frequency_fisher_summary.py) checked 246,240 marginal answers against the archived HSIC queries and recomputed 1,991,090 Fisher Z answers using inverse correlation matrices. The p-values agreed within 10⁻¹² and 10⁻¹⁰, respectively. Every decision agreed. All 216 overlapping search scores matched the [earlier study](../../common-hsic/README.md). [Run record](summary.json)

[Replay the archives](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) using [fisher-v2.10.0.tar.gz](../../paired-grid/SHA256SUMS) and [frequency-v2.9.0.tar.gz](../SHA256SUMS). For new measurements, follow the [fresh trial setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies). Run the first command once per index from 0 through 215 and the second once after all tasks finish.

```bash
ci_trial extension.frequency_fisher "$work/fisher-raw" "$index"
ci_trial extension.frequency_fisher_summary "$work/fisher-raw" "$work/fisher" \
  --reference "$PWD/.runs/paired-replay/archives/frequency-v2.9.0.tar.gz" --pack "$work/fisher.tar.gz"
```
