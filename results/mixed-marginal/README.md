# What happens when we ignore the mixed covariates?

All three designs satisfy conditional independence given Z. The endpoints can still be dependent marginally. The last column gives rejection by a test that ignores Z, on the same 240 evaluation datasets per row. **Those rejections are not Type I errors for a test of marginal independence.**

| Endpoints | GFCM | FFCI | DG LRT | Mixed KCI | Ignoring Z |
| --- | ---: | ---: | ---: | ---: | ---: |
| Continuous pair | 8.3% | 5.4% | 6.7% | 7.9% | 130/240 (54.2%) |
| Continuous and binary | 10.0% | 5.0% | 6.7% | 10.4% | 61/240 (25.4%) |
| Binary pair | 7.9% | 3.8% | 6.7% | 8.3% | 36/240 (15.0%) |

Each sample contains 256 simulated endpoint pairs and four covariates from the [penguin designs](../challenge-v2/README.md). For continuous pairs we permuted the rank correlation statistic. For continuous and binary endpoints we permuted the rank sum. Each reference used 1,999 permutations. For binary pairs we used a two-sided Fisher exact test. All cutoffs were 5%.

The controls use different statistics from the CI tests. The differences show how often these specific marginal procedures reject on the same data. They do not isolate the effect of one estimator of adjustment. We chose these controls after seeing the CI results.

[Control counts and intervals](rates.csv) · [All 12 paired differences](paired.csv) · [Plan](../../docs/mixed-marginal-plan.md) · [Run record](summary.json) · [Reproduction](../../docs/comparison-replay.md)
