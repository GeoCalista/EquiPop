# The R door of EquiPop (BACKLOG 563). It computes nothing: every
# decision is in the Python file equipop/r_bridge.py, where the test
# suite guards it. The files here move a data frame in and the answer
# out.

# The contract this door was written for: CONTRACT in
# equipop/r_bridge.py. tests/test_r_bridge.py reads this line and fails
# when the two halves say different numbers.
.eqp_contract <- 1L

# what is kept for the session: the Python half, once it has loaded
.eqp <- new.env(parent = emptyenv())

# The engine this door asks reticulate for: its own version or newer.
# The door and the engine are released together under one number, so
# nothing has to be kept in step by hand.
engine_floor <- function() {
  parts <- unlist(utils::packageVersion("equipop"))
  paste(parts[seq_len(min(3L, length(parts)))], collapse = ".")
}

.onLoad <- function(libname, pkgname) {
  # A declaration only: nothing is downloaded here. reticulate fetches
  # Python and the engine at the first run, and only when no Python was
  # chosen by hand. A failure to declare must not stop library(equipop);
  # equipop_doctor() reports what Python holds.
  try(reticulate::py_require(paste0("equipop>=", engine_floor()),
                             python_version = ">=3.11"),
      silent = TRUE)
}
