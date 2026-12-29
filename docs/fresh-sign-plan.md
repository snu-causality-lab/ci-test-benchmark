# Does the sign effect repeat on fresh data?

We chose d = 50 after seeing the [existing linear null comparison](../results/paired-grid/cv/README.md). At n = 256, five-fold kernel ridge GCM rejected 5.15% under near cancellation and 18.15% under reinforcement. This replication uses new covariate, innovation and fold streams. It tests one previously identified setting. It provides no information about other dimensions, power or graph recovery.

Generate 2,000 independent pairs of samples with 50 independent standard Gaussian covariates and independent standard Gaussian errors U and V. Let A and B be the first two covariates. Use X = .6A − .3B + U and Y = .3A ± .5B + V. The plus sign gives near cancellation and the minus sign gives reinforcement. Both are true conditional nulls. Use the same covariates, errors and folds within each pair.

Use the [original five-fold prediction rule](gcm-cv-plan.md), including separate choices for X and Y and a full-sample refit. Use Fisher Z with all 50 covariates as a control. Both tests use their native p-values at .05. The [runner](../extension/fresh_sign.py) uses seed 202612300731 for data. It derives a new replicate key from seed 202612300732 for the original fold function. It reads no earlier samples or fitted models.

The primary comparison is the change in GCM rejection from near cancellation to reinforcement. Give a pointwise 95% percentile interval using 2,000 paired bootstrap samples with seed 202612300733. Also report the Fisher Z change. Report simultaneous 95% exact binomial intervals for the four rates using Bonferroni correction. Distinguish a positive change from a reinforcement rate whose simultaneous lower limit exceeds 10%. Retain failed calls in worst-case bounds and withhold incomplete comparisons.

Run 80 blocks of 25 pairs with one CPU and one numerical thread per block. Record sample hashes, fold seeds, prediction losses, selected penalties, warnings, errors, time and peak worker memory. Reconstruct all inputs, verify choices and compare Fisher Z with a precision matrix calculation. For pairs 0, 1000 and 1999, check both GCM p-values independently with augmented linear systems.
