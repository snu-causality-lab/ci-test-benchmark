# How many inactive covariates change the response to a sign reversal?

The [paired controls](../results/kci-controls/README.md) and [four further configurations](../results/sign-extension/README.md) used 100 conditioning variables. We chose this comparison after seeing those results. The [manifest](../suites/sign-dimensions.json) records the seven configurations from the original overview and the historical tables. The added dimensions reuse the same endpoints and covariates. They cannot serve as independent replications.

## Design

For each of 2,000 draws, generate the original paired nulls with 256 observations. The two active coordinates A and B are independent standard normal variables. The conditional mean of X is 0.6A − 0.3B. The conditional mean of Y is 0.3A + 0.5B under cancellation and 0.3A − 0.5B under reinforcement. Each endpoint has an independent standard normal innovation. The two designs share both innovations and all covariates. Keep the first 2, 3, 20 or 50 of the original 100 columns. Only columns after the first two are inactive.

Use the original methods and a native 5% rejection cutoff throughout. Fisher Z adjusts for all supplied columns. Balanced KCI divides Z by the square root of the supplied dimension in the joint kernel, doubles the separate Z bandwidth, uses ridge 1 and a Gamma reference. The configurations retain their dimension-dependent defaults. Truncation thus changes the inputs to the bandwidth rules too. For each method and replicate, use the original sign extension's method seed across signs and dimensions. This pairs seeds for RCoT, whose random feature maps can change with dimension.

## Reporting

Report native rejection and pointwise 95% Wilson intervals by sign, method and dimension. Include scheduled and completed calls, failure bounds, elapsed time, CPU time, worker peak memory and warnings. Each worker handles one method on a block of paired draws, alternating which sign runs first. Read the 100-column results from the original published tables.

Report reinforcement minus cancellation and both discordance counts. Use 2,000 paired percentile bootstrap resamples with shared replicate indices across configurations and dimensions. With no discordance, give the exact one-sided 95% upper bound on its probability. Omit the contrast in incomplete cells. For each new dimension other than two, also subtract the two-column sign difference on paired draws. These intervals are pointwise. No calibration, power or graph searches enter this comparison. The question is whether the original change in null rejection also appears under small conditioning sets, including sizes used in graph search.
