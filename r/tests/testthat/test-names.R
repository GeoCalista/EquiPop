# Review of 1.71.0.dev8, finding R1 (BACKLOG 564). reticulate turns a
# NAMED R vector or list into a Python dict, and the Python half read
# the dict's keys: k = c("7" = 15) asked for the 7 nearest people, and
# the run finished with believable numbers. In R a name is a label on a
# value, so a name must change nothing - whatever it looks like.

two <- function() {
  data.frame(X = c(5000, 5100), Y = c(4000, 4000), pop = c(10, 10),
             g = c(10, 0))
}
# The table itself: the run note is left out of the comparison, because
# it carries the run's own identity and the arguments as given.
bare <- function(table) {
  attr(table, "equipop") <- NULL
  table
}
run <- function(k = NULL, ..., data = two(), treat = "g") {
  bare(suppressMessages(equipop(data, x = "X", y = "Y", pop = "pop",
                                treat = treat, k = k, ...)))
}

test_that("a name on k is a label: the value is what is asked for", {
  need_engine()
  plain <- run(15)
  expect_equal(plain$N_15, c(15, 15))
  expect_equal(plain$T_g_15, c(10, 5))
  # a name that looks like a number was read AS the number
  expect_identical(run(setNames(15, "7")), plain)
  # a word was refused, as "not a number"
  expect_identical(run(c(small = 15)), plain)
  # a named LIST crosses as a dict too
  expect_identical(run(list("7" = 15)), plain)
})

test_that("repeated and half-given names lose no value", {
  need_engine()
  both <- run(c(15, 20))
  expect_true(all(c("N_15", "N_20") %in% names(both)))
  # two values under one name are one key in a dict: one k was lost
  expect_identical(run(c(a = 15, a = 20)), both)
  expect_identical(run(c(a = 15, 20)), both)
  expect_identical(run(c("20" = 15, "15" = 20)), both)
})

test_that("a name changes no other argument either", {
  need_engine()
  d <- two()
  radius <- bare(suppressMessages(equipop(d, x = "X", y = "Y", pop = "pop",
                                          r = 200)))
  expect_true("N_r200" %in% names(radius))
  expect_identical(
    bare(suppressMessages(equipop(d, x = "X", y = "Y", pop = "pop",
                                  r = setNames(200, "1")))),
    radius)

  # missing = 999 under the name "10" blanked every 10 in the data
  plain <- run(15)
  expect_identical(run(15, missing = setNames(999, "10")), plain)

  # a named treat asked for the name, not the column
  expect_identical(run(15, treat = c(group = "g")), plain)

  everything <- bare(suppressMessages(equipop(
    d, x = c(east = "X"), y = c(north = "Y"), pop = c(people = "pop"),
    treat = c(group = "g"), k = c(k = 15), unit = c(cell = 100),
    project = c(p = FALSE), treatmode = c(mode = "counts"),
    replace = c(again = FALSE))))
  expect_identical(everything, plain)
})

test_that("k, r and missing are numbers: a text is refused, not read", {
  need_engine()
  said <- function(expr) {
    tryCatch({
      suppressMessages(expr)
      NA_character_
    }, error = function(e) gsub("\\s+", " ", conditionMessage(e)))
  }
  expect_match(said(run("15")), "k is a number of people")
  expect_match(said(run(factor(15))), "k is a number of people")
  expect_match(said(run(15, missing = "999")), "missing is one or more numbers")
  expect_match(said(suppressMessages(equipop(two(), x = "X", y = "Y",
                                             r = "200"))),
               "r is a radius in metres")
})
