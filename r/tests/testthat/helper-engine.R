# The tests need the engine in Python. On a computer without it they are
# skipped, and say so. On CI a skip would be a green tick that tested
# nothing, so there EQUIPOP_R_MUST_RUN=1 turns the skip into a failure.
need_engine <- function() {
  found <- tryCatch({
    reticulate::import("equipop.r_bridge")
    TRUE
  }, error = function(e) FALSE)
  if (!found && identical(Sys.getenv("EQUIPOP_R_MUST_RUN"), "1")) {
    stop("EQUIPOP_R_MUST_RUN=1, and the EquiPop engine with its R door ",
         "cannot be imported in the Python R is using.", call. = FALSE)
  }
  testthat::skip_if_not(found, "the EquiPop engine is not in R's Python")
}

# Gridby, the town every door is judged on
gridby <- function() {
  reticulate::import("equipop.datasets")$load("gridby")$people
}

quietly <- function(expr) suppressMessages(expr)
