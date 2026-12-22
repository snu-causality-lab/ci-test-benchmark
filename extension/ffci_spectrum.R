# Resolve the 5% decision under the full plug-in weighted chi-square reference.
suppressPackageStartupMessages(library(CompQuadForm))
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 7L, !file.exists(args[2]),
          as.character(packageVersion("CompQuadForm")) == args[3])
alpha <- as.numeric(args[4])
acc <- as.numeric(args[5])
lim <- as.integer(args[6])
radius <- as.numeric(args[7])
stopifnot(radius > 10 * acc)
options(digits = 17)

# A scale change cancels in both references. Equal weights give a chi-square tail.
survival <- function(t, w) {
    scale <- max(w)
    ans <- davies(t / scale, w / scale, lim = lim, acc = acc)
    if (ans$ifault != 0L || !is.finite(ans$Qq) || ans$Qq < -acc || ans$Qq > 1 + acc)
        stop(sprintf("Davies failed at T=%g, fault=%d, Q=%g", t, ans$ifault, ans$Qq))
    ans$Qq
}
stopifnot(abs(survival(24, rep(2, 6)) - pchisq(12, 6, lower.tail = FALSE)) < 2 * acc)

d <- read.csv(args[1], stringsAsFactors = FALSE)
w <- as.matrix(d[paste0("w", 0:129)])
stopifnot(all(is.finite(w)), all(w >= 0), nrow(w) > 0)
mu <- rowSums(w)
variance <- 2 * rowSums(w * w)
p <- pgamma(d$statistic, mu^2 / variance, scale = variance / mu, lower.tail = FALSE)
stopifnot(max(abs(mu - d$mean)) < 1e-9, max(abs(variance - d$variance)) < 1e-8,
          max(abs(p - d$gamma_p)) < 1e-10, all((p <= alpha) == (d$gamma_p <= alpha)))
q <- vapply(seq_len(nrow(d)), function(i) {
    survival(d$statistic[i], w[i, w[i, ] > 0])
}, numeric(1))
check <- d$replicate == 0 | abs(q - alpha) <= radius | ((q <= alpha) != (p <= alpha))
delta <- rep(NA_real_, nrow(d))
negative <- logical(nrow(d))
for (i in which(check)) {
    weights <- w[i, w[i, ] > 0]
    scale <- max(weights)
    alt <- imhof(d$statistic[i] / scale, weights / scale, epsabs = acc, epsrel = acc)
    delta[i] <- abs(q[i] - alt$Qq)
    negative[i] <- alt$Qq < 0
    stopifnot(is.finite(alt$abserr), alt$abserr < 1e-6, delta[i] < 1e-6,
              alt$Qq >= -alt$abserr, alt$Qq <= 1 + alt$abserr,
              (q[i] <= alpha) == (alt$Qq <= alpha), abs(q[i] - alpha) > 2 * acc)
}
out <- data.frame(d[c("cohort", "split", "replicate", "design", "ridge")],
                  davies_p = q, imhof_difference = delta, negative_imhof = as.integer(negative),
                  gamma_error = abs(p - d$gamma_p))
write.csv(out, args[2], row.names = FALSE, quote = FALSE)
