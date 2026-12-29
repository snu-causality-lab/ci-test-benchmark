# Reproduce the marginal and conditional comparisons

Run on a Linux compute host in the [recorded environment](reproduction.md#install-the-recorded-backends). Set `work` to a new directory and run from the repository root. Use one logical CPU and one thread per numerical library. The scripts refuse to overwrite prior outputs.

## Paired dimensions and common marginal test

The dimension study uses its own trials. The graph replay also needs the original PC-Stable archive. The [first-step design](common-hsic-plan.md) and [dimension design](sign-dimensions-plan.md) give the sampling and selection rules.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
mkdir "$work"
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
for item in v2.3.0/ci-paired-v2.3.0.tar.gz v2.7.0/sign-dimensions-v2.7.0.tar.gz \
            v2.7.0/common-hsic-v2.7.0.tar.gz v2.7.0/equal-tuning-v2.7.0.tar.gz
do
    curl -fL "$base/$item" -o "$work/${item##*/}"
done
(cd "$work" && sha256sum -c "$OLDPWD/results/sign-dimensions/SHA256SUMS")
python -m extension.sign_dimensions_summary "$work/sign-dimensions-v2.7.0.tar.gz" "$work/sign" --verify
python -m extension.common_hsic_summary "$work/ci-paired-v2.3.0.tar.gz" \
    "$work/common-hsic-v2.7.0.tar.gz" "$work/hsic"
for f in trials.csv fixed.csv selection.csv contrasts.csv edge-losses.csv summary.json
do
    cmp "$work/hsic/$f" "results/common-hsic/$f"
done
```

To generate new trials, run the following tasks separately with one CPU per task. Use indices 0–199 for the sign comparison and 0–719 for the marginal substitution. The latter uses the earlier graph shard numbering, so the output filenames have gaps. Timing and memory will vary. These commands require the same pinned backends as the archived trials.

```bash
# Sign comparison, one command per index
python -m extension.sign_dimensions "$work/sign-raw" "$i"
# Common marginal test, one command per index
python -m extension.common_hsic "$work/hsic-raw" "$i"

# Once all tasks in both sets finish
python -m extension.sign_dimensions_summary "$work/sign-raw" "$work/fresh-sign" \
    --archive "$work/fresh-sign.tar.gz"
python -m extension.common_hsic_summary "$work/ci-paired-v2.3.0.tar.gz" \
    "$work/fresh-hsic.tar.gz" "$work/fresh-hsic" --pack "$work/hsic-raw"
```

## Other comparisons

* The [mixed marginal controls](mixed-marginal-plan.md) use the original v2.0.0 standalone archive. Follow the plan to check the dataset hashes before scoring.
* Run `python -m extension.grade_counts "$work/grade-counts"` and compare the resulting `grades.csv` and `summary.json` with the [published files](../results/grade-counts/README.md). Only table inputs are needed.
* Run `python -m extension.typed_tables --check` to verify the [typed result tables](../results/typed-mixed/accuracy/README.md) against all scheduled rows.
* [KCI calibration transfer and HEALTHCARE by query class](diagnostics-replay.md#additional-comparisons) use the earlier public trial archives.

## Equal numbers of tuning candidates

The [design](equal-tuning-plan.md) gives the development and evaluation split for each configuration. Use the same `work` and `base` variables as above. The release checksum list covers all three new archives.

```bash
python -m extension.equal_tuning_summary "$work/equal-tuning-v2.7.0.tar.gz" "$work/tuning" --verify
```

To collect new timings, launch `python -m extension.equal_tuning "$work/tuning-raw" "$i"` for each index from 0 through 151. After all tasks finish, run `python -m extension.equal_tuning_summary "$work/tuning-raw" "$work/fresh-tuning" --archive "$work/fresh-tuning.tar.gz"`. Each candidate uses a separate process.

## Follow individual edges

The [edge transitions](../results/common-hsic/README.md#which-edges-changed) use the same archived traces. Each graph contributes all 190 possible edges, classified by truth and by the first removal order in each search. We retain only observed combinations in the table. An absent combination has count zero.

```bash
python -m extension.edge_changes "$work/ci-paired-v2.3.0.tar.gz" \
    "$work/common-hsic-v2.7.0.tar.gz" "$work/changes"
for f in changes.csv transitions.csv
do
    cmp "$work/changes/$f" "results/common-hsic/$f"
done
```
