# EquiPop for R

`equipop()` builds a bespoke neighbourhood around every row of a data
frame: the nearest *k* people, or the people within a radius, rather
than the administrative area the row happens to fall in. It writes
what that neighbourhood holds back as new columns.

It is the same run as the Stata command `equipop`: the same names, the
same defaults, the same numbers. R computes nothing itself. The
numbers come from the EquiPop engine, a Python package, which R reaches
through the [reticulate](https://rstudio.github.io/reticulate/)
package. You do not need to know Python to use it.

**This first version does counts and shares** (tool 1 in QGIS and
ArcGIS Pro). Section 5 lists what is still to come.

---

## 1. Install

**[R]**
```r
install.packages("remotes")
remotes::install_github("GeoCalista/EquiPop", subdir = "r")
```

That installs the R package and, with it, reticulate. Python and the
engine come by themselves at the first run: reticulate fetches them
once (about a minute or two, with an internet connection) and keeps
them for later sessions.

The line above takes the newest state of the repository. For work that
must be repeatable, name the release instead, from the first release
that has the R door:

**[R]**
```r
remotes::install_github("GeoCalista/EquiPop", subdir = "r", ref = "v1.71.0")
```

## 2. If anything goes wrong, ask the doctor

**[R]**
```r
library(equipop)
equipop_doctor()
```

It reports which Python R is using and who chose it, the engine in
that Python and its libraries, and whether a run can start. When it
cannot, the report ends with the line to type. Send that report when
you ask for help.

## 3. A first run

Your data needs one row per place, with coordinates in metres and a
population count.

**[R]**
```r
library(equipop)

places <- data.frame(
  X = c(0, 100, 200, 300), Y = c(0, 0, 100, 100),
  pop = c(10, 20, 30, 40), minority = c(1, 5, 0, 8))

out <- equipop(places, x = "X", y = "Y", pop = "pop",
               treat = "minority", k = c(25, 50))
```

`out` is `places` with new columns. For each *k*:

| column | meaning |
|---|---|
| `N_25` | people in the neighbourhood |
| `Dist_25` | radius needed to reach them, in metres |
| `T_minority_25` | people of that group inside it |
| `R_minority_25` | their share of it |

A radius works the same way: `r = 500` gives `N_r500`,
`T_minority_r500` and `R_minority_r500`.

The engine's sentences about the run arrive as messages, and the last
of them is the run note: every setting that was in force. The note is
also kept in `attr(out, "equipop")`. To silence the messages, wrap the
call in `suppressMessages()`.

### If your coordinates are longitude and latitude

Add `project = TRUE`. Distances measured on degrees are not distances,
so the *k* nearest neighbours come out wrong.

**[R]**
```r
out <- equipop(towns, x = "lon", y = "lat", pop = "pop", k = 1000,
               project = TRUE)
```

The run says which projection it used, and
`attr(out, "equipop")$epsg` holds its number.

With `project = TRUE`, `epsg` may name the UTM zone yourself. It must
be a zone on WGS 84 (32601 to 32660 north of the equator, 32701 to
32760 south). For another projected system, such as a national grid,
project the data yourself and give `x` and `y` in metres.

### Names on your vectors change nothing

`k = c(small = 25, large = 400)` asks for 25 and 400. A name is a label
in R, and the R door sends the values. `k`, `r` and `missing` must be
numbers: the text `"25"` is refused, not read as 25.

### Six column names EquiPop keeps

A `treat` column cannot be called `_x`, `_y`, `_w`, `_E` or `_N`, or
begin with `__ok__`. EquiPop uses those names for its own working
columns. The run stops and says which column to rename. Your
coordinates and your population may be called anything.

### What `treat` contains

By default a `treat` column holds the **number of people** of the group
at each row, which is how census and register data normally arrive. If
it is a 0/1 marker on a weighted row instead, say so:

**[R]**
```r
out <- equipop(people, x = "X", y = "Y", pop = "weight",
               treat = "is_minority", k = 25, treatmode = "flags")
```

### Missing values

A row with a missing coordinate gets `NA` in every new column. Numbers
that stand for "not known" in your data are declared with `missing`,
for example `missing = c(-99, -666666666)`.

`missing` is for the `treat` columns only. It is never applied to
`pop`: a group may use 1 for "not known" where a household of one
person is real. If `pop` holds a declared number, those rows still
count as that many people, and the run says so. If the number means
"not known" in `pop` too, blank it first:

```r
people$pop[people$pop == 999] <- NA
```

A row with no population holds nobody and still gets its own results.

## 4. A Python of your own choice

Left alone, reticulate fetches its own Python with the engine. To use a
Python that is already on the computer, name it **before**
`library(equipop)`:

**[R]**
```r
Sys.setenv(RETICULATE_PYTHON = "C:/path/to/python.exe")
library(equipop)
equipop_doctor()
```

This is the way on **a server without internet**, such as a secure
environment for register data, where Python and the engine were
installed for you: point R at that Python. The engine there must be a
release that has the R door; `equipop_doctor()` says whether it is.

It is also the way to try **a development copy** before its release.
Install the engine from the same copy as this R package, then point R
at that Python:

**[a terminal, in the copy's folder]**
```
python -m pip install -e .
python -c "import sys; print(sys.executable)"
```

**[R]**
```r
remotes::install_local("r")
Sys.setenv(RETICULATE_PYTHON = "the path the last line printed")
library(equipop)
equipop_doctor()
```

The doctor prints the build of the R package in full. A try build is
numbered like `1.71.0.9008`, which R sorts **above** the release
`1.71.0`. So after trying one, install the released R package again
yourself, with the line of section 1: R will not replace a try build
with a release on its own.

## 5. Not in the R door yet

| In Stata | In R |
|---|---|
| `decay()`, `halflife()`, `halflifevar()`, `bins()`, `calibration()` | not yet |
| `selfpot()`, `selfpotname()`, `overshoot()`, `originrule()` | not yet: the run uses the engine's defaults, the same as Stata's, and the run note states them |
| `prefix()` | not yet |
| `[if]` and `[in]` | not yet: every row gets results |
| `equipop_run` (value statistics, friction, slope, access) | not yet |
| `equipop unit` | not yet: the run still says when another cell size would suit the data |

Asking for one of these stops the run with a sentence that says so.
Nothing is ignored.

## 6. Reporting a problem

Send three things: the output of `equipop_doctor()`, the exact call you
ran, and the full text R printed. Then say what changed between a run
that worked and one that did not.

Problems and wishes go to the [issues page](https://github.com/GeoCalista/EquiPop/issues).
