#' The neighbourhood of every row: the k nearest people, or a radius
#'
#' For every row of `data`, `equipop()` measures the neighbourhood of
#' the `k` nearest people, or of the people within `r` metres, and adds
#' what that neighbourhood holds as new columns. It is the same run as
#' the Stata command `equipop`, with the same names and the same
#' numbers.
#'
#' The numbers are computed by the EquiPop engine, a Python package.
#' The first run in a session starts Python; when no Python has been
#' chosen, the 'reticulate' package fetches one, with the engine, and
#' that first time takes a minute or two. [equipop_doctor()] reports
#' what R found.
#'
#' @section What is added:
#' For each `k`, with `25` as the example:
#' \describe{
#'   \item{`N_25`}{people in the neighbourhood}
#'   \item{`Dist_25`}{the radius needed to reach them, in metres}
#'   \item{`T_minority_25`}{people of the group `minority` inside it}
#'   \item{`R_minority_25`}{their share of it}
#' }
#' For each radius, with `500` as the example: `N_r500`,
#' `T_minority_r500` and `R_minority_r500`.
#'
#' A row with a missing coordinate gets `NA` in every new column. The
#' engine's sentences about the run arrive as messages; wrap the call in
#' [suppressMessages()] to silence them. The settings of the run are
#' kept in `attr(result, "equipop")`.
#'
#' @section Not in the R door yet:
#' Distance decay (`decay`, `halflife`, `halflifevar`, `bins`,
#' `calibration`), the choices `selfpot`, `selfpotname`, `overshoot`
#' and `originrule`, and `prefix`. The run uses the engine's defaults
#' for these, the same as Stata's, and the run note states them. Asking
#' for one of them stops the run with a sentence that says so.
#'
#' @param data A data frame with one row per place or person. A tibble
#'   or an sf object is one too.
#' @param x,y The names of the coordinate columns, in quotes. Metres,
#'   unless `project = TRUE`.
#' @param treat The names of the group columns, in quotes, such as
#'   `c("minority", "old")`. Left out, only `N_` and `Dist_` are made.
#' @param k Numbers of people, such as `c(25, 100)`. Names on the
#'   vector are ignored, here and in every other argument: `c(small =
#'   25)` asks for 25.
#' @param r Radii in metres, such as `c(500, 1000)`. Give `k`, `r` or
#'   both.
#' @param pop The name of the column with the number of people each row
#'   stands for. Left out, every row is one person.
#' @param unit The cell size in metres. Left out, it is 100.
#' @param project `TRUE` when `x` and `y` are longitude and latitude in
#'   degrees: they are projected to UTM metres for the run, and the run
#'   says which projection it used.
#' @param epsg With `project = TRUE`, the number of the UTM zone to use
#'   in place of the one EquiPop picks. It must be a zone on WGS 84:
#'   32601 to 32660 north of the equator, 32701 to 32760 south. Another
#'   projected system, such as a national grid, is refused: project the
#'   data yourself and give `x` and `y` in metres.
#' @param treatmode `"counts"`: a `treat` column holds the number of
#'   people of the group at the row (the default). `"flags"`: it holds 0
#'   or 1, a share of the row's population.
#' @param missing Numbers that stand for "not known" in your data, such
#'   as `c(-99, -666666666)`. They are taken out of the `treat` columns
#'   only, never out of `pop`: a group may use 1 for "not known" where a
#'   household of one person is real. A population that holds one of
#'   these numbers still counts as that many people, and the run says
#'   so. If the number means "not known" in `pop` too, set those rows
#'   to `NA` before the run; they then hold nobody and still get their
#'   own results.
#' @param replace `TRUE` to overwrite the columns of an earlier run with
#'   the same `k` or `r`. Left out, such a run is refused before
#'   anything is computed.
#' @param ... Not used. An argument of the Stata command that the R door
#'   does not have yet is refused here by name.
#'
#' @return `data` with the new columns added, and the attribute
#'   `"equipop"`: a list with the engine's version, the names of the new
#'   columns, the projection used (`epsg`, `crs`) and the run note.
#'
#' @examples
#' \dontrun{
#' places <- data.frame(X = c(0, 100, 200, 300), Y = c(0, 0, 100, 100),
#'                      pop = c(10, 20, 30, 40), minority = c(1, 5, 0, 8))
#' out <- equipop(places, x = "X", y = "Y", pop = "pop",
#'                treat = "minority", k = c(25, 50))
#' out$R_minority_25
#'
#' # longitude and latitude
#' out <- equipop(towns, x = "lon", y = "lat", pop = "pop", k = 1000,
#'                project = TRUE)
#' }
#' @export
equipop <- function(data, x, y, treat = NULL, k = NULL, r = NULL,
                    pop = NULL, unit = NULL, project = FALSE, epsg = NULL,
                    treatmode = "counts", missing = NULL, replace = FALSE,
                    ...) {
  if (!is.data.frame(data)) {
    refuse("data must be a data frame, one row per place or person. A tibble or an sf object is one too.")
  }
  if (missing(x) || missing(y)) {
    refuse('give the coordinate columns by name, such as x = "X", y = "Y".')
  }
  # x = X without quotes would stop with "object 'X' not found", which
  # does not say what to do; the same sentence as for any other value
  # that is not a name in quotes
  in_quotes <- function(value, what) {
    tryCatch(value, error = function(e) {
      refuse(paste0(what, " is given as a column name in quotes, such as ",
                    what, ' = "', toupper(what), '".'))
    })
  }
  x <- in_quotes(x, "x")
  y <- in_quotes(y, "y")
  pop <- in_quotes(pop, "pop")
  treat <- in_quotes(treat, "treat")

  # arguments this door does not know: refused by name, never dropped
  extra <- list(...)
  if (length(extra)) {
    asked <- names(extra)
    if (is.null(asked) || any(asked == "")) {
      refuse('after data, every argument is given by name, such as x = "X", k = 25.')
    }
    waiting <- intersect(asked, unlist(bridge()$NOT_YET))
    if (length(waiting)) {
      refuse(bridge()$not_yet(waiting[1]))
    }
    known <- setdiff(names(formals(equipop)), c("data", "..."))
    refuse(paste0("there is no argument called ", asked[1],
                  ". The arguments are: ", paste(known, collapse = ", "), "."))
  }

  for (flag in c("project", "replace")) {
    value <- get(flag)
    if (!is.logical(value) || length(value) != 1L || is.na(value)) {
      refuse(paste0(flag, " is TRUE or FALSE."))
    }
  }

  columns <- list(x = x, y = y, pop = pop, treat = treat)
  for (what in names(columns)) {
    value <- columns[[what]]
    if (!is.null(value) && (!is.character(value) || anyNA(value))) {
      refuse(paste0(what, " is given as a column name in quotes, such as ",
                    what, ' = "', toupper(what), '".'))
    }
  }
  wanted <- unique(unlist(columns, use.names = FALSE))
  absent <- setdiff(wanted, names(data))
  if (length(absent)) {
    refuse(paste0("not in the data: ", paste(absent, collapse = ", "), "."))
  }

  # Every column crosses as a double. An integer column's NA would
  # arrive in Python as -2147483648, which is a number and would be
  # counted; as a double it arrives as a missing value.
  send <- lapply(wanted, function(name) {
    column <- data[[name]]
    if (!is.numeric(column) && !is.logical(column)) {
      refuse(paste0(name, " is not a column of numbers: it is ",
                    class(column)[1], "."))
    }
    as.numeric(column)
  })
  names(send) <- wanted
  send <- structure(send, class = "data.frame",
                    row.names = .set_row_names(nrow(data)))

  # NAMES ARE STRIPPED BEFORE ANYTHING CROSSES (BACKLOG 564). reticulate
  # turns a named R vector or list into a Python dict, and a dict is
  # read by its keys: k = c("7" = 15) asked for the 7 nearest people.
  # In R a name is a label on a value, so the values are what is sent.
  # Every argument goes through plain(); tests/test_r_bridge.py reads
  # this call and fails when one does not.
  plain <- function(value) if (is.null(value)) NULL else unname(value)
  answer <- bridge()$counts(
    frame = send,
    x = plain(x),
    y = plain(y),
    treat = as.list(plain(treat)),
    k = as.list(plain(k)),
    r = as.list(plain(r)),
    pop = plain(pop),
    unit = plain(unit),
    project = plain(project),
    epsg = plain(epsg),
    treatmode = plain(treatmode),
    missing = as.list(plain(missing)),
    replace = plain(replace),
    existing = as.list(plain(names(data))))

  say(answer$messages)
  if (!isTRUE(answer$ok)) {
    refuse(answer$refusal)
  }

  new <- answer$columns
  for (name in names(new)) {
    column <- as.numeric(new[[name]])
    column[is.nan(column)] <- NA_real_
    data[[name]] <- column
  }
  say(answer$record)
  say(answer$advice)

  attr(data, "equipop") <- list(
    engine = answer$engine, columns = names(new),
    epsg = answer$epsg, crs = answer$crs,
    record = as.character(unlist(answer$record)))
  data
}
