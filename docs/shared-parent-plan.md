# Can both endpoints share a nonlinear cause under the null?

The [search paths](../results/frequency/balanced/README.md) motivated this retrospective comparison. The standalone draws use fresh seeds, independent of the graph samples. The equations isolate a common nonlinear parent with other independent covariates. They do not recreate the full graph query distribution.

Draw three independent standard Gaussian covariates and independent standard Gaussian innovations U and V for 256 rows. Give the tests the first two or all three covariates. With the first covariate denoted by A, let

$$
m(A) = 0.85\{\sin(\omega A) + 0.7[\cos(A)-\exp(-1/2)]\}, \qquad
X=m(A)+U, \qquad Y=m(A)+\rho U+\sqrt{1-\rho^2}V .
$$

The two children share the same parent function at frequencies 0.4 and 1.6, using the [graph equation](frequency-plan.md) at a fixed positive coefficient. The conditional correlation ρ is zero in two independent null splits and ±.20 on two separate alternatives. Keep both signs because a positive residual from incomplete adjustment can mask a negative association. The splits have independent data, regression fold seeds and method seeds. Within split and replicate share the parent and innovations across frequencies and conditioning dimensions, and use the same seed for all settings of each randomized method.

Run all four earlier configurations each for RCIT, RCoT, local KDE CRT, kernel ridge GCM and KCI from the [time-budget study](../results/budget-scale/README.md). Add balanced KCI, five-fold penalty selection in GCM and raw Fisher Z as a partial-correlation baseline. The latter assumes a model violated by these nonlinear regressions. No configuration will be chosen using these results. Randomize call order per dataset. Record wall and process CPU seconds, warnings, exceptions and peak worker RSS. Each worker uses one logical CPU with one numerical thread. Its peak covers multiple methods. Withhold point comparisons for incomplete cells and give bounds over all scheduled calls.

At nominal 5%, use 1,000 independent evaluation nulls and 500 datasets of each alternative per design. For the second analysis, rank each p-value against 1,000 independent reference nulls from the same design and setting. Use the [conservative rank](../ci_benchmark/metrics.py) including ties and the evaluation observation. Give simultaneous exact binomial intervals for the 92 native null rates with a Bonferroni correction. The uncertainty for calibrated rates must include resampling the reference draws. Use 2,000 paired bootstrap replicates with common IDs within each split, resampling splits independently.

Report paired differences for balanced minus empirical KCI, cross-validated GCM minus penalty .001, 25 minus 100 features for each of RCIT and RCoT, and local CRT neighborhood exponent .3 minus .5. For the 20 native null differences project simultaneous exact intervals for the 40 discordance probabilities. Other paired intervals are pointwise. Report every setting on each design. These comparisons address two parent frequencies at one sample size and cannot by themselves explain graph recovery.
