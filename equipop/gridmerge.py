# -*- coding: utf-8 -*-
"""
gridmerge.py - LAYERS ONTO A GRID TABLE (tool 3c; BACKLOG 548; rulings
R-66 to R-69).

John, 7 December 2026: a population grid on one side - WorldPop as
points, one per cell - and OpenStreetMap's points of interest and roads
on the other, perhaps in another coordinate system. He wants ONE table:
a row per grid cell, a column per class he lists, a real 0 where a cell
has none of it, and more layers added to the same table as he goes.

This module is the arithmetic the doors share. A door reads the table's
points and the layer's shapes - already placed in the table's own
coordinate system, by the program's own transform - and hands them here
as plain numbers; it gets back the new columns for the rows it has and
the cells that are new.

    grid_of           the regular grid the table's points sit on
    read_classes      the classes box: pharmacy, school, food=cafe+bar
    column_names      the new columns' names, refused when one is taken
    charge            what each cell gets from the layer
    merge             those cells against the table's: old rows, new rows
    continue_columns  what the table's own columns hold in a new cell

THE GRID COMES FROM THE TABLE, not from the rasters it was made of: the
smallest step between columns and between rows, checked against every
point. So the tool works on tool 3's points and on any other regular
grid of points, and a table that is not a grid - reprojected points,
say - is refused with the reason.

WHAT A CELL GETS. A point is counted in its cell. A line gives
the METRES of it inside the cell, measured on the ellipsoid when the
table is in degrees, so a degree grid gets metres too. An area gives
the SHARE of the cell it covers, 0 to 1. Or, when asked: a count of the
features whose midpoint lies in the cell, or 1 where a class touches
the cell at all.

A line is cut exactly where it crosses a cell edge and each piece is
given to one cell, so the metres over all cells add up to the length of
the lines - tests/test_gridmerge.py holds that, and holds this cutting
to equipop.friction.feature_cells, which does the same for barriers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

__all__ = ["GridMergeError", "Grid", "grid_of", "read_classes",
           "column_names", "charge", "merge", "continue_columns",
           "Measure", "HOWS"]

#: what a cell gets: the default by kind of layer, a count of
#: midpoints, or 1 where the class is present
HOWS = ("auto", "count", "present")

#: a piece of line or area smaller than this, in cells, is nothing: a
#: line that only touches a corner charges no cell (as feature_cells)
_KISS = 1e-9


class GridMergeError(Exception):
    """Refused, with the reason in plain words."""


# ======================================================================
# the grid
# ======================================================================
@dataclass(frozen=True)
class Grid:
    """A regular grid: cell (0, 0) is centred on (cx, cy); columns
    count along x, rows along y; a cell is dx wide and dy high, in the
    table's own units."""
    cx: float
    cy: float
    dx: float
    dy: float

    def to_grid(self, x, y):
        """Coordinates in cells: cell (i, j) is the square i <= u <
        i + 1, j <= v < j + 1."""
        return ((np.asarray(x, float) - self.cx) / self.dx + 0.5,
                (np.asarray(y, float) - self.cy) / self.dy + 0.5)

    def to_map(self, u, v):
        return (self.cx + (np.asarray(u, float) - 0.5) * self.dx,
                self.cy + (np.asarray(v, float) - 0.5) * self.dy)

    def centre(self, i, j):
        return (self.cx + np.asarray(i, float) * self.dx,
                self.cy + np.asarray(j, float) * self.dy)


def _axis(values, what, tol):
    """One axis of the grid: the centre of index 0, the step, and each
    point's index."""
    v = np.asarray(values, float)
    if v.size == 0 or not np.isfinite(v).all():
        raise GridMergeError(
            "The grid table has a point without coordinates, so its "
            "grid cannot be read. Remove the empty rows first.")
    u = np.unique(v)
    scale = max(abs(float(u[0])), abs(float(u[-1])), 1.0)
    steps = np.diff(u)
    steps = steps[steps > 1e-9 * scale]
    if steps.size == 0:
        raise GridMergeError(
            f"The grid table's points all share one {what}, so the "
            "size of its cells cannot be read from it. The table has "
            "to span at least two columns and two rows of cells.")
    first = float(steps.min())
    n = float(np.rint((u[-1] - u[0]) / first))
    step = float((u[-1] - u[0]) / n)
    at = (v - u[0]) / step
    idx = np.rint(at)
    off = float(np.abs(at - idx).max())
    if off > tol:
        raise GridMergeError(
            "The grid table's points are not on a regular grid: with "
            f"cells {step:g} wide along {what}, a point sits "
            f"{off:.2f} of a cell away from its place. That happens "
            "when the points were reprojected after they were made. "
            "Use the points as tool 3 wrote them, in the rasters' own "
            "coordinate system.")
    return float(u[0]), step, idx.astype(np.int64)


def grid_of(x, y, tol=1e-3):
    """The regular grid a table's points sit on, from the points
    themselves. Returns (Grid, i, j): each point's column and row.

    The step is the smallest gap between two columns (two rows), then
    taken over the table's whole width so that it does not carry one
    gap's rounding. Every point must sit within `tol` of a cell of
    that grid, and no two points in one cell.
    """
    cx, dx, i = _axis(x, "x", tol)
    cy, dy, j = _axis(y, "y", tol)
    key = _key(i, j)
    if np.unique(key).size != key.size:
        twice = key.size - np.unique(key).size
        raise GridMergeError(
            f"The grid table has more than one row in {twice:,} of its "
            "cells. This tool needs one row per cell: use tool 3's "
            "points in the WIDE shape (one row per point), not the "
            "long one.")
    return Grid(cx, cy, dx, dy), i, j


def _key(i, j):
    """One number per cell. Indices are far below 2**31 in any grid a
    table can hold."""
    return (np.asarray(i, np.int64) << np.int64(32)) \
        + (np.asarray(j, np.int64) & np.int64(0xFFFFFFFF))


# ======================================================================
# the classes box and the names
# ======================================================================
def read_classes(text):
    """The classes box: `pharmacy, school`, and several classes under a
    name of the user's own: `food=cafe+restaurant`.

    Returns [(name, (class, ...)), ...] in the order typed. A class in
    two entries is refused: it would be counted twice.
    """
    out, seen, names = [], {}, set()
    for piece in str(text or "").split(","):
        piece = piece.strip()
        if not piece:
            continue
        if "=" in piece:
            name, _, rest = piece.partition("=")
            name = name.strip()
            members = tuple(m.strip() for m in rest.split("+")
                            if m.strip())
            if not name or not members:
                raise GridMergeError(
                    f"The classes box: '{piece}' is not read. A name "
                    "of your own is written name=class+class, as in "
                    "food=cafe+restaurant.")
        else:
            if "+" in piece:
                raise GridMergeError(
                    f"The classes box: '{piece}' adds classes together "
                    "without a name for the sum. Write it as "
                    f"name={piece}.")
            name, members = piece, (piece,)
        if name.lower() in names:
            raise GridMergeError(
                f"The classes box names '{name}' twice.")
        names.add(name.lower())
        for m in members:
            if m in seen:
                raise GridMergeError(
                    f"The classes box has '{m}' in two places "
                    f"('{seen[m]}' and '{name}'). A class goes into "
                    "one column, or it is counted twice.")
            seen[m] = name
        out.append((name, members))
    return out


def _safe(text):
    """A class as part of a field name: letters, digits, underscore."""
    s = re.sub(r"[^A-Za-z0-9]+", "_", str(text)).strip("_")
    return s


def column_names(short, wanted, taken, cap=None, single=False):
    """The new columns: `short_class` for each entry of `wanted`, or
    `short` alone for a layer taken whole (single=True).

    Refused, never changed: a short name that is not a plain word, two
    columns with one name, a name the table already has - compared
    without regard to case, because a shapefile and a geodatabase do
    not tell `Pois_School` from `pois_school` - and, with `cap`, a name
    the table's format cannot hold.
    """
    short = str(short or "").strip()
    if not short:
        raise GridMergeError(
            "The short name box is empty. Type a short name for this "
            "layer, such as pois or roads: it starts the name of each "
            "new column.")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", short):
        raise GridMergeError(
            f"The short name '{short}' cannot start a field name. Use "
            "letters, digits and underscores, beginning with a letter: "
            "pois, roads, water2.")
    names = []
    if single:
        names.append(short)
    else:
        for name, _members in wanted:
            part = _safe(name)
            if not part:
                raise GridMergeError(
                    f"The class '{name}' has no letter or digit a "
                    "field name could use. Give it a name of your own "
                    f"in the classes box: myname={name}.")
            names.append(f"{short}_{part}")
    low = [n.lower() for n in names]
    for n in names:
        if low.count(n.lower()) > 1:
            raise GridMergeError(
                f"Two of the classes would both become the column "
                f"'{n}'. Give one of them a name of your own in the "
                "classes box: myname=class.")
    have = {str(t).lower(): str(t) for t in taken}
    clash = [n for n in names if n.lower() in have]
    if clash:
        raise GridMergeError(
            "The table already has "
            + ("a column " if len(clash) == 1 else "columns ")
            + ", ".join(f"'{have[n.lower()]}'" for n in clash)
            + ". Nothing was changed. Type another short name, or "
            "delete the old column first if it is to be replaced.")
    if cap:
        long = [n for n in names if len(n) > cap]
        if long:
            raise GridMergeError(
                f"The table's format holds field names of at most "
                f"{cap} characters, and {', '.join(long)} "
                f"{'is' if len(long) == 1 else 'are'} longer. Type a "
                "shorter short name, give long classes a name of your "
                "own (myname=class), or save the table in a format "
                "with room for names.")
    return names


# ======================================================================
# lengths
# ======================================================================
@dataclass(frozen=True)
class Measure:
    """How a length in the table's coordinates becomes metres."""
    geographic: bool = False
    unit_m: float = 1.0
    known: bool = False          # False: no CRS given, map units
    geod: object = field(default=None, compare=False)

    @classmethod
    def of(cls, crs):
        """From the table's coordinate system: an EPSG code or WKT, as
        pyproj reads it. None gives lengths in the table's own units."""
        if crs in (None, ""):
            return cls()
        from pyproj import CRS
        c = CRS.from_user_input(crs)
        if c.is_geographic:
            return cls(True, 1.0, True, c.get_geod())
        unit = 1.0
        try:
            unit = float(c.axis_info[0].unit_conversion_factor)
        except (IndexError, AttributeError, TypeError, ValueError):
            pass
        return cls(False, unit, True, None)

    def unit(self):
        return "metres" if self.known else "map units"

    def lengths(self, x1, y1, x2, y2):
        if self.geographic:
            _a, _b, dist = self.geod.inv(x1, y1, x2, y2)
            return np.asarray(dist, float)
        return np.hypot(x2 - x1, y2 - y1) * self.unit_m


# ======================================================================
# shapes to cells
# ======================================================================
def _columns_of(wanted, classes, n):
    """Each feature's column (-1: not wanted), and how many features
    each column got."""
    if classes is None:
        return np.zeros(n, np.int64)
    if len(classes) != n:
        raise GridMergeError(
            f"{n} features but {len(classes)} class values.")
    look = {}
    for c, (_name, members) in enumerate(wanted):
        for m in members:
            look[m] = c
    return np.fromiter((look.get(str(k).strip(), -1) for k in classes),
                       np.int64, n)


def _line_arrays(shapes, col):
    """Every segment of every wanted line: its ends and its column."""
    x1, y1, x2, y2, cc = [], [], [], [], []
    for f, parts in enumerate(shapes):
        if col[f] < 0:
            continue
        for part in parts:
            p = np.asarray(part, float).reshape(-1, 2)
            p = p[np.isfinite(p).all(axis=1)]
            if len(p) < 2:
                continue
            x1.append(p[:-1, 0])
            y1.append(p[:-1, 1])
            x2.append(p[1:, 0])
            y2.append(p[1:, 1])
            cc.append(np.full(len(p) - 1, col[f], np.int64))
    if not x1:
        e = np.empty(0)
        return e, e, e, e, np.empty(0, np.int64)
    return (np.concatenate(x1), np.concatenate(y1), np.concatenate(x2),
            np.concatenate(y2), np.concatenate(cc))


def _crossings(a1, a2, cut, count):
    """Where the chosen segments cross whole numbers along one axis:
    (segment, t) with 0 <= t <= 1."""
    cnt = count[cut]
    idx = np.repeat(cut, cnt)
    if idx.size == 0:
        return idx, np.empty(0)
    start = np.cumsum(cnt) - cnt
    step = np.arange(idx.size) - np.repeat(start, cnt)
    low = np.minimum(np.floor(a1[idx]), np.floor(a2[idx]))
    line = low + 1 + step
    return idx, (line - a1[idx]) / (a2[idx] - a1[idx])


def cut_segments(u1, v1, u2, v2):
    """Segments in grid coordinates, cut at every cell edge.

    Returns (seg, ua, va, ub, vb): piece k runs from (ua, va) to
    (ub, vb) inside one cell and belongs to segment seg[k]. The pieces
    of a segment add up to it exactly; one of no length is dropped.
    """
    u1, v1, u2, v2 = (np.asarray(a, float) for a in (u1, v1, u2, v2))
    nx = np.abs(np.floor(u2) - np.floor(u1)).astype(np.int64)
    ny = np.abs(np.floor(v2) - np.floor(v1)).astype(np.int64)
    whole = np.flatnonzero((nx + ny) == 0)
    cut = np.flatnonzero((nx + ny) > 0)
    seg, ta, tb = [whole], [np.zeros(whole.size)], [np.ones(whole.size)]
    if cut.size:
        sx, tx = _crossings(u1, u2, cut, nx)
        sy, ty = _crossings(v1, v2, cut, ny)
        s = np.concatenate([sx, sy, cut, cut])
        t = np.concatenate([tx, ty, np.zeros(cut.size),
                            np.ones(cut.size)])
        t = np.clip(t, 0.0, 1.0)
        order = np.lexsort((t, s))
        s, t = s[order], t[order]
        same = s[1:] == s[:-1]
        seg.append(s[:-1][same])
        ta.append(t[:-1][same])
        tb.append(t[1:][same])
    seg = np.concatenate(seg)
    ta = np.concatenate(ta)
    tb = np.concatenate(tb)
    keep = tb > ta
    seg, ta, tb = seg[keep], ta[keep], tb[keep]
    du, dv = u2[seg] - u1[seg], v2[seg] - v1[seg]
    return (seg, u1[seg] + ta * du, v1[seg] + ta * dv,
            u1[seg] + tb * du, v1[seg] + tb * dv)


def _midpoint_line(parts):
    """A line's midpoint: the centre of its length."""
    sx = sy = total = 0.0
    pts = []
    for part in parts:
        p = np.asarray(part, float).reshape(-1, 2)
        p = p[np.isfinite(p).all(axis=1)]
        if not len(p):
            continue
        pts.append(p)
        if len(p) < 2:
            continue
        seg = np.hypot(np.diff(p[:, 0]), np.diff(p[:, 1]))
        mid = (p[:-1] + p[1:]) / 2.0
        sx += float((seg * mid[:, 0]).sum())
        sy += float((seg * mid[:, 1]).sum())
        total += float(seg.sum())
    if total > 0.0:
        return sx / total, sy / total
    if pts:
        allp = np.concatenate(pts)
        return float(allp[:, 0].mean()), float(allp[:, 1].mean())
    return None


def _ring_moments(ring):
    """Area (not signed) and centre of one ring."""
    p = np.asarray(ring, float).reshape(-1, 2)
    p = p[np.isfinite(p).all(axis=1)]
    if len(p) < 3:
        return 0.0, None
    x, y = p[:, 0], p[:, 1]
    xn, yn = np.roll(x, -1), np.roll(y, -1)
    cross = x * yn - xn * y
    a = float(cross.sum()) / 2.0
    if abs(a) < 1e-300:
        return 0.0, (float(x.mean()), float(y.mean()))
    cx = float(((x + xn) * cross).sum()) / (6.0 * a)
    cy = float(((y + yn) * cross).sum()) / (6.0 * a)
    return abs(a), (cx, cy)


def _midpoint_area(parts):
    """An area's midpoint: the centre of its surface, holes taken
    out. The first ring of a part is its outline, the rest holes."""
    sx = sy = total = 0.0
    spare = None
    for rings in parts:
        for r, ring in enumerate(rings):
            a, c = _ring_moments(ring)
            if c is None:
                continue
            spare = spare or c
            sign = 1.0 if r == 0 else -1.0
            sx += sign * a * c[0]
            sy += sign * a * c[1]
            total += sign * a
    if total > 0.0:
        return sx / total, sy / total
    return spare


def _wide(i, j, c, v, names, how, kind):
    """(cell, column, value) triples as one row per cell."""
    if len(i) == 0:
        return pd.DataFrame({"i": np.empty(0, np.int64),
                             "j": np.empty(0, np.int64),
                             **{n: np.empty(0) for n in names}})
    df = pd.DataFrame({"i": np.asarray(i, np.int64),
                       "j": np.asarray(j, np.int64),
                       "c": np.asarray(c, np.int64),
                       "v": np.asarray(v, float)})
    df = df.groupby(["i", "j", "c"], sort=True)["v"].sum().reset_index()
    df = df[df["v"] > _KISS]
    if how == "present":
        df["v"] = 1.0
    elif kind == "polygon" and how == "auto":
        # a SHARE, not an area: areas of one class that overlap could
        # pass the whole cell (as vectorjoin.areas_to_cells)
        df["v"] = df["v"].clip(upper=1.0)
    wide = df.pivot(index=["i", "j"], columns="c", values="v")
    wide = wide.reindex(columns=range(len(names))).fillna(0.0)
    wide.columns = list(names)
    return wide.reset_index()


def charge(grid, kind, shapes, classes, wanted, names, how="auto",
           measure=None, inside=None):
    """What each cell gets from a layer.

    grid    : the table's Grid.
    kind    : "point", "line" or "polygon".
    shapes  : points - (x, y), two arrays; lines - one list of parts
              per feature, a part a list of (x, y); polygons - one list
              of parts per feature, a part a list of rings (outline
              first, then holes). All in the table's coordinates.
    classes : one class per feature, or None for a layer taken whole.
    wanted  : read_classes()' list; ignored when classes is None.
    names   : the columns, one per entry of wanted (one in all for a
              whole layer).
    how     : "auto" - points counted, lines in metres, areas as the
              share of the cell; "count" - features whose midpoint is
              in the cell; "present" - 1 where the class touches it.
    measure : a Measure, for the metres of lines.
    inside  : (i0, i1, j0, j1), the cells the table spans. What falls
              outside is left out and counted.

    Returns (frame, facts): frame has i, j and the columns, one row per
    cell that got something; facts says how many features each column
    took, how many were left out and why, and the unit.
    """
    kind = str(kind).lower()
    if kind not in ("point", "line", "polygon"):
        raise GridMergeError(f"'{kind}' is not point, line or polygon.")
    if how not in HOWS:
        raise GridMergeError(f"'{how}' is not one of {', '.join(HOWS)}.")
    measure = measure or Measure()
    if kind == "point":
        x = np.asarray(shapes[0], float)
        y = np.asarray(shapes[1], float)
        n = x.size
    else:
        n = len(shapes)
    col = _columns_of(wanted, classes, n)
    used = np.bincount(col[col >= 0], minlength=len(names))
    facts = {"features": n, "used": {nm: int(used[k])
                                     for k, nm in enumerate(names)},
             "not_wanted": int((col < 0).sum()), "no_shape": 0,
             "outside": 0, "unit": {}}

    ii, jj, cc, vv = [], [], [], []
    by_midpoint = kind == "point" or how == "count"
    if by_midpoint:
        if kind == "point":
            ok = (col >= 0) & np.isfinite(x) & np.isfinite(y)
            facts["no_shape"] = int(((col >= 0) & ~ok).sum())
            mx, my, mc = x[ok], y[ok], col[ok]
        else:
            mid = _midpoint_line if kind == "line" else _midpoint_area
            mx, my, mc = [], [], []
            for f in range(n):
                if col[f] < 0:
                    continue
                m = mid(shapes[f])
                if m is None:
                    facts["no_shape"] += 1
                    continue
                mx.append(m[0])
                my.append(m[1])
                mc.append(col[f])
            mx, my = np.asarray(mx, float), np.asarray(my, float)
            mc = np.asarray(mc, np.int64)
        u, v = grid.to_grid(mx, my)
        ii, jj = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        cc, vv = mc, np.ones(len(mc))
        unit = "features" if how != "present" else "1 = present"
    elif kind == "line":
        x1, y1, x2, y2, sc = _line_arrays(shapes, col)
        u1, v1 = grid.to_grid(x1, y1)
        u2, v2 = grid.to_grid(x2, y2)
        seg, ua, va, ub, vb = cut_segments(u1, v1, u2, v2)
        ii = np.floor((ua + ub) / 2.0).astype(np.int64)
        jj = np.floor((va + vb) / 2.0).astype(np.int64)
        cc = sc[seg]
        size = np.hypot(ub - ua, vb - va)
        if how == "present":
            vv = size
            unit = "1 = present"
        else:
            xa, ya = grid.to_map(ua, va)
            xb, yb = grid.to_map(ub, vb)
            vv = np.where(size > _KISS,
                          measure.lengths(xa, ya, xb, yb), 0.0)
            unit = measure.unit()
    else:
        from .friction import feature_cells
        acc = {}
        for f in range(n):
            if col[f] < 0:
                continue
            parts = []
            for rings in shapes[f]:
                gr = []
                for ring in rings:
                    p = np.asarray(ring, float).reshape(-1, 2)
                    p = p[np.isfinite(p).all(axis=1)]
                    if len(p) >= 3:
                        u, v = grid.to_grid(p[:, 0], p[:, 1])
                        gr.append(list(zip(u.tolist(), v.tolist())))
                if gr:
                    parts.append(gr)
            if not parts:
                facts["no_shape"] += 1
                continue
            got = feature_cells({"type": "polygon", "parts": parts}, 1.0)
            c = int(col[f])
            for (i, j), a in got.items():
                acc[(i, j, c)] = acc.get((i, j, c), 0.0) + float(a)
        if acc:
            keys = np.asarray(list(acc), np.int64)
            ii, jj, cc = keys[:, 0], keys[:, 1], keys[:, 2]
            vv = np.fromiter(acc.values(), float, len(acc))
        unit = ("1 = present" if how == "present"
                else "share of the cell, 0 to 1")

    ii, jj = np.asarray(ii, np.int64), np.asarray(jj, np.int64)
    cc, vv = np.asarray(cc, np.int64), np.asarray(vv, float)
    if inside is not None and ii.size:
        i0, i1, j0, j1 = inside
        ok = (ii >= i0) & (ii <= i1) & (jj >= j0) & (jj <= j1)
        if by_midpoint:
            facts["outside"] = int((~ok).sum())
        else:
            facts["outside_amount"] = bool((~ok & (vv > _KISS)).any())
        ii, jj, cc, vv = ii[ok], jj[ok], cc[ok], vv[ok]
    facts["unit"] = {nm: unit for nm in names}
    return _wide(ii, jj, cc, vv, names, how, kind), facts


# ======================================================================
# against the table
# ======================================================================
@dataclass
class Merged:
    """The layer against the table: `old` holds each new column for the
    table's own rows, in their order; the cells the table did not have
    are (new_i, new_j) at (new_x, new_y), with their values in `new`."""
    names: list
    old: dict
    new_i: np.ndarray
    new_j: np.ndarray
    new_x: np.ndarray
    new_y: np.ndarray
    new: dict


def merge(grid, i, j, charged, names):
    """Put the charged cells against the table's cells (R-67): a cell
    the table has gets its value, or 0; a cell it does not have becomes
    a new row."""
    have = _key(i, j)
    order = np.argsort(have, kind="stable")
    got = _key(charged["i"].to_numpy(), charged["j"].to_numpy())
    at = np.searchsorted(have[order], got)
    at[at == have.size] = 0
    hit = have[order][at] == got if have.size else np.zeros(got.size, bool)
    old = {}
    for nm in names:
        col = np.zeros(have.size)
        col[order[at[hit]]] = charged[nm].to_numpy(float)[hit]
        old[nm] = col
    fresh = charged[~hit]
    ni = fresh["i"].to_numpy(np.int64)
    nj = fresh["j"].to_numpy(np.int64)
    nx, ny = grid.centre(ni, nj)
    return Merged(list(names), old, ni, nj, nx, ny,
                  {nm: fresh[nm].to_numpy(float) for nm in names})


def _along(values, idx, tol=1e-6):
    """(a, b) when the column is exactly a * index + b on every row,
    with a not 0 and at least three different indices; else None."""
    lo, hi = int(idx.argmin()), int(idx.argmax())
    if np.unique(idx).size < 3:
        return None
    a = (values[hi] - values[lo]) / float(idx[hi] - idx[lo])
    if not np.isfinite(a) or a == 0.0:
        return None
    b = values[lo] - a * idx[lo]
    if np.abs(values - (a * idx + b)).max() > tol * abs(a):
        return None
    return float(a), float(b)


def continue_columns(columns, i, j, new_i, new_j):
    """What each of the table's own columns holds in a cell that is
    new. Returns ({name: values}, {name: what was done}).

    A column that only says WHERE the cell is - exactly a step per
    column of the grid, or per row, on every row of the table: a
    coordinate, tool 3's gx and gy - goes on in step. Tool 3's CellId
    goes on counting. Any other number is 0: nobody was counted there.
    Text is left empty.
    """
    i = np.asarray(i, np.int64)
    j = np.asarray(j, np.int64)
    m = len(new_i)
    out, said = {}, {}
    for name, col in columns.items():
        arr = np.asarray(col)
        if arr.dtype.kind not in "iufb":
            out[name] = np.full(m, "", object)
            said[name] = "empty"
            continue
        v = arr.astype(float)
        whole = bool(np.isfinite(v).all())
        if name == "CellId" and whole and v.size \
                and (v == np.rint(v)).all() \
                and np.unique(v).size == v.size:
            out[name] = v.max() + 1.0 + np.arange(m, dtype=float)
            said[name] = "numbered on"
            continue
        fit = None
        if whole and v.size:
            for idx, new in ((i, new_i), (j, new_j)):
                fit = _along(v, idx)
                if fit is not None:
                    a, b = fit
                    vals = a * np.asarray(new, float) + b
                    if (v == np.rint(v)).all() and a == round(a):
                        vals = np.rint(vals)
                    out[name] = vals
                    said[name] = "in step with the grid"
                    break
        if fit is None:
            out[name] = np.zeros(m)
            said[name] = "0"
    return out, said
