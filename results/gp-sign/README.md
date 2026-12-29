# Does GP fitting help on the same low-dimensional nulls?

**With three covariates, GP KCI rejected 5.20% and 4.75% of the two nulls.** Empirical causal-learn KCI rejected 12.40% and 12.95% on the same samples. GP fitting is a candidate for an occasional query in this setting when its cost is acceptable. Both designs are linear Gaussian, where [Fisher Z also rejected 4.90% under either sign](../sign-dimensions/README.md).

| Linear Gaussian null | GP KCI, rejections | GP KCI, 95% Wilson interval | Empirical KCI | GP minus empirical, points [95% paired interval] |
| --- | ---: | ---: | ---: | ---: |
| Near cancellation | 104 / 2,000 | 4.31%–6.26% | 248 / 2,000 | −7.20 [−8.60, −5.85] |
| Reinforcement | 95 / 2,000 | 3.90%–5.77% | 259 / 2,000 | −8.20 [−9.55, −6.85] |

The change within GP KCI was −0.45 percentage points [−1.40, +0.55]. Of the 2,000 pairs, 49 rejected only under reinforcement and 58 only under near cancellation. We used the same 2,000 resamples of replicate IDs for all three differences.

**Cost and numerical behavior.** All 4,000 GP calls returned a p-value within the 60 CPU second budget. Median elapsed time was 3.42 and 3.41 seconds, versus about 46 ms for empirical KCI in the [earlier run](../sign-dimensions/rates.csv). Peak worker memory was 178 MiB for GP and 97 MiB for empirical KCI. The two configurations ran in separate batches. GP fits issued convergence warnings on **2,072 calls**. The rates include all of them. A returned p-value alone does not establish optimizer convergence.

**Scope.** We selected this dimension after seeing results for other configurations. These 4,000 datasets were already used for the comparison of signs. They measure size on fixed queries. An [earlier pilot](../kci-dimension/gp.csv) showed high rejection at 20 and 50 covariates. For power on other alternatives see the [sensitivity study](../sensitivity/README.md#which-kci-bandwidth-mattered).

[Design](../../docs/gp-sign-plan.md) · [Rates, warnings and resources](rates.csv) · [Paired results](contrasts.csv) · [Run record](summary.json) · [Archive checksum](SHA256SUMS)

## Reproduction

Use the [recorded Linux environment](../../docs/reproduction.md#install-the-recorded-backends), a fresh working directory, one logical CPU per task and a single numerical thread. The summary checks the earlier archive, regenerates all sample identifiers, checks GP outcomes and seeds, and compares three regenerated files with this directory.

```bash
set -eu
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
prior=sign-dimensions-v2.7.0.tar.gz
file=gp-sign-v2.9.0.tar.gz
curl -fL "$base/v2.7.0/$prior" -o "$work/$prior"
curl -fL "$base/v2.9.0/$file" -o "$work/$file"
(cd "$work" && sha256sum -c "$OLDPWD/results/gp-sign/SHA256SUMS")
python -m extension.gp_sign_summary "$work/$file" "$work/$prior" "$work/replay" --verify-dir results/gp-sign
```

To generate new trials, run one task per index from 0 through 249. Then run the second command once. The optional probe calls the GP implementation directly for replicate zero of both signs.

```bash
python -m extension.gp_sign "$work/raw" "$index"
python -m extension.gp_sign_summary "$work/raw" "$work/$prior" "$work/fresh" --archive "$work/fresh.tar.gz" --probe
```
