# Continuous, categorical, and mixed CI tests

Fourteen configurations ran across seven synthetic scenarios. The two controls use continuous Gaussian or categorical binary data. Five scenarios use mixed conditioning sets and cover nominal, ordinal, and continuous endpoints. The sawtooth population adapts equations from Gao, Gan and Ghosal. [Generator provenance](../../docs/data.md) · [Accuracy manifest](../../suites/typed-mixed-accuracy.json) · [Run commands](../../docs/reproduction.md#run-the-typed-mixed-data-comparison)

| Workload | Coverage | Results |
| --- | --- | --- |
| Accuracy | 22,100 attempts on 2,380 paired datasets. 21,952 calls returned a p-value. | [Type I error, power, uncertainty, and failures](accuracy/README.md) |
| Cold resources | 308 attempts on 33 paired datasets. 306 calls returned a p-value. All calls ran on one logical CPU of the same host. | [Wall time, CPU time, and peak RSS](cost/README.md) |
| Configuration catalog | Settings and scheduled comparisons. | [Implementations and case matrix](catalog/README.md) |

In the balanced continuous–nominal case, the response probabilities depend on the magnitude of the centered continuous endpoint. At the nominal 5% level, MXM MM rejected 0/80 alternatives with 6/160 null rejections. MRCIT rejected 26/80 alternatives with 7/160 null rejections. The result describes a specific nonlinear alternative. The conditional-moment, kernel, and neighbor tests are compared with their attained Type I error in the [heatmap](../../docs/figures/typed-mixed.png) and [accuracy tables](accuracy/metrics.csv).

In the adapted sawtooth case, FFCI and MRCIT both rejected 160/160 evaluation nulls at nominal 5%. FFCI returned zero on all 80 alternatives, and MRCIT returned its p-value floor on 75/80 alternatives. The conservative reference-rank rule rejected no nulls or alternatives for either configuration. Direct calls to the pinned backends reproduced the stored p-values on one null and one alternative dataset each. [Saturation and replay details](sawtooth-diagnostics.json)

All 148 accuracy failures came from the MixCIT §4.2 reference. Sixty-five calls had a nonpositive or numerically zero overlap variance and 83 had too few rows in a stratum for its local polynomial. The summary withholds calibrated estimates where the reference stream is incomplete. The sawtooth case completed and had 9/160 attained null rejections and 80/80 alternative rejections. These results apply to the specified numerical reference and adaptation. [Implementation details](../../docs/implementation.md#typed-numerical-nominal-and-ordinal-queries) · [Failure counts](sawtooth-diagnostics.json)

[Accuracy verification](accuracy-verification.json) · [Cost verification](cost-verification.json) · [Verified execution files](execution-files.sha256) · [R environment](r-explicit.txt)
