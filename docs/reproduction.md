# Run the benchmark

[Reproduce the follow-up analyses](followups.md) added after v2.19.0.

[Replay the three graph comparisons](#replay-the-three-graph-comparisons) with v2.19.0 and two earlier archives.

[Replay the marginal baselines and WGCM](#replay-the-marginal-baselines-and-wgcm) including pilot selection with v2.18.0 and earlier trials.

[Replay the alternative mechanisms](#replay-the-alternative-mechanisms), fresh sign replication and expanded CPDAG comparison with v2.17.0 and earlier trials.

[Replay training on fixed queries](#replay-the-ten-setting-selection) with v2.16.0 and six earlier archives.

[Replay the six graph settings, network controls and orientation analysis](#replay-graph-settings-and-network-controls) from v2.15.0 and four earlier archives.

[Replay the paired nulls and graph searches](#replay-paired-nulls-and-graph-searches) through v2.14.0. One command checks the reported tables and three figures. For the earlier studies see [collider controls and GFCM](graph-comparisons.md) and [conditioning dimension, common HSIC and matched tuning](comparison-replay.md).

[Replay the expanded KCI comparison, kernel ridge GCM contrasts and HEALTHCARE selection](diagnostics-replay.md) using the recorded trial data.

[Replay network selection and the two sign comparisons](selection-replay.md) with the v2.5.0 assets and original KCI controls.

[Replay the signal direction, collider and OLS comparisons](robustness-replay.md) from the v2.4.0 and v2.3.0 trial archives.

[Replay the paired sign and graph comparisons](paired-replay.md) or run them with the recorded backends.

[Test an installation](#quickstart) · [Replay v2.2.0 controls and selection](../results/kci-controls/README.md#reproduction) · [Replay v2.0.0 trials](#replay-the-second-release) · [Replay v2.1.0 KCI trials](../results/kci-dimension/README.md#reproduction) · [Add a test and generate a report](add-a-test.md)

## Quickstart

From the repository root on Linux x86-64, use Python 3.11, NumPy, and SciPy. The quickstart makes 24 calls per execution mode across Gaussian and categorical cases. [Resource measurement](protocol.md#measurement-and-uncertainty)

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-core.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

python -m ci_benchmark.runner suites/quickstart.json .runs/quickstart-cold
python -m ci_benchmark.accuracy suites/quickstart.json .runs/quickstart-warm
python -m extension.check_smoke .runs/quickstart-cold/part-000.csv
python -m extension.check_smoke .runs/quickstart-warm/part-000.csv
python -m ci_benchmark.metrics suites/quickstart.json .runs/quickstart-warm .runs/quickstart-summary
```

Both smoke checks should report 24 successful calls. Inspect `.runs/quickstart-summary/metrics.csv` for the rejection and cost columns. The quickstart's two reference draws give a minimum adjusted p-value of one third, so use the frozen suites below to assess error rates and power.

Each suite writes a CSV and a JSON sidecar per shard. The sidecar records the source and suite digests, versions, platform, affinity and execution mode. Inspect the CSV for backend failures and timeouts, which can occur even when the runner exits successfully. The smoke checker requires successful calls. The full summary requires all scheduled rows. Use a fresh output directory for each rerun.

## Replay the three graph comparisons

Use the [recorded Linux environment](#install-the-recorded-backends). From the repository root, pass a fresh output directory to the [replay script](../extension/replay-graph-checks.sh). To use local copies, add the directory containing all four archives as a third argument.

```bash
ci_python="$PWD/.runs/runtime/env/author-env/bin/python"
bash extension/replay-graph-checks.sh "$ci_python" "$PWD/.runs/graph-checks"
```

The script checks the [two release files](../results/frequency/width-prediction/SHA256SUMS) and the original frequency and size archives. It replays the [lower HSIC thresholds](../results/frequency/baseline/lower/README.md), [RCoT at n = 1,024](../results/frequency/large-rcot/README.md) and [width prediction on new graphs](../results/frequency/width-prediction/README.md). It also [applies the earlier HSIC choice to the new graphs](../results/frequency/width-prediction/transfer/README.md). Only RCoT and the two KCI searches collected new CI calls.

To repeat collection, use the [single-CPU setup](#fresh-trials-for-the-paired-studies) with a new work directory. Run each command for indices 0–47 in a separate array. The two commands use different DAGs.

```bash
ci_trial extension.large_rcot "$work/large-rcot" "$index"
ci_trial extension.width_prediction "$work/width-prediction" "$index"
```

After collection, set `archives` to the directory containing the original size archive and run the two summaries.

```bash
ci_trial extension.large_rcot_summary "$work/large-rcot" "$work/large-tables" \
    --reference "$archives/size-graph-v2.11.0.tar.gz" --pack "$work/large-rcot.tar.gz"
ci_trial extension.width_prediction_summary "$work/width-prediction" "$work/width-tables" \
    --pack "$work/width-prediction.tar.gz"
```

To inspect warning categories on a sample of RCoT queries, use the same one-CPU environment. This separate check repeats 576 calls from the larger searches and compares each result with the stored p-value and decision.

```bash
ci_trial extension.rcot_warning_probe "$archives/large-rcot-v2.19.0.tar.gz"
```

## Replay the marginal baselines and WGCM

Run from the repository root with the [recorded Linux environment](#install-the-recorded-backends) and a fresh output directory. The [script](../extension/replay-baselines.sh) checks seven archives and reconstructs 17 CSV and JSON files. For offline replay, pass the directory with all seven archives as the third argument.

```bash
ci_python="$PWD/.runs/runtime/env/author-env/bin/python"
bash extension/replay-baselines.sh "$ci_python" "$PWD/.runs/baselines-replay"
```

[Archive checksums](../results/frequency/pilot/SHA256SUMS) · [Marginal HSIC](../results/frequency/baseline/README.md) · [Monotone graphs](../results/frequency/monotone/screen/README.md) · [Pilot selection](../results/frequency/pilot/README.md) · [Weighted GCM](../results/shared-parent/weighted/README.md)

Replaying archived p-values does not require R. To collect new trials on the original samples, run each index once on one CPU with one BLAS thread. Use indices 0–71 for [pilot searches](pilot-search-plan.md) and 0–39 for [WGCM](weighted-parent-plan.md). Use the WGCM environment specified in the [trial code](../extension/weighted_parent.py) for collection and the [direct R checks](../extension/weighted_check.py). Set up [ci_trial](#fresh-trials-for-the-paired-studies) and [ci_run](#install-the-recorded-backends). Use separate arrays for the two commands, with a fresh shared work directory. For collection, the R packages must come from the locked author environment.

```bash
ci_trial extension.pilot_search "$work/pilot" "$index"            # 0–71
ci_run -m extension.weighted_parent "$work/weighted" "$index"   # 0–39
```

After collection, check six saved p-values against direct R calls, pack both sets of records and generate new summaries. Set `archives` to the directory containing the verified earlier releases.

```bash
ci_run -m extension.weighted_check "$work/weighted"
ci_trial extension.weighted_parent_summary "$work/weighted" "$work/weighted-summary" "$archives" --pack "$work/weighted.tar.gz"
ci_trial extension.pilot_summary "$work/pilot" "$work/pilot-summary" --pack "$work/pilot.tar.gz"
```

## Replay the alternative mechanisms

From the repository root, use the [recorded Linux environment](#install-the-recorded-backends). The [script](../extension/replay-mechanisms.sh) checks 11 archives and regenerates 20 CSV and JSON files. Supply an existing archive directory as the optional third argument for offline replay.

```bash
bash extension/replay-mechanisms.sh "$ci_python" "$PWD/.runs/mechanisms-replay"
```

[Release checksums](../results/frequency/monotone/SHA256SUMS) · [Fresh signs](../results/paired-grid/cv/fresh/README.md) · [Common-parent alternatives](../results/shared-parent/direct/README.md) · [Monotone graphs](../results/frequency/monotone/README.md) · [CPDAG comparisons](../results/frequency/settings/orientation/README.md)

## Replay the ten-setting selection

From the repository root, use the [recorded Linux environment](#install-the-recorded-backends) and a fresh output directory. The [script](../extension/replay-selector.sh) checks seven release archives, all 11 CSV and JSON outputs and direct numerical probes.

```bash
bash extension/replay-selector.sh "$ci_python" "$PWD/.runs/selector-replay"
```

For offline use, pass the directory containing the seven archives as the third argument. See the [trial checksum](../results/frequency/selector/SHA256SUMS), [other input hashes](../results/frequency/selector/summary.json), [marginal controls](../results/frequency/settings/marginal/README.md) and [fresh runs](../results/frequency/selector/README.md#reproduction).

## Replay graph settings and network controls

Use the [recorded Linux environment](#install-the-recorded-backends) from the repository root. The [replay script](../extension/replay-settings.sh) downloads six archives and checks hashes, input identities and 16 CSV and JSON files. It binds one CPU and sets numerical libraries to one thread. Select a new destination on every run.

```bash
ci_python="$PWD/.runs/runtime/env/author-env/bin/python"
bash extension/replay-settings.sh "$ci_python" "$PWD/.runs/settings-replay"
```

To replay offline, pass a third argument containing the directory with all six archives. The new files are [listed with checksums](../results/frequency/settings/SHA256SUMS). The other four come from v2.9.0, v2.11.0, v2.12.0 and v2.13.0. See the instructions for [graph settings](../results/frequency/settings/README.md), [conditioning in the network queries](../results/networks/adjustment/README.md) and [orientation with conflicting collider decisions](../results/frequency/orientation/resolved/README.md). Compact network replay uses archived query labels and p-values. Rebuilding those labels and the marginal permutation controls requires the original fitted models and simulated samples.

## Replay paired nulls and graph searches

Run from the repository root on a Linux x86-64 compute host. Use the [recorded Python environment](#install-the-recorded-backends). The [replay script](../extension/replay-paired.sh) checks the Python and package versions in [the dimension study](../suites/sign-dimensions.json), binds one logical CPU and sets numerical libraries to one thread. The replay runs numerical checks on earlier trials. It needs neither Java nor GFCM.

```bash
set -eu
ci_python="$PWD/.runs/runtime/env/author-env/bin/python"
work="$PWD/.runs/paired-replay"
bash extension/replay-paired.sh "$ci_python" "$work"
```

Choose a new output directory each time. The script downloads seventeen archives to `$work/archives`, checks SHA-256 digests, and reproduces 88 CSV and JSON files and three SVGs byte for byte. The 100-covariate rows of the original panel come from checked tables in the repository. Sample digests can depend on the numerical platform.

For offline use, pass a directory containing all seventeen files as the final argument. After the first replay, run `bash extension/replay-paired.sh "$ci_python" "$work-offline" "$work/archives"`.

| Release checksums | Archives used | Results and trial instructions |
| --- | ---: | --- |
| [v2.14.0](../results/shared-parent/gp/SHA256SUMS) | 1 | [GP fitting on a nonlinear common cause](../results/shared-parent/gp/README.md#reproduction) · [Orientation conflicts using earlier archives](../results/frequency/orientation/README.md#reproduction) |
| [v2.13.0](../results/frequency/nulls/SHA256SUMS) | 3 | [Fixed graph nulls](../results/frequency/nulls/README.md#reproduction) · [GCM cross-validation in PC-Stable](../results/frequency/cv/README.md#reproduction) · [Shared nonlinear parent](../results/shared-parent/README.md#reproduction) |
| [v2.12.0](../results/frequency/balanced/SHA256SUMS) | 3 | [Balanced KCI in PC-Stable](../results/frequency/balanced/README.md#reproduction) · [DAG-defined queries](../results/frequency/queries/README.md#reproduction) · [Regression model selection](../results/paired-grid/model/README.md#reproduction) |
| [v2.11.0](../results/paired-grid/cv/SHA256SUMS) | 4 | [Cross-validation](../results/paired-grid/cv/README.md#reproduction) · [Permuted covariates](../results/sign-defaults/permutation/README.md#reproduction) · [Larger paired samples](../results/paired-grid/size/README.md#reproduction) · [Larger graph searches](../results/frequency/size/README.md#reproduction) |
| [v2.10.0](../results/paired-grid/SHA256SUMS) | 2 | [Paired tuning choices](../results/paired-grid/README.md#reproduction) · [High-dimensional comparisons](../results/high-dimensional/README.md) · [Fisher Z after HSIC](../results/frequency/fisher/README.md#reproduction) |
| [v2.9.0](../results/paired-screen/SHA256SUMS) | 3 | [Two more defaults](../results/sign-defaults/README.md#reproduction) · [GP KCI](../results/gp-sign/README.md#reproduction) · [Nine configurations](../results/paired-screen/README.md) · [Graph recovery](../results/frequency/README.md#reproduction) |
| [v2.7.0](../results/sign-dimensions/SHA256SUMS) | 1 | [Original sign comparison](../results/sign-dimensions/README.md) using `sign-dimensions-v2.7.0.tar.gz` |

### Fresh trials for the paired studies

Use this setup in each compute task, including the final summary task. Set `work` to the same fresh run location across tasks. For trial generation, set `index` to the zero-based task number, for example `index=$SLURM_ARRAY_TASK_ID` in a Slurm array. For the v2.9.0 sign studies, `prior` should point to the verified v2.7.0 archive.

```bash
set -eu
ci_python="$PWD/.runs/runtime/env/author-env/bin/python"
work="$PWD/.runs/fresh-2.13"
prior="$PWD/.runs/paired-replay/archives/sign-dimensions-v2.7.0.tar.gz"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
ci_cpu=$("$ci_python" -c 'import os; print(min(os.sched_getaffinity(0)))')
ci_trial() {
    taskset --cpu-list "$ci_cpu" "$ci_python" -m "$@"
}
```

Use the trial instructions in the [release table](#replay-paired-nulls-and-graph-searches). Each study specifies the earlier archives it uses. Give each study separate paths for trials and summaries. New timing and memory records change archive hashes.

## Replay the second release

Use the [v2.0.0 source](https://github.com/snu-causality-lab/ci-test-benchmark/tree/v2.0.0) and the [trial archive](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.0.0). The archive is about 80 MB. Run from the repository root on a Linux compute host using Python 3.11.18 in the [recorded environment](#install-the-recorded-backends).

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download/v2.0.0
file=ci-test-benchmark-v2.0.0.tar.gz
mkdir -p .runs/v2
(cd .runs/v2 && curl -fLO "$base/$file" && curl -fLO "$base/SHA256SUMS" && sha256sum -c SHA256SUMS)
python -m extension.replay_release ".runs/v2/$file" .runs/v2/replay
```

The [replay script](../extension/replay_release.py) also verifies a checksum pinned in the source. It unpacks the archive under a fresh destination, checks the external example, rebuilds the standalone, tuning, throughput and rating tables, and compares the CSVs and SVG byte for byte. It reconstructs graph comparisons from published search scores. To replay all ordered CI decisions, regenerate graph samples, verify population separators and perform the KCI and G² numerical checks, append `--full` and use a new destination. For parallel graph verification only, set `CI_GRAPH_VERIFY_WORKERS` to the allocated core count, up to 36.

| Archived inputs | Contents and instructions for fresh simulations |
| --- | --- |
| `challenge-raw/` | [136 standalone shards](../results/challenge-v2/README.md#reproduce), with p-values, dataset hashes and timings |
| `lg-raw/` | [36 graph records](../results/large-graphs/README.md#reproduce-the-numbers), with DAG weights, data hashes, ordered p-values and search results |
| `grid/`, `scale/` | [84 tuning shards and six throughput shards](../results/budget-scale/README.md#reproduction) |
| `queries.json.gz` | [Original rating inputs](../results/rating-stability/README.md), restricted to the query records used to compute the grades |
| `entry-full/` | [External adapter example](add-a-test.md) on cases 0 and 4 with Fisher Z and OLS GCM, including the generated report |

For the later [analysis of the size screen](../results/size-selection/README.md#reproduce), use the current checkout with this same v2.0.0 archive. The commands rebuild both sets of grades, the shared panels, paired resampling results and the unadjusted control. They also check the grades with an independent implementation.

The raw archive covers the second release and the inputs needed to reproduce the original ratings. Earlier timing studies, dependency builds and unrelated historical logs are outside its scope. A new simulation regenerates the observations from seeds. Timing and memory measurements will vary. Use the bundled trial records to reproduce published measurements.

## Install the recorded backends

The full installation targets Linux x86-64 with Bash, micromamba, Git, GCC, and utilities including `curl`, `tar`, `unzip`, `sha256sum`, and `taskset`. The pinned CIml XGBoost wheel requires glibc 2.28 or later. The locks specify Python 3.11.18, R 4.5.3, and the native libraries. Rebuild from a fresh checkout on a writable compute filesystem. The optional `--with-sdcit` flag builds the authors' code with Blossom V 2.05, which the upstream distributor licenses for research use. The full release smoke includes SDCIT. [XGBoost wheel](https://pypi.org/project/xgboost-cpu/3.1.3/#files) · [Blossom V terms](https://pub.ista.ac.at/~vnk/software.html)

```sh
bash environment/install-release.sh .runs/runtime --with-sdcit
export CI_BENCHMARK_RUNTIME="$PWD/.runs/runtime"

# Add the six extension methods.
bash extension/build.sh python
bash extension/build.sh r
bash environment/install-micd.sh

ci_cpu=$(bash extension/runtime.sh python -c 'import os; print(min(os.sched_getaffinity(0)))')
ci_run() {
    bash extension/runtime.sh taskset --cpu-list "$ci_cpu" python "$@"
}
```

The install steps fetch upstream packages and check the declared source archives. They retain the author's SDCIT checkout and use the same interpreter for the extension overlays. The micd installer uses the recorded R 4.5.3 dependency lock and adds packages absent from the base and common R libraries. Choose a different allowed CPU for each simultaneously running shard when your scheduler allocates separate CPUs. Keep timing comparisons on one host and within one execution mode. See the [implementation notes](implementation.md) for exact backend behaviour.

```sh
ci_run -m ci_benchmark.accuracy suites/release-smoke.json .runs/release-smoke
ci_run -m extension.check_smoke .runs/release-smoke/part-000.csv
ci_run -m ci_benchmark.runner suites/extension-smoke.json .runs/extension-smoke
ci_run -m extension.check_smoke .runs/extension-smoke/part-000.csv
```

The release and extension smokes schedule 57 and 78 calls, respectively. Run the extension smoke on a compute node because CIml executes its original model-selection and resampling workload. Reproduce on a different host to compare data digests, p-values, decisions and failure status. Floating-point results and timings depend on the host and libraries.

A fresh Linux x86-64 installation reproduced all 135 smoke input hashes and p-values on the recorded host. The 68 tests in that source snapshot passed. [Installation check](../results/verification/fresh-install.json)

## Run a frozen experiment

Submit the following as Linux compute tasks. Set `task_index` to the zero-based index for the selected workload. Accuracy uses reusable workers. Cold calls start a fresh worker and record per-call peak RSS. Copy the same source to every shard, keeping suites unchanged, and wait for all shards before aggregation.

| Workload | Manifest | Mode | Shard indices |
| --- | --- | --- | --- |
| Original held-out accuracy | `suites/holdout-frozen.json` | `ci_benchmark.accuracy` | 0–4 |
| Original cost | `suites/release-cost.json` | `ci_benchmark.runner` | 0–3 |
| Extension accuracy | `suites/extension-frozen.json` | `ci_benchmark.accuracy` | 0–4 |
| Extension cost | `suites/extension-cost.json` | `ci_benchmark.runner` | 0–5 |

```sh
# One task of the five-shard original accuracy run.
ci_run -m ci_benchmark.accuracy suites/holdout-frozen.json .runs/raw-holdout \
    --shard-index "$task_index" --shard-count 5

# One task of the six-shard extension cost run.
ci_run -m ci_benchmark.runner suites/extension-cost.json .runs/raw-extension-cost \
    --shard-index "$task_index" --shard-count 6
```

On Slurm, use `extension/task.sh accuracy` to split the first three cases into chunks. A CIml call can take close to a minute. Use array indices 0–19 with one task per allocation, `extension/task.sh cost` for indices 0–5, and `extension/task.sh smoke` for indices 0–3. Pin the shards and merge of each extension workload to the same compute host and environment, for example with `--nodes=1 --nodelist="$node"` on each submission. Run under `srun --cpu-bind=cores bash` with `CI_BENCHMARK_RUNTIME` set to the runtime directory. The tasks write to `raw-cost/` and `raw-accuracy/`. The merge verifies the suite, data hashes, and replay sentinels for the first three accuracy cases. [Slurm node allocation](https://slurm.schedmd.com/sbatch.html#OPT_nodelist)

```sh
for case_index in 0 1 2; do
    case_dir=$(printf 'components/case-%03d' "$case_index")
    ci_run replay_splits.py merge suites/extension-frozen.json "$case_dir" raw-accuracy \
        --case-index "$case_index" --chunk-size 80
done
```

Generate a summary from complete accuracy shards. Substitute the manifest and raw path to summarize the extension.

```sh
suite=suites/holdout-frozen.json
raw=.runs/raw-holdout
summary=.runs/holdout-summary
ci_run -m ci_benchmark.metrics "$suite" "$raw" "$summary"
ci_run -m ci_benchmark.calibration "$suite" "$raw" "$summary/calibration.csv"
ci_run -m ci_benchmark.bootstrap "$suite" "$raw" "$summary/paired-bootstrap.csv" --repeats 500
ci_run verify_holdout.py "$suite" "$raw" "$summary" .runs/holdout-verification.json
ci_run verify_splits.py "$suite" "$raw" .runs/holdout-split-independence.json
ci_run -m ci_benchmark.frontier "$summary/metrics.csv" "$summary/frontier.csv"
```

Summarize cold shards separately. The resource verifier requires one logical CPU and one platform across shards.

```sh
ci_run -m ci_benchmark.metrics suites/extension-cost.json .runs/raw-extension-cost .runs/extension-cost
ci_run -m extension.verify_runtime .runs/raw-extension-cost .runs/extension-cost-verification.json \
    --metrics .runs/extension-cost/metrics.csv
ci_run -m extension.plot_cost suites/extension-cost.json .runs/extension-cost/metrics.csv \
    .runs/extension-cost.pdf
```

After running the Slurm task script, `srun --cpu-bind=cores bash extension/aggregate.sh cost` summarizes the same six shards and writes the cost and dataset verification receipts. Use the `accuracy` mode to merge completed accuracy components and create the accuracy tables.

Render the original holdout heatmap from the saved summary. The figure script checks the suite and metric hashes against the verification file and uses the recorded platform aliases in the caption.

```sh
ci_run plot_holdout.py suites/holdout-frozen.json results/holdout-frozen/summary/metrics.csv \
    .runs/holdout.pdf --verification results/holdout-frozen/verification.json
```

## Run the GFCM and FFCI comparison

Use the pinned release Python environment above. On a Linux x86-64 compute node, install the verified GFCM source, Tetrad JAR, Java runtime, and JPype overlay into a new directory. The launcher uses one allocated logical CPU. Independent Slurm tasks can run in parallel. [Backend settings](implementation.md#what-the-packages-run)

```sh
ci_python="$CI_BENCHMARK_RUNTIME/env/author-env/bin/python"
ci_typed_runtime="$PWD/.runs/gfcm-ffci-runtime"
bash environment/install-gfcm-ffci.sh "$ci_python" "$ci_typed_runtime"
```

For the original accuracy, cost and graph comparisons, use the launcher below. For the paired nulls, continue with [the sign comparison commands](../results/sign-defaults/README.md#reproduction).

```sh
ci_typed_results="$PWD/.runs/gfcm-ffci-results"
ci_typed() {
    local workload="$1"
    shift
    bash extension/gfcm-ffci.sh "$workload" "$ci_python" "$ci_typed_runtime" "$ci_typed_results" "$@"
}

ci_typed accuracy 0       # Run all indices from 0 to 4 in separate tasks.
ci_typed cost             # Run all four cold conditions on the same host.
ci_typed graph 0          # Run indices 0, 1, and 2 for monotone, binary, and mixed graphs.
ci_typed summarize        # Run after the accuracy and cost shards finish.
```

Run from the repository root. The launcher accepts Slurm's array index when the final argument is omitted. Graph runs use the existing fixed query generator and PC-Stable search and pass declared types per query. Accuracy uses reusable workers. The cold worker charges GFCM source verification and import, and FFCI JAR verification, JVM initialization, and data conversion. [Accuracy design](../suites/gfcm-ffci-accuracy.json) · [Cost design](../suites/gfcm-ffci-cost.json)

## Check a categorical replay

Use the frozen manifest and shard indices for each mode. Save the original and revised raw outputs in separate directories and use the same host and backend versions for both. The comparator checks the complete schedules, paired input hashes, distinct source digests, and unchanged wUCI and asymptotic G² p-values. It records nominal and reference-matched decision changes for stratified permutation G². [Correction and measured changes](implementation.md#reproduced-errors-and-corrections) · [Recorded comparison files](../results/extension-categorical/)

```sh
ci_run -m extension.compare_categorical suites/extension-frozen.json \
    .runs/archived-extension-accuracy .runs/revised-extension-accuracy \
    .runs/categorical-accuracy-comparison.json --shards 3 4

ci_run -m extension.compare_categorical suites/extension-cost.json \
    .runs/archived-extension-cost .runs/revised-extension-cost \
    .runs/categorical-cost-comparison.json --shards 2
```

## Repeat tuning and discovery

Run `ci_benchmark.tuning run-family` once for each of the three indices in the tuning plan. Use Slurm with `--cpus-per-task=1 --mem=1024M` and the same host for all three tasks. Allow extra scheduler wall time for setup and the internal budget. Select after all tasks complete. [Tuning plan](../suites/tuning-plan.json) · [Selection criteria](protocol.md#development-selection)

```sh
ci_run -m ci_benchmark.tuning run-family suites/tuning-plan.json "$task_index" .runs/tuning
ci_run -m ci_benchmark.tuning select suites/tuning-plan.json .runs/tuning .runs/selection.json
ci_run -m ci_benchmark.tuning freeze suites/tuning-plan.json .runs/selection.json \
    suites/holdout-template.json .runs/holdout-from-your-selection.json
```

Use the checked-in `holdout-frozen.json` to replay the reported evaluation. Freezing your own selection records its new digest and the settings selected in your run.

The published [graph command configurations](../results/verification/graph-configs.json) list the exact arguments for each workload. Use `ci_benchmark.graph` for continuous models, `ci_benchmark.typed_graph` for categorical and mixed models, and `ci_benchmark.fci_graph` for latent-variable models. Run a binary PC-Stable workload with the commands below.

```sh
ci_run -m ci_benchmark.typed_graph --model binary_fork --n 180 --replicates 32 --seed 2026121222 \
    --alpha .05 --max-order 2 --per-class 3 --output .runs/binary-fork.json
ci_run -m ci_benchmark.graph_metrics .runs/binary-fork.json .runs/binary-fork-summary
```

## Run the typed mixed-data comparison

Use the pinned release Python and the [GFCM/FFCI runtime](#run-the-gfcm-and-ffci-comparison). The separate R 4.5.3 environment uses `Rfast` 2.1.5.2 and `nnet` 7.3-21. Create it from the explicit package list and install `momentchi2` from its verified source archive. The Python overlay supplies the author code’s preprocessing dependencies.

```sh
typed_runtime="$PWD/.runs/typed-runtime"
ci_python="$CI_BENCHMARK_RUNTIME/env/author-env/bin/python"
ci_typed_runtime=${ci_typed_runtime:-"$PWD/.runs/gfcm-ffci-runtime"}
mkdir -p "$typed_runtime"
micromamba create --yes --prefix "$typed_runtime/r" --file results/typed-mixed/r-explicit.txt
curl --fail --location https://cran.r-project.org/src/contrib/momentchi2_0.1.5.tar.gz \
    -o "$typed_runtime/momentchi2_0.1.5.tar.gz"
printf '%s  %s\n' 691a95c0788c2e89c5e74f46dda2e878339b84bc6e79a55ba2b312cd799560bb \
    "$typed_runtime/momentchi2_0.1.5.tar.gz" | sha256sum --check -
micromamba run --prefix "$typed_runtime/r" R CMD INSTALL "$typed_runtime/momentchi2_0.1.5.tar.gz"
"$ci_python" -m pip install --target "$typed_runtime/python" --no-deps \
    astropy==7.2.0 pyerfa==2.0.1.5 astropy-iers-data==0.2026.12.14.0.39.43 PyYAML==6.0.3

export PATH="$typed_runtime/r/bin:$PATH" R_HOME="$typed_runtime/r/lib/R" RPY2_CFFI_MODE=ABI
export LD_LIBRARY_PATH="$typed_runtime/r/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONPATH="$typed_runtime/python:$ci_typed_runtime/python${PYTHONPATH:+:$PYTHONPATH}"
export JAVA_HOME="$ci_typed_runtime/java" CI_BENCHMARK_FFCI_JAR="$ci_typed_runtime/tetrad.jar"
export CI_BENCHMARK_MIXED_SOURCE="$PWD/.runs/mixed-source"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
bash environment/install-mixed-source.sh "$CI_BENCHMARK_MIXED_SOURCE"
ci_mixed_cpu=$("$ci_python" -c 'import os; print(min(os.sched_getaffinity(0)))')
ci_mixed() { taskset --cpu-list "$ci_mixed_cpu" "$ci_python" "$@"; }
```

With pytest available, run `ci_mixed -m pytest -q tests/test_typed_mixed.py tests/test_gfcm_ffci.py`. Run accuracy once for each shard index 0 through 6 on separate one-CPU allocations, and run cold cost independently on one host. Accuracy reuses workers, and cold calls include initializing the runtime used by each method.

```sh
ci_mixed -m ci_benchmark.accuracy suites/typed-mixed-accuracy.json .runs/typed-accuracy \
    --shard-index "$task_index" --shard-count 7
ci_mixed -m ci_benchmark.runner suites/typed-mixed-cost.json .runs/typed-cost
```

Use `ci_mixed` with the existing [summary commands](#run-a-frozen-experiment), the typed manifests, and their shard paths. [Data provenance](data.md) · [Typed backend details](implementation.md#typed-numerical-nominal-and-ordinal-queries)

## Repeat discovery across sample sizes

Use the [typed runtime](#run-the-typed-mixed-data-comparison) and its `ci_mixed` function. The recorded run had NetworkX 3.4.2 on the Python path. The population check also supports the 3.2.1 release pin. To match the recorded version, install `networkx==3.4.2` in a fresh overlay and prepend it to `PYTHONPATH`. The [manifest](../suites/discovery.json) and [design](protocol.md#discovery-across-sample-sizes) describe the paired simulation.

Run the following from the repository root. Use a fresh process per block and assign one logical CPU to that process and its descendants. The first command prints 880. Submit indices 0 through 879 as separate tasks, setting `task_index` in each allocation. Run the summary and plot once after all blocks finish.

```sh
out="$PWD/.runs/discovery"
ci_mixed -m extension.discovery
ci_mixed -m extension.discovery "$out/raw" "$task_index"

ci_mixed -m extension.summarize_discovery "$out/raw" "$out/results"
ci_mixed -m extension.plot_discovery "$out/results/mixed-sinks.csv" "$out/results/mixed-sinks.png"
```

The summary reconstructs each dataset, checks the source and schedule, verifies CI labels by d-separation, and replays successful searches from their p-values. Every completed block has one JSONL header and 12 records. The raw digest covers block hashes in index order and includes timing. Compare the scientific output separately when repeating a run on different hardware.

For the fresh-call check, run the first command below on indices 0 through 43, then the second once. It repeats draws 0 and 1 at n = 250 for every eligible method and scenario. It compares the entire record except wall time, CPU time and peak memory.

```sh
ci_mixed -m extension.repeat_discovery "$out/raw" "$out/repeat" "$task_index"
ci_mixed -m extension.repeat_discovery "$out/repeat" "$out/results/repeat.json"
ci_mixed -m pytest -q tests/test_discovery.py tests/test_discovery_analysis.py
```

The [earlier collider diagnosis](../results/discovery/old/README.md) is separate. With the original archived files, run `ci_mixed -m extension.diagnose_mixed_colliders "$original" "$followup" "$out/old"`. Both files must match the published hashes. These raw archives are outside the repository. A fresh simulation has different timing fields and cannot substitute for either hashed input.

## Check test selection across generators

The [published transfer tables](../results/transfer/README.md) support a standard-library check without access to the raw trials. Run these commands from the repository root in a fresh output directory. The checker uses full-precision half-sample means to reconstruct the choices, compares them with the archived discovery summaries and checks both splits, pooled differences and file hashes.

```sh
out="$PWD/.runs/transfer"
mkdir -p "$out"
python -m extension.check_transfer results/transfer results/discovery "$out/checks.json"
cmp results/transfer/checks.json "$out/checks.json"
```

To rebuild from raw trials, use the [discovery environment and archive](#repeat-discovery-across-sample-sizes). Set `raw` to the directory containing the 880 JSONL blocks. Set `ref` to the matching summary directory. The default reference is the published discovery run. A new simulation must supply its own summary because the input hashes include the timing records.

```sh
raw="$PWD/.runs/discovery/raw"
ref="$PWD/.runs/discovery/results"
dst="$PWD/.runs/transfer/rebuilt"
ci_mixed -m extension.transfer "$raw" "$dst" --reference "$ref"
ci_mixed -m extension.check_transfer "$dst" "$ref" "$dst/checks.json"
ci_mixed -m extension.replay_transfer "$raw" "$dst"
ci_mixed -m extension.plot_transfer "$dst/comparisons.csv" "$dst/transfer.png"
ci_mixed -m pytest -q tests/test_transfer.py
```

The analysis replays decisions from saved p-values. It stops if the input is incomplete or mismatched. The [second implementation](../extension/replay_transfer.py) computes F1 from edge differences and balanced accuracy from correct decisions, then uses replicate counts to check all contrast intervals. It shares the original graph definitions, query bank and resampling seeds. [Design and limitations](protocol.md#choosing-a-test-across-generators)

## Repeat the hyperparameter study

Use the [typed runtime](#run-the-typed-mixed-data-comparison) with Python 3.11, causal-learn 0.1.4.8, momentchi2 0.1.8 for Python and momentchi2 0.1.5 for R. Run inside a one-CPU allocation with numerical thread limits. Use an empty output root. For each block command, set `task_index` once per allocation and run all the stated indices. The commands that summarize a directory run once after the corresponding blocks finish.

```sh
hp="$PWD/.runs/sensitivity"
ci_mixed -m extension.sensitivity  # prints 840
# Run indices 0 through 839.
ci_mixed -m extension.sensitivity "$hp/raw" "$task_index"

ci_mixed -m extension.summarize_sensitivity "$hp/raw" "$hp/summary"
ci_mixed -m extension.check_sensitivity "$hp/raw" "$hp/summary"
ci_mixed -m extension.plot_sensitivity "$hp/summary" "$hp/summary/primary.png"
ci_mixed -m pytest -q tests/test_sensitivity.py
```

Each main block contains 20 datasets. Even indices run the GP fit in a separate worker. Odd indices evaluate the other settings in randomized order. The summary requires both records for every dataset. The independent checker verifies the published complete run and stops on an incomplete call.

For the [large-sample follow-up](../results/sensitivity/README.md#random-features-at-1000-observations), run the Python block on indices 0 through 179. Preserve these records for the R comparison.

```sh
ci_mixed -m extension.feature_sensitivity "$hp/features" --index "$task_index"
ci_mixed -m extension.feature_sensitivity "$hp/features" --summary "$hp/feature-summary"
```

Download the six upstream R files once outside the source tree. The [authors' package](https://github.com/ericstrobl/RCIT/tree/7a7fb2be17ca6d8c657c750d435032824d1111a9) specifies CC BY-NC 4.0. The benchmark verifies each file by SHA-256 and runs the original conditional paths for nonempty Z. Keep the original line endings. The [driver](../extension/feature_port.R) writes transient binary data in the configured temporary directory and requires `Rscript` on the inherited path.

```sh
rev=7a7fb2be17ca6d8c657c750d435032824d1111a9
mkdir -p "$hp/author"
for f in matrix2 repmat normalize random_fourier_features RCoT RCIT; do
    curl -fsSL "https://raw.githubusercontent.com/ericstrobl/RCIT/$rev/R/$f.R" \
        -o "$hp/author/$f.R"
done
# Run indices 0 through 179 after the matching Python tasks.
ci_mixed -m extension.check_feature_port "$hp/r-raw" --index "$task_index" \
    --author "$hp/author" --python-raw "$hp/features"
ci_mixed -m extension.check_feature_port "$hp/r-raw" --summary "$hp/r-summary"
```

Compare the rate and paired-difference columns, plus the completed counts in each summary. Full raw checksums include timing measurements or source metadata. [Study design](protocol.md#hyperparameter-sensitivity) · [Results](../results/sensitivity/README.md)

## Replay the mixed-data generators

Set up `ci_mixed` in the typed environment above and install the pinned generators and their dependencies. Run native indices 0 through 9 and oracle indices 0 through 11 into the same raw output directory, using one CPU per shard.

```bash
ci_replay_runtime="$PWD/.runs/replay-runtime"
ci_replay_raw="$PWD/.runs/mixed-replay-raw"
bash environment/install-replay-generators.sh "$ci_python" "$ci_replay_runtime"
export CI_BENCHMARK_REPLAY_SOURCE="$ci_replay_runtime/author"
export PYTHONPATH="$ci_replay_runtime/python${PYTHONPATH:+:$PYTHONPATH}"
ci_mixed -m pytest -q tests/test_mixed_replay.py
ci_mixed -m extension.mixed_replay suites/mixed-replay.json "$ci_replay_raw" native 0
ci_mixed -m extension.mixed_replay suites/mixed-replay.json "$ci_replay_raw" oracle 0
```

After all shards finish, verify and summarize them in a fresh directory.

```bash
ci_mixed -m extension.summarize_mixed_replay suites/mixed-replay.json \
    "$ci_replay_raw" "$PWD/.runs/mixed-replay-summary"
```

[Mixed-data replay results](../results/mixed-replay/README.md) · [Generator provenance](data.md) · [Statistic capture](implementation.md#replay-statistic-capture)

### Compare FFCI ranks on GFCM CC

Use the replay environment and native index 0 shard `native-000.csv` with its JSON sidecar. Choose a fresh output directory.

```bash
ci_mixed -m extension.ffci_score_rank suites/gfcm-cc-ffci-rank.json \
    "$ci_replay_raw/native-000.csv" "$PWD/.runs/gfcm-cc-ffci-rank"
```

[Rank comparison results](../results/mixed-replay/gfcm-cc-ffci-rank/README.md)

### Inspect FFCI Gamma tails

Use the same replay environment, native index 0 shard and JSON sidecar. Set `observer_bin` to the directory containing `java` and `javac` from a full JDK with the Java Debug Interface. The recorded run used JDK 25 for the observer and the pinned Java 21 runtime for FFCI. Keep `JAVA_HOME` set to the latter. The observer connects to the replay over the loopback interface. Use a fresh output directory.

```bash
tail_run="$PWD/.runs/gfcm-cc-ffci-tail"
mkdir "$tail_run"
"$ci_python" -m pip install --no-deps --target "$tail_run/python" mpmath==1.3.0
export PYTHONPATH="$tail_run/python:$PYTHONPATH"
"$observer_bin/javac" --release 21 --add-modules jdk.jdi -d "$tail_run" extension/CaptureFfciGamma.java
taskset --cpu-list "$ci_mixed_cpu" "$observer_bin/java" -XX:ActiveProcessorCount=1 -Xmx256m \
    --add-modules jdk.jdi -cp "$tail_run" CaptureFfciGamma "$tail_run/moments.csv" \
    "$ci_python" -m extension.ffci_score_rank suites/gfcm-cc-ffci-rank.json \
    "$ci_replay_raw/native-000.csv" "$tail_run/rank"
ci_mixed -m extension.ffci_gamma_tail suites/gfcm-cc-ffci-tail.json "$tail_run" "$tail_run/analysis"
Rscript --vanilla extension/check_ffci_gamma.R "$tail_run" "$tail_run/analysis"
```

The [observer](../extension/CaptureFfciGamma.java) reads the statistic and fitted moments in `QuadraticFormPValues.gammaSatterthwaiteP` at bytecode offset 132 in the [pinned JAR](https://github.com/cmu-phil/py-tetrad/blob/acd876e87223452709516bc9037a04087e92244b/pytetrad/resources/tetrad-current.jar). Offsets 132–143 compute and clamp `1 − CDF`. To inspect the method, run `"$observer_bin/javap" -classpath "$CI_BENCHMARK_FFCI_JAR" -p -c -l edu.cmu.tetrad.search.test.QuadraticFormPValues`.

The [analysis](../extension/ffci_gamma_tail.py) requires a byte-for-byte match to the archived score file. A different host or numerical library can break that check. For statistic T, shape k and scale θ, the script compares the original calculation with [Commons Math Gamma Q](https://commons.apache.org/proper/commons-math/javadocs/api-3.6.1/org/apache/commons/math3/special/Gamma.html) at (k, T/θ) and the [regularized upper incomplete Gamma integral](https://mpmath.org/doc/1.3.0/functions/expintegrals.html) at two precisions. The [R check](../extension/check_ffci_gamma.R) recomputes log tails with `pgamma` and counts reference extremes directly. Inspect `analysis/summary/` for the [reported counts and numerical checks](../results/mixed-replay/gfcm-cc-ffci-rank/README.md).

### Separate FFCI regression and reference distribution effects

Start from [the Gamma tail replay](#inspect-ffci-gamma-tails) with its `analysis/tails.csv`, the same `ci_mixed` environment and the R compiler toolchain. Install [CompQuadForm 1.4.4](https://cran.r-project.org/package=CompQuadForm) into a separate library. Each of the ten shards uses one CPU. The loop below runs them in sequence. Separate allocations can run distinct shard indices in parallel.

```bash
factors="$PWD/.runs/gfcm-cc-ffci-factors"
manifest=suites/gfcm-cc-ffci-factors.json
mkdir "$factors"
export R_LIBS_USER="$factors/r-library"
mkdir "$R_LIBS_USER"
curl -fLsS https://cran.r-project.org/src/contrib/CompQuadForm_1.4.4.tar.gz -o "$factors/quad.tar.gz"
echo "84af2087bf7cd6dfb7aa9468fd88939267559f46c0dc7bea9d010314f42fa143  $factors/quad.tar.gz" | sha256sum -c -
R CMD INSTALL --library="$R_LIBS_USER" "$factors/quad.tar.gz"
ci_mixed -m pytest -q tests/test_ffci_factors.py
for shard in {0..9}; do
    ci_mixed -m extension.ffci_factors "$manifest" "$tail_run/analysis/tails.csv" "$factors/raw" "$shard"
done
ci_mixed -m extension.summarize_ffci_factors "$manifest" "$factors/raw" "$factors/results"
Rscript --vanilla extension/check_ffci_factors.R "$factors/raw" "$factors/results"
```

The [runner](../extension/ffci_factors.py) reads Tetrad’s cached feature matrices. For the native conditioning matrix Z with d columns, both designs use the penalty multiplier times `max(1, trace(ZᵀZ)/d)`. The statistic is n times the squared Frobenius norm of the sample cross-covariance between centered residuals. The reference weights are eigenvalues above `1e-12` of the uncentered second moment of row-wise residual products, with divisor n − 1. The [tests](../tests/test_ffci_factors.py) check the interaction fit by augmented least squares in a different basis and the X control by Gauss–Hermite integration of Tetrad’s own feature map.

The [summary](../extension/summarize_ffci_factors.py) checks the shard hashes, schedule and data pairing. The [spectral calculation](../extension/ffci_spectrum.R) checks Gamma tails in R and compares Davies with Imhof at the first replicate of each cell, near 5% and on all discordant decisions. Numerical integration can return values near zero within its absolute tolerance. Use these outputs for the 5% decision only. The [independent count check](../extension/check_ffci_factors.R) pairs decisions by dataset hash.

In [paired.csv](../results/mixed-replay/gfcm-cc-ffci-factors/paired.csv), differences are the second rejection rate minus the first. Percentile intervals resample whole datasets 10,000 times within each seed range and hypothesis. A constant observed difference has a degenerate bootstrap interval. [Results and limitations](../results/mixed-replay/gfcm-cc-ffci-factors/README.md)

### Replace the X feature regression on sawtooth data

Use the same pinned Tetrad replay environment and single-CPU binding as above. Choose a fresh directory for the four shards and a fresh output directory. Each shard contains the two null conditions for its assigned seed pairs.

```bash
sawtooth="$PWD/.runs/sawtooth-known-x"
manifest=suites/ffci-sawtooth.json
ci_mixed -m pytest -q tests/test_ffci_sawtooth.py tests/test_ffci_factors.py
for shard in {0..3}; do
    ci_mixed -m extension.ffci_sawtooth run "$manifest" "$sawtooth/raw" "$shard"
done
ci_mixed -m extension.ffci_sawtooth summarize "$manifest" "$sawtooth/raw" "$sawtooth/results"
```

[Known-X results and checks](../results/mixed-replay/sawtooth-known-x/README.md)

## External fitted networks

Generate the 2,160 R data frames using the [pinned fitted models and R scripts](../extension/networks-data/README.md). The example assumes the raw models and data are under `$work`, a writable directory on your compute host. Run from the repository root with the recorded Python backend environment active and R 4.5.3 on your path.

```bash
Rscript --vanilla extension/network_export.R "$work/draws" "$work/data"
Rscript --vanilla extension/network_truth.R "$work/raw" "$work/models"
python -m extension.network_truth "$work/models" "$work/truth"
python -m extension.network_dev_choices "$work/development-choices.json"
python -m extension.networks suites/networks.json "$work/truth" "$work/data" "$work/shards"
```

The final command prints the shard count. Run each index from 0 through 839 with one logical CPU per process. For example, within a Slurm array with one CPU requested per task, use the following. Set the BLAS and OpenMP thread limits to 1 in the job environment.

```bash
python extension/one_cpu.py -m extension.networks suites/networks.json \
  "$work/truth" "$work/data" "$work/shards" "$SLURM_ARRAY_TASK_ID"
```

Reproduce the tables in a fresh output directory.

```bash
python -m extension.summarize_networks suites/networks.json "$work/truth" \
  "$work/shards" "$work/summary" --development "$work/development-choices.json"
python -m extension.calibrate_networks suites/networks.json "$work/truth" \
  "$work/shards" "$work/calibrated"
python -m extension.network_selection_cost suites/networks.json "$work/truth" \
  "$work/shards" "$work/selection-cost"
python -m extension.check_networks suites/networks.json "$work/truth" \
  "$work/shards" "$work/summary" --development "$work/development-choices.json" \
  --data "$work/data"
python -m extension.plot_networks suites/networks.json \
  "$work/summary/transfer.csv" "$work/summary/selection.png"
```

The summary verifies that every scheduled trial is present and checks input identity across methods. Compare the truth and table digests with the result receipt. Timing and RSS depend on the compute environment. [Protocol and measurement details](protocol.md#external-fitted-networks)

### Replay selection with a shared training-time limit

Use the archived shards, their truth files, and the corresponding summary receipt. The shipped receipt pins the historical timing archive. For a new benchmark run, use its own generated `summary.json`. The replay refits no tests.

```bash
python -m extension.network_budget_replay suites/networks.json "$work/truth" \
  "$work/shards" "$work/budget-replay" --archive-receipt "$work/summary/summary.json"
```

[Replay results and time accounting](../results/networks/budget-replay/README.md)

### Compare fixed banks on the same source search variables

Use the same exported models, truth files, sample matrices and verified shards as in the external network run. The runner binds test selection to the archived primary split for MEHRA at 100 observations. It fits source CI tests on the new query banks and looks up target scores in the original archive. Run from the repository root inside a one-CPU Slurm allocation with the pinned backend environment and thread limits.

```bash
python extension/one_cpu.py -m extension.network_matched_bank suites/network-matched-bank.json \
  "$work/models" "$work/truth" "$work/data" "$work/shards" "$work/matched-bank"
```

[Query bank comparison and timing scope](../results/networks/matched-bank/README.md)

### Replay network calibration and MEHRA search scores

From the repository root, use the published tables to reproduce the network panels, the comparison guide, and the paired graph scores. Choose a writable `$work` with fresh output paths. These commands need no raw shards or CI backend runs.

```bash
net=results/networks
python -m extension.replay_network_panels "$net/rank-calibration" "$work/panels"
cmp "$work/panels/shared_power.csv" "$net/rank-calibration/shared_power.csv"
python -m extension.build_method_profiles "$work/guide"
python -m extension.mehra_paired_scores replay suites/mehra-cutoffs.json \
  "$net/mehra-cutoffs/paired.csv" "$net/mehra-cutoffs"
```

The first command checks the calibration table and regenerates four panel tables against their published hashes. The guide builder keeps the original `evidence.csv` for the frozen panels and uses `network-ranks.csv` for the guide's calibrated network rows. The last command reconstructs both F1 targets, precision, recall and paired bootstrap intervals from the edge counts on 24 evaluation draws. [Network calibration results](../results/networks/rank-calibration/README.md) · [Search results](../results/networks/mehra-cutoffs/README.md)

#### Recompute from the original archive

Recomputing individual ranks or rerunning the searches requires the original 840 shards and truth files. The search also needs the original MEHRA draws, a one-CPU Slurm allocation and the pinned backends. These inputs are outside the checkout. The runners verify the historical shard hashes, which include timing records and will differ in a new simulation run.

```bash
python -m extension.network_rank_calibration suites/network-rank-calibration.json \
  "$work/truth" "$work/shards" "$work/rank-calibration"
python extension/one_cpu.py -m extension.mehra_cutoffs suites/mehra-cutoffs.json \
  "$work/truth" "$work/data" "$work/shards" "$work/mehra-cutoffs"
python -m extension.mehra_paired_scores export suites/mehra-cutoffs.json \
  "$work/truth" "$work/shards" "$work/mehra-cutoffs" "$work/paired.csv"
```

## Compare calibrated power on common conditions

This analysis reads the original guide evidence with fractional rejection on networks and suite manifests from the checkout. Its manifest checks their digests and fixes the candidate panels. Use a fresh output directory.

```bash
python -m extension.common_panel_power "$work/common-panel-power"
```

[Panel coverage and power comparisons](../results/common-panel-power/README.md)
