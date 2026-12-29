# Benchmark figures

The [KCI native size](../../results/kci-dimension/size.svg) and [calibrated power](../../results/kci-dimension/power.svg) figures use the same 40 rows and eight columns. Outlined cells mark configurations chosen on separate development samples. The [KCI results](../../results/kci-dimension/README.md) distinguish those choices from the independent replication.

The [conditioning dimension heatmap](../../results/challenge-v2/size.svg) compares native rejection at nominal 5% on the same 240 evaluation nulls per cell. It uses linear and curved conditional means with 256 samples. [Interpretation, uncertainty and regeneration](../../results/challenge-v2/README.md)

The [README heatmap](typed-overview.png) shows four typed scenarios. The [full heatmap](typed-mixed.png) adds rare nominal conditioning strata, a nominal endpoint pair, and an ordinal response. Each scenario shows nominal Type I error at 5%, calibrated Type I error, and calibrated power. The last two columns use the same test-specific cutoff, determined from reference nulls and applied to separate evaluation datasets. [Typed estimates, intervals, and failure counts](../../results/typed-mixed/accuracy/README.md)

In the sawtooth columns, FFCI and MRCIT rejected 160/160 nulls each at nominal 5%. Their smallest observed adjusted p-values were 68/101 and 15/101, respectively, because 67 and 14 of the 100 reference p-values reached the respective floors. Both calibrated powers were therefore zero. [Calibration counts](../../results/typed-mixed/accuracy/calibration.csv) · [Backend replay](../../results/typed-mixed/README.md)

Rows follow [method classes](../methods.md#method-classes). A dash marks an unscheduled call, `NA` marks an unavailable estimate, and an asterisk marks incomplete calls. The oracle CRT uses the true conditional law. Sawtooth uses an adaptation of the MixCIT design. [Data provenance](../data.md)

Regenerate both typed images with `python3 plot_typed_mixed.py` from the repository root.

The [extension heatmap](extension-overview.png) shows Type I error at nominal 5%, then Type I error and power after independent null calibration. One set of simulated null datasets defines the calibration. Separate datasets estimate the error and power at the resulting cutoffs. Power columns give the strength parameter of each data-generating mechanism, and the percentages describe that alternative. [Measurement protocol](../protocol.md#measurement-and-uncertainty) · [Scenario definitions](../../suites/extension-frozen.json)

The heatmap reads the [extension summary](../../results/extension-accuracy/accuracy/metrics.csv) for continuous and mixed cases and the [corrected categorical table](../../results/extension-categorical/accuracy/metrics.csv) for dense and sparse cases. Use the paired intervals when comparing close results. [Continuous and mixed intervals](../../results/extension-accuracy/accuracy/paired-bootstrap.csv) · [Categorical intervals](../../results/extension-categorical/accuracy/paired-bootstrap.csv)

Regenerate the PNG from the repository root with NumPy and Matplotlib installed.

```sh
python3 plot_extension.py
```

The [external network heatmap](../../results/networks/selection.png) shows differences in adjacency F1 when CI tests are chosen using fixed queries, pilot PC-Stable searches, or uniform choice. Its rows distinguish development simulations from selection on other external networks. [Interpret the selection results](../../results/networks/README.md#test-selection-for-pc-stable-on-held-out-networks)

See also the [holdout figure](../../results/holdout-frozen/holdout.pdf) and the [cold runtime scaling figure](../../results/extension-cost/timing.pdf).
