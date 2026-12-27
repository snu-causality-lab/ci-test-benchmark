# Experiment independence checks

## Second release

The [public design commit](https://github.com/snu-causality-lab/ci-test-benchmark/commit/edd59fafc1b344d823625b01a6925d46e36600c1) preceded generation of the new standalone and graph samples. It specifies cases and rules. The code was developed separately. During execution we implemented a missing sign-changing alternative and [reran the entire budget study](../results/budget-scale/README.md#evaluating-the-choices). We also parallelized the verification of independent graph traces after a serial verification timed out. No draws or planned comparisons were removed.

The [standalone replay](../results/challenge-v2/independent.json) checks the generated values and the 8,400 comparisons across nested conditioning sets. It independently reconstructs the native and inclusive-rank point estimates. Methods on a draw are paired. Different dimensions with shared endpoints are also dependent. [Additional numerical checks](../results/challenge-v2/nulls.json) were chosen after observing high rejection rates. The [graph analysis](../results/large-graphs/README.md) resamples whole evaluation DAGs within each density. Its monotone and Gaussian observations share the same underlying sample.

The [stability analysis](../results/rating-stability/README.md) uses the original observations and ratings. The [tuning study](../results/budget-scale/README.md) uses fresh draws from previously explored mechanisms. The [public entry example](add-a-test.md) illustrates the reporting interface on two known settings. These three exercises provide no independent confirmation of the original ratings.

## Original holdout and extension

The original holdout uses generator implementations and a seed distinct from tuning. None of the six development candidates passed the size screen, so the holdout compares defaults and sensitivity settings. The freeze records template and selection hashes and checks generator identifiers and seeds. An external dated commitment would be needed to establish that the holdout design was inaccessible during selection. [Frozen suite](../suites/holdout-frozen.json) · [Case template](../suites/holdout-cases.json) · [Selection](../results/tuning-budget/selection.json)

The six-method extension draws new samples from existing generator laws. Its short copula and tail cases retain the corresponding holdout dimensions and effects, the mixed case changes sample size, and its two categorical cases use a development law. The cost suite changes the seed again. Interpret these as procedure and sample-size comparisons on specified populations. The identity and monotone observation models in the graph comparison use paired latent draws to test sensitivity to the observation scale. [Extension suite](../suites/extension-frozen.json) · [Cost suite](../suites/extension-cost.json)

## Separate reference and evaluation data

The reference, null evaluation, and alternative keys enter seed derivation before data generation. Methods use the same data hash under the same key. The independent [split verifier](../verify_splits.py) reads the raw files without importing the runner or scorer. It checks the expected case, split, alternative, replication, and method coverage, and requires every dataset key to have a distinct recorded digest. This establishes recorded non-reuse within each verified suite. The analytic DGP construction and seed derivation support the sampling assumptions. [Verification receipts](../results/verification/)

The checks verified 5,600 original holdout datasets, 1,940 extension accuracy datasets, and 66 cold profile datasets. The digest sets are disjoint across the three suites. [Cross-suite check](../results/verification/cross-suite-reuse.json)

## Population labels and aggregation

For the standalone experiments, the CI labels follow from the [conditional construction](protocol.md#data-and-population-truth). The runner's split-label assertion verifies that each result is filed under the expected label.

The binary models enumerate population mass tables. For FCI, the truth bank covers two four-node observed chains with latent confounding. Exact Gaussian partial covariances and d-separation in the full DAG agree on all 48 possible CI queries across the two models. Unshielded colliders determine the invariant arrowheads. Pairs of Markov-equivalent maximal ancestral graphs witness the endpoint variability denoted by circles. The pinned FCI implementation returns both PAGs when it uses the population query oracle. [Binary query truth](../ci_benchmark/typed_graph.py) · [FCI population and oracle checks](../ci_benchmark/fci_graph.py)

The [sample-size comparison](protocol.md#discovery-across-sample-sizes) checks all 4,550 population labels across 18 underlying graph instances against NetworkX d-separation. The [trace verifier](../extension/check_discovery.py) reruns the same searches from recorded p-values. This checks consistency with the recorded decisions. The [backend repeat](../extension/repeat_discovery.py) independently recomputes p-values for two draws per method and scenario at n = 250. Rankings use disjoint draws within the same graph. Replays that correct a CI decision use the population answer only after the measured search. [Results](../results/discovery/README.md)

The summary verifier independently recomputes rejection counts, paired intervals, and other summaries from raw results. [Summary verification](../verify_holdout.py)

## Test selection across generators

The [transfer analysis](protocol.md#choosing-a-test-across-generators) reuses the discovery samples. The [table checker](../extension/check_transfer.py) derives the source views from the discovery manifest, compares all 380 archived method pairs and checks the selected methods by comparing each candidate with every rival. Both splits cover 600 choices and 700 contrasts in total. [Table checks](../results/transfer/checks.json)

The [bootstrap replay](../extension/replay_transfer.py) separately reconstructs outcomes from the recorded graphs and fixed-query decisions. It reuses the graph definitions and query bank. An alternative implementation of the same resampling design checked 1,568 contrast intervals across settings and pooled summaries. The maximum absolute numerical difference was below 10⁻¹⁵. This checks reproducibility conditional on the recorded samples. It supplies no external validation of the selection rules. [Replay result](../results/transfer/replay.json)

The repository includes summary tables, hashes, and software provenance. The original holdout uses host aliases in its exported metadata. The tuning selection retains its recorded bytes for digest verification. Full raw shards remain in the experiment archive.

## Typed mixed-data comparison

The same prespecified queries run for eligible configurations with paired sample hashes. Method identifiers and their settings are frozen before evaluation. Oracle CRT receives the generator’s conditional sampler. The balanced and rare-stratum cases differ in category probabilities and sample size, so their contrast combines both changes. Sawtooth compares a specified adaptation of the published equations. The experiments measure performance on the listed synthetic populations. [Typed manifests](../suites/README.md) · [Provenance](data.md) · [Oracle information and tuning](protocol.md#comparability)

The mixed generator replay uses the authors' evaluation seeds in the GFCM and Popescu subsets and separate seeds for the benchmark's null references. The four sawtooth variants deliberately share their draws within each split and replicate. Paired contrasts resample these replicate blocks. The same-statistic CRT is evaluated on the sawtooth variant with both terms active and uses fresh independent conditional replacement draws within each query. [Replay manifest](../suites/mixed-replay.json) · [Verification receipt](../results/mixed-replay/verification.json)
