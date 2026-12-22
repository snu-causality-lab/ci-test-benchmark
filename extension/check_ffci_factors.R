# Independently join decisions by dataset, then check all rates and paired contrasts.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2L)
parts <- function(path) {
    files <- list.files(path, "^fit-[0-9]+[.]csv$", full.names = TRUE)
    do.call(rbind, lapply(files, read.csv, stringsAsFactors = FALSE))
}
fits <- parts(args[1])
tails <- parts(args[2])
summary_dir <- file.path(args[2], "summary")
metrics <- read.csv(file.path(summary_dir, "metrics.csv"))
pairs <- read.csv(file.path(summary_dir, "paired.csv"))
keys <- c("cohort", "split", "replicate", "design", "ridge")
stopifnot(!anyDuplicated(fits[keys]), !anyDuplicated(tails[keys]))
d <- merge(fits, tails, by = keys)
stopifnot(nrow(d) == nrow(fits), nrow(d) == nrow(tails), nrow(d) == 10000,
          length(unique(d$data_sha256)) == 2000, nrow(metrics) == 40, nrow(pairs) == 68)
alpha <- unique(metrics$alpha)
stopifnot(length(alpha) == 1, alpha == .05)
decision <- function(block, design, ridge, reference) {
    sub <- block[block$design == design & block$ridge == ridge, ]
    stopifnot(nrow(sub) == 500, !anyDuplicated(sub$data_sha256))
    result <- sub[[paste0(reference, "_p")]] <= alpha
    setNames(result, sub$data_sha256)
}
for (i in seq_len(nrow(metrics))) {
    m <- metrics[i, ]
    block <- d[d$cohort == m$cohort & d$split == m$split, ]
    yes <- decision(block, m$design, m$ridge, m$reference)
    stopifnot(m$rejected == sum(yes), m$rate == mean(yes), m$attempted == length(yes))
}
for (i in seq_len(nrow(pairs))) {
    p <- pairs[i, ]
    block <- d[d$cohort == p$cohort & d$split == p$split, ]
    a <- decision(block, p$from_design, p$from_ridge, p$from_reference)
    b <- decision(block, p$to_design, p$to_ridge, p$to_reference)[names(a)]
    stopifnot(!anyNA(b), p$from_only == sum(a & !b), p$to_only == sum(!a & b),
              p$pairs == length(a), abs(p$difference - mean(b - a)) < 1e-12)
}
result <- data.frame(fits = nrow(d), rates_checked = nrow(metrics), contrasts_checked = nrow(pairs),
                     gamma_only = sum(d$gamma_p <= alpha & d$davies_p > alpha),
                     davies_only = sum(d$gamma_p > alpha & d$davies_p <= alpha))
path <- file.path(summary_dir, "independent-check.csv")
stopifnot(!file.exists(path))
write.csv(result, path, row.names = FALSE, quote = FALSE)
