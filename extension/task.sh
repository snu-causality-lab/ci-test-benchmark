#!/usr/bin/env bash
set -euo pipefail
umask 077

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$root"
task=${SLURM_ARRAY_TASK_ID:?Use a Slurm array}
run=(bash extension/runtime.sh python extension/one_cpu.py)

case "${1:?Pass smoke, accuracy, or cost}" in
    smoke)
        output="$root/smoke-${SLURM_ARRAY_JOB_ID:?}"
        "${run[@]}" -m ci_benchmark.runner suites/extension-smoke.json "$output" \
            --shard-index "$task" --shard-count 4
        printf -v part '%s/part-%03d.csv' "$output" "$task"
        "${run[@]}" -m extension.check_smoke "$part"
        ;;
    accuracy)
        if (( task < 18 )); then
            case_index=$((task / 6))
            stream=$((task % 6))
            if (( stream < 4 )); then
                variant_index=$((stream / 2))
                chunk_index=$((stream % 2))
            else
                variant_index=$((stream - 2))
                chunk_index=0
            fi
            printf -v components '%s/components/case-%03d' "$root" "$case_index"
            exec "${run[@]}" replay_splits.py run suites/extension-frozen.json "$components" \
                --case-index "$case_index" --variant-index "$variant_index" \
                --chunk-size 80 --chunk-index "$chunk_index"
        fi
        exec "${run[@]}" -m ci_benchmark.accuracy suites/extension-frozen.json "$root/raw-accuracy" \
            --shard-index "$((task - 15))" --shard-count 5
        ;;
    cost)
        exec "${run[@]}" -m ci_benchmark.runner suites/extension-cost.json "$root/raw-cost" \
            --shard-index "$task" --shard-count 6
        ;;
    *)
        printf 'Unknown extension workload %s\n' "$1" >&2
        exit 2
        ;;
esac
