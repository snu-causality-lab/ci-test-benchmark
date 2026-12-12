# Benchmark figures

[Extension accuracy overview](extension-overview.png) shows nominal and attained Type I error and power after independent null calibration. It uses the [extension summary](../../results/extension-accuracy/accuracy/metrics.csv) for continuous and mixed cases and the [corrected categorical replay](../../results/extension-categorical/accuracy/metrics.csv) for the two categorical cases. See the [protocol](../protocol.md#measurement-and-uncertainty) for how the benchmark measures these quantities.

Regenerate the PNG from the repository root with NumPy and Matplotlib installed.

```sh
python3 plot_extension.py
```

See also the [original holdout figure](../../results/holdout-frozen/holdout.pdf) and the [cold runtime scaling figure](../../results/extension-cost/timing.pdf).
