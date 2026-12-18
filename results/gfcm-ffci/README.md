# GFCM and FFCI comparison

This comparison evaluates the GFCM authors’ implementation and Tetrad FFCI on the same synthetic datasets as their designated baseline tests. The five standalone scenarios use seeds independent of earlier runs. [Design and reproduction](../../docs/reproduction.md#run-the-gfcm-and-ffci-comparison) · [Native settings](../../docs/implementation.md#what-the-packages-run)

| Workload | Results |
| --- | --- |
| Accuracy on five standalone scenarios | [8,180 calls, rejection counts and paired intervals](accuracy/README.md) |
| Single-CPU cold resource profile | [154 calls, wall time, CPU time and peak RSS](cost/README.md) |
| Fixed CI queries and PC-Stable on four small graphs | [424 method-by-dataset evaluations on shared datasets](graphs/README.md) |

After test-specific null calibration, FFCI rejected 64 of 80 sign-changing copula alternatives at 8.1% attained Type I error. GFCM rejected 0 of 80 at 1.9%. In sparse binary strata, GFCM rejected 79 of 80 alternatives at 9.4% attained Type I error, and FFCI rejected 15 of 80 at 1.9%. Read power alongside the attained error rates and paired intervals. [Accuracy tables](accuracy/README.md)

[Configuration catalog](catalog/README.md) · [Execution settings](runtime.json) · [Checksums](checksums.sha256) · [Results index](../README.md)
