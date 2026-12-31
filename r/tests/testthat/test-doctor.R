# Review of 1.71.0.dev8, finding R2 (BACKLOG 564). The doctor's last
# line was drawn from the door contract alone: with SciPy unable to
# load it listed scipy as BROKEN and then said the R door could run.

doctor_says <- function() {
  result <- NULL
  printed <- utils::capture.output(result <- equipop_doctor())
  list(result = result, printed = printed)
}

# Make one library unloadable for the length of a test. Python is
# already running, so the library is hidden where Python looks first.
without <- function(library, code) {
  reticulate::py_run_string(sprintf(paste(
    "import sys",
    "_eqp_kept = {k: v for k, v in sys.modules.items() if k == '%s' or k.startswith('%s.')}",
    "for _k in _eqp_kept: sys.modules[_k] = None",
    sep = "\n"), library, library))
  on.exit(reticulate::py_run_string(paste(
    "import sys",
    "sys.modules.update(_eqp_kept)",
    sep = "\n")))
  force(code)
}

test_that("the doctor says the door can run when it can", {
  need_engine()
  seen <- doctor_says()
  expect_true(seen$result$ok)
  expect_true(any(grepl("The R door can run", seen$printed, fixed = TRUE)))
  # the build in full, not the engine it asks for
  expect_true(any(grepl(
    paste0("this package : ", as.character(utils::packageVersion("equipop"))),
    seen$printed, fixed = TRUE)))
})

test_that("a required library that cannot load is in the verdict", {
  need_engine()
  seen <- without("scipy", doctor_says())
  expect_false(seen$result$ok)
  verdict <- seen$printed[seq(match("VERDICT", seen$printed),
                              length(seen$printed))]
  expect_false(any(grepl("can run", verdict, fixed = TRUE)))
  expect_true(any(grepl("cannot run: this Python cannot load scipy",
                        verdict, fixed = TRUE)))
  # and afterwards the library is back
  expect_true(doctor_says()$result$ok)
})
