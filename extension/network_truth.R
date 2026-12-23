# Export fitted-model coefficients without resampling or modifying the models.
args <- commandArgs(trailingOnly=TRUE)
stopifnot(length(args)==2, dir.exists(args[1]), !file.exists(args[2]), dir.create(args[2]))
Sys.setlocale("LC_NUMERIC", "C")
sources <- list.files(args[1], pattern="[.]rds$", full.names=TRUE)
stopifnot(length(sources)==9)
for (path in sources) {
  id <- sub("(-complete)?[.]rds$", "", basename(path))
  fit <- readRDS(path)
  sub <- file.path(args[2], id)
  stopifnot(dir.create(sub), !anyDuplicated(names(fit)))
  types <- vapply(fit, function(node) if (inherits(node, "bn.fit.dnode")) "nominal" else "continuous", "")
  cards <- vapply(fit, function(node) if (inherits(node, "bn.fit.dnode")) dim(node$prob)[1] else 0L, integer(1))
  for (k in seq_along(fit)) {
    node <- fit[[k]]
    parents <- match(node$parents, names(fit))
    stopifnot(!anyNA(parents), !anyDuplicated(parents), node$node==names(fit)[k])
    if (types[k]=="nominal") {
      indices <- c(k, parents)
      stopifnot(all(types[indices]=="nominal"), identical(unname(dim(node$prob)), unname(cards[indices])))
      stopifnot((length(parents)==0L && is.null(names(dimnames(node$prob)))) ||
                identical(names(dimnames(node$prob)), names(fit)[indices]))
      stopifnot(all(vapply(seq_along(indices), function(j) {
        identical(dimnames(node$prob)[[j]], dimnames(fit[[indices[j]]]$prob)[[1]])
      }, logical(1))))
      coeff <- matrix(node$prob, nrow=cards[k])
      sd <- numeric()
    } else {
      cont <- parents[types[parents]=="continuous"]
      disc <- parents[types[parents]=="nominal"]
      if (inherits(node,"bn.fit.cgnode")) {
        stopifnot(identical(parents[node$dparents], disc), identical(parents[node$gparents], cont))
        stopifnot(identical(unname(node$dlevels), unname(lapply(fit[disc], function(p) dimnames(p$prob)[[1]]))))
        stopifnot(identical(colnames(node$coefficients), as.character(seq_len(prod(cards[disc]))-1L)))
      } else {
        stopifnot(inherits(node,"bn.fit.gnode"), length(disc)==0L)
      }
      coeff_names <- if (is.matrix(node$coefficients)) rownames(node$coefficients) else names(node$coefficients)
      stopifnot(identical(coeff_names, c("(Intercept)",names(fit)[cont])))
      coeff <- matrix(node$coefficients, ncol=prod(cards[disc]))
      sd <- unname(node$sd)
      stopifnot(nrow(coeff)==length(cont)+1L, length(sd)==ncol(coeff), all(sd>=0))
    }
    stopifnot(!any(grepl("[[:space:]]", names(fit)[k])), all(is.finite(c(coeff,sd))))
    writeLines(c(names(fit)[k], types[k], as.character(cards[k]), paste(parents-1L, collapse=" "),
                 paste(sprintf("%.17g", sd), collapse=" "),
                 paste(sprintf("%.17g", as.vector(coeff)), collapse=" ")),
               file.path(sub,sprintf("%03d.txt",k-1L)))
  }
}
