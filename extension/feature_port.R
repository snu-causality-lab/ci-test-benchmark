# Run unmodified upstream conditional paths with explicit feature counts and R seeds.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 5L)
suppressPackageStartupMessages(library(momentchi2))
stopifnot(as.character(packageVersion("momentchi2")) == "0.1.5")
for (name in c("matrix2", "repmat", "normalize", "random_fourier_features", "RCoT", "RCIT")) {
    source(file.path(args[1], paste0(name, ".R")))
}
setwd(args[2])
n <- as.integer(args[3])
d <- as.integer(args[4])
start <- as.integer(args[5])
seeds <- scan("seeds.txt", what = integer(), quiet = TRUE)
con <- file("data.bin", "rb")
out <- list()
for (i in seq_along(seeds)) {
    values <- readBin(con, "double", n * (d + 2L), endian = "little")
    stopifnot(length(values) == n * (d + 2L))
    dat <- matrix(values, nrow = n)
    for (method in c("rcot", "rcit")) {
        test <- if (method == "rcot") RCoT else RCIT
        for (nf in c(25L, 100L)) {
            p <- tryCatch(test(dat[, 1], dat[, 2], dat[, -(1:2), drop = FALSE],
                               approx = "lpd4", num_f = nf, num_f2 = 5L, seed = seeds[i])$p,
                          error = function(e) NA_real_)
            out[[length(out) + 1L]] <- data.frame(rep = start + i - 1L, method = method, features = nf,
                p = p, status = if (is.finite(p)) "ok" else "error")
        }
    }
}
stopifnot(length(readBin(con, "double", 1L)) == 0L)
close(con)
write.csv(do.call(rbind, out), "results.csv", row.names = FALSE)
writeLines(c(R.version.string, paste("momentchi2", packageVersion("momentchi2"))), "versions.txt")
