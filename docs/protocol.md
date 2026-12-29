# Experimental protocol

The [KCI comparison without a lower size limit](kci-conservative-plan.md) and [HEALTHCARE query comparison](healthcare-plan.md) extend the preceding studies after inspection of their results. [Kernel ridge GCM contrasts](../results/direction/pairs/README.md) reuse the entire direction study.

Three follow-up analyses address [network selection and target omission](network-local-plan.md), [binary common causes](binary-sign-plan.md) and [every KCI configuration within a specified range on one earlier null](kci-screen-plan.md). Each plan states which outcomes were already known. [Reproduction](selection-replay.md)

Two retrospective analyses vary the [direction of dependence](direction-plan.md) and the [rule for declaring colliders](collider-rules-plan.md). We identified the questions using previous results and recorded the new designs before computing the follow-ups. The [OLS scale comparison](../results/sign-extension/ols.md) is a diagnostic. These analyses leave the initial ratings and graph thresholds unchanged.

The later [sign comparison](sign-extension-plan.md) adds four methods to the existing linear controls. The [nonlinear graph plan](nonlinear-graphs-plan.md) uses separate training graphs to choose among three thresholds per method. The original schedules below retain their original thresholds and rosters.

## KCI settings in high dimension

The [sensitivity study](kci-dimension-plan.md) reuses the first eight standalone cases from v2.0.0. Development samples have a separate seed. The [replication](kci-replication-plan.md) evaluates five fixed settings on fresh draws at dimension 100. Two were chosen on development samples and two were identified after inspecting the original evaluation results. The fifth is the original configuration. [Results and reproduction](../results/kci-dimension/README.md)

## Second release

We published the [plan and four manifests](https://github.com/snu-causality-lab/ci-test-benchmark/tree/edd59fafc1b344d823625b01a6925d46e36600c1/suites) before generating the new evaluation samples. The [plan](evaluation-plan-v2.md) specifies conditional margins, alternatives, eligibility criteria and resampling units. The implementation and the results are in a later commit. This is a public evaluation. Authors can tune to these cases, so please report any use of the evaluation data during development.

The [17 standalone cases](../results/challenge-v2/README.md) keep candidates fixed within input type. Native rejection rates are primary. A secondary comparison requires every candidate to finish and reach 2.5–7.5% Type I error after independent null calibration. Those reference samples come from the known generator. In practice, an investigator may have no such samples. The [graph evaluation](../results/large-graphs/README.md) uses native decisions and separates training from evaluation by DAG.

Two analyses revisit known designs. [Rating stability](../results/rating-stability/README.md) quantifies the effects of resampling and omitting one design. [Tuning and throughput](../results/budget-scale/README.md) compares choices under measured CPU budgets and parallel batches of independent queries. All intervals are pointwise. The studies use different candidate sets and answer different questions.

## Data and population truth

| Evaluation | Design and evidence |
| --- | --- |
| Development and tuning | The [pilot](../suites/pilot.json) spans linear Gaussian, post-nonlinear, heteroskedastic, threshold-and-interaction, binary categorical, and mixed populations. The [precision suite](../suites/precision.json) increases repetitions for selected mechanisms, and the [tuning plan](../suites/tuning-plan.json) defines the matched development workload. |
| Original holdout | The [frozen suite](../suites/holdout-frozen.json) uses generators and seeds distinct from development. Each case has 320 reference nulls, 400 evaluation nulls, and 200 replicates per alternative. |
| Six-method extension | The [accuracy suite](../suites/extension-frozen.json) compares six additions with applicable existing methods. Three cases reuse the holdout's generator families, and two categorical cases reuse a development law. Fresh seeds supply 100 reference nulls, 160 evaluation nulls, and 80 replicates per alternative. |
| GFCM and FFCI comparison | The [accuracy suite](../suites/gfcm-ffci-accuracy.json) uses fresh seeds on the five extension scenarios, with the same replicate counts. The [cold suite](../suites/gfcm-ffci-cost.json) profiles mixed, categorical, and continuous inputs. The [fixed queries and PC-Stable runs](reproduction.md#run-the-gfcm-and-ffci-comparison) add both procedures to existing monotone, binary, and mixed graph models. |
| Typed mixed-data comparison | The [accuracy suite](../suites/typed-mixed-accuracy.json) adds nominal and ordinal endpoints and conditioning sets with continuous and nominal columns. Linear Gaussian and binary-only scenarios serve as controls. The [cold suite](../suites/typed-mixed-cost.json) measures one continuous, one categorical, and one mixed scenario. |
| Mixed generator replay and calibration | The [replay manifest](../suites/mixed-replay.json) covers the published GFCM and Popescu generators and a paired sawtooth factorial. [GFCM CC ranks](../results/mixed-replay/gfcm-cc-ffci-rank/README.md) · [Sawtooth oracle CRT](../results/mixed-replay/README.md#same-statistic-oracle-crt) |
| Resource profiles | The [cold suite](../suites/extension-cost.json) includes samples of 384, 768, and 1,536 with five conditioning variables. Each condition has five null and five alternative evaluation datasets and one reference dataset. |
| Discovery | Fixed query banks and adaptive workloads compare test inputs and discovery decisions on paired datasets. See the [discovery workload](#discovery-workload). |

Under the standalone synthetic nulls, the endpoint noises are independent given observed Z. Several holdout and challenge alternatives change the joint law while preserving conditional endpoint marginals. The typed and paper-derived alternatives can change the conditional response marginal. Mechanisms include sign-changing residual association and dependence between residual magnitudes. Graph query labels come from population calculations or population graphical relations. D-connection needs faithfulness or a distribution-level check to imply dependence. [Data provenance](data.md) · [The ADEMP simulation design framework](https://doi.org/10.1002/sim.8086)

The archived [paper-replay manifest](../suites/paper-replay.json) documents two published simulation designs. The [independence checks](experiment-checks.md) record what the freeze and sample digests establish about separation between workloads.

| Population | What the alternatives change |
| --- | --- |
| Transformed Gaussian copula | Correlation of the conditional normal innovations. One alternative reverses its sign across a covariate. |
| Tail coupling | Association between residual magnitudes, with independent signs. Conditional covariance of the observed endpoints is zero. |
| Continuous–binary | The Bernoulli propensity depends on a centered score of the continuous endpoint. The symmetric score changes dispersion while leaving conditional covariance zero. |
| Dense and sparse categorical | A latent Gaussian correlation couples two thresholded endpoints. Conditioning on two or seven binary variables changes the density of exact strata. |

In the development location-scale cases, sign-flipping a correlation of constant magnitude preserves Gaussian conditional mutual information and averages the conditional covariance to zero. Mixing correlations of both signs at each conditioning value also cancels conditional covariance, while squared standardized residuals remain associated. Interpret strength within each mechanism and endpoint type. [Development generators](../ci_benchmark/dgps.py) · [Holdout generators](../ci_benchmark/holdout_dgps.py) · [Suite manifests](../suites/)

## Comparability

- **Inputs.** Methods receive the same observations in the same endpoint order on each paired replicate. Data hashes make pairing verifiable. Stochastic variants such as fitted and oracle CRT deliberately share designated RNG streams. The [endpoint-order experiment](../results/endpoint-order/summary.csv) separately evaluates asymmetric tests.
- **Configurations.** The inventory records the release, preprocessing, statistic, nuisance fit, null approximation, and resampling budget. The runner screens on input track and conditioning dimension. Check individual backend requirements as well. For example, the author SDCIT backend requires nonempty Z and a sample size of at least eight divisible by four. [Configuration inventory](../results/typed-mixed/catalog/implementations.csv) · [Case matrix](../results/typed-mixed/catalog/case-method-matrix.csv) · [SDCIT adapter](../ci_benchmark/sdcit_adapter.py)
- **Tuning.** The matched development search uses the prespecified family budget and size screen described below. Built-in per-query tuning uses that query's data, follows the backend's split or cross-validation, and stays inside the measured call.
- **Oracle information.** Oracle CRT receives the true conditional sampler. Reference-matched calibration receives null draws from the simulation generator. These comparisons diagnose components under extra information. The inventory flags oracle methods.
- **Resources.** Extension workers inherit affinity to one logical CPU and numerical thread limits. CIml and FastKCI select the sequential joblib backend. Independent jobs can run simultaneously. The original holdout uses the recorded platform within each case. Compare cost within one host and execution mode. [Execution setup](reproduction.md#install-the-recorded-backends) · [Linux CPU affinity](https://man7.org/linux/man-pages/man2/sched_setaffinity.2.html)

### Development selection

The plan matches development populations and dataset counts for two candidates each for GCM-KRR ridge strength, KCI bandwidth, and RCoT feature count. Each method family receives one CPU, 1 GiB of memory, and 480 seconds on the same host, including imports, worker startup, data generation, and all trials. A candidate must complete every call and meet a one-sided upper size bound of .10 at nominal .05 in all three populations. Exact binomial bounds use Bonferroni correction over 18 candidate-by-null checks at simultaneous error .05. Eligible candidates are ordered by descending mean nominal power with equal weight per population, then by lower worst-case size bound. Further ties favor the default, then the first candidate by identifier. The recorded selection found no eligible candidate. [Tuning plan](../suites/tuning-plan.json) · [Selection code](../ci_benchmark/tuning.py) · [Selection record](../results/tuning-budget/selection.json)

### Hyperparameter sensitivity

The [sensitivity experiment](../results/sensitivity/README.md) reports every setting in a [separate grid](../suites/sensitivity.json). It uses fresh seeds after a bandwidth-dependent ordering emerged on a previous holdout. The primary comparison repeats that design. It is a replication on new draws from a known generator. It provides no independent evidence about selecting a setting for an unseen population.

Each setting receives the same generated data. Smaller sample sizes within a source use nested prefixes. The 199/200 comparison crosses both sample sizes with both empirical bandwidth scales. Feature counts within a method use the same RNG seed. Changing the count can change the random maps throughout the calculation. The optional [large-sample follow-up](../suites/sensitivity-features.json) uses separate seeds and nominal decisions. R and Python see the same inputs and have different random-feature streams.

Pointwise percentile intervals use 2,000 paired bootstrap resamples of complete datasets. Within a source, each split and alternative has its own index stream. The same resampling indices apply across configurations and nested sample sizes. For matched rates each resample recomputes the cutoff from the resampled reference nulls, then evaluates it on resampled nulls or alternatives. A tied reference p-value counts against rejection. The matched comparison requires a complete reference stream. The summary retains failure bounds and omits paired intervals for incomplete settings. These intervals do not adjust for choosing a configuration after viewing all results.

## Measurement and uncertainty

The standard accuracy summaries estimate rejection rates under the null and each alternative at nominal levels .01, .05, and .10. The [mixed generator replay](../suites/mixed-replay.json) uses .05. With `B` reference draws and `k` reference p-values at or below the evaluated p-value, its reference-matched p-value is `(k + 1)/(B + 1)`. This includes ties and the evaluation draw, and requires a complete independent reference stream. Report attained size on fresh null datasets alongside power and the finite reference grid. The null diagnostics record mass at zero and one, both directional deviations from the uniform CDF, and the minimum null evaluation p-value and its matched rank. Discrete p-values and ties can further limit attainable size. [Monte Carlo ranks](https://doi.org/10.1007/s11749-017-0571-1) · [Calibration implementation](../ci_benchmark/calibration.py)

Wilson intervals describe evaluation-sample variability conditional on the reference stream. The two-stage paired bootstrap resamples reference and evaluation rows independently, using common row indices across methods. The paired denominator counts shared successes. [Raw-to-summary verifier](../verify_holdout.py)

The cold profile forks an isolated worker. Adapter wall and CPU time include input conversion, lazy loading, fitting, and resampling. CPU time and peak RSS cover the worker process and its threads. Peak RSS includes the interpreter. Isolation wall time includes the fork, communication, and cleanup. Dataset generation, hashing, and queue time sit outside measured call time. Reusable workers report latency and omit per-call RSS. Summaries retain statuses and report median and 95th-percentile cost for completed calls. Incomplete calls contribute to the attempt denominator and rejection-rate bounds. [Process resource usage](https://man7.org/linux/man-pages/man2/getrusage.2.html) · [Python clocks](https://docs.python.org/3/library/time.html#time.process_time)

Keep source, runtime, backend version, and execution mode with measurements. [Reproduction](reproduction.md) · [Backend conformance](implementation.md)

The descriptive frontier screens deployable nominal tests at .05 for full completion and a pointwise 95% Wilson upper size bound at or below .10. It compares observed power and available resource measures within one execution mode. Each conclusion describes the evaluated population and operating point. [Frontier code](../ci_benchmark/frontier.py)

## Discovery workload

Fixed query banks isolate Type I error, power, and elapsed time by conditioning order and truth class. Adaptive searches use the same graph algorithm with alternative CI backends on paired datasets. Earlier decisions can change which queries the search reaches. Report the actual query counts and latency, and compute paired Monte Carlo uncertainty across datasets.

The [PC-Stable](../ci_benchmark/graph.py) and [typed PC-Stable](../ci_benchmark/typed_graph.py) workloads measure skeleton and unshielded collider recovery under their declared separating-set rule. The [FCI workload](../ci_benchmark/fci_graph.py) compares adjacency, endpoints, arrowheads, and exact PAG recovery on two latent-confounded observed chains. Its checks establish population query labels and endpoint marks before finite-sample evaluation. [Population and oracle checks](experiment-checks.md#population-labels-and-aggregation) · [Zhang, FCI orientation rules](https://doi.org/10.1016/j.artint.2008.08.001)

### Discovery across sample sizes

The [manifest](../suites/discovery.json) specifies the ten scenarios, the methods eligible for each panel, sample sizes and random streams. The [generator](../extension/discovery_models.py) and [runner](../extension/discovery.py) implement these choices. All generators in this comparison are synthetic benchmark designs.

| Design | Data and population check |
| --- | --- |
| Random order and preferential attachment | Six seven-node Gaussian DAGs per rule. A random ordering starts with two parents of a common child. Each later vertex selects one or two earlier parents uniformly or in proportion to current total degree, without replacement. Signs are random and absolute coefficients range from .35 to .85 in hundredths. Independent standard Gaussian noise enters each equation. Exact rational partial covariances determine CI. The [degree-based sampling rule](https://doi.org/10.1126/science.286.5439.509) makes no assumption about a power law in seven vertices. |
| Binary fork and mixed sinks | Two [six-node networks](../ci_benchmark/typed_graph.py) with exact integer masses. In mixed sinks, two binary parents each emit a separate Gaussian leaf with variance one. Polynomial identities handle conditioning on these leaves. |
| Ordinal and mixed colliders | The five-node DAG has edges 0 → 2 ← 1 and 2 → 3 ← 4. Enumeration over 243 positive states checks conditional table ranks with integer arithmetic. All five variables have three ordered levels in the ordinal panel. The mixed panel adds independent uniform noise on [−.35, .35] to variables 0, 3 and 4, declares 1 ordinal and 2 nominal, and shares the discrete draws. Disjoint intervals preserve the original categories and all CI statements. This design excludes overlap between adjacent categories. |
| Latent double collider and noncollider chain | The two [latent Gaussian models](../ci_benchmark/fci_graph.py) have four observed nodes and one latent common cause. Exact observed covariances, d-separation on the full DAG and equivalence-class witnesses check the CI labels and PAG marks. |
| Monotone observations | The random-order DAGs and latent double collider each have a matching transformed scenario. Even-indexed variables use x + 0.8x³ and odd-indexed variables use asinh(2.5x). The mapping is invertible. The transformed and original samples share their underlying draws. |

Every scheduled graph must recover the target skeleton and unshielded colliders or PAG with population CI answers. The [PC-Stable skeleton search](https://jmlr.org/papers/v15/colombo14a.html) freezes neighborhoods at each conditioning order. It takes the first separating set in sorted order and scores only unshielded collider orientations. FCI uses causal-learn 0.1.4.8, FAS depth two and unrestricted path length. Both algorithms test at .05 through order two. All methods use the [registered defaults](../ci_benchmark/methods.py) and the smaller endpoint index as X. Each method sees the same data and type declarations supported by its adapter. G² treats ordinal levels as categories. The linear methods on monotone data are model-restricted controls.

**Fixed queries and adaptive searches.** The fixed bank samples up to four distinct queries per graph, order and truth class, independently of observed data and test results. For each dataset, average rejection rates equally over represented orders within each truth class. Balanced accuracy is (1 − Type I error + power) / 2. The by-order table instead pools counts within a cell. Rejection rates among adaptive requests depend on earlier decisions and the realized search path. They describe the selected queries only.

The runner measures the original adaptive search first. A query has one answer per method and dataset. Subsequent fixed queries and replays reuse that answer, evaluating previously unseen queries with the same query-specific seed policy. The first replay replaces the first wrong decision with its population answer. The separate mixed-sinks replay changes only the missed dependence between 1 and 2 given 3, when reached. Each rerun follows its own resulting search path. These diagnostics use truth after measurement and cannot be deployed as tests.

**Paired comparisons.** Each scenario and sample size has 48 draws. For each random graph rule there are eight draws on each of six fixed DAGs. Even-numbered draws predict the sign of the difference in odd-draw mean adjacency F1 using either fixed balanced accuracy or even-draw adjacency F1. All observations in a comparison must be complete. Differences within 10⁻¹² count as ties, including ties in the outcome. Report joint coverage for the two predictors. Comparisons share data and methods, so their counts are descriptive. This split measures transfer to fresh data on the same graphs.

Pointwise 95% percentile intervals use 2,000 resamples of whole datasets, paired across methods within each graph and parity. The intervals condition on the chosen graphs and query banks. The leave-one-DAG-out column counts how many of the six omissions preserve the fixed-query agreement verdict. F1 is undefined if both sets are empty. Precision and recall require a nonempty predicted and true set, respectively. The tables retain the number of defined values and successful runs. Skeleton SHD counts added and missing adjacencies. FCI endpoint F1 counts a shared edge with a different mark as one missing and one extra endpoint mark.

**Resources.** Each process handles 12 draws of a single method, scenario and size on one logical CPU. Wall and process CPU times include the original adaptive search and its CI calls. Data generation, population checks, fixed queries and replays are outside the timer. The first draw includes any lazy backend initialization during the search. Warm summaries omit the first draw of each process. Peak RSS is the largest process high-water reading after a measured search and can include prior diagnostics in the same process. Allocation hosts and concurrent workloads varied. [Results and limitations](../results/discovery/README.md)

## Choosing a test across generators

This [retrospective analysis](../results/transfer/README.md) asks how much graph recovery changes when a researcher chooses a CI test using labelled simulations from a different generator. We specified the [transfer comparison](../suites/transfer.json) after inspecting the [discovery results](../results/discovery/README.md). It uses the archived nominal decisions at 5% with no additional CI calls. Neither the cutoff nor the candidate list depends on target performance.

### Source and target

The search algorithm, input panel, candidate configurations and sample size stay fixed. For each row below, take either side as the source and evaluate each scenario on the other side as a target. Multiple source views receive equal weight. An original dataset and its transformed view always stay on the same side.

| Search and panel | First source | Second source |
| --- | --- | --- |
| PC-Stable, continuous | Random order and its monotone view | Preferential attachment |
| PC-Stable, categorical | Ordinal collider | Binary fork |
| PC-Stable, mixed | Mixed sinks | Mixed collider |
| FCI, continuous | Latent double collider and its monotone view | Latent noncollider chain |

At each sample size there are eight directions and ten target scenarios. Every rule uses the same four continuous or five categorical or mixed candidates from the [discovery manifest](../suites/discovery.json). Some are intentionally model-restricted controls. Each transferred rule chooses on 24 even-numbered datasets per source view. Hold that choice fixed across the 24 odd-numbered target datasets. The reversed split exchanges even and odd throughout. Both splits reuse the same archive.

### Rules and outcomes

| CSV rule | Selection criterion |
| --- | --- |
| `fixed` | Highest mean balanced accuracy on the source fixed queries |
| `pilot` | Highest mean adjacency F1 in source searches |
| `uniform` | Expected outcome if each eligible test is equally likely, without simulation labels |
| `local_fixed`, `local_pilot` | Corresponding source criterion applied to the training half of the target scenario |
| `oracle` | Highest mean F1 on the evaluation half itself, an optimistic hindsight reference |

The two source rules need labels for the source only. The local rules assume access to labelled simulations of the same graphs. We also compare both source rules with always using GFCM, the only configuration shared by all three panels. This common reference was chosen for the retrospective comparison. All candidates within 10⁻¹² of the maximum unrounded score share equal weight. For ties and uniform selection we average the individual outcomes without combining graphs or p-values. A missing trial or failed call stops this complete-archive comparison. No method is dropped to obtain a complete panel.

The primary contrast is the target mean adjacency F1 of `fixed` minus that of `pilot`. Regret is the best observed target mean minus the selected mean. The best observed mean can overstate attainable performance. The `minus_local` columns subtract the corresponding same-scenario control, so a negative value indicates a loss from transferring. Fixed-query Type I error and power average the native rejection fractions equally over represented orders within each truth class and then over datasets. They are evaluation outcomes only. No target size screen or generator-specific calibration enters selection.

Target costs are means of the original warm searches, excluding the first replicate in each block of 12. All 24 odd draws and 20 of 24 even draws are warm. Peak RSS is the largest recorded worker high-water mark among eligible winners on that half, including earlier activity in the process. The measurements exclude the cost of choosing a method. Worker hosts varied. The orientation columns contain mean collider recall only when defined throughout the cell, and FCI additionally reports mean endpoint F1 and exact PAG recovery.

### Uncertainty and weighting

We report two paired bootstrap summaries from 4,000 resamples. Each resample keeps all methods together on each dataset, preserves graph and split membership, and uses common draws for linked views. A random stream is keyed by data stream, sample size, graph seed and parity. This also preserves shared discrete observations across the ordinal and mixed views.

- The 2.5th and 97.5th percentiles in `_lo` and `_hi` hold the observed training choices fixed and resample evaluation datasets. These are pointwise 95% intervals conditional on the observed choices, graphs and query banks.
- The `_reselect_lo` and `_reselect_hi` percentiles also resample the training data and repeat the selection in every draw. These ranges describe sensitivity to choosing among close scores. Selection is discontinuous near ties, so the ranges carry no nominal coverage claim. Method selection weights average over training resamples with ties divided equally.

The main mean weights each of the 50 scenario and sample-size cells equally. In `equal_streams`, average the views within each search, panel, target stream and sample size first, giving 40 equal contributions. Group summaries weight their cells equally. We pool each bootstrap draw before taking percentiles. Positive, tied and negative counts always refer to individual cells. These dependent counts do not support binomial inference. The intervals have no multiplicity adjustment.

Each panel offers only one other source. The two Gaussian DAG rules share initial seeded colliders. Sample sizes, observation laws, graph structure and graph size can affect performance, and some changes occur together. These results are conditional on the chosen simulations and cannot establish generalization to independent networks.

## External fitted networks

The [external suite](../suites/networks.json) compares the discovery panel's default configurations on simulated draws from nine fitted Bayesian networks. Each data type has three sources. We pair every method on all 48 draws at each of five sample sizes per source and keep all replicates of each network together when selecting a test. [Network provenance and sample generation](../extension/networks-data/README.md)

### Fixed conditional independence queries

We select up to four nulls and four verified alternatives at each represented conditioning order from zero through two. We use d-separation for nulls. For alternatives, we also check that the fitted distribution has a numerical dependence witness of magnitude at least \(10^{-7}\). The witness is an absolute partial correlation in Gaussian networks, a conditional probability residual after variable elimination in categorical networks, or a conditional correlation between numeric variables or category indicators in a Gaussian mixture. These effect magnitudes have different interpretations. The candidate search prefers distinct endpoints and variable types. CHILD, HEALTHCARE and SANGIOVESE have fewer represented orders. [Query and population calculations](../extension/network_truth.py)

Each method receives identical observations and declared column types where supported. For all methods, a constant endpoint in the sample returns a shared \(p=1\) without a backend call. We drop sample-constant conditioning columns and report these cases separately. Declared factor levels remain in the input metadata, including levels unobserved in a specific draw. All configurations use their nominal cutoff \(\alpha=.05\). We report rejections among valid answers and the bounds obtained by treating failed queries as rejections or nonrejections. Balanced accuracy for selection gives a failed query zero credit in its truth class. [Execution and failures](../extension/networks.py)

For each network, sample size and method, we pool the fixed null queries from even-numbered draws as the reference, evaluate on odd-numbered draws, then reverse the roles and pool the two evaluation halves. The guide counts a rejection when the inclusive rank `(1 + count(reference p ≤ evaluated p)) / (B + 1)` is at most 0.05, where B is the number of reference nulls. A missing reference answer disables that fold and the pooled estimate. The [original calculation](../extension/calibrate_networks.py) uses valid reference answers and credits a fraction of rejections at the cutoff to attain 5% in the reference half. Both rules depend on labeled simulations from the same network. Within a draw, queries can share observations and have different null distributions. The comparison describes this query mixture. [Coverage and power under both rules](../results/networks/rank-calibration/README.md)

### PC-Stable and test selection

For each network we choose at most 12 ancestral variables by topological order, prioritizing more parents, then more children and the upstream node order. PC-Stable uses the nominal 5% cutoff and allows up to two conditioning variables. We compare the estimated skeleton with the generating skeleton and with PC-Stable's result under a d-separation oracle at the same depth. The oracle comparison identifies errors due to the depth limit and the search ordering under graph CI labels. We assign failed searches zero utility for selection and report completed-search scores and failures separately.

We compare two selection rules, balanced accuracy on fixed queries and adjacency F1 on pilot graph searches. We lock choices from the earlier synthetic experiments before evaluating any external network, giving equal weight to each development stream in a panel. In a second analysis, each external network is held out while the two other networks in its panel select a test at the same sample size. We use even replicates for selection and odd replicates for evaluation, and report the reversed split. Ties give all winning configurations equal weight. The comparisons include uniform choice, a data-type default and GFCM. Uncertainty uses 2,000 paired resamples of draws within each network and sample size, both with choices held fixed and with selection repeated for the external-network splits. Results condition on the nine selected models.

The [training-time replay](../results/networks/budget-replay/README.md) gives both rules the full fixed-query phase time as a common ceiling within each target and split. It takes the longest prefix of complete training rounds in ascending replicate order. Each round includes one draw from each source and every candidate. An attempted phase with a failure contributes its recorded time and receives the original failure treatment in the score. If the first complete round exceeds the ceiling, the rule uses the type-specific default. Successive rounds use recorded phase times and preserve the original worker histories. The replay evaluates archived choices on the same held-out target draws, with paired intervals conditional on the choices. A separate [oracle-stratified summary](../results/networks/README.md#sensitivity-to-the-graph-target) describes how both graph targets and network composition affect the reported contrasts.

In a separate [MEHRA diagnostic](../results/networks/mehra-cutoffs/README.md), we fixed the two previously selected methods and estimated a cutoff for each from the even target draws. Each search on the odd draws rejected for `p < cutoff` using the original empirical fifth percentile. This intervention uses target labels and lets the sequence of queries change. It cannot establish Type I error control for adaptive queries.

### Resource measurements

Each worker and its descendants are bound to one logical CPU. Fixed queries and graph search have independent caches. We alternate their order by replicate, identify warm runs by a previous completed track in the same worker and measure wall and CPU time separately. The maximum recorded RSS is the worker's lifetime high-water mark and can include the previous track. Each track has a 240-second limit and each backend call a 60-second limit. The supervisor records completed answers and elapsed wall time on a deadline, with CPU and RSS unavailable for tracks interrupted by a deadline. Slurm parallelizes independent shards.

The benchmark measures conditional independence (CI) for scalar endpoints in i.i.d. observational data. A configuration specifies the statistic, backend version, preprocessing, nuisance fit, bandwidth or regularization, null approximation, and resampling budget. Results apply to the populations, sample sizes, and settings in the manifests. Unrestricted continuous CI admits no distribution-free guarantee with nontrivial power across the full alternative class. [Shah and Peters](https://doi.org/10.1214/19-AOS1857)

## Calibrated power on common conditions

The [comparison guide](ci-tests/README.md) rates each configuration on eligible conditions. The [standalone](../results/common-panel-power/README.md) and [network](../results/networks/rank-calibration/README.md) panels fix the candidate roster and retain a jointly scheduled condition when every candidate completes the null and alternative runs and reaches an attained calibrated Type I error from 2.5% to 7.5%. The tables include excluded conditions. We average retained conditions within each fitted network or generator group before averaging groups. Comparisons still depend on the shared eligibility rule and the available reference nulls.

The [retrospective sensitivity analysis](../results/size-selection/README.md) repeats this comparison on all complete conditions and on complete conditions without ties at the reference cutoff. It also recomputes the guide grades after removing the size screen and checks the effect of retaining it for network queries alone. All versions retain inclusive ranks. The [separate challenge panels](../results/challenge-v2/README.md) weight each setting equally per alternative and stay outside the guide grades. The exact beta-binomial exclusion probabilities assume independent draws from a common continuous null distribution. They do not apply to dependent network query banks.
