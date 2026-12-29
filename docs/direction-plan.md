# Effect direction on the continuous challenge

This retrospective comparison changes the sign of the innovation correlation
in the [challenge](evaluation-plan-v2.md). The earlier results were visible
when we chose the question. The original grades and panels stay fixed.

Use the [schedule](../suites/direction.json) for the linear and curved designs
at n = 256 and 2, 20, 50 or 100 covariates. Repeat the original 240 reference
nulls, 240 evaluation nulls and 240 positive alternatives from their seeds.
For each positive draw, hold X, Z, the conditional means, the two independent
standard normal innovations E and F, and method randomness fixed. Replace
ρ = +3/16 by −3/16 in ρE + √(1 − ρ²) F. This changes the direction of the
dependence without changing its magnitude. It leaves the common causes intact.

Run all five original continuous configurations and causal-learn empirical-width
KCI with the registered defaults. Compare both original null and positive
rejection rates with the published challenge and KCI tables. Record failures,
warnings, call time and per-worker peak resident memory on one CPU.

Report native and independently rank-calibrated rejection at 5% separately.
Use the same reference p-values in both directions. Keep ties in the inclusive
rank count and retain every setting regardless of attained size. Report
scheduled counts, completion and failure bounds. Withhold paired contrasts
with incomplete inputs. A failed reference blocks calibration for that method.

For both rules compare positive minus negative rejection for every method and
each other method minus Fisher Z within direction. Give pointwise 95% percentile
intervals from 2,000 paired bootstrap samples. Resample reference and evaluation
draws independently and preserve pairing across methods, directions and nested
dimensions. These exploratory intervals have no multiplicity adjustment.

Use the pinned packages and one thread per numerical library. On Slurm run
indices 0 through 127 once, with logs outside the raw directory.

```sh
python -m extension.one_cpu -m extension.direction RAW INDEX
python -m extension.direction_summary RAW OUTPUT
```
