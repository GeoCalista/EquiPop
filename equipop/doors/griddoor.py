# -*- coding: utf-8 -*-
"""
griddoor.py - tool 3c, LAYERS ONTO THE POPULATION GRID: the half both
GIS doors share (BACKLOG 548; rulings R-66 to R-69).

A grid table - tool 3's points, one per cell of the population rasters,
or a table this tool has already added to - gets columns from another
layer: OpenStreetMap's points of interest, roads, land use, in any
coordinate system. The arithmetic is equipop/gridmerge.py.

The boxes, as a person types them:
    Grid table     a point layer, one point per grid cell
    Layer to add   points, lines or areas
    Class field    fclass, highway, landuse (empty = the layer whole)
    Classes        pharmacy, school, food=cafe+restaurant
    Short name     starts each new column: pois gives pois_pharmacy
    What a cell gets   HOW_LABELS

John's rulings of 7 December 2026:
R-66  one row per grid cell. The layer's features are put on the
      table's own grid; their own positions and fields do not survive.
R-67  the table holds every cell with people OR with something of a
      listed class; whatever a cell lacks is a real 0.
R-68  a layer becomes one column per class the user lists - never a
      column per class the layer happens to hold.
R-69  another layer is added to the SAME table as new columns: the old
      columns stay as they were, and a cell that is new gets 0 in them.

What a door does itself: read the table's points and fields, read the
layer's shapes in the table's coordinate system, and write - the new
columns onto the rows the table has, then the rows that are new.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..gridmerge import (GridMergeError, Measure, charge, column_names,
                         continue_columns, grid_of, merge, read_classes)

__all__ = ["HOW_LABELS", "HOW_KEYS", "KIND_WORDS", "Plan", "Result",
           "how_of", "box_problem", "plan", "check_found", "run",
           "found_text", "class_text", "written", "as_whole",
           "GridMergeError"]

#: "What a cell gets", in the order both doors show it
HOW_LABELS = (
    "Points are counted, lines give metres, areas give the share of "
    "the cell (default)",
    "Count - the features whose midpoint lies in the cell",
    "Present - 1 where the class touches the cell, 0 elsewhere",
)
HOW_KEYS = ("auto", "count", "present")

KIND_WORDS = {"point": "points", "line": "lines", "polygon": "areas"}


def how_of(choice) -> str:
    """A door's choice - its position in the list, its words, or its
    key - as one of HOW_KEYS. Anything else is refused: a choice that
    is not read must not quietly become the default."""
    if isinstance(choice, (int, np.integer)) \
            and 0 <= int(choice) < len(HOW_KEYS):
        return HOW_KEYS[int(choice)]
    text = str(choice if choice is not None else "").strip()
    if text == "":
        return "auto"
    if text in HOW_KEYS:
        return text
    if text in HOW_LABELS:
        return HOW_KEYS[HOW_LABELS.index(text)]
    raise GridMergeError(
        f"'What a cell gets' holds '{text}', which is not one of its "
        "choices.")


def class_text(value) -> str:
    """A class as the text it is matched by, the same in both doors:
    nothing for a missing value, 7 for the number 7.0 (a whole number
    kept in a decimal field), otherwise the value as written."""
    if value is None:
        return ""
    if isinstance(value, (float, np.floating)):
        if value != value:
            return ""
        if float(value).is_integer():
            return str(int(value))
    return str(value).strip()


@dataclass
class Plan:
    """What the boxes ask for, before the layer is read."""
    single: bool                 # the layer whole: one column
    wanted: list                 # [(name, (class, ...)), ...]
    names: list                  # the new columns
    members: frozenset           # every class asked for

    def wants(self, value) -> bool:
        """Whether a feature of this class is used at all - so a door
        can drop the rest while it reads."""
        return self.single or str(value).strip() in self.members


def box_problem(class_field, classes_text, short):
    """A sentence when the boxes contradict each other or cannot be
    read - for the dialog, before anything is opened - else None."""
    try:
        wanted = read_classes(classes_text)
        if wanted and not str(class_field or "").strip():
            return ("The classes box lists classes, but no class field "
                    "is chosen to find them in. Choose the class field "
                    "(fclass, highway, landuse), or empty the classes "
                    "box to take the layer whole as one column.")
        column_names(short, wanted, (),
                     single=not str(class_field or "").strip())
    except GridMergeError as bad:
        return str(bad)
    return None


def plan(class_field, classes_text, short, taken, cap=None) -> Plan:
    """The boxes as a Plan; GridMergeError says what is wrong."""
    clash = box_problem(class_field, classes_text, short)
    if clash:
        raise GridMergeError(clash)
    single = not str(class_field or "").strip()
    wanted = read_classes(classes_text)
    names = column_names(short, wanted, taken, cap=cap, single=single) \
        if (single or wanted) else []
    return Plan(single, wanted, names,
                frozenset(m for _n, ms in wanted for m in ms))


def found_text(counts, limit=40) -> str:
    """The classes a layer holds, most features first."""
    items = sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))
    shown = ", ".join(f"{k if str(k) != '' else '[no class]'} ({n:,})"
                      for k, n in items[:limit])
    more = len(items) - limit
    return shown + (f", and {more:,} more" if more > 0 else "")


def check_found(pl: Plan, counts, class_field=""):
    """Hold the classes box against what the layer holds. `counts` is
    {class: features}, over the whole layer.

    An empty classes box is refused WITH the list, because the list is
    what the user needs to fill it (R-68); a listed class the layer
    does not have is refused too - an all-zero column from a typing
    slip would look like a finding.
    """
    if pl.single:
        return
    counts = {str(k).strip(): int(v) for k, v in counts.items()}
    if not pl.wanted:
        raise GridMergeError(
            "The classes box is empty. List the classes you want as "
            "columns, separated by commas - or empty the class field "
            "box to take the layer whole as one column. The field "
            f"'{class_field}' holds: {found_text(counts)}.")
    missing = [m for m in sorted(pl.members) if counts.get(m, 0) == 0]
    if missing:
        raise GridMergeError(
            "The classes box lists "
            + ", ".join(f"'{m}'" for m in missing)
            + f", which the field '{class_field}' does not hold in "
            "this layer. Nothing was changed. Check the spelling "
            "(capital letters count), or take it out of the box. The "
            f"field holds: {found_text(counts)}.")


@dataclass
class Result:
    """What a door writes. `old[name]` is a new column for the table's
    own rows, in their order; `rows` holds EVERY column - the table's
    and the new ones - for the cells that are new, at (new_x, new_y);
    `texts` describes each new column."""
    names: list
    old: dict
    new_x: np.ndarray
    new_y: np.ndarray
    rows: dict
    texts: dict


def _cell_words(grid, measure, y_mid):
    """The cell size as people know it."""
    if measure.geographic:
        w = abs(grid.dx) * 111_320.0 * float(np.cos(np.radians(y_mid)))
        h = abs(grid.dy) * 110_574.0
        return (f"{grid.dx:.6g} by {grid.dy:.6g} degrees, about "
                f"{w:,.0f} by {h:,.0f} m here")
    if measure.known:
        return (f"{grid.dx * measure.unit_m:,.6g} by "
                f"{grid.dy * measure.unit_m:,.6g} m")
    return f"{grid.dx:,.6g} by {grid.dy:,.6g} map units"


def _amount(total, unit):
    if unit == "metres":
        return (f"{total / 1000.0:,.1f} km in all" if total >= 10_000
                else f"{total:,.0f} m in all")
    if unit.startswith("share"):
        return f"{total:,.1f} cells' worth in all"
    if unit.startswith("1 ="):
        return ""
    return f"{total:,.0f} in all"


def run(pl: Plan, x, y, columns, kind, shapes, classes, *, how="auto",
        crs=None, counts=None, layer_name="the layer", say=print,
        warn=print) -> Result:
    """The layer onto the table.

    pl       : plan() of the boxes, already held against the layer by
               check_found().
    x, y     : the table's points; columns: its fields, {name: values}
               in the table's order (numbers as numbers, text as text).
    kind, shapes, classes : the layer, in the table's coordinate
               system, as gridmerge.charge() takes it. For a layer
               taken whole, classes is None.
    how      : one of HOW_KEYS.
    crs      : the table's coordinate system as pyproj reads it, for
               the metres of lines; None gives map units.
    counts   : {class: features} over the WHOLE layer, when the door
               dropped the classes nobody asked for while it read - so
               the messages can still say how many those were.
    """
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if x.size == 0:
        raise GridMergeError("The grid table has no rows.")
    measure = Measure.of(crs)
    grid, i, j = grid_of(x, y)
    ncol = int(i.max() - i.min() + 1)
    nrow = int(j.max() - j.min() + 1)
    say(f"The table's grid: {ncol:,} columns by {nrow:,} rows of "
        f"cells, each {_cell_words(grid, measure, float(np.median(y)))}"
        f"; {x.size:,} of them have a row.")
    how = how if how in HOW_KEYS else "auto"
    charged, facts = charge(
        grid, kind, shapes, None if pl.single else classes, pl.wanted,
        pl.names, how=how, measure=measure,
        inside=(int(i.min()), int(i.max()), int(j.min()), int(j.max())))
    merged = merge(grid, i, j, charged, pl.names)
    words = KIND_WORDS.get(kind, "features")

    texts = {}
    for k, name in enumerate(pl.names):
        unit = facts["unit"][name]
        of = ("all of it" if pl.single
              else " + ".join(pl.wanted[k][1]))
        cells = int((charged[name] > 0).sum()) if len(charged) else 0
        total = float(charged[name].sum()) if len(charged) else 0.0
        what = {"features": f"{words} counted in the cell",
                "metres": "metres of line in the cell",
                "map units": "length of line in the cell, in map units",
                "1 = present": "1 where it touches the cell, else 0",
                }.get(unit, "share of the cell covered, 0 to 1")
        texts[name] = f"{layer_name}: {of} - {what}"
        tail = _amount(total, unit)
        say(f"{name}: {facts['used'][name]:,} {words} ({of}) -> "
            f"{cells:,} cells; {what}" + (f"; {tail}." if tail else "."))
        if facts["used"][name] and not cells:
            warn(f"{name} is 0 in every cell: its {words} lie outside "
                 "the area the table covers. Is this the right layer, "
                 "and is its coordinate system set correctly?")
    other = facts["not_wanted"]
    if counts and not pl.single:
        other = sum(int(v) for k, v in counts.items()
                    if str(k).strip() not in pl.members)
    if other:
        say(f"{other:,} {words} of other classes were not asked for "
            "and are in no column.")
    if facts["no_shape"]:
        warn(f"{facts['no_shape']:,} {words} had no usable shape and "
             "were left out.")
    if facts.get("outside"):
        warn(f"{facts['outside']:,} {words} lie outside the rectangle "
             "the table's cells span and were left out: the table says "
             "nothing about who lives there.")
    if facts.get("outside_amount"):
        warn(f"Some of the {words} reach outside the rectangle the "
             "table's cells span. Only what lies inside it is in the "
             "columns.")

    m = int(merged.new_i.size)
    cont, said = continue_columns(columns, i, j, merged.new_i,
                                  merged.new_j)
    rows = dict(cont)
    rows.update(merged.new)
    if m:
        zero = [n for n, s in said.items() if s == "0"]
        step = [n for n, s in said.items() if s != "0" and s != "empty"]
        empty = [n for n, s in said.items() if s == "empty"]
        say(f"{m:,} cells got a NEW ROW: something of the layer is "
            "there and the table had no row for the cell. "
            + (f"In those rows the table's own numbers - "
               f"{_some(zero)} - are 0: it had counted nothing there. "
               if zero else "")
            + (f"{_some(step)} go on from the table's own numbering. "
               if step else "")
            + (f"{_some(empty)} {'is' if len(empty) == 1 else 'are'} "
               "left empty." if empty else ""))
    else:
        say("No new rows: every cell the layer touches already had a "
            "row.")
    say(f"In the table's other rows the new "
        f"{'column is' if len(pl.names) == 1 else 'columns are'} a "
        "real 0, not empty.")
    return Result(list(pl.names), merged.old, merged.new_x, merged.new_y,
                  rows, texts)


def as_whole(value) -> int:
    """A new row's number for a field of whole numbers (tool 3's
    CellId): the nearest whole number, the same in both doors."""
    return int(np.rint(float(value)))


def written(res: Result, n_old: int) -> list:
    """What was written, in both doors' words."""
    m = len(res.new_x)
    k = len(res.names)
    lines = [f"Written into the table itself: {k} new "
             f"column{'s' if k != 1 else ''} ({', '.join(res.names)}) "
             f"on {n_old:,} rows"
             + (f", and {m:,} new rows." if m else ".")]
    lines += [f"  {n} - {res.texts[n]}" for n in res.names]
    return lines


def _some(names, limit=6):
    names = list(names)
    if len(names) <= limit:
        return ", ".join(names)
    return ", ".join(names[:limit]) + f" and {len(names) - limit} more"
