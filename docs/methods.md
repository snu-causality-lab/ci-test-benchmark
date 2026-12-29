# Diagnosing conditional independence tests

[Check Type I error on shared data](ci-tests/README.md#native-type-i-error-on-shared-data) or [browse all configurations](ci-tests/README.md#compare-configurations) for tuning, assumptions and costs. The earlier studies cover different settings for different methods. To hold the candidates fixed, use the [external network panels](../results/networks/rank-calibration/README.md) or [standalone panels](../results/common-panel-power/README.md).

**Read the two power grades together.** The first uses alternatives for which the observed null rejection rate after calibration was 2.5–7.5%. The second uses all complete results. A change can reflect different competitors, different alternatives or both. If they disagree, inspect the [per-condition rates and coverage](../results/size-selection/README.md#which-comparisons-survive) before choosing a test.

<a name="choose-a-ci-test"></a>

## Find relevant comparisons

These examples help identify assumptions and failure modes worth checking on a new problem. On [nine simulated networks](../results/networks/by-size/README.md), pilot selection improved mean F1 only when four small-sample cells were included. The continuous networks were linear Gaussian and omitted KCI and kernel ridge GCM. The evidence does not validate a general selection rule.

For a query $X \perp Y \mid Z$, start with the types of X and Y and the types and number of columns in Z. Choose evidence near your sample size and the kind of dependence you want to detect. Within that setting, compare Type I error and completion before interpreting power, then compare resources within the same execution mode.

| Your query or priority | Configurations to compare | Evidence |
| --- | --- | --- |
| Sensitivity to tuning choices | Compare the same four null designs before using power to choose a setting. A fixed setting can hide sensitivity. | [Feature counts, regression penalties, neighborhood size and kernel widths](../results/sensitivity/coverage.md) |
| Choosing KCI settings in high dimension | Check the joint kernel, the conditioning bandwidth, the ridge convention and the null approximation together. Check whether the null design has strong marginal dependence. | [Sign reversal and repeated tuning](../results/kci-controls/README.md) · [40 KCI settings](../results/kci-dimension/README.md) |
| A few continuous queries with three covariates | Consider GP KCI if fitting time is affordable. Check warnings and compare Fisher Z when a Gaussian model is credible. | [Paired size and cost](../results/gp-sign/README.md) · [Higher-dimensional pilot](../results/kci-dimension/gp.csv) |
| KCI with unknown marginal association | Check conditional independence under both cancellation and reinforcement. | [Six settings in the original band](../results/kci-screen/README.md) · [Power and size for all 22 retained settings](../results/kci-conservative/README.md) |
| Two common causes can mask each other | Compare [penalty selection](../results/paired-grid/cv/README.md) and [tuning the kernel width or including lasso](../results/paired-grid/model/README.md). [OLS standardization matters](../results/sign-extension/ols.md). | [Four paired comparisons with Fisher Z as a control](../results/sign-extension/README.md) |
| Dependence after nonlinear adjustment | GCM can work well for correlated innovations. If the edge itself is nonmonotone, residual covariance can be small. Compare a broader dependence test on plausible edges. | [Innovation correlations](../results/direction/README.md) · [Direct effects](../results/residual-signal/README.md) · [GCM penalties](../results/graph-penalty/README.md) |
| Uncertain direction of an association | Check whether an effect can cancel dependence left after adjustment. Compare native size and power in both directions. | [Paired positive and negative alternatives](../results/direction/README.md) · [Kernel ridge GCM comparisons](../results/direction/pairs/README.md) |
| Collider recovery | Inspect precision, recall and abstentions at the same graph skeleton and threshold. | [Common triples](../results/collider-baselines/README.md) · [First separator and majority decisions](../results/collider-rules/README.md) |
| Many continuous covariates at n = 256 | No general recommendation. Of seven configurations, none met the 10% upper limit on both nulls at d = 20 or 50. At d = 100 only causal-learn KCI with median XY widths met it. Check power too. | [Two null designs and pointwise 95% limits](../results/high-dimensional/README.md) · [Adding irrelevant covariates](../results/challenge-v2/README.md#type-i-error-at-nominal-5) |
| Weak or localized effects with real mixed covariates | Compare GFCM, FFCI, DG and mixed-kernel KCI separately for each endpoint type. | [Simulated endpoints and empirical covariates](../results/challenge-v2/README.md#power-and-common-comparison-coverage) |
| Using fixed queries to select a test for PC-Stable | The highest balanced accuracy on 24 training DAGs missed the highest observed evaluation adjacency F1 by .018 at frequency .4. The choice was unstable at .8. | [Selection and achieved rejection on graph queries](../results/frequency/queries/README.md) |
| Graph discovery with nonmonotone additive effects | With HSIC screening, n = 256 and α = .10, switching KCI configuration reversed the ordering against GCM at frequency .4. With n = 1,024 GCM led at .4. Both KCI settings led in adjacency F1 at 1.6. Check false edges, collider recovery and the CPU cost of complete searches separately. | [Two KCI settings and GCM](../results/frequency/balanced/README.md) · [Fisher Z comparison](../results/frequency/fisher/README.md) · [Six thresholds](../results/frequency/shared-alpha/README.md) · [HSIC screening](../results/common-hsic/README.md) |
| Graph discovery on 20 to 100 variables with linear Gaussian equations, monotone measurements or binary nodes | Compare edge and collider recovery and the effect of transforming continuous variables. | [PC-Stable at orders two and three](../results/large-graphs/README.md) |
| Fixed tuning budget or parallel workload | Check whether the selected setting transferred to a new mechanism. Compare one, two and four workers on batches of independent queries. | [Four settings per test](../results/equal-tuning/README.md) · [Tuning and throughput](../results/budget-scale/README.md) |
| Continuous X, Y and Z with a plausible joint Gaussian model | Fisher Z as a partial-correlation baseline, with dense RBF KCI as a kernel comparison | [Continuous Gaussian control](../results/typed-mixed/accuracy/README.md#continuous-gaussian) |
| Continuous inputs and interest in nonlinear association | Fisher Z and kernel or random-feature tests in the sign-changing scenario. In the tail scenario, compare the recorded kernel, neighbor and residual-moment tests. | [Sign-changing association](../results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](../results/extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Categorical X, Y and Z | Stratified asymptotic and permutation G² in the corresponding dense or sparse strata | [Dense strata](../results/extension-categorical/accuracy/README.md#dense-binary-strata) · [Sparse strata](../results/extension-categorical/accuracy/README.md#sparse-binary-strata) · [Paired binary nulls](../results/binary-sign/README.md) |
| At least one continuous and one categorical variable in the query | Choose by the roles of those variables below | [Mixed data](#mixed-data) |
| Selecting a CI test from simulations | Compare training on the target with transferring a choice from other networks. | [Sample sizes and five mixed comparators](../results/networks/by-size/README.md) · [Selection and query resampling](../results/networks/regret/README.md) · [Varying the queries on HEALTHCARE](../results/networks/healthcare-bank/README.md) |
| PC-Stable or FCI | Check adjacency F1 alongside collider recall or PAG recovery at your sample size | [Five sample sizes](../results/discovery/README.md) · [Other discovery runs](../results/README.md#causal-discovery) |
| You are choosing a test for a different population | Check how often the leading test changes and its native Type I error on the target. Review the assumptions of each candidate. | [Test selection on external networks](../results/networks/README.md#test-selection-for-pc-stable-on-held-out-networks) · [Transfer across designed simulations](../results/transfer/README.md) |
| A method has several plausible settings | Compare the native Type I error, calibrated power and runtime at each setting | [Sensitivity to kernel width, feature count and ridge](../results/sensitivity/README.md) |
| Time or memory is the binding constraint | Compare matching input types, sample sizes and worker modes within the measured profiles | [Time and memory](../results/README.md#time-and-memory) |

### Mixed data

All of the typed mixed scenarios below use one continuous and one nominal conditioning variable. X and Y need their own type labels, including which endpoint is ordinal.

| X and Y | Examples in the measured comparisons | Where to look |
| --- | --- | --- |
| Continuous and nominal | MXM MM, MRCIT, GFCM, dense RBF × equality KCI | [Balanced and rare conditioning strata](../results/typed-mixed/accuracy/README.md#continuous-and-nominal-endpoints) |
| Continuous and ordinal | MXM MM uses an ordered regression for the ordinal response. The listed FFCI, MRCIT, GFCM and mixed KCI configurations treat ordinal inputs as categorical. | [Ordinal response with a dispersion alternative](../results/typed-mixed/accuracy/README.md#continuous-and-ordinal-endpoints) |
| Both nominal | MXM MM, CMIknnMixed, GFCM, dense RBF × equality KCI | [Nominal endpoints](../results/typed-mixed/accuracy/README.md#nominal-endpoints) |
| Both continuous | GFCM, FFCI, MRCIT and dense RBF × equality KCI in the sawtooth design. The published replay also covers spread and shared-noise alternatives. | [Continuous endpoints with mixed conditioning](../results/typed-mixed/accuracy/README.md#continuous-endpoints-with-mixed-conditioning) · [Published generators](../results/mixed-replay/README.md#published-generators) |

Check the [configuration catalog](../results/typed-mixed/catalog/README.md) for backend, preprocessing, tuning, and calibration. The case matrix records scheduled configurations. Result tables report which calls completed. An oracle CRT uses the true conditional distribution from the simulation. A fitted CRT estimates a conditional distribution and has its own results. [Oracle information and tuning](protocol.md#comparability)

## Method classes

**Data type describes a query. Method class describes its assumptions and statistic.** A mixed query can have continuous endpoints and categorical covariates. A model-based test can fit a nonlinear response and a kernel test can use a Gaussian RBF without assuming Gaussian data. Check both the data type and the method settings before comparing results.

| Method class | Representative configurations | What matters for interpretation |
| --- | --- | --- |
| Gaussian partial correlation and likelihood ratios | Fisher Z, conditional Gaussian LRT (`micd`), degenerate Gaussian LRT (Tetrad) | Linear Gaussian partial correlation, Gaussian conditioning within discrete strata, or Gaussian covariance on dummy-expanded observations, respectively. |
| Parametric regressions with non-Gaussian or nonlinear responses | MXM MM, order-2 Tetrad basis-function LRT | MXM selects linear, binomial, multinomial or ordinal regressions. Tetrad expands numeric columns into a finite nonlinear basis. They rely on their fitted model and reference distribution. |
| Finite contingency tables | Asymptotic G², permutation G², weighted U-statistic CI | The discrete conditioning strata are exact. Sparsity and the choice of reference distribution matter. |
| Kernel and finite features | KCI, SplitKCI, SDCIT, FastKCI, RCIT/RCoT, FFCI, MRCIT, MixCIT analytic reference | Continuous comparisons primarily use RBF kernels. Record kernels, bandwidth, ridge, approximation and calibration. A full Gram calculation can still have a Gamma or spectral null approximation. |
| Neighbor and distance tests | CMIknn, CMIknnMixed, conditional distance covariance | The distance metric, conditioning dimension, and local resampling can affect size and power. |
| Residual moments | GCM with linear regression or kernel ridge, WGCM, GFCM | The nuisance fits and selected residual features determine which alternatives the test can detect. |
| Predictive and conditional randomization | CIml, CRT with Gaussian or local estimates, oracle CRT | Prediction-based calibration and fitted conditional laws require separate assessment. Oracle CRT receives the true conditional sampler. |

Dense RBF × equality KCI uses the same statistic formula, ridge, and Gamma approximation as the dense RBF baseline. It multiplies the continuous RBF kernel by equality kernels for categorical columns. Tetrad FFCI and MRCIT use finite features and their own statistics and calibration, so their runtime and accuracy differences include more than Gram approximation. The categorical part of these comparisons treats ordinal labels as categories except where the method explicitly uses their order, such as MXM's ordered response. [Implementation checks](implementation.md) · [Categorical and mixed inputs](data.md)

When a nominal variable has many levels, check the multinomial fit limits of MXM MM. In MEHRA one query exceeded the default `nnet` weight limit and completed with a higher limit. [MEHRA replay](../results/networks/README.md#a-resource-limit-in-mxm)

Compare repeated runs of the same procedure under matching preprocessing, hyperparameters, null calibration and randomization. A backend disagreement under those conditions is a conformance issue to investigate. Changes to the statistic, kernel, approximation, resampling or p-value reference define distinct configurations. [Current implementation inventory](../results/typed-mixed/catalog/implementations.csv) · [Configuration registry](../ci_benchmark/methods.py)
