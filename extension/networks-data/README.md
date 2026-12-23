# Fitted network inputs

The fitted models come from the [bnlearn Bayesian Network Repository](https://www.bnlearn.com/bnrepository/). The [input manifest](networks.csv) lists the nine models and reference pages. The download checks each [SHA-256 digest](sources.sha256). MEHRA uses the repository's complete-parameter version.

From this directory on a compute host, use R 4.5.3 and bnlearn 5.3 in a fresh working copy. You can install the verified archive into your active R library with `R CMD INSTALL raw/bnlearn_5.3.tar.gz` after downloading.

```bash
bash fetch.sh
Rscript --vanilla prepare.R draws
Rscript --vanilla verify.R draws
(cd draws && sha256sum */*.rds > matrices.sha256)
```

The GSDS run used Linux x86-64, R 4.5.3 and OpenBLAS 0.3.34. Compare the digest of `draws/matrices.sha256` with the value in the [suite manifest](../../suites/networks.json). R serialization and numerical library differences can affect byte-level reproduction.

Each network provides 48 independently seeded draws at each of five sample sizes. Factor columns retain their declared levels. The generation and replay check column types, factor levels, dimensions, and finiteness. `draws/index.csv` records the seed, relative path and sample diagnostics for each draw. Obtain the fitted models and simulate draws using the commands above.
