# Single-CPU cold cost

The [frozen workload](../../../suites/gfcm-ffci-cost.json) executes 154 calls on one host, including 140 evaluation calls. The worker starts fresh for each call. FFCI timings include JAR verification and JVM initialization, as well as data conversion and testing. GFCM timings include source verification, imports, and testing. Peak RSS covers the whole worker, including its language runtime.

At `n = 1536` and five covariates, the median wall time over five null datasets was 0.72 seconds for GFCM and 2.08 seconds for FFCI. Peak worker RSS medians were 166 and 148 MiB, respectively. [Runtime metrics](metrics.csv) · [Resource verification](verification.json) · [Dataset coverage](split-independence.json)

[Comparison overview](../README.md)
