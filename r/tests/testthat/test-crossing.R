# What can go wrong on the way between R and Python, each with the
# fault it would cause.

places <- function() {
  data.frame(X = c(0, 100, 200, 300, 0, 100, 200, 300),
             Y = c(0, 0, 0, 0, 100, 100, 100, 100),
             pop = c(10, 20, 30, 40, 10, 20, 30, 40),
             minority = c(1, 5, 0, 8, 2, 4, 6, 10))
}

test_that("a small run by hand: two places of ten people, k = 15", {
  need_engine()
  # Each place holds 10, so the 15 nearest are its own 10 and 5 of the
  # other place's 10: half of that place, taken in proportion.
  two <- data.frame(X = c(0, 100), Y = c(0, 0), pop = c(10, 10),
                    g = c(10, 0))
  out <- quietly(equipop(two, x = "X", y = "Y", pop = "pop", treat = "g",
                         k = 15))
  expect_equal(out$N_15, c(15, 15))
  expect_equal(out$T_g_15, c(10, 5))
  expect_equal(out$R_g_15, c(10 / 15, 5 / 15))
})

test_that("an integer column's NA is a missing value, not a number", {
  need_engine()
  # reticulate hands an integer NA over as -2147483648. As a group
  # count that is a negative number of people, which the engine
  # refuses; as a missing value the run goes through. So an integer
  # column must give what the same column gives as doubles.
  d <- places()
  d$minority[3] <- NA
  as_double <- quietly(equipop(d, x = "X", y = "Y", pop = "pop",
                               treat = "minority", k = 25))
  d$minority <- as.integer(d$minority)
  expect_true(is.integer(d$minority) && is.na(d$minority[3]))
  as_integer <- quietly(equipop(d, x = "X", y = "Y", pop = "pop",
                                treat = "minority", k = 25))
  expect_equal(as_integer$T_minority_25, as_double$T_minority_25)
  expect_equal(as_integer$N_25, as_double$N_25)
})

test_that("a row with no coordinate gets NA, and the others their numbers", {
  need_engine()
  d <- places()
  whole <- quietly(equipop(d[-2, ], x = "X", y = "Y", pop = "pop", k = 25))
  d$X[2] <- NA
  out <- quietly(equipop(d, x = "X", y = "Y", pop = "pop", k = 25))
  expect_true(is.na(out$N_25[2]) && !is.nan(out$N_25[2]))
  expect_true(is.na(out$Dist_25[2]))
  expect_equal(out$N_25[-2], whole$N_25)
  expect_equal(out$Dist_25[-2], whole$Dist_25)
})

test_that("one row, and one k, cross as a table and a list", {
  need_engine()
  # reticulate turns a vector of length one into a single number; a
  # one-row table or a single k must still arrive as what they are.
  one <- data.frame(X = 0, Y = 0, pop = 50)
  out <- quietly(equipop(one, x = "X", y = "Y", pop = "pop", k = 25))
  expect_equal(nrow(out), 1L)
  expect_equal(out$N_25, 25)
})

test_that("the class of the data and its other columns are kept", {
  need_engine()
  d <- places()
  d$name <- letters[seq_len(nrow(d))]
  class(d) <- c("my_table", "data.frame")
  out <- quietly(equipop(d, x = "X", y = "Y", pop = "pop", k = 25))
  expect_s3_class(out, "my_table")
  expect_identical(out$name, d$name)
  expect_identical(out$pop, d$pop)
})

test_that("degrees are warned about, and project = TRUE projects them", {
  need_engine()
  bristol <- data.frame(lon = c(-2.60, -2.59, -2.58, -2.57),
                        lat = c(51.45, 51.45, 51.46, 51.46),
                        pop = c(100, 100, 100, 100))
  expect_message(equipop(bristol, x = "lon", y = "lat", pop = "pop", k = 150),
                 "project = TRUE")
  expect_message(
    out <- equipop(bristol, x = "lon", y = "lat", pop = "pop", k = 150,
                   project = TRUE),
    "projected to")
  expect_equal(attr(out, "equipop")$epsg, 32630L)
  # metres, not degrees: the places are some 700 m apart
  expect_true(all(out$Dist_150 > 100 & out$Dist_150 < 5000))
})

test_that("the run note states the rules in force", {
  need_engine()
  out <- quietly(equipop(places(), x = "X", y = "Y", pop = "pop", k = 25))
  note <- attr(out, "equipop")$record
  expect_true(any(grepl("overshoot_mode = proportional", note, fixed = TRUE)))
  expect_true(any(grepl("self_rule = include", note, fixed = TRUE)))
  expect_true(any(grepl("unit_size = 100", note, fixed = TRUE)))
})
