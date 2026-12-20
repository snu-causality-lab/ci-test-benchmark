# Experimental protocol

The benchmark measures conditional independence (CI) for scalar endpoints in i.i.d. observational data. A configuration specifies the statistic, backend version, preprocessing, nuisance fit, bandwidth or regularization, null approximation, and resampling budget. Results apply to the populations, sample sizes, and settings in the manifests. Unrestricted continuous CI admits no distribution-free guarantee with nontrivial power across the full alternative class. [Shah and Peters](https://doi.org/10.1214/19-AOS1857)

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

## Measurement and uncertainty

The standard accuracy summaries estimate rejection rates under the null and each alternative at nominal levels .01, .05, and .10. The [mixed generator replay](../suites/mixed-replay.json) uses .05. With `B` reference draws and `k` reference p-values at or below the evaluated p-value, its reference-matched p-value is `(k + 1)/(B + 1)`. This includes ties and the evaluation draw, and requires a complete independent reference stream. Report attained size on fresh null datasets alongside power and the finite reference grid. The null diagnostics record mass at zero and one, both directional deviations from the uniform CDF, and the minimum null evaluation p-value and its matched rank. Discrete p-values and ties can further limit attainable size. [Monte Carlo ranks](https://doi.org/10.1007/s11749-017-0571-1) · [Calibration implementation](../ci_benchmark/calibration.py)

Wilson intervals describe evaluation-sample variability conditional on the reference stream. The two-stage paired bootstrap resamples reference and evaluation rows independently, using common row indices across methods. The paired denominator counts shared successes. [Raw-to-summary verifier](../verify_holdout.py)

The cold profile forks an isolated worker. Adapter wall and CPU time include input conversion, lazy loading, fitting, and resampling. CPU time and peak RSS cover the worker process and its threads. Peak RSS includes the interpreter. Isolation wall time includes the fork, communication, and cleanup. Dataset generation, hashing, and queue time sit outside measured call time. Reusable workers report latency and omit per-call RSS. Summaries retain statuses and report median and 95th-percentile cost for completed calls. Incomplete calls contribute to the attempt denominator and rejection-rate bounds. [Process resource usage](https://man7.org/linux/man-pages/man2/getrusage.2.html) · [Python clocks](https://docs.python.org/3/library/time.html#time.process_time)

Keep source, runtime, backend version, and execution mode with measurements. [Reproduction](reproduction.md) · [Backend conformance](implementation.md)

The descriptive frontier screens deployable nominal tests at .05 for full completion and a pointwise 95% Wilson upper size bound at or below .10. It compares observed power and available resource measures within one execution mode. Each conclusion describes the evaluated population and operating point. [Frontier code](../ci_benchmark/frontier.py)

## Discovery workload

Fixed query banks isolate Type I error, power, and elapsed time by conditioning order and truth class. Adaptive searches use the same graph algorithm with alternative CI backends on paired datasets. Earlier decisions can change which queries the search reaches. Report the actual query counts and latency, and compute paired Monte Carlo uncertainty across datasets.

The [PC-Stable](../ci_benchmark/graph.py) and [typed PC-Stable](../ci_benchmark/typed_graph.py) workloads measure skeleton and unshielded collider recovery under their declared separating-set rule. The [FCI workload](../ci_benchmark/fci_graph.py) compares adjacency, endpoints, arrowheads, and exact PAG recovery on two latent-confounded observed chains. Its checks establish population query labels and endpoint marks before finite-sample evaluation. [Population and oracle checks](experiment-checks.md#population-labels-and-aggregation) · [Zhang, FCI orientation rules](https://doi.org/10.1016/j.artint.2008.08.001)
