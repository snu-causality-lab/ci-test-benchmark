# Weighted GCM on the shared-parent samples

This comparison follows the [direct-effect analysis](direct-parent-plan.md).
The other methods' results were known when choosing this question. The plan
specifies the comparison before collecting the WGCM batch. Two positive
direct-effect inputs were used to check the R installation with seed 46.
They remain in the batch with the scheduled seeds.

Use all 4,000 distinct samples at n = 256, three conditioning coordinates and
ω = 1.6. Reuse the 1,000 reference nulls, 1,000 evaluation nulls, and 500
samples per sign for each mechanism (innovation correlation ±.2 or direct
coefficient ±.55). Match by input digest. Use the registered fixed-weight
WGCM with GAM regression, seven sign weights per coordinate and a constant,
499 simulations and a new deterministic seed per split and replicate.
Pair the WGCM random stream across the two mechanisms within sign.
Retain failed calls and record elapsed and process time, Python warnings
and cumulative worker peak RSS. Limit each worker to one CPU.

Report native rejection at p ≤ .05 and calibrated rejection strictly below
the 50th reference order statistic, including ties and achieved size.
Reuse the original 2,000 paired bootstrap resamples, including fresh draws
from the reference split in each resample. Compare calibrated direct-effect
power against GCM with kernel ridge penalty .0001 and median KCI for each
sign. Give approximate Bonferroni percentile intervals across those four
contrasts. Other comparisons are descriptive. Do not treat a power
difference as a weight ablation. Both the regression and the test change.
