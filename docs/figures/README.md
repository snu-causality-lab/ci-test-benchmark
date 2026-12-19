# Benchmark figures

The [typed heatmap](typed-mixed.png) groups columns by observation type and rows by test construction. It reads the verified continuous, categorical and mixed results. Missing matched estimates indicate an incomplete reference stream. Read the numerator and denominator in the tables when a cell is marked with an asterisk. [Typed results and sawtooth diagnostics](../../results/typed-mixed/README.md)

Regenerate the typed heatmap with `python3 plot_typed_mixed.py` from the repository root.

The [extension heatmap](extension-overview.png) shows Type I error at nominal 5%, then Type I error and power after independent null calibration. One set of simulated null datasets defines the calibration. Separate datasets estimate the error and power at the resulting cutoffs. Power columns give the strength parameter of each data-generating mechanism, and the percentages describe that alternative. [Measurement protocol](../protocol.md#measurement-and-uncertainty) · [Scenario definitions](../../suites/extension-frozen.json)

The heatmap reads the [extension summary](../../results/extension-accuracy/accuracy/metrics.csv) for continuous and mixed cases and the [corrected categorical table](../../results/extension-categorical/accuracy/metrics.csv) for dense and sparse cases. Use the paired intervals when comparing close results. [Continuous and mixed intervals](../../results/extension-accuracy/accuracy/paired-bootstrap.csv) · [Categorical intervals](../../results/extension-categorical/accuracy/paired-bootstrap.csv)

Regenerate the PNG from the repository root with NumPy and Matplotlib installed.

```sh
python3 plot_extension.py
```

See also the [original holdout figure](../../results/holdout-frozen/holdout.pdf) and the [cold runtime scaling figure](../../results/extension-cost/timing.pdf).
