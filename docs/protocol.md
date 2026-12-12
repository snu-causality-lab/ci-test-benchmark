# Experimental protocol

The benchmark measures conditional independence (CI) for scalar endpoints in i.i.d. observational data. A configuration specifies the statistic, backend version, preprocessing, nuisance fit, bandwidth or regularization, null approximation, and resampling budget. Results apply to the populations, sample sizes, and settings in the manifests. Unrestricted continuous CI admits no distribution-free guarantee with nontrivial power across the full alternative class. [Shah and Peters](https://doi.org/10.1214/19-AOS1857)

## Data and population truth

| Evaluation | Design and evidence |
| --- | --- |
| Development and tuning | The [pilot](../suites/pilot.json) and [precision suite](../suites/precision.json) cover Gaussian and nonlinear means, heteroskedasticity, sparse categorical data, and mixed inputs. The [tuning manifest](../suites/tuning-plan.json) matches the three data populations, CPU and memory budget, and dataset count. Six candidates spanning ridge strength, kernel width, and feature count received simultaneous one-sided binomial size checks. The [selection](../results/tuning-budget/selection.json) admits no candidate under the prespecified screen. |
| Original holdout | The [frozen suite](../suites/holdout-frozen.json) uses three generators constructed in a separate evaluation pass, spanning five conditions and ten alternatives. Its seeds and generators differ from those used for tuning. Each case has 320 reference nulls, 400 evaluation nulls, and 200 replicates per alternative. The manifest records the holdout template and tuning-selection digests. |
| Six-method extension | The [accuracy suite](../suites/extension-frozen.json) compares six additions with applicable existing methods. Three cases reuse the holdout's generator families, and two categorical cases reuse a development law. Fresh seeds supply 100 reference nulls, 160 evaluation nulls, and 80 replicates per alternative. |
| Resource profiles | The [cold suite](../suites/extension-cost.json) includes samples of 384, 768, and 1,536 with five conditioning variables. Each condition has five null and five alternative evaluation datasets and one reference dataset. |
| Discovery | Fixed query banks and adaptive [PC-Stable](../ci_benchmark/graph.py), [typed PC-Stable](../ci_benchmark/typed_graph.py), and [FCI](../ci_benchmark/fci_graph.py) workloads measure individual population queries and CI calls made by a discovery algorithm. Methods are paired across datasets. |

Under the standalone synthetic nulls, the endpoint noises are independent given observed Z. Shared latent noise or another controlled coupling changes the joint conditional law under alternatives while preserving the conditional endpoint marginals. Alternatives include sign-changing residual association and dependence between residual magnitudes. Published DGP replays use the source's generator, which can change conditional marginals across hypotheses. Graph query labels come from population calculations or population graphical relations. D-connection needs faithfulness or a distribution-level check to imply dependence. [Published designs](literature.md) · [The ADEMP simulation design framework](https://doi.org/10.1002/sim.8086)

Evaluator access at the time of authoring is process provenance. The freeze verifies distinct named generators and seeds and hashes its inputs. Fresh samples from a familiar generator measure performance in that population. [Experiment independence checks](experiment-checks.md)

| Population | What the alternatives change |
| --- | --- |
| Transformed Gaussian copula | Correlation of the conditional normal innovations. One alternative reverses its sign across a covariate. |
| Tail coupling | Association between residual magnitudes, with independent signs. Conditional covariance of the observed endpoints is zero. |
| Continuous–binary | The Bernoulli propensity depends on a centered score of the continuous endpoint. The symmetric score changes dispersion while leaving conditional covariance zero. |
| Dense and sparse categorical | A latent Gaussian correlation couples two thresholded endpoints. Conditioning on two or seven binary variables changes the density of exact strata. |

See the [frozen manifests](../suites/) for sample sizes, strengths, and eligible methods. The [holdout source](../ci_benchmark/holdout_dgps.py) and [development source](../ci_benchmark/dgps.py) specify the conditional marginals and alternative couplings.

## Comparability

- **Inputs.** Methods receive the same observations in the same endpoint order on each paired replicate. Data hashes make pairing verifiable. Stochastic variants such as fitted and oracle CRT deliberately share designated RNG streams. The [endpoint-order experiment](../results/endpoint-order/summary.csv) separately evaluates asymmetric tests.
- **Defaults.** Configurations use documented releases or revisions. The inventory records benchmark-fixed resample budgets, preprocessing, and empirical, median, or GP-tuned RBF width where applicable. [Configuration inventory](../results/catalog/implementations.csv)
- **Tuning.** The development-only search charges trials and failures to a common family budget. Selection requires size control across development populations and then maximizes mean nominal power. Built-in per-query tuning uses that query's data, follows the backend's split or cross-validation, and stays inside the measured call.
- **Oracle information.** Oracle CRT receives the true conditional sampler. Reference-matched calibration receives null draws from the simulation generator. These comparisons diagnose components under extra information. The inventory flags oracle methods.
- **Resources.** Extension workers inherit affinity to one logical CPU and numerical thread limits. CIml and FastKCI select the sequential joblib backend. Independent jobs can run simultaneously. The original holdout shards use the recorded platform within each case. Use the one-host cold profile for cost comparisons.

## Measurement and uncertainty

Estimate nominal rejection rates under the null and each alternative at every target level. Reference-matched p-values equal one plus the count of reference p-values at or below the evaluated p-value, divided by one plus the number of reference draws. This rank includes ties and the evaluation draw. Matching requires a complete independent reference stream. Report attained size alongside power and the finite reference grid. [Monte Carlo ranks](https://doi.org/10.1007/s11749-017-0571-1)

Wilson intervals describe evaluation-sample variability conditional on the reference stream. Method contrasts reuse identical datasets. The two-stage paired bootstrap resamples reference and evaluation rows independently, using common row indices across methods. The paired denominator counts shared successes. Discovery reports fixed-query Type I error and power by conditioning order, adaptive graph errors, query counts, completion, and latency. [Raw-to-summary verifier](../verify_holdout.py)

The cold profile forks an isolated worker. Adapter wall and CPU time include input conversion, lazy loading, fitting, and resampling. Isolation wall time includes the fork and cleanup. Peak RSS measures the worker's absolute high-water mark including the interpreter. Dataset generation, hashing, and queue time sit outside measured call time. Reusable workers report latency and omit per-call RSS. Summaries retain statuses and report median and 95th-percentile cost for completed calls. Incomplete calls contribute to the attempt denominator and rejection-rate bounds.

Keep source, runtime, backend version, and execution mode with measurements. [Reproduction](reproduction.md) · [Backend conformance](implementation.md)
