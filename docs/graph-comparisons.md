# Reproduce the graph comparisons

Use a Linux compute host with the [recorded backends](reproduction.md#install-the-recorded-backends). Run from the project root and set `work` to a fresh directory. The [collider comparisons](../results/collider-baselines/README.md) replay earlier search traces. [GFCM](../results/gfcm-graph/README.md) uses an additional archive.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
mkdir "$work"
url=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
curl -fL "$url/v2.3.0/ci-paired-v2.3.0.tar.gz" -o "$work/ci-paired-v2.3.0.tar.gz"
curl -fL "$url/v2.8.0/gfcm-graph-v2.8.0.tar.gz" -o "$work/gfcm-graph-v2.8.0.tar.gz"
(cd "$work" && sha256sum -c "$OLDPWD/results/nonlinear-graphs/SHA256SUMS" &&
    sha256sum -c "$OLDPWD/results/gfcm-graph/SHA256SUMS")
python -m extension.paired_archive extract "$work/ci-paired-v2.3.0.tar.gz" "$work/raw" --results results
python -m extension.collider_baselines "$work/raw/graph-raw" "$work/baselines"
for f in baselines.csv common.csv hsic.csv summary.json
do
    cmp "$work/baselines/$f" "results/collider-baselines/$f"
done
python -m extension.gfcm_graph_summary "$work/gfcm-graph-v2.8.0.tar.gz" "$work/gfcm" --verify
```

The [edge transition analysis](comparison-replay.md#follow-individual-edges) additionally uses the v2.7.0 archive. For fresh GFCM trials use the [frozen design](gfcm-graph-plan.md) and run `python -m extension.gfcm_graph "$work/gfcm-raw" "$i"` for each index from 0 through 47. The raw filenames use the corresponding original KCI shard number. After all tasks finish, run `python -m extension.gfcm_graph_summary "$work/gfcm-raw" "$work/fresh" --archive "$work/fresh.tar.gz"`. Costs are expected to vary.

## Additional paired comparisons

* [Change the sine frequency and search threshold](../results/frequency/README.md#reproduction). The v2.9.0 archive contains the full ordered traces for both methods and all six thresholds.
* [Change the GCM ridge penalty](graph-penalty-plan.md#reproduction) or [estimate residual covariance on selected queries](../results/residual-signal/README.md#reproduction). Both start from the verified v2.7.0 search records.
* [Resample the queries used to select a test](../results/networks/regret/README.md#reproduction) and [compare five fixed mixed-data policies by sample size](../results/networks/by-size/README.md#reproduction).
