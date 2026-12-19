# Experiment manifests

Manifests define the cases, seeds, method configurations, and scheduled calls. Start with the manifest for the workload you want to run.

| Workload | Manifest |
| --- | --- |
| Quickstart and installation checks | [Quickstart](quickstart.json) · [Release smoke](release-smoke.json) · [Extension smoke](extension-smoke.json) |
| Separate-generator accuracy evaluation | [Frozen holdout](holdout-frozen.json) |
| Extension accuracy and single-CPU cost | [Extension accuracy](extension-frozen.json) · [Extension cost](extension-cost.json) |
| GFCM and FFCI | [Accuracy](gfcm-ffci-accuracy.json) · [Single-CPU cost](gfcm-ffci-cost.json) |
| Nominal, ordinal, and mixed queries | [Accuracy](typed-mixed-accuracy.json) · [Single-CPU cost](typed-mixed-cost.json) · [Generator provenance](../docs/data.md) |
| Published mixed generators and sawtooth calibration | [Replay and oracle CRT](mixed-replay.json) · [Generator provenance](../docs/data.md) |
| GFCM CC comparison of FFCI ranks | [Native p-value and raw-statistic rank](gfcm-cc-ffci-rank.json) · [Results](../results/mixed-replay/gfcm-cc-ffci-rank/README.md) |
| Development selection and holdout freeze | [Tuning plan](tuning-plan.json) · [Holdout template](holdout-template.json) |
| Published-design replays and sensitivity studies | [Paper replay](paper-replay.json) · [Scale stress](scale-stress.json) · [SplitKCI resolution](splitkci-resolution.json) |

[Run commands](../docs/reproduction.md) · [Case-by-method matrix](../results/gfcm-ffci/catalog/case-method-matrix.csv) · [Project overview](../README.md)
