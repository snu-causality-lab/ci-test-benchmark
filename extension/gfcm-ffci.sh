#!/usr/bin/env bash
set -euo pipefail
umask 077

mode=${1:?Pass accuracy, cost, graph, or summarize}
python=${2:?Pass the benchmark Python executable}
runtime=${3:?Pass the installed GFCM and FFCI runtime directory}
output=${4:?Pass an output directory}
index=${5:-${SLURM_ARRAY_TASK_ID:-0}}

if [[ ! -f extension/one_cpu.py ]]; then
    echo "Run from the benchmark repository root" >&2
    exit 2
fi
export JAVA_HOME="$runtime/java" CI_BENCHMARK_FFCI_JAR="$runtime/tetrad.jar"
export PYTHONPATH="$runtime/python${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
run=("$python" extension/one_cpu.py)
accuracy=suites/gfcm-ffci-accuracy.json
cost=suites/gfcm-ffci-cost.json
mkdir -p -- "$output"

case "$mode" in
    accuracy)
        "${run[@]}" -m ci_benchmark.accuracy "$accuracy" "$output/raw-accuracy" \
            --shard-index "$index" --shard-count 5
        ;;
    cost)
        "${run[@]}" -m ci_benchmark.runner "$cost" "$output/raw-cost"
        ;;
    graph)
        case "$index" in
            0)
                name=monotone
                graph=(-m ci_benchmark.graph --models fork_diamond chain_collider \
                    --observation monotone --n 240 --replicates 20 --per-class 4 \
                    --methods fisher_z gcm_krr rcot_causal_learn gfcm_author ffci_tetrad)
                ;;
            1)
                name=binary
                graph=(-m ci_benchmark.typed_graph --model binary_fork \
                    --n 180 --replicates 32 --per-class 3 \
                    --methods g2_stratified_asymptotic g2_stratified_perm gfcm_author ffci_tetrad)
                ;;
            2)
                name=mixed
                graph=(-m ci_benchmark.typed_graph --model mixed_sinks \
                    --n 120 --replicates 32 --per-class 3 \
                    --methods crt_local_typed gfcm_author ffci_tetrad)
                ;;
            *) echo "Graph index must be 0, 1, or 2" >&2; exit 2 ;;
        esac
        raw="$output/graph-$name.json"
        status=0
        "${run[@]}" "${graph[@]}" --alpha .05 --max-order 2 --seed 2026121813 --output "$raw" || status=$?
        "${run[@]}" -m ci_benchmark.graph_metrics "$raw" "$output/graph-$name"
        exit "$status"
        ;;
    summarize)
        "${run[@]}" -m ci_benchmark.metrics "$accuracy" "$output/raw-accuracy" "$output/accuracy"
        "${run[@]}" -m ci_benchmark.calibration "$accuracy" "$output/raw-accuracy" \
            "$output/accuracy/calibration.csv"
        "${run[@]}" -m ci_benchmark.bootstrap "$accuracy" "$output/raw-accuracy" \
            "$output/accuracy/paired-bootstrap.csv" --repeats 1000
        "${run[@]}" verify_holdout.py "$accuracy" "$output/raw-accuracy" "$output/accuracy" \
            "$output/accuracy-verification.json"
        "${run[@]}" verify_splits.py "$accuracy" "$output/raw-accuracy" "$output/accuracy-splits.json"
        "${run[@]}" -m ci_benchmark.metrics "$cost" "$output/raw-cost" "$output/cost"
        "${run[@]}" verify_splits.py "$cost" "$output/raw-cost" "$output/cost-splits.json"
        "${run[@]}" -m extension.verify_runtime "$output/raw-cost" "$output/cost-verification.json" \
            --metrics "$output/cost/metrics.csv"
        ;;
    *) echo "Unknown workload: $mode" >&2; exit 2 ;;
esac
