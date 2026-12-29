# Does FFCI depend on the positions of the active covariates?

**Under reinforcement, shuffling the conditioning columns changed 396 of 2,000 decisions (19.80%).** The net increase in rejection was smaller because 221 calls switched to rejection and 175 switched the other way. The increase of 2.30 percentage points and its paired interval fell below the [five-point margin](../../../docs/ffci-permute-plan.md).

| Linear Gaussian null | Original order | Permuted order | Change in points [95% interval] | Rejected only after / only before |
| --- | ---: | ---: | ---: | ---: |
| Near cancellation | 184/2,000 (9.20%) | 224/2,000 (11.20%) | +2.00 [+0.70, +3.40] | 120 / 80 |
| Reinforcement | 1,422/2,000 (71.10%) | 1,468/2,000 (73.40%) | +2.30 [+0.40, +4.20] | 221 / 175 |

Both nulls satisfy conditional independence. The nominal rejection rate is 5%. The difference between reinforcement and near cancellation rose from 61.90 to 62.20 points, a change of +0.30 [−2.10, +2.65]. All intervals above are pointwise percentile intervals from 2,000 bootstrap samples of whole pairs.

## What changed?

The [original trial](../README.md) placed the two active covariates in the first two columns of Z. Each dataset contains 256 observations of 100 conditioning variables. Only the coefficient of the second active covariate in the equation for Y changes between signs. We drew one column permutation per pair and used it for both signs, keeping the variable names assigned by position.

All 8,000 calls returned p-values. All 4,000 original-order p-values matched the earlier archive exactly. Each timed call includes dataset conversion, creation of the test object and inspection of the seeds. The first call per worker also includes backend initialization.

**What do the intervals cover?** On these continuous data Tetrad’s `FfCi` uses `FfCiContinuous`. The [runner](../../../extension/ffci_permute.py) read both seed fields on each test by reflection. Both had the default value 1729. The intervals condition on this seed. The permuted results include variation in column order across datasets. They cannot predict the effect of drawing a new feature seed for each call, or of using the mixed-data branch.

[Plan](../../../docs/ffci-permute-plan.md) · [Counts, Wilson intervals, costs and warnings](rates.csv) · [Paired estimates](contrasts.csv) · [Checks](summary.json) · [Release checksums](../../paired-grid/cv/SHA256SUMS)

## Reproduction

Use the [combined replay](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) or run the following from the repository root in the [recorded Linux environment](../../../docs/reproduction.md#install-the-recorded-backends). The [summary](../../../extension/ffci_permute_summary.py) checks both archive hashes, regenerates the observations and assignments independently, and verifies the three published files. Replaying the records does not require Java.

```bash
set -eu
work=$(mktemp -d "$PWD/.runs/ffci-order.XXXXXXXX")
ci_python="$PWD/.runs/runtime/env/author-env/bin/python"
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
prior="$work/sign-defaults-v2.9.0.tar.gz"
file="$work/ffci-permute-v2.11.0.tar.gz"
curl -fL "$base/v2.9.0/${prior##*/}" -o "$prior"
curl -fL "$base/v2.11.0/${file##*/}" -o "$file"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
"$ci_python" -m extension.ffci_permute_summary "$file" "$prior" "$work/replay" \
    --verify-dir results/sign-defaults/permutation
```

For fresh calls, use the [one-CPU trial setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and the [Tetrad runtime and exports](../README.md#reproduction). After loading the setup, set `prior` to the absolute path of the **v2.9.0** archive downloaded above. Run the first command for each index from 0 through 99 and the second once when all tasks finish. The optional probe repeats replicate zero via the registered CI interface.

```bash
ci_trial extension.ffci_permute "$work/permute-raw" "$index"
# After all 100 tasks finish
ci_trial extension.ffci_permute_summary "$work/permute-raw" "$prior" "$work/permute" \
    --archive "$work/permute.tar.gz" --probe
```
