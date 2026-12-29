# Can a shared-parent experiment predict which KCI width improves PC-Stable?

**Prediction.** Using the median width for the conditioning kernel alone will increase mean adjacency F1 over empirical KCI on new sine graphs at ω = 1.6. We fix this prediction before generating the new observations. We have seen earlier results on other graphs and chose the mechanism and settings in light of those results.

On the [shared-parent samples](../results/shared-parent/direct/rates.csv) with three covariates, median on Z had native null rejection of 8.4% versus 14.5% for empirical KCI. For positive and negative direct effects its calibrated powers were 99.4% and 97.8% versus 90.8% and 87.8%. Neither native null rate was close to 5%. PC-Stable will use native answers and may test an edge repeatedly. This prediction tests one extrapolation from that experiment. The [earlier ten configurations](graph-settings-plan.md) included median widths on all kernels and omitted this hybrid.

## Frozen comparison

Use the [layered generator](../extension/large_graphs.py) and [sine equations](frequency-plan.md) with n = 256, 20 nodes in five layers, 24 sparse and 24 dense evaluation DAGs. Use new master seed 2026123019 and graph IDs 0–47. The first two children of NumPy SeedSequence([master seed, ID]) determine the labeled weighted DAG and Gaussian innovations. Check that all labeled edge sets differ from each other and from the earlier 72 sine and 72 tanh DAGs.

Both searches use α = .05, raw empirical HSIC at order zero, maximum conditioning order three and a limit of 25,000 queries. Use causal-learn 0.1.4.8 with Gaussian kernels, the Gamma approximation and no GP fitting. For nonempty Z, compare empirical KCI with the [shared-parent width implementation](../extension/sensitivity.py). Retain empirical widths on (X, 0.5Z) and Y. Replace the Z width alone by √2 times the median positive pairwise distance after column standardization. For a secondary comparison, stop after the same marginal HSIC tests at .05. No setting or threshold is tuned on these graphs.

## Decision and reporting

The sole primary contrast is mean paired adjacency F1 for median on Z minus empirical KCI. Give each graph equal weight and score a failed search as zero. Use 4,000 paired whole-graph bootstrap draws with replacement, 24 per density per draw, using seed 2026123020. **Directional support requires the lower endpoint of the two-sided 95% percentile interval to exceed zero.** A positive point estimate alone is insufficient. Report the two differences from HSIC with descriptive pointwise intervals. The study does not establish a general choice rule or the best achievable marginal threshold.

The [runner](../extension/width_prediction.py) uses one CPU per graph and a seeded order for the two configurations. Keep input and source digests, p-value traces, failures, warnings, CPU and wall times and cumulative worker peak memory. Regenerate the samples independently, replay the searches, verify all marginal answers and check representative queries against backend kernels. Report retained true edges, false positives and true edges lost by order.
