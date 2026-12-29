# How KCI settings behave with many conditioning variables

[Follow-up study · Match the tuning budget to two other tests](../equal-tuning/README.md)

**A setting close to 5% Type I error in one model could be far from 5% in another.** With 100 conditioning variables, the balanced joint kernel and doubled Z bandwidth gave 4.50% on fresh linear Gaussian samples and 19.35% with curved conditional means. A causal-learn configuration gave 0.40% and 5.40%, respectively. Both results used 256 observations and exactly two active conditioning variables.

[Fresh replication](replication.csv) · [40 configurations](rates.csv) · [Paired differences](paired.csv) · [Development choices](selection.csv) · [GP pilot](gp.csv) · [Costs and warnings](cost.csv) · [Raw trials](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.1.0)

**Follow-up.** The two shared causes nearly cancel in this linear model. [Reversing one coefficient](../kci-controls/README.md) raised native rejection for Balanced KCI with doubled Z width and λ = 1 from 4.55% to 57.40% on a new set of paired nulls. The follow-up also repeats the [entire selection rule](../kci-controls/README.md#how-often-did-tuning-choose-the-same-setting) on the archived grid.

## Fresh replication

We first compared 40 settings on [existing paired samples](../challenge-v2/README.md). Two settings had exactly 12 rejections out of 240 in their respective null models. We chose them **after seeing those results**. We [fixed the replication design](https://github.com/snu-causality-lab/ci-test-benchmark/blob/9847ad5d7feed7e30326e79ede73c48b46e2c414/docs/kci-replication-plan.md) before drawing fresh samples. We included the original dense KCI and the two independently tuned choices. Every setting saw all 8,000 fresh datasets. All 40,000 calls completed.

Each entry is the native rejection rate, with no reference calibration. We used 2,000 null and 2,000 alternative datasets per model. The alternative correlates Gaussian innovations at 3/16 and leaves both conditional margins unchanged. **Bold** marks cells whose corresponding null rejection lies in the descriptive 2.5–7.5% band. A high rejection rate under the alternative can reflect poor Type I error control.

| Configuration | Linear Type I | Linear power | Curved Type I | Curved power |
| --- | ---: | ---: | ---: | ---: |
| Original dense median, λ = 0.001 | 100% | 100% | 100% | 100% |
| Balanced, λ = 1 | **5.55%** | **57.30%** | 22.85% | 80.65% |
| Z width ×2, λ = 0.1 | 0.40% | 19.95% | 8.60% | 55.90% |
| Balanced and Z width ×2, λ = 1 | **4.50%** | **54.25%** | 19.35% | 79.15% |
| Causal-learn, median XY | 0.40% | 25.50% | **5.40%** | **55.35%** |

- **Linear Gaussian.** The development choice, Balanced with λ = 1, rejected 111 of 2,000 nulls (95% interval 4.63–6.64%). The exploratory version with doubled Z width rejected 90 (3.68–5.50%). Both had median null-call times near 14 ms and peak worker RSS near 96 MiB.
- **Curved means.** The development choice, doubled Z width with λ = 0.1, rejected 172 nulls (7.45–9.91%). The exploratory causal-learn setting rejected 108 (4.49–6.48%). Its median null-call time was 53 ms and peak worker RSS was 106 MiB.
- **Using these results.** Across the five settings, none met the descriptive band in both models. The task of choosing a test for an unknown conditional mean remains open. These are paired simulations within two mechanisms. They do not establish error control on arbitrary high-dimensional data or during adaptive graph searches.

The [replication CSV](replication.csv) gives Wilson intervals, failure bounds, paired differences from the original dense setting, timings and memory. The [replication receipt](replication.json) records independent reconstruction of the draws and zero shared data hashes with the earlier screen.

## What changed in the 40-setting comparison?

[![Native Type I error for 40 KCI configurations in two mechanisms and four dimensions](size.svg)](size.svg)

Columns are the number of conditioning variables. The two active coordinates, X and Y stay fixed as independent nuisance coordinates enter. Each cell uses 240 null draws. The outlined setting in each column was chosen using separate development draws. The same observations are reused across settings. [Prespecified comparison](https://github.com/snu-causality-lab/ci-test-benchmark/blob/946d4ff359260571fa1e8a5a3aff275405c98541/docs/kci-dimension-plan.md) · [Exact settings](../../suites/kci-dimension.json)

| Label | Meaning |
| --- | --- |
| Median | Dense Gaussian kernels on standardized (X, Z), Y and Z. Each width is the square root of its median positive squared distance. |
| Z ×0.5, ×2 or ×4 | Multiply only the conditioning kernel width by the indicated factor. |
| Balanced | Use (X, Z/√d) for the joint kernel. Recompute its median width. The variance of the d scaled columns sums to one. |
| Balanced + Z ×2 | Use the balanced joint input and double the separate Z kernel width. |
| Ridge λ | Add λ to the diagonal of the unnormalized centered conditioning Gram. A penalty on average loss uses a different scale. |
| Gamma or spectral | Match two moments of the conditional reference distribution, or simulate a weighted sum of independent chi-squares using 999 draws and an inclusive add-one rank. Both use the same residualized statistic. |
| CL | Causal-learn 0.1.4.8 with its Gamma approximation. Median XY uses median widths on the joint (X, Z) and on Y, and the empirical width on Z. Median Z reverses that assignment. [Width conventions and code](../../extension/sensitivity.py) |

The six dense rules, three penalties and two null approximations give 36 combinations. Four additional causal-learn configurations use different preprocessing and kernel conventions. Differences between implementations can have several causes. For a comparison that changes just one factor, use the dense rows with the other factors fixed.

**Changing only the null approximation did little for the original high-dimensional configuration.** At d = 100, Gamma and spectral both rejected all 240 nulls in each mechanism. Keeping the median widths and increasing λ to 1 led to zero native rejections in both. At the larger penalty, changing the joint input to Balanced yielded 7.50% and 21.67%. Width and regularization choices can move error rates in either direction.

## Independent tuning and calibrated power

Each setting had the same development budget in datasets, with 160 null and 160 alternative draws, split equally between the stronger local and localized effects. Within each case we required complete responses and a development null rate in the band, then chose the highest pooled native power. Ties followed manifest order. This choice assumes access to labeled examples from the same mechanism. It does not minimize computation time.

| Model | d | Selected rule, Gamma | λ | Development Type I | Evaluation Type I | Calibrated Type I | Calibrated power |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Linear | 2 | Z ×4 | 1 | 7.50% | 10.42% | 3.33% | 55.83% |
| Linear | 20 | Balanced + Z ×2 | 0.1 | 5.63% | 8.33% | 5.42% | 55.00% |
| Linear | 50 | Balanced | 0.1 | 7.50% | 16.67% | 4.17% | 50.83% |
| Linear | 100 | Balanced | 1 | 5.00% | 7.50% | 3.75% | 52.92% |
| Curved | 2 | Z ×4 | 0.1 | 6.25% | 5.83% | 2.50% | 52.50% |
| Curved | 20 | Median | 1 | 5.00% | 8.75% | 3.75% | 54.58% |
| Curved | 50 | Z ×0.5 | 0.001 | 5.63% | 7.08% | 4.58% | 35.00% |
| Curved | 100 | Z ×2 | 0.1 | 6.88% | 8.75% | 2.92% | 35.42% |

Only three of the eight choices remained inside the native size band in the original evaluation. Each power entry above uses the stronger local effect and **an additional 240 matching reference nulls**. Calibration uses inclusive reference ranks. It measures separation given access to the simulated null distribution. Real applications may lack these reference datasets. [All three alternatives](rates.csv) · [Development costs](selection.csv)

[![Calibrated power at correlation three over the square root of sample size](power.svg)](power.svg)

For linear Gaussian samples with 100 conditioners, the selected setting increased calibrated power from 30.83% to 52.92% relative to the original configuration (paired difference +22.08 percentage points, 95% interval +7.50 to +34.17). For curved means, the selected setting changed it from 36.67% to 35.42% (−1.25 points, −12.08 to +17.50). The [paired table](paired.csv) also compares each spectral setting against its corresponding Gamma setting. Intervals use 2,000 paired resamples of evaluation draws and, for calibrated estimates, independent resamples of reference draws. They condition on the selected setting and are pointwise.

**Finite spectral resolution matters.** For the original kernels and ridge at d = 100, 129 of 240 linear reference p-values and 142 of 240 curved reference p-values were already at the Monte Carlo minimum of 0.001. Inclusive calibration could never reject at 5% in either case. This explains the two zero calibrated-power cells for that spectral setting. [Counts at the minimum](replication.json)

## GP pilot and computational cost

The separate [GP pilot](gp.csv) used causal-learn with empirical widths and GP fitting on the first 60 reference, null and stronger local draws per case. It ran 1,440 calls and reached the 60 CPU-second limit 12 times, all with 20 conditioning variables. We report rates among completed calls and bounds counting failed calls as either rejections or nonrejections. Missing reference responses disable calibrated rates. The pilot had fewer observations of each outcome and was excluded from development selection.

At d = 100 it rejected 54 of 60 linear nulls and 2 of 60 curved nulls. Median wall times were 10.89 and 12.92 seconds per null call, respectively, with peak worker RSS around 291 MiB. The small pilot does not support a general recommendation for GP fitting.

Each shard ran on one CPU with numerical threads limited to one. In the grid and replication, a fresh process handled each setting within a shard of 40 draws. GP processes handled ten calls. Wall time and CPU time exclude startup and data generation. Peak RSS includes inherited memory and earlier calls in that worker. [All resource measurements and warnings](cost.csv) · [Package versions and hashes](receipt.json)

## Reproduction

Use Linux, Python 3.11.18 and the [recorded backends](../../docs/reproduction.md#install-the-recorded-backends). Start from the [v2.1.0 source](https://github.com/snu-causality-lab/ci-test-benchmark/tree/v2.1.0) on a compute host. The [archive](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.1.0) contains the grid, GP and fresh replication CSVs with metadata. The replay checks its pinned SHA-256 before extraction.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download/v2.1.0
file=kci-dimension-v2.1.0.tar.gz
mkdir -p .runs/kci
curl -fL "$base/$file" -o ".runs/kci/$file"
python -m extension.replay_kci ".runs/kci/$file" .runs/kci/replay
```

To verify the older [v2.0.0 trials](../../docs/reproduction.md#replay-the-second-release) as well, append `--v2 .runs/v2/replay/raw/challenge-raw` to the last command and use a fresh destination. The [numerical replay](independent.json) reproduced all 9,600 original p-values exactly. It separately checked 288 Gamma and 288 spectral answers using an eigenbasis implementation, with no decision changes. An [independent aggregation](counts.json) verified all rate, selection, pilot and paired point estimates. The fresh samples were reconstructed from the equations and shared no data hashes with the original grid.

For new trials, set `work` to a fresh writable directory. Run each of the first three commands in a separate single-CPU Slurm array, using the indicated inclusive index ranges. Run the remaining commands once after all arrays finish. Fresh timings and timeouts may differ.

```bash
# Array 0–303
python extension/one_cpu.py -m extension.kci_dimension grid "$work/grid" "$SLURM_ARRAY_TASK_ID"
# Array 0–143
python extension/one_cpu.py -m extension.kci_dimension gp "$work/gp" "$SLURM_ARRAY_TASK_ID"
# Array 0–199
python extension/one_cpu.py -m extension.kci_replication "$work/replication" "$SLURM_ARRAY_TASK_ID"

python -m extension.kci_dimension_summary "$work/grid" "$work/gp" "$work/tables"
python -m extension.check_kci_dimension "$work/grid" "$work/numeric.json"
python -m extension.check_kci_tables "$work/grid" "$work/gp" "$work/tables" "$work/counts.json"
python -m extension.kci_replication_summary "$work/replication" "$work/grid" "$work/fresh"
python -m extension.plot_kci_dimension "$work/tables/rates.csv" "$work/figures"
```

[Kernel implementation](../../extension/kci_grid.py) · [Statistical analysis](../../extension/kci_inference.py) · [Original KCI study and bandwidth choices](../sensitivity/README.md#what-the-source-papers-tested) · [Method guide](../../docs/ci-tests/kci.md)
