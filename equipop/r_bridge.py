# -*- coding: utf-8 -*-
"""
r_bridge.py - the Python half of the R door (BACKLOG 563).

The R package in r/ is EquiPop's fifth door. Like every door it
computes nothing: it hands a table over and gets new columns and the
engine's sentences back. John, 31 December 2026: "one code 5 doors is
the right way". The native R port of machine 1 (BACKLOG 200) stays
open beside it; this is not that.

EVERYTHING THE R DOOR DECIDES IS IN THIS FILE - which arguments exist,
what is refused and in which words, the order of the steps - so that
pytest guards it on every machine, R installed or not. The R code only
moves a data frame in and the answer out (CONTRIBUTING, house rule 6:
one rule, one place). The Stata command keeps the same decisions in
its `python:` blocks, where no other program can import them; here
they can be imported, so they are.

WHAT R SENDS. A pandas DataFrame holding only the columns the run
names, every one already a double. R makes them doubles BEFORE they
cross, because reticulate hands an integer column's NA over as
-2147483648, which is a number, and a number is counted.

WHAT GOES BACK. A dict, and never an exception for something the user
can put right: {"ok": False, "refusal": sentence} is a refusal, and R
stops with that sentence alone. A Python traceback in an R console
names arguments nobody typed (the same reasoning as the Stata block's
"a refusal is a MESSAGE, not a traceback"). Anything that is NOT a
refusal is a fault in EquiPop, and is allowed to raise.

THE SAME RUN AS STATA'S. The arguments, their names, their defaults
and the result columns are those of the Stata command `equipop`:
x, y, treat, k, r, pop, unit, project, epsg, treatmode, missing,
replace. tests/test_r_bridge.py runs the Stata command (through its
stand-in) and counts() on the same data and compares every column.
What Stata has and R has not yet is named in NOT_YET, so that R
refuses each BY NAME (house rule 4) and a new Stata option cannot
arrive without somebody deciding what R does with it.

Nothing heavy is imported at the top: `import equipop.r_bridge` must
succeed on the machine where numpy is what is broken, so that the
door can say so in words.
"""
from __future__ import annotations

import contextlib
import io
import math

#: The shape of what crosses between R and Python. The R package
#: states the contract it was written for and refuses when the two
#: halves no longer fit (the rule of equipop.doors.require). Raise it
#: only when an R file must be replaced together with the package.
CONTRACT = 1

#: What the Stata command has and this door does not have yet.
NOT_YET = ("decay", "halflife", "halflifevar", "bins", "calibration",
           "selfpot", "selfpotname", "overshoot", "originrule", "prefix")

TREATMODES = ("counts", "flags")


class Refusal(ValueError):
    """Something the user can put right, said in the R door's words."""


def not_yet(name: str) -> str:
    """The sentence for an argument this door does not have yet."""
    return (f"{name} is not in the R door yet. It is in Stata, QGIS and "
            "ArcGIS Pro. The R door has: x, y, treat, k, r, pop, unit, "
            "project, epsg, treatmode, missing and replace.")


# ------------------------------------------------------------ readers
def _one_name(value, what: str) -> str:
    if isinstance(value, (list, tuple)) and len(value) == 1:
        value = value[0]
    if not isinstance(value, str) or not value.strip():
        raise Refusal(f"{what} is the name of one column, in quotes, "
                      f'such as {what} = "{what.upper()}".')
    return value


def _names(value) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    out = []
    for v in value:
        if not isinstance(v, str) or not v.strip():
            raise Refusal('treat is one or more column names, in quotes, '
                          'such as treat = c("minority", "old").')
        if v not in out:
            out.append(v)
    return out


def _numbers(value) -> list:
    if value is None:
        return []
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = [value]
    return list(value)


def _people(k) -> list:
    """k: numbers of PEOPLE, so whole and above zero. A fractional k
    is refused rather than rounded - the rule of doors.numbers.to_int."""
    out = []
    for v in _numbers(k):
        try:
            f = float(v)
        except (TypeError, ValueError):
            f = float("nan")
        if isinstance(v, bool) or not math.isfinite(f) or f <= 0 \
                or f != int(f):
            raise Refusal(
                "k is a number of people, so whole numbers above 0, "
                f"such as k = c(25, 100). This is not one: {v}.")
        out.append(int(f))
    return out


def _metres(r) -> list:
    out = []
    for v in _numbers(r):
        try:
            f = float(v)
        except (TypeError, ValueError):
            f = float("nan")
        if isinstance(v, bool) or not math.isfinite(f) or f <= 0:
            raise Refusal("r is a radius in metres, so numbers above 0, "
                          f"such as r = c(500, 1000). This is not one: "
                          f"{v}.")
        out.append(f)
    return out


def _cell(unit):
    """(size in metres, whether the user gave it). The cell-size
    advice speaks differently about a size somebody chose (BACKLOG
    385), so the fact is kept."""
    if unit is None:
        return 100.0, False
    if isinstance(unit, (list, tuple)) and len(unit) == 1:
        unit = unit[0]
    try:
        f = float(unit)
    except (TypeError, ValueError):
        f = float("nan")
    if isinstance(unit, bool) or not math.isfinite(f) or f <= 0:
        raise Refusal("unit is the cell size in metres and must be one "
                      "number above 0, such as unit = 250.")
    return f, True


def _fmt(v) -> str:
    return f"{v:g}"


# ---------------------------------------------------- counts and shares
def counts(frame, *, x, y, treat=None, k=None, r=None, pop=None,
           unit=None, project=False, epsg=None, treatmode="counts",
           missing=None, replace=False, existing=None) -> dict:
    """Machine 1, counts and shares, for the R function equipop().

    `frame`: the columns the run names, as doubles. `existing`: every
    column name of the R data frame, so that a result which would
    overwrite one is refused BEFORE anything is computed.

    Returns {"ok": True, "columns": DataFrame of the new columns in
    order, "overwritten": names, "messages", "record", "advice": lists
    of lines, "epsg", "crs", "engine"} - or {"ok": False, "refusal":
    sentence, "messages": lines said before it}.
    """
    said: list = []
    try:
        return _counts(frame, said, x=x, y=y, treat=treat, k=k, r=r,
                       pop=pop, unit=unit, project=project, epsg=epsg,
                       treatmode=treatmode, missing=missing,
                       replace=replace, existing=existing)
    except Refusal as no:
        return {"ok": False, "refusal": str(no), "messages": said}


def _counts(frame, said, *, x, y, treat, k, r, pop, unit, project,
            epsg, treatmode, missing, replace, existing) -> dict:
    # ---- the arguments, before any library is touched ------------
    x = _one_name(x, "x")
    y = _one_name(y, "y")
    treats = _names(treat)
    pop = _one_name(pop, "pop") if pop not in (None, "", []) else None
    ks, rs = _people(k), _metres(r)
    if not ks and not rs:
        raise Refusal("Give k, r or both: k is a number of people, such "
                      "as k = c(25, 100), and r a radius in metres, "
                      "such as r = 500.")
    size, size_given = _cell(unit)
    project = bool(project)
    if isinstance(epsg, (list, tuple)) and len(epsg) == 1:
        epsg = epsg[0]
    if epsg in ("", 0, 0.0):
        epsg = None
    if epsg is not None:
        if not project:
            raise Refusal("epsg says which projection to use, so it "
                          "needs project = TRUE as well.")
        try:
            code = float(epsg)
            if isinstance(epsg, bool) or code != int(code) or code <= 0:
                raise ValueError
        except (TypeError, ValueError):
            raise Refusal("epsg is the number of a projected coordinate "
                          "system, such as epsg = 32633.")
        epsg = int(code)
    if isinstance(treatmode, (list, tuple)) and len(treatmode) == 1:
        treatmode = treatmode[0]
    if treatmode not in TREATMODES:
        raise Refusal(
            'treatmode must be "counts" or "flags". "counts": a treat '
            "column holds the NUMBER OF PEOPLE of the group at the "
            'point (the default). "flags": it holds 0 or 1, a share of '
            "the row's population.")
    codes = []
    for v in _numbers(missing):
        try:
            codes.append(float(v))
        except (TypeError, ValueError):
            raise Refusal("missing is one or more numbers that stand "
                          "for 'not known' in your data, such as "
                          "missing = c(-99, -666666666).")

    have = [str(c) for c in frame.columns]
    absent = [n for n in [x, y] + ([pop] if pop else []) + treats
              if n not in have]
    if absent:
        raise Refusal("Not in the data: " + ", ".join(absent) + ".")

    # ---- PREFLIGHT: what the run will write, before it runs -------
    # The Stata command's rule since 1.38: every intended name is
    # checked before anything is created, so a run that stops has
    # changed nothing.
    from .doors.fields import predict_result_fields
    promised = predict_result_fields(
        "counts", " ".join(str(v) for v in ks),
        " ".join(_fmt(v) for v in rs), "", treats, [], [],
        decaying=False, efforting=False)
    there = set(str(c) for c in (existing or []))
    clash = [n for n in promised if n in there]
    if clash and not replace:
        shown = ", ".join(clash[:6]) + (" ..." if len(clash) > 6 else "")
        raise Refusal(
            f"The data already has {shown}: the columns of an earlier "
            "run with the same k or r. Add replace = TRUE to overwrite "
            "them, or run on the data without them.")

    # ---- the numbers ---------------------------------------------
    import numpy as np
    import pandas as pd

    from . import __version__
    from .meta import record, render_settings
    from .stata_bridge import (degrees_warning, dispatch,
                               project_for_stata, zone_span_warning)

    xs = frame[x].to_numpy(float)
    ys = frame[y].to_numpy(float)

    # Projection happens HERE, on the way in, exactly as in the Stata
    # command: the engine receives metres and knows nothing of degrees.
    code, crs = None, None
    if project:
        try:
            east, north, code, crs = project_for_stata(xs, ys, epsg=epsg)
        except Exception as exc:                      # noqa: BLE001
            raise Refusal(str(exc).splitlines()[0])
        # on the DEGREES, so before xs and ys are replaced
        span = zone_span_warning(xs, ys, epsg=code)
        xs, ys = east, north
        said.append(f"equipop: projected to {crs}")
        if span:
            said.append(span)
    else:
        warning = degrees_warning(xs, ys, names="x and y",
                                  option="project = TRUE")
        if warning:
            said.append(warning)

    weight = frame[pop].to_numpy(float) if pop else None
    bag = {t: frame[t].to_numpy(float) for t in treats} or None

    # The arguments as ONE dict, so that the run note is built from
    # the object the engine was called with (BACKLOG 293).
    #
    # THE THREE SETTINGS THIS DOOR HAS NO ARGUMENT FOR YET ARE PASSED
    # BY VALUE, from the engine's own defaults, never left to "whatever
    # the default is" (BACKLOG 99): the overshoot rule and the origin
    # rule moved every k-based number once, and a record that shows
    # them blank is how they came to be recorded nowhere.
    from .overshoot import DEFAULT as overshoot_default
    from .selfpot import DEFAULT_SELF_POTENTIAL
    from .selfrule import DEFAULT as origin_default
    call = dict(unit_size=size, treat=bag, weight=weight,
                k_values=ks or None, r_values=rs or None,
                missing_codes=codes or None,
                treat_are_counts=(treatmode != "flags"),
                self_potential=float(DEFAULT_SELF_POTENTIAL),
                overshoot_mode=overshoot_default,
                self_rule=origin_default)
    heard = io.StringIO()
    try:
        with contextlib.redirect_stdout(heard):
            res = dispatch("counts", xs, ys, **call)
    except ValueError as no:
        # the engine's own refusals: a group larger than its
        # population, a negative count, a size it cannot use
        said.extend(_lines(heard))
        raise Refusal(str(no))
    said.extend(_lines(heard))

    # THE ENGINE'S OWN ORDER, which is the order Stata's variables
    # arrive in - by kind: N_, Dist_, T_, R_ - so that the two
    # stats-package doors hand back the same table. (The GIS doors
    # order by neighbourhood; that is theirs.)
    order = [n for n in res if n not in ("x", "y")]
    late = [n for n in order if n in there and n not in clash]
    if late and not replace:
        # a name the prediction did not foresee; nothing is written
        raise Refusal("The data already has " + ", ".join(late[:6])
                      + ". Add replace = TRUE to overwrite, or run on "
                      "the data without them.")
    out = pd.DataFrame({n: np.asarray(res[n], dtype=float)
                        for n in order})

    note = []
    try:
        log = record("counts", int(len(xs)), call)
        log.set_data(output_columns=len(order))
        note = list(render_settings(log.doc))
    except Exception as exc:                          # noqa: BLE001
        # a note must never lose a finished analysis - but it says so
        note = ["(the run note could not be written: "
                + str(exc).splitlines()[0] + "; the results are "
                "complete.)"]

    # LAST, as in Stata: a word about the grid is worth nothing if it
    # scrolls away above the results. The full population, the same
    # people the engine used.
    advice = []
    try:
        from . import unitsize
        adv = unitsize.advise_unit(xs, ys, weight,
                                   k_values=(ks or [100]),
                                   current=float(size),
                                   self_rule=origin_default)
        advice = list(unitsize.advise_on_run(
            adv, unit=float(size), unit_was_set=size_given, door="r"))
    except Exception as exc:                          # noqa: BLE001
        advice = ["(the cell-size advice could not be worked out: "
                  + str(exc).splitlines()[0] + "; the results are "
                  "complete.)"]

    return {"ok": True, "columns": out,
            "overwritten": [n for n in order if n in there],
            "messages": said, "record": note, "advice": advice,
            "epsg": code, "crs": crs, "engine": __version__}


def _lines(buffer) -> list:
    return [ln for ln in buffer.getvalue().splitlines() if ln.strip()]
