# Generate one matrix per external source, sample size and replicate.
# Every method gets the same matrix. No CI tests or search outcomes enter here.
suppressPackageStartupMessages(library(bnlearn))
stopifnot(getRversion() == '4.5.3', packageVersion('bnlearn') == '5.3')
options(warn = 2)
RNGkind("Mersenne-Twister", "Inversion", "Rejection")
net <- read.csv("networks.csv", stringsAsFactors = FALSE)
sizes <- c(100L, 250L, 500L, 1000L, 2000L)
reps <- 0:47
stopifnot(identical(net$id, 1:9), !anyDuplicated(net$source),
          length(unique(net$panel)) == 3, all(table(net$panel) == 3))
dest <- commandArgs(trailingOnly = TRUE)
stopifnot(length(dest) == 1, !file.exists(dest), dir.create(dest))
rows <- vector('list', nrow(net) * length(sizes) * length(reps))
info <- list()
k <- 0L
for (i in seq_len(nrow(net))) {
  s <- net[i, ]
  fit <- readRDS(file.path('raw', basename(s$object)))
  typ <- c(continuous='bn.fit.gnet', categorical='bn.fit.dnet', mixed='bn.fit.cgnet')
  stopifnot(inherits(fit, typ[[s$panel]]), length(fit) == s$nodes,
            !anyDuplicated(names(fit)), nrow(arcs(fit)) == s$arcs,
            max(vapply(fit, function(x) length(x$parents), integer(1))) == s$max_parents)
  discrete <- vapply(fit, inherits, logical(1), 'bn.fit.dnode')
  for (node in fit) {
    if (inherits(node, 'bn.fit.dnode')) {
      prob <- node$prob
      stopifnot(all(is.finite(prob)), all(prob >= 0), all(prob <= 1),
                max(abs(colSums(matrix(prob, nrow=dim(prob)[1])) - 1)) < 1e-6)
    } else {
      stopifnot(length(node$sd) > 0, length(node$coefficients) > 0,
                all(is.finite(node$sd)), all(node$sd >= 0), all(is.finite(node$coefficients)))
    }
  }
  stats <- data.frame(source=s$source, panel=s$panel, continuous=sum(!discrete),
                      categorical=sum(discrete), arcs=s$arcs, max_parents=s$max_parents,
                      zero_sd=sum(vapply(fit, function(z) sum(z$sd == 0), numeric(1))),
                      zero_prob=sum(vapply(fit, function(z) sum(z$prob == 0), numeric(1))))
  info[[i]] <- stats
  print(stats)
  stopifnot(dir.create(file.path(dest, s$source)))
  for (n in sizes) for (rep in reps) {
    seed <- 410000000L + 1000000L * s$id + 100L * n + rep
    set.seed(seed)
    d <- rbn(fit, n = n)
    stopifnot(nrow(d) == n, identical(names(d), names(fit)),
              identical(vapply(d, is.factor, logical(1)), discrete),
              all(vapply(d[!discrete], is.numeric, logical(1))),
              !anyNA(d), all(vapply(d[!discrete], function(x) all(is.finite(x)), logical(1))))
    for (v in names(d)[discrete]) {
      stopifnot(identical(levels(d[[v]]), dimnames(fit[[v]]$prob)[[1]]))
    }
    constant <- vapply(d, function(x) all(x == x[1L]), logical(1))
    missing_levels <- vapply(d[discrete], function(x) sum(tabulate(x, nlevels(x)) == 0), integer(1))
    rel <- sprintf("%s/n%d-r%02d.rds", s$source, n, rep)
    saveRDS(d, file.path(dest, rel), compress=FALSE, version=3)
    k <- k + 1L
    rows[[k]] <- data.frame(source=s$source, n=n, replicate=rep, seed=seed, file=rel,
                            constant_columns=sum(constant), absent_levels=sum(missing_levels),
                            constant_names=paste(names(d)[constant], collapse='|'))
  }
}
index <- do.call(rbind, rows)
stopifnot(k == 2160L, !anyDuplicated(index$seed), !anyDuplicated(index$file))
write.csv(index, file.path(dest,'index.csv'), row.names=FALSE)
write.csv(do.call(rbind, info), file.path(dest,'models.csv'), row.names=FALSE)
print(sessionInfo())
