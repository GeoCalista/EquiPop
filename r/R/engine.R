# Reaching the engine, and saying in words why it cannot be reached.

# The Python half, loaded once a session.
bridge <- function() {
  if (!is.null(.eqp$bridge)) {
    return(.eqp$bridge)
  }
  mod <- tryCatch(reticulate::import("equipop.r_bridge"),
                  error = function(e) e)
  if (inherits(mod, "error")) {
    stop(paste(engine_missing(mod), collapse = "\n"), call. = FALSE)
  }
  have <- tryCatch(as.integer(mod$CONTRACT), error = function(e) NA_integer_)
  if (is.na(have) || have != .eqp_contract) {
    stop(paste(contract_differs(have), collapse = "\n"), call. = FALSE)
  }
  .eqp$bridge <- mod
  mod
}

# The Python R is using, or NULL when none could be started.
python_in_use <- function() {
  tryCatch(reticulate::py_config()$python, error = function(e) NULL)
}

# The engine's version in that Python, or NULL when it is not there.
engine_version <- function() {
  tryCatch(as.character(reticulate::import("equipop")[["__version__"]]),
           error = function(e) NULL)
}

first_line <- function(e) {
  strsplit(conditionMessage(e), "\n", fixed = TRUE)[[1]][1]
}

engine_missing <- function(err) {
  python <- python_in_use()
  version <- if (is.null(python)) NULL else engine_version()
  out <- c("equipop: the EquiPop engine cannot be loaded in the Python that R is using.",
           paste0("  Python: ", if (is.null(python)) "none could be started" else python))
  if (!is.null(version)) {
    out <- c(out, paste0("  It holds EquiPop ", version,
                         ", which has no R door: the R door came after that release."))
  } else {
    out <- c(out, paste0("  ", first_line(err)))
  }
  c(out, "  Run equipop_doctor(): it says what to do.")
}

contract_differs <- function(have) {
  version <- engine_version()
  older <- !is.na(have) && have < .eqp_contract
  c(paste0("equipop: this R package (", engine_floor(),
           ") and the EquiPop engine in Python (",
           if (is.null(version)) "unknown" else version,
           ") are from releases that no longer fit together."),
    if (older || is.na(have)) {
      "  The engine is the older one: update it, then start R again."
    } else {
      "  The R package is the older one: install it again from the same release as the engine."
    },
    "  Run equipop_doctor(): it gives the line to type.")
}

# The engine's sentences, in the R console. message(), so that
# suppressMessages() silences them and a knitted document shows them.
say <- function(lines) {
  for (line in unlist(lines)) {
    message(line)
  }
  invisible(NULL)
}

# One refusal. A single sentence is wrapped to the width of the console;
# one the engine wrote on several lines keeps its lines.
refuse <- function(sentence) {
  text <- paste0("equipop: ", sentence)
  if (!grepl("\n", text, fixed = TRUE)) {
    text <- paste(strwrap(text, width = 76, exdent = 2), collapse = "\n")
  }
  stop(text, call. = FALSE)
}
