# How much power did conservative KCI settings retain?

**15 of 22 KCI configurations had a 95% Wilson upper endpoint at or below 7.5% for Type I error in both linear designs. Of those 15, 12 had power of 0–0.30% in both designs.** The other three had power of 19.00–25.10% under cancellation and 30.70–61.55% under reinforcement.

[All 22 configurations](overview.csv) · [Counts, intervals and costs](rates.csv) · [Paired differences](contrasts.csv) · [Analysis plan](../../docs/kci-conservative-plan.md)

## What changed when we removed the lower cutoff?

The [earlier comparison](../kci-screen/README.md) included six settings that rejected 6–18 of 240 nulls in the [original linear screen](../kci-dimension/rates.csv). All six exceeded 7.5% under reinforcement. We added all 16 settings with fewer than six rejections. This retrospective expansion followed inspection of the grid and several sign comparisons.

Each dataset has 256 observations and 100 covariates. Reversing one coefficient changes the marginal covariance from 0.03 to 0.33 while keeping the covariates and innovations fixed within each pair. For each sign we used 2,000 null datasets and 2,000 separate alternatives with innovation correlation +3/16. All tests used their own p-values at 5%.

## Type I error and power on the same draws

Type I error columns show the observed percentage and the **upper endpoint** of its two-sided 95% Wilson interval in parentheses. All intervals are pointwise. The first three rows are the settings described above. The final two provide context on the same draws.

| Configuration | Cancellation<br>Type I (upper) | Cancellation<br>power | Reinforcement<br>Type I (upper) | Reinforcement<br>power |
| --- | ---: | ---: | ---: | ---: |
| Z width ×2, ridge 0.1, Gamma | 0.35% (0.72%) | 19.00% | 0.50% (0.92%) | 31.25% |
| Z width ×2, ridge 0.1, spectral | 0.35% (0.72%) | 19.00% | 0.40% (0.79%) | 30.70% |
| causal-learn KCI, median XY | 0.40% (0.79%) | 25.10% | 2.90% (3.73%) | 61.55% |
| causal-learn KCI, empirical | 0.65% (1.11%) | 46.30% | 7.15% (8.36%) | 81.75% |
| [Fisher Z with all covariates](../kci-controls/controls.csv) | 5.40% (6.48%) | 63.25% | 5.40% (6.48%) | 63.25% |

**Empirical KCI illustrates why the interval matters.** Its observed 7.15% under reinforcement was below 7.5%, but its upper endpoint was 8.36%. The different null rejection rates also limit direct comparisons of power.

**Median XY was sensitive to the design.** It uses median widths for the joint (X, Z) and Y kernels and an empirical width for Z. Under reinforcement its power rose by 36.45 percentage points (paired 95% interval 34.35–38.55) and its null rejection rose by 2.50 points (1.75–3.30). With just 20 covariates in the [earlier grid](../kci-dimension/rates.csv), it rejected 50/240 linear nulls (20.83%) and 52/240 curved nulls (21.67%). The results at 100 covariates offer no general assurance of error control.

## Does low native power imply poor separation?

The distinction matters for `narrow_0.001_gamma`. Its native power was 0.05% and 0.30%. [Calibrating on separate null draws](../kci-rank-transfer/README.md) from each design raised the two estimates to 50.10% and 61.35%. Applying the cancellation cutoff under reinforcement raised Type I error to 15.1%.

## Reproduction

All 176,000 calls completed. The [run record](summary.json) covers 8,000 datasets, comparisons with 32,000 archived v2.2.0 answers and 24,000 v2.5.0 answers, and 88 numerical probes. See the [v2.6.0 trial archives](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.6.0) and [replay instructions](../../docs/diagnostics-replay.md).
