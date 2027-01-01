# Refuse, don't ignore (house rule 4), and in the words of the R door
# (house rule 7): a refusal names the argument as R writes it and is one
# sentence, never a Python traceback.

places <- function() {
  data.frame(X = c(0, 100, 200, 300), Y = c(0, 0, 100, 100),
             pop = c(10, 20, 30, 40), minority = c(1, 5, 0, 8),
             name = c("a", "b", "c", "d"))
}

refusal_of <- function(expr) {
  err <- tryCatch({
    suppressMessages(expr)
    NULL
  }, error = function(e) e)
  if (is.null(err)) return(NA_character_)
  gsub("\\s+", " ", conditionMessage(err))
}

test_that("what cannot be a run is refused before Python is needed", {
  expect_match(refusal_of(equipop(1:3, x = "X", y = "Y", k = 25)),
               "data must be a data frame")
  expect_match(refusal_of(equipop(places(), k = 25)),
               "give the coordinate columns by name")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Z", k = 25)),
               "not in the data: Z")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", treat = "name",
                                  k = 25)),
               "name is not a column of numbers: it is character")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", k = 25,
                                  project = "yes")),
               "project is TRUE or FALSE")
  expect_match(refusal_of(equipop(places(), x = X_without_quotes, y = "Y",
                                  k = 25)),
               'x is given as a column name in quotes, such as x = "X"')
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", k = 25,
                                  pop = 3)),
               "pop is given as a column name in quotes")
})

test_that("the engine's refusals arrive as one sentence in R's words", {
  need_engine()
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y")),
               "Give k, r or both")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", k = 25.5)),
               "whole numbers above 0")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", r = -5)),
               "radius in metres")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", k = 25,
                                  unit = 0)),
               "unit is the cell size")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", k = 25,
                                  epsg = 32633)),
               "needs project = TRUE")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", k = 25,
                                  treatmode = "shares")),
               'treatmode must be "counts" or "flags"')
  # a negative number of people: the engine's own refusal, with its
  # two remedies, and no traceback with it
  below_zero <- places()
  below_zero$minority[1] <- -5
  said <- refusal_of(equipop(below_zero, x = "X", y = "Y", pop = "pop",
                             treat = "minority", k = 25))
  expect_match(said, "a number of people cannot be negative")
  expect_no_match(said, "Traceback|py_call_impl|File \"")
})

test_that("a column named like one of the engine's own is refused", {
  need_engine()
  # BACKLOG 565: a group called _w was read as the population, and the
  # run finished with N = (10, 10) where the answer is (15, 15)
  two <- data.frame(X = c(5000, 5100), Y = c(4000, 4000), pop = c(10, 10),
                    `_w` = c(10, 0), check.names = FALSE)
  said <- refusal_of(equipop(two, x = "X", y = "Y", pop = "pop",
                             treat = "_w", k = 15))
  expect_match(said, "a column called '_w' cannot be used as a group")
  expect_match(said, "Rename the column")
  expect_no_match(said, "Traceback|py_call_impl")
  # the population itself may be called _w
  names(two) <- c("X", "Y", "_w", "g")
  out <- suppressMessages(equipop(two, x = "X", y = "Y", pop = "_w",
                                  treat = "g", k = 15))
  expect_equal(out$N_15, c(15, 15))
  expect_equal(out$T_g_15, c(10, 5))
})

test_that("a negative count is refused with or without a population", {
  need_engine()
  # BACKLOG 566: with no population this ran, and gave T = -8 and
  # R = -4 at both places
  two <- data.frame(X = c(5000, 5100), Y = c(4000, 4000), g = c(-9, 1))
  said <- refusal_of(equipop(two, x = "X", y = "Y", treat = "g", k = 2))
  expect_match(said, "a number of people cannot be negative")
  two$pop <- c(1, 1)
  expect_match(refusal_of(equipop(two, x = "X", y = "Y", pop = "pop",
                                  treat = "g", k = 2)),
               "a number of people cannot be negative")
  # declared, the -9 is "not known" and the run goes through
  out <- suppressMessages(equipop(two, x = "X", y = "Y", treat = "g",
                                  k = 2, missing = -9))
  expect_equal(out$T_g_2, c(1, 1))
})

test_that("a missing code is not taken out of the population, and R is told", {
  need_engine()
  # R-77: populations (999, 10) with 999 declared. Still 999 people.
  two <- data.frame(X = c(5000, 5100), Y = c(4000, 4000),
                    pop = c(999, 10), g = c(1, 1))
  expect_message(
    out <- equipop(two, x = "X", y = "Y", pop = "pop", treat = "g",
                   k = 100, missing = 999),
    "declared as a missing code")
  expect_equal(out$N_100, c(100, 100))
  # blanked first, as the note says: the first place holds nobody and
  # still gets its own results - the ten people of the other place
  two$pop[two$pop == 999] <- NA
  # R's NA is a NaN of a kind of its own, and Python printed "All-NaN
  # slice encountered" into the console when it met one (BACKLOG 566)
  printed <- reticulate::py_capture_output(
    out <- suppressMessages(equipop(two, x = "X", y = "Y", pop = "pop",
                                    treat = "g", k = 100, missing = 999)))
  expect_equal(out$N_100, c(10, 10))
  expect_no_match(printed, "RuntimeWarning|All-NaN")
})

test_that("what the engine allows with a note is a message, not a stop", {
  need_engine()
  # a group larger than the population at its place: allowed since the
  # engine learned that R can be a ratio; the run must say so and go on
  many <- places()
  many$minority[1] <- 500
  expect_message(
    out <- equipop(many, x = "X", y = "Y", pop = "pop", treat = "minority",
                   k = 25),
    "exceeds the reference population")
  expect_true("R_minority_25" %in% names(out))
})

test_that("an argument Stata has and R has not yet is refused by name", {
  need_engine()
  said <- refusal_of(equipop(places(), x = "X", y = "Y", k = 25,
                             decay = "negexp", halflife = 500))
  expect_match(said, "decay is not in the R door yet")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", k = 25,
                                  overshoot = "whole")),
               "overshoot is not in the R door yet")
  expect_match(refusal_of(equipop(places(), x = "X", y = "Y", k = 25,
                                  tret = "minority")),
               "there is no argument called tret")
  expect_match(refusal_of(equipop(places(), "X", "Y", "minority", 25, NULL,
                                  "pop", 100, FALSE, NULL, "counts", NULL,
                                  FALSE, 7)),
               "every argument is given by name")
})

test_that("an earlier run's columns are kept unless replace = TRUE", {
  need_engine()
  first <- suppressMessages(equipop(places(), x = "X", y = "Y", pop = "pop",
                                    k = 25))
  said <- refusal_of(equipop(first, x = "X", y = "Y", pop = "pop", k = 25))
  expect_match(said, "already has N_25, Dist_25")
  expect_match(said, "replace = TRUE")

  changed <- first
  changed$pop <- changed$pop * 2
  again <- suppressMessages(equipop(changed, x = "X", y = "Y", pop = "pop",
                                    k = 25, replace = TRUE))
  expect_identical(names(again), names(first))
  expect_false(isTRUE(all.equal(again$Dist_25, first$Dist_25)))
})
