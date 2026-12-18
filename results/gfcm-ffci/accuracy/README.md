# Standalone accuracy

The [frozen manifest](../../../suites/gfcm-ffci-accuracy.json) uses 100 reference nulls, 160 evaluation nulls, and 80 datasets per alternative in each of five scenarios. At nominal 5%, sparse-stratum FFCI rejected 83 of 160 nulls. The independent null calibration reduced that count to 3. The paired power comparisons retain the corresponding attained Type I error for each method.

- [Rejection counts, confidence intervals, and timing](metrics.csv) · [Null p-value diagnostics](calibration.csv)
- [Paired rejection differences](paired-differences.csv) · [Two-stage paired bootstrap](paired-bootstrap.csv)
- [Independent summary verification](verification.json) · [Dataset and split verification](split-independence.json)

[Comparison overview](../README.md)
