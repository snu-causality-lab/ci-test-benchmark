#!/usr/bin/env bash
set -euo pipefail
umask 077

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$root"
run=(bash extension/runtime.sh python extension/one_cpu.py)
out="$root/summary-${SLURM_JOB_ID:?}"
mkdir "$out"

case "${1:?Pass accuracy or cost}" in
    accuracy)
        suite=suites/extension-frozen.json
        for case_index in 0 1 2; do
            printf -v components '%s/components/case-%03d' "$root" "$case_index"
            printf -v part '%s/raw-accuracy/part-%03d.csv' "$root" "$case_index"
            if [[ -s "$part" && -s "${part%.csv}.json" ]]; then
                continue
            fi
            "${run[@]}" replay_splits.py merge "$suite" "$components" "$root/raw-accuracy" \
                --case-index "$case_index" --chunk-size 80
        done
        "${run[@]}" -m ci_benchmark.metrics "$suite" "$root/raw-accuracy" "$out/accuracy"
        "${run[@]}" -m ci_benchmark.calibration "$suite" "$root/raw-accuracy" "$out/accuracy/calibration.csv"
        "${run[@]}" -m ci_benchmark.bootstrap "$suite" "$root/raw-accuracy" "$out/accuracy/paired-bootstrap.csv" --repeats 500
        "${run[@]}" -m ci_benchmark.frontier "$out/accuracy/metrics.csv" "$out/accuracy/frontier.csv"
        "${run[@]}" verify_holdout.py "$suite" "$root/raw-accuracy" "$out/accuracy" "$out/verification.json"
        "${run[@]}" verify_splits.py "$suite" "$root/raw-accuracy" "$out/split-independence.json"
        "${run[@]}" -m extension.verify_runtime "$root/raw-accuracy" "$out/runtime-verification.json"
        "${run[@]}" -m ci_benchmark.catalog "$out/catalog" "$suite" suites/extension-cost.json
        mkdir "$out/shard-metadata"
        cp "$root/raw-accuracy"/part-*.json "$out/shard-metadata/"
        ;;
    cost)
        "${run[@]}" -m ci_benchmark.metrics suites/extension-cost.json "$root/raw-cost" "$out/cost"
        "${run[@]}" verify_splits.py suites/extension-cost.json "$root/raw-cost" "$out/split-independence.json"
        "${run[@]}" -m extension.verify_runtime "$root/raw-cost" "$out/runtime-verification.json" --metrics "$out/cost/metrics.csv"
        "${run[@]}" -m extension.plot_cost suites/extension-cost.json "$out/cost/metrics.csv" "$out/timing.pdf"
        mkdir "$out/shard-metadata"
        cp "$root/raw-cost"/part-*.json "$out/shard-metadata/"
        ;;
    *)
        printf 'Unknown extension summary %s\n' "$1" >&2
        exit 2
        ;;
esac

bash extension/runtime.sh Rscript --vanilla -e '
    p <- installed.packages(fields = c("RemoteSha"))
    write.table(p[, c("Package", "Version", "Built", "RemoteSha", "LibPath")],
                row.names = FALSE, sep = "\t")
' > "$out/r-packages.tsv"
while IFS= read -r line; do
    case "$line" in
        Architecture:*|Model\ name:*|Thread\(s\)\ per\ core:*|CPU\ family:*) printf '%s\n' "$line" ;;
    esac
done < <(LC_ALL=C lscpu) > "$out/cpu.txt"
if [[ -f run-source.sha256 ]]; then
    cp run-source.sha256 "$out/source.sha256"
fi
sha256sum extension/aggregate.sh extension/plot_cost.py extension/verify_runtime.py verify_holdout.py verify_splits.py > "$out/summary-source.sha256"

cd "$out"
find . -type f -print0 | sort -z | xargs -0 sha256sum > ../checksums-${SLURM_JOB_ID}.sha256
mv ../checksums-${SLURM_JOB_ID}.sha256 checksums.sha256
