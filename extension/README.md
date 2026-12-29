# Extension execution and verification

[Replay three graph comparisons](replay-graph-checks.sh) with [lower HSIC thresholds](hsic_lower.py), [RCoT at n = 1,024](large_rcot.py) and [two bandwidth rules on new graphs](width_prediction.py).

[Replay the marginal baselines and WGCM](replay-baselines.sh) using the [sine](hsic_baseline.py) and [tanh](monotone_screen.py) comparisons, [pilot searches](pilot_search.py) and [weighted GCM](weighted_parent.py).

[Replay the alternative mechanisms](replay-mechanisms.sh) using [fresh signs](fresh_sign.py), [direct effects](direct_parent.py), [monotone graphs](monotone_graph.py) and [CPDAG comparisons](settings_orientation.py).

[Replay fixed-query selection](replay-selector.sh) across ten configurations with the [archived marginal controls](graph_marginal.py), [additional training and direct-edge queries](graph_selector.py), [data checks](graph_selector_summary.py) and [resampled choices](graph_selector_scores.py).

[Reproduce the calibration and selection comparisons](../docs/diagnostics-replay.md#additional-comparisons) · [Render the typed comparison](typed_tables.py)

[Replay the additional analyses](replay_diagnostics.py) for [KCI settings](kci_conservative.py), [paired power differences](direction_pairs.py) and [HEALTHCARE queries](healthcare_bank.py) and [16-query subsets](healthcare_subsets.py). The [KCI](kci_conservative_summary.py) and [HEALTHCARE](healthcare_summary.py) summaries support replay directly from the trial archives.

[Replay test and setting selection](replay_selection.py) from [network scores](network_local.py), [binary trials](binary_sign.py) and [KCI trials](kci_screen.py). See the [binary summary](binary_sign_summary.py) and [KCI summary](kci_screen_summary.py) for checks on the individual answers.

[Replay the sensitivity analyses](replay_robustness.py) using the [archive reader](robustness_archive.py). The [direction study](direction.py) has a [summary](direction_summary.py) and [independent check](direction_check.py). The [collider comparison](collider_rules.py) has [scores](collider_summary.py) and [error counts](collider_checks.py). [OLS rescaling](ols_sensitivity.py) uses existing paired data.

[Replay both paired studies](replay_paired.py) from the [checked archive](paired_archive.py). Sign controls use a [runner](sign_extension.py), [analysis](sign_extension_summary.py) and [numerical check](sign_extension_check.py). The nonlinear graph study has a [runner](nonlinear_graphs.py), [threshold selection and scoring](nonlinear_graphs_summary.py) and [independent trace replay](check_nonlinear_graphs.py).

The [power sensitivity analysis](../results/size-selection/README.md#reproduce) uses [archived ranks and panel selection](size_selection.py), [challenge controls and paired resampling](challenge_diagnostics.py), and an [independent rank and grade check](check_size_selection.py).

The [KCI follow-up](../results/kci-controls/README.md) pairs [linear sign changes](kci_controls.py) and estimates [rejection differences](kci_controls_summary.py). A [separate analysis](kci_reselection.py) repeats tuning on the archived grid. [Numerical checks](check_kci_controls.py) · [Scalar selection check](check_kci_reselection.py) · [Figure](plot_kci_controls.py) · [Trial replay](replay_kci_controls.py)

The [KCI dimension study](../results/kci-dimension/README.md) uses the [paired grid](kci_dimension.py), [kernel settings](kci_grid.py), [selection and intervals](kci_inference.py), [independent numerical checks](check_kci_dimension.py), [replication](kci_replication.py) and [archive replay](replay_kci.py).

Start with the [reproduction guide](../docs/reproduction.md#run-a-frozen-experiment) for the workload manifests and execution commands.

For the [second release](../docs/reproduction.md#replay-the-second-release), use the [standalone runner](challenge.py), [graph runner](large_graphs.py), [tuning and throughput runner](budget_scale.py), [rating analysis](rating_stability.py) or [external test interface](participate.py). The [archive builder](release_archive.py) reads the published checksums and packages the selected trial records.

- [Build](build.sh) prepares the extension backends. [Runtime](runtime.sh) sets up the recorded environment and [CPU pinning](one_cpu.py) binds a worker to an allocated CPU.
- [Run shards](task.sh) and [aggregate shards](aggregate.sh) support the Slurm workflow.
- [Sensitivity trials](sensitivity.py), [paired summary](summarize_sensitivity.py), [independent checks](check_sensitivity.py) and [heatmap](plot_sensitivity.py) cover four continuous tests. The [large-sample follow-up](feature_sensitivity.py) and [port comparison](check_feature_port.py) use the [R driver](feature_port.R). [Run instructions](../docs/reproduction.md#repeat-the-hyperparameter-study)
- [Discovery trials](discovery.py) use [population-checked models](discovery_models.py). [Replay search decisions](check_discovery.py), [repeat backend calls](repeat_discovery.py), [summarize paired results](summarize_discovery.py) and [plot the mixed graph](plot_discovery.py). [Reproduction steps](../docs/reproduction.md#repeat-discovery-across-sample-sizes)
- [Selection across generators](transfer.py) uses the discovery archive. [Check the published tables](check_transfer.py), [recompute bootstrap contrasts](replay_transfer.py) or [plot the differences](plot_transfer.py). [Reproduction steps](../docs/reproduction.md#check-test-selection-across-generators)
- [External fitted networks](networks-data/README.md) supply [population CI queries](network_truth.py) and samples for [paired test and PC-Stable runs](networks.py). [Summarize](summarize_networks.py), [calibrate](calibrate_networks.py), [check](check_networks.py) or [plot](plot_networks.py) the results. [Reproduction steps](../docs/reproduction.md#external-fitted-networks)
- [Diagnose earlier collider losses](diagnose_mixed_colliders.py) checks the two archived graphs against their published hashes.
- [GFCM and FFCI launcher](gfcm-ffci.sh) runs paired accuracy, cold cost, and fixed-query and PC-Stable comparisons.
- [Mixed generator replay](mixed_replay.py) runs the native tests and same-statistic oracle CRT. The [replay summary](summarize_mixed_replay.py) verifies shards and computes the comparison tables.
- [FFCI score replay](ffci_score_rank.py) compares independent null ranks on GFCM CC. The [Java observer](CaptureFfciGamma.java), [Gamma tail analysis](ffci_gamma_tail.py) and [R check](check_ffci_gamma.R) isolate the effect of rounding. [Run instructions](../docs/reproduction.md#inspect-ffci-gamma-tails)
- [FFCI regression comparisons](ffci_factors.py) reuse the native feature maps. The [spectral calculation](ffci_spectrum.R), [paired summary](summarize_ffci_factors.py) and [independent counts](check_ffci_factors.R) compare Gamma and weighted χ² decisions. [Run instructions](../docs/reproduction.md#separate-ffci-regression-and-reference-distribution-effects)
- [Verify resource summaries](verify_runtime.py) checks aggregate quantiles against recorded calls. [Compare categorical replays](compare_categorical.py) verifies the original and corrected categorical snapshots on matched inputs.

[Extension accuracy results](../results/extension-accuracy/README.md) · [Project overview](../README.md)
