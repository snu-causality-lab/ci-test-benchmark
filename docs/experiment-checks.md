# Experiment independence checks

The test is the procedure returning a p-value. The scorer uses that value, the manifest's population label, and the declared significance rule. The generator designer supplies the populations and the runner supplies the sample streams. The checks below establish what evidence enters each comparison independently.

## Original holdout and extension

The original holdout has a separate set of generator implementations and a separate seed from tuning. The prescribed size screen selected none of the six development candidates, so its comparisons concern the listed defaults and sensitivity settings. The freeze records the template and selection hashes. It checks separation by generator identifier and seed. This evidence documents the design and run order. A dated external commitment would be needed to establish that the design was inaccessible during method selection. [Frozen suite](../suites/holdout-frozen.json) · [Case template](../suites/holdout-cases.json) · [Selection](../results/tuning-budget/selection.json)

The six-method extension draws new samples from existing generator laws. Its short copula and tail cases retain the corresponding holdout dimensions and effects, the mixed case changes sample size, and its two categorical cases use a development law. The cost suite changes the seed again. Interpret these as procedure and sample-size comparisons on specified populations. The identity and monotone observation models in the graph comparison use paired latent draws to test sensitivity to the observation scale. [Extension suite](../suites/extension-frozen.json) · [Cost suite](../suites/extension-cost.json)

## Separate reference and evaluation data

The reference, null evaluation, and alternative keys enter seed derivation before data generation. Methods use the same data hash under the same key. The independent [split verifier](../verify_splits.py) reads the raw files without importing the runner or scorer. It checks the expected case, split, alternative, replication, and method coverage, and requires every dataset key to have a distinct recorded digest. This establishes recorded non-reuse within each verified suite. The analytic DGP construction and seed derivation support the sampling assumptions. [Verification receipts](../results/verification/)

The checks verified 5,600 original holdout datasets, 1,940 extension accuracy datasets, and 66 cold profile datasets. The digest sets are disjoint across the three suites. [Cross-suite check](../results/verification/cross-suite-reuse.json)

Matched power uses the simulation reference nulls for calibration and a separate stream for evaluation. It describes whether the test has power at its achieved size in that population. The reference rank can tie and has a finite grid. Nominal accuracy and the fitted deployment arms remain visible alongside the matched and oracle diagnostics. [Measurement and uncertainty](protocol.md#measurement-and-uncertainty)

## Population labels and aggregation

For the standalone nulls the generator draws the endpoint innovations independently before applying endpoint transformations conditional on the same observed Z. The alternative uses a shared signal or a dependent coupling with the same conditional marginals. The runner's split-label assertion checks bookkeeping. The CI claim follows from the conditional construction. [Generators](../ci_benchmark/dgps.py) · [Holdout generators](../ci_benchmark/holdout_dgps.py)

Discovery uses population calculations or checked graph relations to supply a truth bank before asking the sample tests. The binary models enumerate population mass tables. FCI validates against the declared population graph and fixed query bank. The score verification independently replays rejection counts, paired intervals, and other summary arithmetic against raw results. These are checks on distinct parts of the experiment. [Binary query truth](../ci_benchmark/typed_graph.py) · [Latent graph benchmark](../ci_benchmark/fci_graph.py) · [Summary verification](../verify_holdout.py)

The release retains scientific tables, hashes, and software provenance. Exported runtime metadata uses stable host aliases and omits machine-specific paths. The tuning-selection manifest retains its recorded bytes to match the frozen digest. Original result files and full raw shards remain in the experiment archive.
