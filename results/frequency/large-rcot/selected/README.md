# Does RCoT outperform a separately tuned marginal screen at n = 1,024?

**The answer depends on how the marginal threshold is chosen.** At frequency 1.6 and a common α = .05, continuing after HSIC with 100-feature RCoT increased mean adjacency F1 from .6540 to .9247. Selecting a threshold for HSIC alone on 24 labeled training graphs raised its evaluation F1 to .9459. The selected rule retained only numerical zeros. Use this result to diagnose sensitivity to the baseline. **A computed p-value of zero depends on the implementation and its numerical precision.**

## What did the original grid select?

On the [17-cutoff grid](thresholds.csv), zero maximized training F1 in the original split and all 4,000 training resamples. On 48 evaluation graphs that rule retained 1,389 of 1,418 true edges and 138 false ones. The table compares fixed PC-Stable searches against this selected screen on the same graphs. F1 weights graphs equally. Intervals cover eight paired differences simultaneously.

| Procedure | α | Mean F1 | Difference from selected HSIC [95% interval] |
| --- | ---: | ---: | ---: |
| RCoT 25 | .05 | .9195 | −.0264 [−.0408, −.0119] |
| RCoT 25 | .10 | .9289 | −.0170 [−.0316, −.0024] |
| RCoT 100 | .05 | .9247 | −.0211 [−.0366, −.0057] |
| RCoT 100 | .10 | .9405 | −.0054 [−.0205, +.0098] |
| Kernel ridge GCM .001 | .05 | .7671 | −.1788 [−.1974, −.1602] |
| Kernel ridge GCM .001 | .10 | .7782 | −.1677 [−.1849, −.1504] |
| Empirical KCI | .05 | .9794 | +.0336 [+.0240, +.0432] |
| Empirical KCI | .10 | .9679 | +.0221 [+.0129, +.0312] |

[All paired differences and win counts](contrasts.csv). The interval for RCoT 100 at .10 permits gains and losses. These comparisons examine one graph model at one frequency. A good marginal screen can still retain associations through a shared parent.

## What if every candidate threshold must be positive?

After seeing the zero selection, we repeated selection on the [16 positive candidates](positive.csv). The smallest, $10^{-10}$, won in the sample and every resample. It gave evaluation F1 .9171. With 100 features at .10, the RCoT difference became +.0234 [+.0062, +.0406]. The other three RCoT intervals included zero. Empirical KCI scored higher and GCM lower at both thresholds. [Eight sensitivity comparisons](positive-contrasts.csv) use a separate simultaneous correction.

Both choices lie at the edge of the grid. The positive grid still accepts numerical zeros. A [follow-up with the gamma survival function](../tail/README.md) removed all numerical zeros, reproduced the decisions on this positive grid and reached .9454 after extending the grid.

## What the baseline gets to see

This [retrospective comparison](../../../../docs/large-hsic-plan.md) uses the [same grid as at n = 256](../../baseline/lower/README.md). The graph identities and small samples stay fixed. Each training sample now includes 768 additional rows. For each training graph we computed all 190 marginal HSIC p-values once. An edge survives at a cutoff if its p-value is at most that cutoff. Zero is included to diagnose numerical saturation. The first maximum of mean training adjacency F1 breaks ties. The [threshold table](thresholds.csv) shows all candidates in that order.

We kept all 48 evaluation graphs out of the numerical selection. Their outcomes were known when we designed this comparison. HSIC receives labeled graphs for choosing its cutoff. The eight PC-Stable settings use their fixed thresholds without this information. This is a comparison with a supervised choice of marginal baseline. The [original shared-threshold comparison](../README.md) isolates the change from continuing after marginal screening. Neither design assesses orientation or the validity of individual conditional p-values.

In each of 4,000 bootstrap draws, resample graphs within the sparse and dense groups separately for training and evaluation. Repeat threshold selection on the training draw and compare all procedures on the same evaluation draw. The critical value is the 95th percentile of the largest absolute standardized deviation across eight differences. The resulting intervals have approximate simultaneous 95% coverage under graph resampling. They do not account for the choice of graph model, frequency or method set.

## Reproduce

Use the [single-CPU environment](../../../../docs/reproduction.md#fresh-trials-for-the-paired-studies). Run one [training job](../../../../extension/large_hsic.py) per index from 0 through 23. Then use the [analysis](../../../../extension/large_hsic_summary.py) to combine those outputs with the [archived evaluation searches](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.11.0) and the [verified search table](../trials.csv).

```bash
ci_trial extension.large_hsic "$work/hsic-training" "$index"
# After all training jobs finish
ref="$archives/size-graph-v2.11.0.tar.gz"
ci_trial extension.large_hsic_summary "$work/hsic-training" "$ref" "$work/hsic-summary" \
    --pack "$work/hsic-training.tar.gz"
ci_trial extension.large_hsic_summary "$work/hsic-training.tar.gz" "$ref" "$work/hsic-check" \
    --verify-dir "$work/hsic-summary"
```

The [record](summary.json) identifies the original training archive on the compute cluster. The verifier reconstructs the training samples, repeats one HSIC call per graph and checks the evaluation decisions across all 17 cutoffs for the 192 original KCI and GCM searches. [Training resources](costs.csv) vary on a new run. The [per-graph results](graphs.csv) give F1 and edge counts for both splits.
