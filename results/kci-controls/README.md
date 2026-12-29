# When common causes cancel or reinforce each other

The [comparison across six configurations](../kci-screen/README.md) covers every KCI setting with 6 to 18 rejections among 240 evaluation nulls in the earlier linear design with 100 conditioning variables.

[Four more tests on the same paired linear samples](../sign-extension/README.md) include OLS and kernel ridge GCM, RCoT and causal-learn KCI with empirical widths.

**One change in a linear Gaussian model moved the Type I error of a KCI setting from 4.55% to 57.40%.** The difference was 52.85 percentage points (paired 95% interval 50.45–55.10). Both models satisfy conditional independence. They differ in the sign of one coefficient.

[Design fixed before sampling](https://github.com/snu-causality-lab/ci-test-benchmark/blob/49579c24dc5688726552493d22197787068edcb4/docs/kci-controls-plan.md) · [Rates, intervals and costs](controls.csv) · [Paired differences](contrasts.csv) · [Repeated tuning](#how-often-did-tuning-choose-the-same-setting) · [Reproduction](#reproduction)

[![CI-null rejection across three designs, with the paired difference between the two linear designs](controls.svg)](controls.csv)

The [earlier dimension study](../challenge-v2/README.md#what-happens-if-we-ignore-z) uses near cancellation in each linear setting. Its unadjusted Fisher Z comparison provides context for interpreting performance on that design.

## What changed?

Each of 12,000 fresh datasets has 256 observations and 100 independent Gaussian covariates. Only the first two, A and B, affect the conditional means. In both linear models the mean of X is 0.6A − 0.3B. For Y we used two equations.

| Design | Mean of Y given Z | Marginal covariance under conditional independence |
| --- | --- | ---: |
| Cancellation | 0.3A + 0.5B | 0.18 − 0.15 = 0.03 |
| Reinforcement | 0.3A − 0.5B | 0.18 + 0.15 = 0.33 |

We used the same covariates and innovations in each pair. The sign change preserves the signal variance of each endpoint and the distribution of the residuals given Z. The separate [curved model](../../docs/kci-controls-plan.md) includes a shared interaction and changes more than one property. Each design has 2,000 null and 2,000 alternative draws. The alternative changes only the innovation correlation, from zero to 3/16.

We kept the [five KCI settings](../kci-dimension/README.md#fresh-replication) fixed. Each entry below gives **CI-null rejection / alternative rejection** at the native 5% threshold. High rejection under both hypotheses can make a test look powerful even when it gives many false positives.

| Configuration | Cancellation | Reinforcement | Curved |
| --- | ---: | ---: | ---: |
| KCI, median RBF, λ = 0.001 | 100% / 100% | 100% / 100% | 100% / 100% |
| KCI, Balanced, λ = 1 | 4.95% / 57.05% | 29.25% / 95.05% | 23.40% / 80.90% |
| KCI, Z width ×2, λ = 0.1 | 0.35% / 19.00% | 0.50% / 31.25% | 8.85% / 54.45% |
| KCI, Balanced and Z width ×2, λ = 1 | 4.55% / 53.60% | 57.40% / 99.40% | 19.60% / 80.00% |
| KCI, causal-learn median XY | 0.40% / 25.10% | 2.90% / 61.55% | 5.65% / 53.45% |
| Fisher Z, no conditioning | 6.75% / 71.35% | 97.35% / 100% | 41.10% / 95.55% |
| Fisher Z, two known causes | 5.05% / 85.70% | 5.05% / 85.70% | 40.45% / 96.25% |
| Fisher Z, all 100 covariates | 5.40% / 63.25% | 5.40% / 63.25% | 27.25% / 83.15% |

**Why include Fisher Z?** The unadjusted version tests zero marginal correlation, which is false even in the cancellation model. Its 6.75% rejection rate shows why a near-nominal result in that design alone provides little evidence of effective conditioning. The two-cause version knows which variables matter. Only the full version receives the same covariates as KCI. In the linear pair, subtracting B from Y leaves its residual unchanged whenever the regression includes B. Both adjusted versions made identical decisions on every paired draw. In the curved model, linear adjustment can leave a shared interaction in the residuals.

**What the KCI comparison establishes.** With Balanced input and doubled Z width, 1,081 pairs rejected only under reinforcement and 24 only under cancellation. With Balanced input and the original Z width the increase was 24.30 points (22.20–26.25). The causal-learn setting stayed below 5% in both linear designs, with very low rejection under cancellation. It uses median widths for the joint input and Y and an empirical width for Z. [Exact conventions](../kci-dimension/README.md#what-changed-in-the-40-setting-comparison)

None of the five KCI configurations fell inside the descriptive 2.5–7.5% band on all three designs. A rate below the band indicates conservatism. These results do not show that KCI ignores Z, identify a universal setting or measure graph recovery.

## How often did tuning choose the same setting?

We separately revisited the [archived 40-setting comparison](../kci-dimension/README.md#independent-tuning-and-calibrated-power). The 12,000 fresh datasets above never entered selection. We resampled the original development datasets 2,000 times per case, reran the full rule and independently resampled evaluation datasets. All settings shared indices within a split. Nested dimensions shared indices within each mechanism.

A candidate needed complete calls and 4–12 native rejections among 160 development nulls. We maximized rejection across 80 stronger local and 80 localized development alternatives. Ties followed manifest order. If none qualified, the original rule used median RBF with λ = 0.001. This procedure needs labeled simulations from the target mechanism.

| Model | Z columns | Original choice repeated | No candidate | Mean null rejection [central 95% range] | Null rate in band | Mean alternative rejection |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linear | 2 | 42.75% | 0% | 8.42% [3.75, 13.33] | 41.55% | 45.04% |
| Linear | 20 | 47.25% | 0% | 9.77% [4.58, 18.75] | 31.05% | 39.57% |
| Linear | 50 | 21.45% | 0% | 11.64% [5.41, 19.58] | 11.00% | 46.18% |
| Linear | 100 | 83.45% | 0.10% | 8.51% [3.75, 21.25] | 54.60% | 39.60% |
| Curved | 2 | 57.55% | 0.10% | 5.30% [2.50, 8.75] | 91.05% | 46.00% |
| Curved | 20 | 86.60% | 3.05% | 10.50% [5.42, 48.34] | 25.40% | 45.26% |
| Curved | 50 | 82.45% | 4.30% | 11.21% [2.92, 96.25] | 59.55% | 35.76% |
| Curved | 100 | 54.40% | 7.45% | 15.49% [3.75, 100] | 31.80% | 42.08% |

The last three columns vary both development and evaluation samples. Each evaluation split has 240 draws. The alternative column averages the stronger local and localized rejection rates equally. The [complete table](reselection.csv) also reports each alternative separately, including the weaker local effect. Its `evaluation` columns hold the original choice fixed, `selection` holds evaluation fixed and `joint` varies both. Ranges are empirical bootstrap percentiles. They describe resampling of these data, with no guarantee for new mechanisms.

**What happened when no candidate qualified?** In the curved model with 100 covariates, the original choice returned in 1,088 of 2,000 resamples. Another 149 had no eligible candidate. The fallback rejected every evaluation null in those 149 resamples. Mean null rejection was 8.69% when a candidate qualified and 15.49% overall. This breakdown by fallback status is a post hoc diagnostic. All primary estimates retain the original rule.

Three of eight original selections had evaluation null rates in the band. When we repeated both steps, the most frequent count was three (472 of 2,000 resamples). All eight qualified together in nine resamples. The eight cases share data across dimensions. [Distribution of counts](band-counts.csv) · [Selection frequencies for all 320 candidates across cases](selection-frequency.csv)

## Verification and cost

All 96,000 fresh calls completed. We checked all 12,000 data hashes against independent reconstruction and found no overlap with 12,160 grid or 8,000 previous replication datasets. A precision-matrix calculation checked all 36,000 Fisher Z answers. An eigenbasis implementation checked 72 dense KCI answers and an adapter check used the same causal-learn backend for 18 additional answers. All checked decisions agreed. A separate calculation rebuilt 48 rates with Wilson intervals, 58 paired point estimates and their discordant counts. We also reran all 16,000 bootstrap selections through the original scalar selector.

Each task used one CPU and one numerical thread. A new worker ran each setting within a block of 40 datasets. Wall and CPU times exclude startup and generation. Peak RSS includes earlier calls within the worker. [Rates and costs](controls.csv) include completion bounds. [Contrasts](contrasts.csv) subtract the right column from the left and use 2,000 paired percentile resamples for pointwise 95% intervals. Cases 0, 1 and 2 denote cancellation, reinforcement and curved means. A zero-width bootstrap interval occurs when all observed paired differences are identical.

[Run record](controls.json) · [Numerical checks](independent.json) · [Resampling record](reselection.json) · [Scalar replay](scalar.json)

## Reproduction

Use the [recorded Linux environment](../../docs/reproduction.md#install-the-recorded-backends) and the v2.2.0 source on a compute host. The replay checks both archive hashes before using their contents. It rebuilds the tables and figure, then runs the numerical and selection checks.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
url=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
mkdir -p .runs/controls
curl -fL "$url/v2.1.0/kci-dimension-v2.1.0.tar.gz" -o .runs/controls/grid.tar.gz
curl -fL "$url/v2.2.0/kci-controls-v2.2.0.tar.gz" -o .runs/controls/controls.tar.gz
python -m extension.replay_kci_controls replay .runs/controls/controls.tar.gz \
  .runs/controls/grid.tar.gz .runs/controls/replay
```

To generate new trials, set `work` to a fresh output directory. Run the first command as a one-CPU Slurm array with indices 0–299. Run the remaining commands once after completion. Set `prior` to the replay's `old` directory. Host names and measured resource costs may differ.

```bash
python extension/one_cpu.py -m extension.kci_controls "$work/raw" "$SLURM_ARRAY_TASK_ID"
python -m extension.kci_controls_summary "$work/raw" "$work/tables"
python -m extension.check_kci_controls "$work/raw" "$prior/grid" "$prior/replication" "$work/tables" "$work/check.json"
python -m extension.plot_kci_controls "$work/tables" "$work/controls.svg"
python -m extension.kci_reselection "$prior/grid" "$work/tuning"
python -m extension.check_kci_reselection "$prior/grid" "$work/tuning" "$work/scalar.json"
```

[Study manifest](../../suites/kci-controls.json) · [KCI method page](../../docs/ci-tests/kci.md) · [Trial archive](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.2.0) · [SHA-256](SHA256SUMS)
