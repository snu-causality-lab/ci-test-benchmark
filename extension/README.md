# Extension execution and verification

Start with the [reproduction guide](../docs/reproduction.md#run-a-frozen-experiment) for the workload manifests and execution commands.

- [Build](build.sh) prepares the extension backends. [Runtime](runtime.sh) sets up the recorded environment and [CPU pinning](one_cpu.py) binds a worker to an allocated CPU.
- [Run shards](task.sh) and [aggregate shards](aggregate.sh) support the Slurm workflow.
- [GFCM and FFCI launcher](gfcm-ffci.sh) runs paired accuracy, cold cost, and fixed-query and PC-Stable comparisons.
- [Verify resource summaries](verify_runtime.py) checks aggregate quantiles against recorded calls. [Compare categorical replays](compare_categorical.py) verifies the original and corrected categorical snapshots on matched inputs.

[Extension accuracy results](../results/extension-accuracy/README.md) · [Project overview](../README.md)
