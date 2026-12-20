# Continuous, categorical, and mixed CI tests

Fourteen configurations ran across seven synthetic scenarios. The two controls use continuous Gaussian or categorical binary data. Five scenarios use mixed conditioning sets and cover nominal, ordinal, and continuous endpoints. The sawtooth population adapts equations from Gao, Gan and Ghosal. [Generator provenance](../../docs/data.md) · [Accuracy manifest](../../suites/typed-mixed-accuracy.json) · [Run commands](../../docs/reproduction.md#run-the-typed-mixed-data-comparison)

| Workload | Coverage | Results |
| --- | --- | --- |
| Accuracy | 22,100 attempts on 2,380 paired datasets. 21,952 calls returned a p-value. | [Type I error, power, uncertainty, and failures](accuracy/README.md) |
| Cold resources | 308 attempts on 33 paired datasets. 306 calls returned a p-value. All calls ran on one logical CPU of the same host. | [Wall time, CPU time, and peak RSS](cost/README.md) |
| Configuration catalog | Settings and scheduled comparisons. | [Implementations and case matrix](catalog/README.md) |

For the balanced continuous–nominal case, the accuracy tables report the quadratic alternative and its corresponding null rejection rates. The [heatmap](../../docs/figures/typed-mixed.png) shows power and Type I error at the same cutoff. [Continuous–nominal results](accuracy/README.md#continuous-and-nominal-endpoints)

In the adapted sawtooth case, FFCI and MRCIT both rejected 160/160 evaluation nulls at nominal 5%. FFCI returned zero on all 80 alternatives, and MRCIT returned its p-value floor on 75/80 alternatives. The conservative reference-rank rule rejected no nulls or alternatives for either configuration. Direct calls to the pinned backends reproduced the stored p-values on one null and one alternative dataset each. [Saturation and replay details](sawtooth-diagnostics.json)

MixCIT §4.2 accounted for all 148 accuracy failures. In 65 calls the estimated overlap variance was nonpositive or numerically zero. In 83 calls a stratum had too few observations for the local polynomial. An incomplete reference stream prevents calibrated estimates. All MixCIT calls completed in the adapted sawtooth case, with calibrated rejections of 9/160 nulls and 80/80 alternatives. [Implementation details](../../docs/implementation.md#typed-numerical-nominal-and-ordinal-queries) · [Failure counts](sawtooth-diagnostics.json)

[Accuracy verification](accuracy-verification.json) · [Cost verification](cost-verification.json) · [Verified execution files](execution-files.sha256) · [R environment](r-explicit.txt)
