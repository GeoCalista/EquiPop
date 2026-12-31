# The cross-door conformance reference (equipop/doors/reference.py): one
# documented run on the town of Gridby, stored inside the engine. A door
# is finished when it reproduces that table. The R door is judged on
# counts and shares; value statistics is not in the R door yet, and the
# columns it would make are NAMED here, so the gap is declared and
# cannot hide.

test_that("the R door gives the reference numbers for counts and shares", {
  need_engine()
  town <- gridby()
  out <- quietly(equipop(town, x = "x", y = "y", pop = "count_all",
                         treat = "count_group", k = 400, r = 800))
  reference <- reticulate::import("equipop.doors.reference")
  report <- reference$compare(as.data.frame(out), key = "proportional")

  expect_null(report$row_mismatch)
  expect_equal(report$rows_compared, 2360L)
  expect_length(report$columns_differing, 0L)
  expect_setequal(
    unlist(report$missing_columns),
    c("Gini_count_group_400", "Mean_count_group_400", "Med_count_group_400",
      "N_local", "Nv_count_group_400"))
})

test_that("the new columns are the ones Stata makes, after the input's own", {
  need_engine()
  town <- gridby()
  out <- quietly(equipop(town, x = "x", y = "y", pop = "count_all",
                         treat = "count_group", k = 400, r = 800))
  expect_identical(names(out)[seq_along(town)], names(town))
  # by kind, the order Stata's variables arrive in
  expect_identical(
    setdiff(names(out), names(town)),
    c("N_400", "N_r800", "Dist_400", "T_count_group_400",
      "T_count_group_r800", "R_count_group_400", "R_count_group_r800"))
  expect_identical(attr(out, "equipop")$columns,
                   setdiff(names(out), names(town)))
})
