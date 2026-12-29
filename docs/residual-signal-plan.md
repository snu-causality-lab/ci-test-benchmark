# How much residual covariance do the lost edges carry?

Use the 48 held-out curved graphs from [the HSIC comparison](common-hsic-plan.md) at α = .10. For each true adjacency removed by kernel ridge GCM at order one, keep the exact stopping query. For context take the first order-one query on each true adjacency that survived order one and had such a query. Report the count of preceding order-one queries on the same pair. Both groups depend on earlier data and search decisions. This retrospective study fixes their identities before drawing new innovations.

For X and Y given a single observed Z, let U = X − E[X | Z] and V = Y − E[Y | Z]. Estimate the standardized signal 16 E[UV] / sd(UV). The multiplier is the square root of the original sample size. Tabulate its absolute value below 2, from 2 to below 3 and at least 3. These are descriptive cutoffs, with no conversion to power or to probability of deleting an edge.

Use eight independent batches of 131,072 new observations per graph under the original labeled structural equations, sharing a batch across queries on that graph. Sort by the observed Z and form consecutive blocks of 8. Repeat with 64 to assess the effect of wider neighborhoods. For each block let mᵢⱼ be the sample central moment of order (i,j), using divisor b. Estimate the conditional moments by

- b m₁₁ / (b − 1)
- b [(b² − 2b + 3) m₂₂ − (2b − 3)(m₂₀ m₀₂ + 2 m₁₁²)] / [(b − 1)(b − 2)(b − 3)].

For independent draws at a common Z these are unbiased by expansion of the centered products. Sorting only approximates that condition. Average the two moments separately over blocks and batches before forming the ratio. Use variation of signed batch ratios to estimate Monte Carlo standard errors. Count estimates within two such errors of a cutoff. These errors exclude smoothing bias, selection and graph uncertainty.

As a numerical control, use the same innovations and weighted edges in a linear Gaussian model. For each triple compare against the analytic conditional covariance c and conditional variances v, w by a Schur complement. The reference score is 16 c / √(vw + c²). Report errors for both block sizes. The control checks the estimator in a tractable model. Conditional moments on the curved graphs remain approximations.
