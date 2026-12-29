# Experiment manifests

Each manifest specifies its scenarios, seeds, method configurations, and scheduled calls.

| Workload | Manifest |
| --- | --- |
| Additional settings and queries | [KCI](kci-conservative.json) · [HEALTHCARE](healthcare-bank.json) · [Reproduction](../docs/diagnostics-replay.md) |
| Selection and sign comparisons | [Network inputs](networks.json) · [Binary nulls](binary-sign.json) · [KCI settings](kci-screen.json) · [Reproduction](../docs/selection-replay.md) |
| Sensitivity analyses | [Signal direction](direction.json) · [Collider decisions](collider-rules.json) · [Reproduction](../docs/robustness-replay.md) |
| Paired simulations | [Sign controls](sign-extension.json) · [Linear and curved graphs](nonlinear-graphs.json) · [Reproduction](../docs/paired-replay.md) |
| Power sensitivity to the attained-size criterion | [Retrospective analysis](size-selection.json) · [Results](../results/size-selection/README.md) |
| KCI paired controls and repeated selection | [Settings and seeds](kci-controls.json) · [Design](../docs/kci-controls-plan.md) · [Results](../results/kci-controls/README.md) |
| KCI at 2–100 conditioning variables | [Sensitivity and development](kci-dimension.json) · [Fresh replication](kci-replication.json) · [Results](../results/kci-dimension/README.md) |
| Second release | [Standalone panels](challenge-v2.json) · [Larger DAGs](large-graphs.json) · [Tuning and scaling](budget-scale.json) · [Rating stability](rating-stability.json) · [Plan](../docs/evaluation-plan-v2.md) |
| Quickstart and installation checks | [Quickstart](quickstart.json) · [Release smoke](release-smoke.json) · [Extension smoke](extension-smoke.json) |
| Separate-generator accuracy evaluation | [Frozen holdout](holdout-frozen.json) |
| Extension accuracy and single-CPU cost | [Extension accuracy](extension-frozen.json) · [Extension cost](extension-cost.json) |
| GFCM and FFCI | [Accuracy](gfcm-ffci-accuracy.json) · [Single-CPU cost](gfcm-ffci-cost.json) |
| Nominal, ordinal, and mixed queries | [Accuracy](typed-mixed-accuracy.json) · [Single-CPU cost](typed-mixed-cost.json) · [Generator provenance](../docs/data.md) |
| PC-Stable and FCI across sample sizes | [Discovery schedule and prediction split](discovery.json) · [Graph designs](../docs/protocol.md#discovery-across-sample-sizes) |
| Test selection across generators | [Source groups and resampling plan](transfer.json) · [Retrospective design](../docs/protocol.md#choosing-a-test-across-generators) |
| External fitted networks | [Network and method schedule](networks.json) · [Ground truth, selection and measurement protocol](../docs/protocol.md#external-fitted-networks) |
| Calibration and common conditions | [Candidate panels](common-panel-power.json) · [External network calibration rules](network-rank-calibration.json) · [MEHRA search cutoffs](mehra-cutoffs.json) |
| Published mixed generators and sawtooth calibration | [Replay and oracle CRT](mixed-replay.json) · [Generator provenance](../docs/data.md) |
| FFCI on GFCM CC | [P-value and statistic ranks](gfcm-cc-ffci-rank.json) · [Gamma upper tails](gfcm-cc-ffci-tail.json) · [Regression and reference distributions](gfcm-cc-ffci-factors.json) · [Results](../results/mixed-replay/gfcm-cc-ffci-factors/README.md) |
| Development selection and holdout freeze | [Tuning plan](tuning-plan.json) · [Holdout template](holdout-template.json) |
| Sensitivity of four continuous CI tests | [Paired settings](sensitivity.json) · [Large-sample feature counts](sensitivity-features.json) · [Results](../results/sensitivity/README.md) |
| Published-design replays and sensitivity studies | [Paper replay](paper-replay.json) · [Scale stress](scale-stress.json) · [SplitKCI resolution](splitkci-resolution.json) |

[Run commands](../docs/reproduction.md) · [Case-by-method matrix](../results/gfcm-ffci/catalog/case-method-matrix.csv) · [Project overview](../README.md)
