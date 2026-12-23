# Check saved matrices against a reverse-order replay, including factor levels.
library(bnlearn)
options(warn=2)
stopifnot(getRversion() == '4.5.3', packageVersion("bnlearn") == '5.3')
RNGkind("Mersenne-Twister", "Inversion", "Rejection")
root <- commandArgs(TRUE)
stopifnot(length(root)==1)
manifest <- read.csv("networks.csv")
idx <- read.csv(file.path(root,"index.csv"), na.strings=NULL)
target <- expand.grid(replicate=0:47, n=c(100,250,500,1000,2000), source=manifest$source,
                      stringsAsFactors=FALSE)
stopifnot(nrow(idx)==2160L, all(idx$source==target$source), all(idx$n==target$n),
          all(idx$replicate==target$replicate), !anyDuplicated(idx$seed),
          all(idx$seed == 410000000 + 1e6 * match(target$source,manifest$source) + 100*target$n + target$replicate),
          all(idx$file == sprintf("%s/n%d-r%02d.rds", target$source,target$n,target$replicate)),
          setequal(list.files(root,pattern="[.]rds$",recursive=TRUE),idx$file))
summary <- list()
for (i in rev(seq_len(nrow(manifest)))) {
  s <- manifest[i,]
  fit <- readRDS(file.path("raw",basename(s$object)))
  block <- idx[idx$source==s$source,]
  for (j in rev(seq_len(nrow(block)))) {
    r <- block[j,]
    d <- readRDS(file.path(root,r$file))
    set.seed(r$seed)
    stopifnot(identical(d,rbn(fit,r$n)), nrow(d)==r$n, ncol(d)==s$nodes,
              !anyNA(d), all(is.finite(data.matrix(d))))
    constants <- names(d)[vapply(d,function(x) length(unique(x))==1L,logical(1))]
    stopifnot(length(constants)==r$constant_columns, paste(constants,collapse='|')==r$constant_names,
              sum(vapply(d,function(x) if (is.factor(x)) nlevels(x)-nlevels(droplevels(x)) else 0L,integer(1))) == r$absent_levels)
  }
  for (n in unique(block$n)) {
    d <- block[block$n==n,]
    summary[[length(summary)+1L]] <- data.frame(source=s$source,n=n,replayed=nrow(d),
           any_constant=sum(d$constant_columns>0),max_constant=max(d$constant_columns),
           any_absent=sum(d$absent_levels>0),max_absent=max(d$absent_levels))
  }
  cat(s$source,'replayed',nrow(block),'matrices. Constant columns in',sum(block$constant_columns>0),
      'and missing levels in',sum(block$absent_levels>0),'matrices.\n')
}
ans <- do.call(rbind,summary)
stopifnot(nrow(ans)==45, all(ans$replayed==48))
write.csv(ans,file=file.path(root,'coverage.csv'),row.names=FALSE)
print(colSums(ans[,c('replayed','any_constant','any_absent')]))
