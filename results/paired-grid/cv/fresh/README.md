# Does the sign effect repeat with new samples and folds?

**Yes. With 50 covariates, cross-validated kernel ridge GCM rejected 5.35% of true nulls under near cancellation and 17.15% under reinforcement.** The increase was 11.80 percentage points [pointwise 95% interval 10.30, 13.40]. The [earlier increase](../README.md#native-type-i-error-at-nominal-5) was 13.00 points on different samples. Fisher Z made the same decision within every fresh pair.

In a [retrospective check](swap/README.md), using the same Y penalty for both signs within each pair left an increase of 12.7 points with the first sign’s choice and 11.8 with the second’s.

## Native Type I error at 5%

Each rate uses 2,000 fresh datasets. Brackets give simultaneous 95% intervals in percent, using exact binomial intervals with Bonferroni correction across the four rates.

| Test | Near cancellation | Reinforcement |
| --- | ---: | ---: |
| Kernel ridge GCM, five-fold CV | 107/2,000 · 5.35% [4.17, 6.74] | 343/2,000 · 17.15% [15.10, 19.35] |
| Fisher Z | 94/2,000 · 4.70% [3.60, 6.01] | 94/2,000 · 4.70% [3.60, 6.01] |

GCM rejected only under reinforcement in 262 pairs and only under near cancellation in 26. The [interval for the change](contrasts.csv) uses 2,000 bootstrap resamples of whole pairs. The simultaneous lower limit for the reinforcement rate exceeded 10%. A rate close to 5% under one sign therefore gave little assurance of size control under the other. This replication concerns two linear Gaussian nulls at one dimension. It does not measure power or graph recovery.

## Design

We chose 50 conditioning variables after inspecting [the original comparison](../README.md). The [replication plan](../../../../docs/fresh-sign-plan.md) fixes this one dimension, n = 256 and 2,000 new pairs. We generated fresh covariates, Gaussian errors and five-fold assignments. Within each pair, both tests used identical data. The two signs used the same folds.

Only the first two covariates, A and B, affect the endpoints. Independent standard Gaussian errors U and V make both conditional nulls true.

$$
X = 0.6A - 0.3B + U, \qquad
Y = 0.3A \pm 0.5B + V.
$$

Changing the plus sign to minus raises marginal covariance from .03 to .33. Kernel ridge GCM selects [one penalty for each endpoint](../README.md#what-changed) by prediction error, then refits on every row. Fisher Z uses all 50 covariates. In exact arithmetic, regressing Y on those covariates leaves the same residuals under either sign because the change lies in their linear span.

## Costs and checks

All [8,000 calls](summary.json) completed without recorded warnings. Median CPU time per call was about 25.6 ms for GCM and 1.1 ms for Fisher Z under either sign. Peak worker memory reached 88.1 MiB. Each worker ran both tests. [Rates, intervals and costs](rates.csv) · [Selected penalties](choices.csv)

The [replay](../../../../extension/fresh_sign_summary.py) reconstructs every sample and fold seed, checks each penalty choice against its prediction losses and verifies the X fit across signs. Independent calculations matched all 4,000 Fisher Z p-values using precision matrices and six GCM p-values using kernel systems with explicit intercepts.

## Reproduction

Use the [single-CPU setup](../../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and the [release checksums](../../../frequency/monotone/SHA256SUMS). This part of the [combined replay](../../../../docs/reproduction.md#replay-the-alternative-mechanisms) requires only the fresh sample archive.

```bash
mkdir -p "$work"
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download/v2.17.0
archive=fresh-sign-v2.17.0.tar.gz
curl -fL "$base/$archive" -o "$work/$archive"
ci_trial extension.fresh_sign_summary "$work/$archive" "$work/fresh-sign-replay" \
    --verify-dir results/paired-grid/cv/fresh
```

For new measurements, run the first command once per index from 0 through 79 and the second once after all 80 blocks complete.

```bash
ci_trial extension.fresh_sign "$work/fresh-sign-raw" "$index"
ci_trial extension.fresh_sign_summary "$work/fresh-sign-raw" "$work/fresh-sign-table" \
    --pack "$work/fresh-sign.tar.gz"
```
