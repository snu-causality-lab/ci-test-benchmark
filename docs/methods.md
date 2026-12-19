# Comparing CI test configurations

**Data type describes a query. Method class describes its assumptions and statistic.** A mixed query can have continuous endpoints and categorical covariates. A model-based test can fit a nonlinear response and a kernel test can use a Gaussian RBF without assuming Gaussian data. Check both the data type and the method settings before comparing results.

| Method class | Representative configurations | What matters for interpretation |
| --- | --- | --- |
| Gaussian partial correlation and likelihood ratios | Fisher Z, conditional Gaussian LRT (`micd`), degenerate Gaussian LRT (Tetrad) | Linear Gaussian partial correlation, Gaussian conditioning within discrete strata, or Gaussian covariance on dummy-expanded observations, respectively. |
| Parametric regressions with non-Gaussian or nonlinear responses | MXM MM, order-2 Tetrad basis-function LRT | MXM selects linear, binomial, multinomial or ordinal regressions. Tetrad expands numeric columns into a finite nonlinear basis. They rely on their fitted model and reference distribution. |
| Finite contingency tables | Asymptotic G², permutation G², weighted U-statistic CI | The discrete conditioning strata are exact. Sparsity and the choice of reference distribution matter. |
| Kernel and finite features | KCI, SplitKCI, SDCIT, FastKCI, RCIT/RCoT, FFCI, MRCIT, MixCIT analytic reference | Continuous comparisons primarily use RBF kernels. Record kernels, bandwidth, ridge, approximation and calibration. A full Gram calculation can still have a Gamma or spectral null approximation. |
| Neighbor and distance tests | CMIknn, CMIknnMixed, conditional distance covariance | The geometry, dimensionality of (Z), and local resampling can affect size and power. |
| Residual moments | GCM with linear regression or kernel ridge, WGCM, GFCM | The nuisance fits and selected residual features determine which alternatives the test can detect. |
| Predictive and conditional randomization | CIml, CRT with Gaussian or local estimates, oracle CRT | Prediction-based calibration and fitted conditional laws require separate assessment. Oracle CRT receives the true conditional sampler. |

Dense RBF × equality KCI holds the statistic, ridge, and Gamma reference fixed relative to the dense RBF baseline. It adds exact equality factors for categorical coordinates. Tetrad FFCI and MRCIT use finite features and their own statistics and calibration, so their runtime and accuracy differences include more than Gram approximation. The categorical part of these comparisons treats ordinal labels as categories except where the method explicitly uses their order, such as MXM's ordered response. [Implementation checks](implementation.md) · [Categorical and mixed inputs](data.md)

Compare repeated runs of the same procedure under matching preprocessing, hyperparameters, null calibration and randomization. A backend disagreement under those conditions is a conformance issue to investigate. Changes to the statistic, kernel, approximation, resampling or p-value reference define distinct configurations. [Current implementation inventory](../results/typed-mixed/catalog/implementations.csv) · [Configuration registry](../ci_benchmark/methods.py)
