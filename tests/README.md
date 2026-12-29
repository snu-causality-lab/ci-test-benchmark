# Tests

Additional checks cover [HEALTHCARE query selection](test_healthcare_bank.py), [16-query subsets](test_healthcare_subsets.py), [conservative KCI settings](test_kci_conservative.py), [paired differences](test_direction_pairs.py) and [replay inputs](test_replay_diagnostics.py).

Selection checks cover [training and evaluation splits](test_network_local.py), [binary nulls](test_binary_sign.py), [KCI inclusion and paired comparisons](test_kci_screen.py) and [archive replay](test_replay_selection.py).

The sensitivity analyses cover [opposite alternatives](test_direction.py), [OLS scaling](test_ols_sensitivity.py), [collider rules](test_collider_rules.py), [error counts](test_collider_checks.py) and [archive validation](test_robustness_archive.py).

The paired follow-up checks [sign contrasts](test_sign_extension.py), [adaptive searches and threshold selection](test_nonlinear_graphs.py), [trace replay](test_check_nonlinear_graphs.py) and [archive validation](test_paired_archive.py).

The paired KCI controls cover [shared innovations and contrasts](test_kci_controls.py), [independent numerical checks](test_check_kci_controls.py) and [resampling with reselection](test_kci_reselection.py).

The KCI dimension checks cover [the grid](test_kci_dimension.py), [independent numerical calculations](test_check_kci_dimension.py), [development selection and inference](test_kci_inference.py), [costs and failure handling](test_kci_dimension_summary.py), [independent counts](test_check_kci_tables.py) and [fresh replication](test_kci_replication.py).

Install the required backends using the [reproduction guide](../docs/reproduction.md). The fixtures for causal-learn 0.1.3.8 and 0.1.4.8 require separate environments.

For the [second release](../docs/evaluation-plan-v2.md), see [conditional generators and calibration](test_challenge.py), [independent reconstruction](test_check_challenge.py), [PC-Stable traces](test_large_graphs.py), [tuning and concurrency](test_budget_scale.py), [rating stability](test_rating_stability.py) and the [external test interface](test_participate.py).

- [Core contracts](test_contract.py), [calibration](test_calibration.py), and [frontier summaries](test_frontier.py) cover rejection and comparison logic.
- [R adapters](test_r_extensions.py), [kernel extensions](test_kernel_extensions.py), and [SplitKCI](test_splitkci.py) cover implementation behavior.
- [Analytic and legacy conformance](test_legacy_conformance.py) and [optional backend conformance](test_native_conformance.py) compare independent calculations or direct package calls against the benchmark interface.
- [Replay chunks](test_replay_chunks.py), [split verification](test_verify_splits.py), and [resource verification](test_verify_runtime.py) cover results assembly and checks.
- [Typed graphs](test_typed_graph.py) and [FCI graphs](test_fci_graph.py) cover discovery workloads.

[Installation and test evidence](../results/verification/fresh-install.json) · [Project overview](../README.md)
