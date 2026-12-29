# How much do CI test settings matter?

[Which settings have we varied?](coverage.md) compares five four-setting grids on the same designs and lists the remaining methods by coverage. The [shared-parent study](../shared-parent/README.md) repeats those grids with positive and negative residual associations. Compare the [same configurations with nonlinear direct effects](../shared-parent/direct/README.md), including all four settings of RCIT, RCoT, local KDE CRT, kernel ridge GCM and KCI.

For conditioning sets with up to 100 variables, see the [KCI dimension study](../kci-dimension/README.md), including the ridge penalty, Gamma and spectral null distributions, the GP pilot and a replication on fresh samples.

**In this sign-switching example, KCI and RCoT changed places when we changed KCI's bandwidth rule.** With seven conditioning variables, power after independent null calibration was 10.0% for empirical KCI, 63.0% for RCoT with 100 conditioning features and 84.5% for median KCI. Starting from empirical KCI and changing only the bandwidth rule for the Z kernel gave 85.0% power.

[All settings and intervals](rates.csv) · [Within-method differences](paired.csv) · [KCI vs RCoT](kci-rcot.csv) · [Author R code vs Python](author-r.csv) · [Reproduction](../../docs/reproduction.md#repeat-the-hyperparameter-study)

[![Native and null-calibrated error and power with median runtime for 18 settings of KCI, RCoT, RCIT and GCM-KRR.](primary.png)](rates.csv)

The figure uses 288 observations and a transformed Gaussian copula in which the sign of the conditional association changes across Z. The nominal level is 5%. **Read native Type I error first.** For example, GCM-KRR with ridge .1 rejected every null and every alternative in this panel. Its apparent 100% power gives no separation at this threshold.

Null calibration uses an extra 400 datasets generated under the matching null. It measures separation with information typically unavailable in applications. Each setting has a separate cutoff. Its attained Type I error on the 400 evaluation nulls can still differ from 5%. Power uses 200 additional draws per alternative. The [earlier holdout](../holdout-frozen/summary/README.md) motivated this comparison. These are fresh draws from known generators.

## Which KCI bandwidth mattered?

The conditional KCI implementation has Gaussian kernels on the joint input (X, Z), the endpoint Y and the conditioning variables Z. We changed the first two together and the last independently. The GP configuration instead fits two nuisance regressions.

| Setting | Native Type I | Calibrated Type I | Calibrated power | Change in calibrated power vs empirical, 95% interval | Median wall time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Empirical | 27.25% | 4.25% | 10.0% | Reference | 47 ms |
| Median on (X, Z) and Y only | 26.75% | 4.00% | 10.5% | +0.5 pp [−4.5, +5.5] | 46 ms |
| Median on Z only | 9.75% | 6.25% | 85.0% | +75.0 pp [+66.0, +84.5] | 53 ms |
| Median on all three | 7.50% | 5.00% | 84.5% | +74.5 pp [+66.5, +84.0] | 55 ms |
| GP fit | 3.25% | 4.25% | 93.5% | +83.5 pp [+76.5, +90.0] | 10.03 s |

Intervals are pointwise paired bootstrap intervals in percentage points. The GP fit produced convergence warnings on 318 of 1,200 calls in this scenario. All returned p-values. The reported times are medians of warm calls across the null and both alternatives. GP fits ran in separate workers on the same cluster. [Timing and warning counts](resources.csv)

The size of the effect depended on the generator. With two conditioning variables at n = 288, calibrated sign-switch power was 97.5% for empirical KCI and 99.0% for median KCI. On the tail-switch alternative at n = 192 the corresponding rates were 4.0% and 0.5%. The settings in the figure do not define a universal ranking.

### One more observation or a different width?

In [causal-learn 0.1.4.8](https://github.com/py-why/causal-learn/blob/0.1.4.8/causallearn/utils/KCI/GaussianKernel.py#L35-L44), the empirical width changes at n = 200. We compared the same 400 null datasets with seven conditioning variables before and after adding the 200th observation. We also ran both width rules at each size.

| Width rule | Type I at n = 199 | Type I at n = 200 | Paired change |
| --- | ---: | ---: | ---: |
| Fixed at 1.2√7 | 16.00% | 16.25% | +0.25 pp |
| Fixed at 0.7√7 | 26.75% | 27.00% | +0.25 pp |
| Native empirical rule | 16.00% | 27.00% | +11.00 pp |

On the **same 200 rows**, switching the width changed the rejection rate by +10.75 percentage points (95% interval +5.5 to +16.0). Both fixed rules exceeded the nominal level here. [All paired boundary comparisons](boundary.csv)

## Random features at 1,000 observations

[Strobl, Zhang and Visweswaran, §7](https://doi.org/10.1515/jci-2018-0017) focus on samples of at least 500. We therefore ran a separate large-sample comparison. The table shows **native Type I error** at a nominal 5%, each entry based on 1,000 null datasets. Both implementations saw exactly the same data.

| Null generator | Z variables | Test | Z features | Author R | Python port |
| --- | ---: | --- | ---: | ---: | ---: |
| Strobl post-nonlinear | 1 | RCoT | 25 | 5.5% | 4.9% |
| Strobl post-nonlinear | 7 | RCoT | 25 | 6.6% | 5.6% |
| Transformed copula | 7 | RCoT | 25 | 99.2% | 99.8% |
| Transformed copula | 7 | RCoT | 100 | 61.0% | 55.7% |
| Strobl post-nonlinear | 7 | RCIT | 25 | 9.2% | 8.3% |
| Transformed copula | 7 | RCIT | 25 | 94.7% | 94.6% |
| Transformed copula | 7 | RCIT | 100 | 24.7% | 22.7% |

The severe overrejection on this copula occurs in both implementations. Under that null, X and Y are separate transformations of independent Gaussian innovations given Z. Their locations and scales vary with Z. The post-nonlinear design uses a different conditional law. The comparison does not identify which aspect of the law drives the change.

The [Python panel](large-sample.csv) includes 25, 50, 100 and 200 features, Wilson intervals, null KS distances and a separate 500 draws per alternative. The [author comparison](author-r.csv) covers 25 and 100 features, paired Monte Carlo errors and counts of disagreements. R and Python generate different random features, so individual p-values can differ. The published post-nonlinear size and power generators have different conditioning structures. Their rates are reported separately without reference matching.

## What the source papers tested

| Method | Published study | What this benchmark varied |
| --- | --- | --- |
| KCI | [Zhang et al., §§3.5–4.1](https://arxiv.org/pdf/1202.3775#page=6) discuss simple empirical settings at low dimension and use GP hyperparameter learning in the simulation comparison. [Lee and Honavar, §5.3 and Fig. 4](https://www.sanghacklee.me/assets/SDCIT-edited.pdf#page=8) vary a kernel multiplier for KCIT and SDCIT. | We crossed the two endpoint kernel rules with the conditioning kernel rule and included the Python GP path. We also tested the sample-size threshold in this particular implementation. |
| RCIT and RCoT | [Strobl et al., §7.1](https://doi.org/10.1515/jci-2018-0017) use 25 features for Z and five elsewhere. The pinned [RCoT](https://github.com/ericstrobl/RCIT/blob/7a7fb2be17ca6d8c657c750d435032824d1111a9/R/RCoT.R#L10-L24) and [RCIT](https://github.com/ericstrobl/RCIT/blob/7a7fb2be17ca6d8c657c750d435032824d1111a9/R/RCIT.R#L10-L25) function signatures default to 100 for Z. [Runge, Fig. S7](https://proceedings.mlr.press/v84/runge18a/runge18a-supp.pdf#page=6) directly studies feature-count sensitivity. | We kept the other maps at five features and varied Z features, then compared the two implementations on three large-sample populations. |
| GCM | [Shah and Peters, §§4–5](https://arxiv.org/pdf/1804.07203#page=14) analyze kernel ridge regression and use cross-validated boosted trees in the simulation study. | The five average-loss ridge penalties are benchmark choices for the KRR variant. These results do not evaluate boosted-tree GCM. |

## Design and checks

The [main grid](../../suites/sensitivity.json) uses a common draw within each case. It crosses n = 144 and 288 with two and seven conditioning variables, adds the boundary pair and includes a separate tail-coupling case. Smaller samples within a source are prefixes of the same draws. The [follow-up](../../suites/sensitivity-features.json) uses fresh seeds and the [published-design generator](../../ci_benchmark/paper_dgps.py) alongside the [benchmark copula](../../ci_benchmark/holdout_dgps.py).

For empirical and median width rules we used the [pinned KCI implementation](https://github.com/py-why/causal-learn/blob/0.1.4.8/causallearn/utils/KCI/KCI.py#L301-L382). It standardizes the inputs and concatenates X with 0.5 Z. Its median rule uses √2 times the median positive pairwise distance. The two hybrid settings supply the corresponding widths explicitly. The GCM regressor uses a centered RBF kernel and adds n times the indicated ridge penalty to its diagonal. RCIT and RCoT rerun the Python port from the same seed within each method, which need not yield nested feature maps.

All 156,000 main calls, 36,000 large-sample Python calls and 18,000 R calls completed. The [main verification](verification.json) covers input hashes and the 2,400 boundary p-value checks. An [independent recount](checks.json) verified all 780 rate cells and 636 paired contrasts and repeated 112 registered calls. [Large-sample receipt](large-sample.json) · [R comparison receipt](author-r.json)

We fixed the main grid after reviewing the earlier holdout and before generating its fresh samples. We added the large-sample study after checking the paper's stated scope, then added the R comparison after seeing the Python results. Selecting each method's highest observed power would use information about the evaluation population. [Protocol and uncertainty](../../docs/protocol.md#hyperparameter-sensitivity) · [All results](../README.md)
