# Export the verified R draws as row-major float64 files for the Python runner.
# Factor levels keep their order even when some levels are absent from a draw.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2L) {
  stop("Usage: Rscript --vanilla extension/network_export.R draws-directory output-directory")
}
options(warn = 2)
index <- read.csv(file.path(args[1], "index.csv"), stringsAsFactors = FALSE)
expected_paths <- sprintf("%s/n%d-r%02d.rds", index$source, index$n, index$replicate)
stopifnot(nrow(index) > 0L, identical(index$file, expected_paths),
          all(grepl("^[a-z0-9-]+$", index$source)), !anyDuplicated(index$file))
output <- args[2]
partial <- paste0(output, ".partial-", Sys.getpid())
stopifnot(!file.exists(output), dir.create(partial))

schema <- function(d) {
  stopifnot(is.data.frame(d), !anyDuplicated(names(d)), !anyNA(d),
            all(vapply(d, function(x) is.factor(x) || is.numeric(x), logical(1))))
  levels_by_column <- lapply(d, levels)
  fields <- data.frame(name = names(d),
                       type = ifelse(vapply(d, is.factor, logical(1)), "nominal", "continuous"),
                       levels = lengths(levels_by_column))
  list(fields = fields, values = levels_by_column)
}

for (source in unique(index$source)) {
  selected <- index[index$source == source, , drop = FALSE]
  directory <- file.path(partial, source)
  stopifnot(dir.create(directory))
  first_draw <- readRDS(file.path(args[1], selected$file[1]))
  metadata <- schema(first_draw)
  write.table(metadata$fields, file.path(directory, "schema.tsv"),
              sep = "\t", row.names = FALSE, qmethod = "double")
  level_table <- data.frame(
    name = rep(names(first_draw), metadata$fields$levels),
    code = as.integer(unlist(lapply(metadata$fields$levels, function(n) seq_len(n) - 1L))),
    level = as.character(unlist(metadata$values, use.names = FALSE))
  )
  write.table(level_table, file.path(directory, "levels.tsv"),
              sep = "\t", row.names = FALSE, qmethod = "double")
  for (row in seq_len(nrow(selected))) {
    d <- readRDS(file.path(args[1], selected$file[row]))
    stopifnot(nrow(d) == selected$n[row], identical(schema(d), metadata))
    values <- vapply(d, function(x) {
      if (is.factor(x)) as.double(x) - 1 else as.double(x)
    }, numeric(nrow(d)))
    stopifnot(all(is.finite(values)))
    target <- file.path(partial, sub("[.]rds$", ".bin", selected$file[row]))
    writeBin(as.double(t(values)), target, size = 8L, endian = "little")
    stopifnot(file.size(target) == 8 * nrow(d) * ncol(d))
  }
}
stopifnot(file.rename(partial, output))
cat(nrow(index), "matrices exported from", length(unique(index$source)), "networks\n")
