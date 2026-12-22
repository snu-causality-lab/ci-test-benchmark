# Independently recompute the fitted Gamma tails and all seven decision rules.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2L)
read <- function(root, name) read.csv(file.path(root, name), stringsAsFactors = FALSE)
s <- read(args[1], "rank/scores.csv")
m <- read(args[1], "moments.csv")
tails <- read(args[2], "tails.csv")
metrics <- read(args[2], "summary/metrics.csv")
keys <- c("split", "replicate", "data_sha256", "native_pvalue", "statistic")
ref <- s$split == "reference"
stopifnot(nrow(s) == 1100L, sum(ref) == 100L, all(s$status == "ok"),
          !anyDuplicated(s[c("split", "replicate")]), !anyDuplicated(s$data_sha256),
          isTRUE(all.equal(s[keys], tails[keys], tolerance = 0)),
          identical(m, tails[names(m)]), identical(m$statistic, s$statistic),
          all(m$mean > 0), all(m$variance > 0),
          isTRUE(all.equal(m$shape, m$mean^2 / m$variance, tolerance = 1e-13)),
          isTRUE(all.equal(m$scale, m$variance / m$mean, tolerance = 1e-13)),
          all(1 - tails$cdf == s$native_pvalue))
log_p <- pgamma(m$statistic, m$shape, scale = m$scale, lower.tail = FALSE, log.p = TRUE)
q <- pgamma(m$statistic, m$shape, scale = m$scale, lower.tail = FALSE)
err <- max(abs(log_p / log(10) - tails$log10_p))
stopifnot(err < 1e-10, all(abs(q - tails$gamma_q) <= 1e-10 * q + .Machine$double.xmin),
          nrow(metrics) == 14L, !anyDuplicated(metrics[c("split", "calibration")]))
alpha <- 0.05
rank_reject <- function(x, i) {
    vapply(x[i], function(y) (1 + sum(x[ref] <= y)) / (1 + sum(ref)) <= alpha, logical(1))
}
for (split in c("null", "alternative")) {
    i <- s$split == split
    stopifnot(sum(i) == 500L)
    decisions <- list(native = s$native_pvalue[i] <= alpha, gamma_q = q[i] <= alpha,
                      high_precision = log_p[i] <= log(alpha),
                      native_rank = rank_reject(s$native_pvalue, i),
                      gamma_q_rank = rank_reject(q, i), high_precision_rank = rank_reject(log_p, i),
                      statistic_rank = rank_reject(-s$statistic, i))
    for (name in names(decisions)) {
        entry <- metrics[metrics$split == split & metrics$calibration == name, ]
        reject <- decisions[[name]]
        stopifnot(nrow(entry) == 1L, entry$alpha == alpha, entry$attempted == sum(i),
                  entry$reference == if (endsWith(name, "_rank")) sum(ref) else 0L,
                  entry$rejected == sum(reject),
                  entry$changed_vs_statistic_rank == sum(reject != decisions$statistic_rank),
                  entry$changed_vs_high_precision_rank == sum(reject != decisions$high_precision_rank))
    }
}
result <- data.frame(R_version = as.character(getRversion()), paired = nrow(s),
                     native_zeros = sum(s$native_pvalue == 0), gamma_q_zeros = sum(q == 0),
                     max_abs_log10_error = err, decision_rows_checked = nrow(metrics),
                     fifth_smallest_reference_log10_p = sort(log_p[ref])[5] / log(10))
output <- file.path(args[2], "summary/independent-check.csv")
stopifnot(!file.exists(output))
write.csv(result, output, row.names = FALSE, quote = FALSE)
