# Reproduce the selection and sign comparisons

The [analysis plans and new runners](https://github.com/snu-causality-lab/ci-test-benchmark/commit/fa11696e9ac0939aad355219f4ec6f0ad24b74db) preceded the new runs. These retrospective comparisons leave the original selections, panel membership and grades unchanged.

| Study | New evidence | Earlier inputs |
| --- | --- | --- |
| [Choosing a CI test for PC-Stable](../results/networks/local/README.md) | Selection on a separate half of the target simulations and omission of one target at a time | 10,080 archived test and dataset combinations on nine networks |
| [Binary nulls](../results/binary-sign/README.md) | Fresh paired samples for two coefficient signs | Four categorical procedures and one marginal control |
| [KCI under stronger confounding](../results/kci-screen/README.md) | Six settings under both signs, including four new comparisons | A screen on 240 evaluation nulls and 2,000 separate paired draws from v2.2.0 |

## Replay the archived results

Use the v2.5.0 checkout and the [recorded environment](reproduction.md#install-the-recorded-backends) on a Linux compute host. Set `work` to a new directory on that host. Run from the repository root.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
url=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
mkdir "$work"
for asset in network-scores-v2.5.0.csv.gz binary-sign-v2.5.0.csv.gz kci-screen-v2.5.0.tar.gz
do
    curl -fL "$url/v2.5.0/$asset" -o "$work/$asset"
done
curl -fL "$url/v2.2.0/kci-controls-v2.2.0.tar.gz" -o "$work/controls.tar.gz"
python -m extension.replay_selection "$work" "$work/controls.tar.gz" "$work/replay"
```

The [replay script](../extension/replay_selection.py) checks the [three v2.5.0 archives](../results/kci-screen/SHA256SUMS) and the [earlier controls](../results/kci-controls/SHA256SUMS). It reconstructs the sign comparisons and uses the archived per-draw scores to repeat network selection. It compares every published CSV and JSON file for the three studies byte for byte. The recorded timings belong to the original runs.

To reproduce only network selection, download just the network scores and use a fresh destination.

```bash
python -m extension.network_local --replay "$work/network-scores-v2.5.0.csv.gz" "$work/local"
```

## Run from the original inputs

For the [target selection analysis](network-local-plan.md), use the verified [network truth and search records](reproduction.md#external-fitted-networks). To generate the sign trials use the [GFCM and Tetrad environment](reproduction.md#run-the-gfcm-and-ffci-comparison) for the binary comparison and the recorded KCI environment for the continuous comparison. Use one CPU per worker and the thread limits above. Run separate Slurm arrays with indices 0–19 for [binary data](binary-sign-plan.md) and 0–49 for [KCI](kci-screen-plan.md).

```bash
# Run once with the original network inputs.
python -m extension.network_local suites/networks.json "$work/truth" "$work/shards" "$work/from-networks"
# Run one line per array.
python -m extension.binary_sign "$work/binary" "$SLURM_ARRAY_TASK_ID"
python -m extension.kci_screen "$work/kci" "$SLURM_ARRAY_TASK_ID"
```

After all tasks finish, run each summary once. The second uses the original v2.2.0 trial records extracted during replay.

```bash
python -m extension.binary_sign_summary "$work/binary" "$work/from-binary"
python -m extension.kci_screen_summary "$work/kci" "$work/replay/original/controls" "$work/from-kci"
```

Compare rejection counts, differences and failures. Fresh resource measurements can vary by host. Network replay uses aggregate scores and query counts for each draw, so it cannot verify the underlying search traces. The [original network checks](../results/networks/checks.json) cover that step.
