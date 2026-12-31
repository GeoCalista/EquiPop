#' What R found: Python, the EquiPop engine, and whether a run can start
#'
#' `equipop_doctor()` reports which Python R is using and who chose it,
#' the EquiPop engine in that Python and the libraries it needs, and
#' whether the R door can run. When it cannot, the report ends with the
#' line to type. Nothing is installed or changed by the report itself,
#' with one exception: when no Python has been chosen, 'reticulate'
#' fetches one, with the engine, exactly as the first run would.
#'
#' Send this report when you ask for help: it answers most questions
#' before they are asked.
#'
#' @return Invisibly, a list: `ok` (can a run start), `python`,
#'   `engine` (its version) and `contract`.
#' @examples
#' \dontrun{
#' equipop_doctor()
#' }
#' @export
equipop_doctor <- function() {
  line <- function(...) cat(..., "\n", sep = "")
  floor <- engine_floor()

  line("EquiPop for R - a report, nothing is changed")
  line("")
  line("R")
  line("  R            : ", R.version.string)
  line("  system       : ", R.version$platform)
  # the build in full: a try build's R package is 1.71.0.9008, and
  # "1.71.0" alone would pass for the release
  line("  this package : ", as.character(utils::packageVersion("equipop")))
  line("  reticulate   : ", as.character(utils::packageVersion("reticulate")))

  chosen <- Sys.getenv("RETICULATE_PYTHON", unset = "")
  if (!reticulate::py_available(initialize = FALSE)) {
    line("")
    line("Starting Python. When none has been chosen, reticulate fetches one")
    line("with the EquiPop engine; the first time that takes a minute or two.")
  }
  python <- python_in_use()

  if (is.null(python)) {
    line("")
    line("PYTHON")
    line("  none could be started.")
    line("")
    line("VERDICT")
    line("  The R door cannot run: R has no Python to start.")
    line("  With an internet connection, start R again and type:")
    line('     Sys.setenv(RETICULATE_PYTHON = "managed")')
    line("     library(equipop)")
    line("     equipop_doctor()")
    line("  reticulate then fetches Python and the engine by itself.")
    return(invisible(list(ok = FALSE, python = NULL, engine = NULL,
                          contract = NA_integer_)))
  }
  # reticulate's own mark for a Python it fetched itself
  managed <- isTRUE(tryCatch(reticulate::py_config()$ephemeral,
                             error = function(e) FALSE))
  chosen_by <- paste0(
    "  chosen by    : ",
    if (managed) {
      "reticulate, which fetched it for this package"
    } else if (nzchar(chosen) && chosen != "managed") {
      "you, in RETICULATE_PYTHON"
    } else {
      "reticulate, from what it found on this computer"
    })

  # The engine's own report - its Python and its libraries, present or
  # absent - with who chose that Python added to its first block. Its
  # verdict is Stata's, so the R door writes its own below.
  version <- engine_version()
  report <- character()
  if (!is.null(version)) {
    report <- tryCatch(
      as.character(unlist(reticulate::import("equipop.doctor")$report())),
      error = function(e) character())
    start_at <- match("PYTHON", report, nomatch = 0L)
    stop_at <- match("VERDICT", report, nomatch = length(report) + 1L)
    report <- if (start_at > 0L && stop_at > start_at) {
      report[seq(start_at, stop_at - 1L)]
    } else {
      character()
    }
  }
  line("")
  if (length(report)) {
    block_end <- match(TRUE, !nzchar(trimws(report)), nomatch = length(report) + 1L)
    report <- append(report, chosen_by, after = block_end - 1L)
    for (text in report) line(text)
  } else {
    line("PYTHON")
    line("  executable   : ", python)
    line(chosen_by)
  }

  contract <- NA_integer_
  if (!is.null(version)) {
    contract <- tryCatch(
      as.integer(reticulate::import("equipop.r_bridge")$CONTRACT),
      error = function(e) NA_integer_)
  }
  fits <- !is.na(contract) && contract == .eqp_contract

  # CAN MACHINE 1 RUN? The engine answers, as data (BACKLOG 564). The
  # verdict below is the R door's own, and it used to be drawn from the
  # contract alone: with SciPy unable to load, the report above listed
  # scipy as BROKEN and the last line said the door could run.
  unloadable <- character()
  if (fits) {
    libraries <- tryCatch(
      reticulate::import("equipop.doctor")$required_libraries(),
      error = function(e) NULL)
    if (is.null(libraries)) {
      # an engine from before the question could be asked: its report,
      # which is printed above, still says ok or not for each library
      wanted <- grep("^  (numpy|pandas|scipy) +: ", report, value = TRUE)
      unloadable <- sub("^  (\\w+) .*$", "\\1",
                        wanted[!grepl("^  \\w+ +: ok ", wanted)])
    } else {
      for (entry in libraries) {
        if (!identical(as.character(entry[[2]]), "ok")) {
          unloadable <- c(unloadable, as.character(entry[[1]]))
        }
      }
    }
  }
  ok <- fits && length(unloadable) == 0L

  # The line that puts an engine into THIS Python, with its path filled
  # in: pip run by that very Python cannot land anywhere else.
  install <- if (managed) {
    NULL
  } else {
    paste0("     system2(", encodeString(python, quote = '"'),
           ', c("-m", "pip", "install", "--upgrade", "equipop>=', floor,
           '"))')
  }
  fetch <- c('     Sys.setenv(RETICULATE_PYTHON = "managed")',
             "     library(equipop)")

  line("")
  line("VERDICT")
  if (ok) {
    line("  The R door can run: engine ", version, ", door contract ",
         contract, ".")
    line('  Next: ?equipop, or equipop(data, x = "X", y = "Y", k = 25).')
  } else if (fits) {
    line("  The R door cannot run: this Python cannot load ",
         paste(unloadable, collapse = " and "),
         ", and the engine needs ",
         if (length(unloadable) == 1L) "it" else "them", ".")
    line("  The lines under REQUIRED, above, say what is wrong and what to do.")
  } else if (is.null(version)) {
    line("  The R door cannot run: this Python has no EquiPop engine.")
    if (!is.null(install)) {
      line("  Put it there, then start R again:")
      line(install)
      line("  Or let reticulate fetch its own Python with the engine. Start R")
      line("  again and type, before anything else:")
      for (text in fetch) line(text)
    }
  } else if (is.na(contract)) {
    line("  The R door cannot run: the engine in this Python is ", version,
         ", which has no R door.")
    line("  The R door came after that release.")
    if (!is.null(install)) {
      line("  Update the engine, then start R again:")
      line(install)
      line("  If the update changes nothing, this R package is newer than the")
      line("  latest release of the engine. Install the engine from the same copy")
      line("  as this R package: the README in the r folder says how.")
    } else {
      line("  reticulate fetched this engine itself, so this R package is newer")
      line("  than the latest release of the engine. Install the engine from the")
      line("  same copy as this R package: the README in the r folder says how.")
    }
  } else {
    line("  The R door cannot run: this R package speaks door contract ",
         .eqp_contract, " and the engine ", version, " speaks ", contract, ".")
    if (contract > .eqp_contract) {
      line("  The R package is the older one: install it again from the same")
      line("  release as the engine.")
    } else if (!is.null(install)) {
      line("  The engine is the older one. Update it, then start R again:")
      line(install)
    }
  }
  invisible(list(ok = ok, python = python, engine = version,
                 contract = contract))
}
