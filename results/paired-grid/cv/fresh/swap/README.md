# Does reselecting the penalty explain the increase in GCM rejections?

**The increase persisted under both penalty choices.** On [2,000 paired nulls](../README.md) at n = 256 with 50 covariates, the selected Y penalty changed in 586 pairs. Applying the same choice across both signs within each pair still raised rejection by at least 11.8 percentage points in the sample.

| Source for the Y penalty | Near cancellation | Reinforcement | Paired change in percentage points [pointwise 95% interval] |
| --- | ---: | ---: | ---: |
| Each response selects its own | 5.35% | 17.15% | +11.80 [10.30, 13.40] |
| Near cancellation | 5.35% | 18.05% | +12.70 [11.15, 14.30] |
| Reinforcement | 5.35% | 17.15% | +11.80 [10.30, 13.40] |

Switching the penalty changed 16 decisions under near cancellation and 96 under reinforcement. Equal rejection rates can conceal changes in individual decisions. Averaged over both responses, switching from the first sign's penalty to the second's changed rejection by −0.45 points [−0.98, +0.08]. This interval includes zero.

## What changes when the response changes?

Let $D_{ij}$ be a binary rejection on the sample with sign $i$, using the penalty selected on sign $j$ within the same pair. The X response and its selected penalty agree for every pair. We recompute both regressions on all rows for each combination. Here 0 denotes near cancellation and 1 denotes reinforcement.

* The original contrast is the mean of $D_{11}-D_{00}$.
* The two fixed-choice contrasts average $D_{1j}-D_{0j}$ separately for each $j$.
* Subtracting the mean of the fixed-choice contrasts from the original gives the average change from switching penalties within each response, $[(D_{01}-D_{00})+(D_{11}-D_{10})]/2$.

This decomposition gives both paths equal weight. The transferred penalties still depend on the same random innovations. It is a retrospective diagnostic, with no general identification claim about the causes of rejection. Each [interval](changes.csv) uses percentiles over 2,000 bootstrap resamples of 2,000 intact pairs, conditional on this design. The columns in [rates.csv](rates.csv) include the count of decisions that changed relative to each original fit.

## Replay

Follow the [archive setup](../README.md) and use a new output directory. The [analysis](../../../../../extension/penalty_swap.py) checks every original GCM p-value within $10^{-9}$ and every original decision exactly before summarizing all 8,000 refits. The [record](summary.json) identifies the input, code and tables.

```bash
ci_trial extension.penalty_swap "$work/$archive" "$work/swap" \
    --verify-dir results/paired-grid/cv/fresh/swap
```
