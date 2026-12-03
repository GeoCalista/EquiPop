# -*- coding: utf-8 -*-
"""
hexareas.py - hexagons as the areas of tool 1b, Summaries by area
(BACKLOG 533; ruling R-64).

John, 3 December 2026: "we could offer the hexagon as output in the 1b
tool - there we can suggest the different sizes in H3 a dropdown list,
and our own as well ... this way - we can push anything we generate
onto a hexagon system".

Two kinds of hexagon, one rule.

OWN   EquiPop's own hexagons: the tessellation build_hex_cells lays
      (equipop/hex.py) - pointed at the top, laid from the origin of
      the points' coordinate system, in metres, any width across the
      flats. The doors offer 107.5, 268.6, 537.3 and 1,074.6 m, within
      0.1 % of the area of a 100 m, 250 m, 500 m and 1 km square, and a
      typed width. A hexagon's id is "q|r", as build_hex_cells labels
      its cells; it means something only together with the width.

H3    Uber's global grid at a resolution from 0 to 15 (the doors offer
      5 to 11), through the optional h3 package (equipop[h3]). A
      point's place on the earth comes from its coordinates and their
      system, through pyproj; the cell's corners are put back in the
      points' system, with points along the edges of big cells so that
      a drawn edge is H3's edge and not a straight line across it. A
      hexagon's id is the H3 index, which joins to any other H3 layer.

THE RULE (R-64): a point counts in the one hexagon its location falls
in. Hexagons cover the plane with no gaps and no overlaps, so R-61's
borders, nearest areas and levels do not arise; a point exactly on an
edge goes where the rounding (own) or H3 puts it, and counts once.
Only the hexagons that hold a point are made - the tessellation never
ends. What an area reports is tool 1b's R-62, unchanged.

Nothing here touches the network (R-46): h3 and pyproj compute.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .hex import _axial_from_xy, _center_from_axial, _cube_round

#: width across the flats -> the side of a square of the same area
SQUARE_SIDE = math.sqrt(math.sqrt(3) / 2)

#: H3's resolutions; the doors offer the middle of the range
H3_RESOLUTIONS = range(0, 16)


class HexagonError(ValueError):
    """A hexagon choice or input that cannot be used, with a sentence
    a door can show as it is."""


@dataclass(frozen=True)
class Grid:
    """Which hexagons: EquiPop's own of a width, or H3 at a resolution.

    Grid.own(107.5)  - own hexagons, 107.5 m across the flats
    Grid.h3(8)       - H3 cells at resolution 8
    """
    kind: str
    width: float = 0.0
    resolution: int = 0

    @classmethod
    def own(cls, width) -> "Grid":
        w = float(width)
        if not (math.isfinite(w) and w > 0):
            raise HexagonError("The width of own hexagons is a distance "
                               "in metres above 0, such as 107.5.")
        return cls("own", width=w)

    @classmethod
    def h3(cls, resolution) -> "Grid":
        text = str(resolution).strip()
        r = int(text) if text.isdigit() else -1
        if r not in H3_RESOLUTIONS:
            raise HexagonError("An H3 resolution is a whole number from "
                               f"0 to 15, not {resolution!r}.")
        return cls("h3", resolution=r)

    @property
    def area_m2(self) -> float:
        """One hexagon's area: exact for own hexagons, H3's average for
        H3 (its cells differ by place, the largest about twice the
        smallest)."""
        if self.kind == "own":
            return math.sqrt(3) / 2 * self.width ** 2
        return _H3_AREA_M2[self.resolution]

    def words(self) -> str:
        """The hexagons, as the messages say them."""
        side = math.sqrt(self.area_m2)
        like = (f"{side / 1000:,.2g} km" if side >= 2000 else
                f"{side:,.0f} m")
        if self.kind == "own":
            return (f"EquiPop's own hexagons, {self.width:,.6g} m across "
                    f"the flats ({self.area_m2:,.0f} square metres each, "
                    f"the area of a square {like} on a side)")
        return (f"H3 hexagons at resolution {self.resolution} (on "
                f"average {_km2(self.area_m2)} square km each, the area "
                f"of a square {like} on a side)")


def _km2(m2) -> str:
    km2 = m2 / 1e6
    return f"{km2:,.0f}" if km2 >= 10 else f"{km2:.2g}"


#: H3's average cell area per resolution, in square metres, and its
#: average edge length in metres: h3 4.5's average_hexagon_area and
#: average_hexagon_edge_length, written here so the words above and the
#: edges below need no h3 (tests/test_hexareas.py holds them to h3's)
_H3_AREA_M2 = (
    4357449416078.3833, 609788441794.1332, 86801780398.99721,
    12393434655.08816, 1770347654.491307, 252903858.1819449,
    36129062.164412454, 5161293.359717191, 737327.5975944176,
    105332.51342720671, 15047.50190766435, 2149.643129451879,
    307.091875631606, 43.870267947282954, 6.2671811353243125,
    0.895311590760579)
_H3_EDGE_M = (
    1281256.011, 483056.8391, 182512.9565, 68979.22179, 26071.75968,
    9854.09099, 3724.532667, 1406.475763, 531.41401, 200.786148,
    75.863783, 28.663897, 10.830188, 4.09201, 1.5461, 0.584169)


@dataclass
class Hexagons:
    """The hexagons that hold the points, and which one each point is in.

    ids     : one id per hexagon - "q|r" (own) or the H3 index
    code    : per point, its hexagon's row in ids; -1 without coordinates
    rings   : per hexagon, its closed outline in the points' system
    centres : per hexagon, its centre (x, y) in the points' system
    """
    grid: Grid
    ids: list
    code: np.ndarray
    rings: list = field(repr=False)
    centres: np.ndarray = field(repr=False)

    def __len__(self):
        return len(self.ids)


def locate(x, y, grid: Grid, crs=None) -> Hexagons:
    """Which hexagon each point counts in (R-64), and those hexagons.

    x, y : the points, in the coordinate system `crs`
    crs  : that system, as pyproj reads it ("EPSG:3006", a WKT text,
           an EPSG number); needed for H3, and checked for metres for
           own hexagons when given
    """
    x = np.asarray(x, float).ravel()
    y = np.asarray(y, float).ravel()
    if len(x) != len(y):
        raise HexagonError("x and y differ in length.")
    good = np.isfinite(x) & np.isfinite(y)
    if grid.kind == "own":
        return _own(x, y, good, grid, crs)
    if grid.kind == "h3":
        return _h3(x, y, good, grid, crs)
    raise HexagonError(f"{grid.kind!r} is not a kind of hexagon: own or "
                       "h3.")


# ------------------------------------------------------------- own
def _own(x, y, good, grid, crs):
    unit = _unit_of(crs) if crs is not None else None
    if unit is not None and unit != "metre":
        raise HexagonError(
            "Own hexagons are measured in metres, and the points are in "
            f"{unit}s. Save the points in a projected system in metres, "
            "or choose H3 hexagons, which work in any system.")
    size = grid.width / math.sqrt(3)        # circumradius, as hex.py
    qf, rf = _axial_from_xy(x[good], y[good], size)
    q, r = _cube_round(qf, rf)
    qr = np.column_stack([q, r])
    uniq, inv = (np.unique(qr, axis=0, return_inverse=True) if len(qr)
                 else (np.zeros((0, 2), np.int64), np.zeros(0, np.int64)))
    code = np.full(len(x), -1, np.int64)
    code[good] = np.asarray(inv).ravel()
    cx, cy = _center_from_axial(uniq[:, 0], uniq[:, 1], size)
    ang = np.radians(30.0 + 60.0 * np.arange(7))       # closed: 7 corners
    rings = [np.column_stack([a + size * np.cos(ang),
                              b + size * np.sin(ang)])
             for a, b in zip(cx, cy)]
    ids = [f"{int(a)}|{int(b)}" for a, b in uniq]
    return Hexagons(grid, ids, code, rings, np.column_stack([cx, cy]))


# -------------------------------------------------------------- H3
def h3_install_line(machine=None, system=None):
    """The command that installs h3 on this computer. h3 has made no
    ready-built package for Intel Macs since 4.4 (December 2025), and
    there pip would try to compile it; 4.3 has one (BACKLOG 533)."""
    import platform
    import sys
    machine = platform.machine() if machine is None else machine
    system = sys.platform if system is None else system
    if system == "darwin" and machine == "x86_64":
        return 'python -m pip install --upgrade "h3>=4,<4.4"'
    return 'python -m pip install --upgrade "h3>=4"'


def _import_h3():
    try:
        import h3
    except ImportError:
        raise HexagonError(
            "H3 hexagons need the h3 package on this computer, and it is "
            "not there. Install it into the Python that runs EquiPop: "
            f"{h3_install_line()} (in QGIS on Windows: the OSGeo4W Shell; "
            "in ArcGIS Pro: its Python Command Prompt). EquiPop's own "
            "hexagons need nothing more.") from None
    major = str(getattr(h3, "__version__", "0")).split(".")[0]
    if not major.isdigit() or int(major) < 4:
        raise HexagonError(
            f"This h3 is version {getattr(h3, '__version__', '?')}; "
            "EquiPop uses version 4 or later, whose functions have other "
            f"names. Upgrade it: {h3_install_line()}")
    return h3


def _h3(x, y, good, grid, crs):
    if crs is None or (isinstance(crs, str) and not crs.strip()):
        raise HexagonError(
            "H3 hexagons need the points' coordinate system, to find "
            "where on the earth each point is, and these points have "
            "none. Save them with their system (a GeoPackage or "
            "shapefile keeps it), or choose EquiPop's own hexagons.")
    h3 = _import_h3()
    from pyproj import CRS, Transformer
    try:
        src = CRS.from_user_input(crs)
    except Exception as exc:
        raise HexagonError(f"The points' coordinate system could not be "
                           f"read ({exc}).") from None
    to_geo = Transformer.from_crs(src, 4326, always_xy=True)
    back = Transformer.from_crs(4326, src, always_xy=True)
    lon, lat = to_geo.transform(x[good], y[good])
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    ok = np.isfinite(lon) & np.isfinite(lat)
    if not ok.all():
        raise HexagonError(
            f"{int((~ok).sum()):,} points could not be placed on the "
            "earth from their coordinates - are they in the system the "
            "layer says?")
    res = grid.resolution
    # one call per distinct place: a grid's points share none, but
    # register rows on 100 m squares share many
    ll = np.column_stack([lat, lon])
    uniq_ll, inv = (np.unique(ll, axis=0, return_inverse=True) if len(ll)
                    else (np.zeros((0, 2)), np.zeros(0, np.int64)))
    cells = [h3.latlng_to_cell(float(a), float(b), res)
             for a, b in uniq_ll]
    ids = sorted(set(cells))
    row = {c: i for i, c in enumerate(ids)}
    code = np.full(len(x), -1, np.int64)
    code[good] = np.asarray([row[c] for c in cells],
                            np.int64)[np.asarray(inv).ravel()]
    n_seg = max(1, math.ceil(_H3_EDGE_M[res] / 2000.0))
    geographic = src.is_geographic
    rings, centres = [], []
    for c in ids:
        b = np.asarray(h3.cell_to_boundary(c), float)      # (lat, lng)
        la, lo = _densify(b, n_seg)
        clat, clng = h3.cell_to_latlng(c)
        if geographic:
            # a cell across the antimeridian keeps its corners together
            lo = clng + (lo - clng + 180.0) % 360.0 - 180.0
        rx, ry = back.transform(lo, la)
        rings.append(np.column_stack([rx, ry]))
        centres.append(back.transform(clng, clat))
    return Hexagons(grid, ids, code, rings,
                    np.asarray(centres, float).reshape(-1, 2))


def _densify(b, n_seg):
    """A closed ring of corners (lat, lng in degrees) with n_seg - 1
    points added along each edge on the great circle, which is where
    H3's edge runs (a straight line between corners in a map's own
    system lies off it by metres for big cells)."""
    corners = np.vstack([b, b[:1]])
    if n_seg <= 1:
        return corners[:, 0], corners[:, 1]
    lat, lng = np.radians(corners[:, 0]), np.radians(corners[:, 1])
    v = np.column_stack([np.cos(lat) * np.cos(lng),
                         np.cos(lat) * np.sin(lng), np.sin(lat)])
    t = np.linspace(0.0, 1.0, n_seg, endpoint=False)[:, None]
    out = []
    for a, c in zip(v[:-1], v[1:]):
        om = math.acos(max(-1.0, min(1.0, float(a @ c))))
        if om < 1e-15:
            out.append(a[None, :])
            continue
        s = math.sin(om)
        out.append((np.sin((1 - t) * om) * a + np.sin(t * om) * c) / s)
    out.append(v[-1:])
    p = np.vstack(out)
    la = np.degrees(np.arcsin(np.clip(p[:, 2], -1.0, 1.0)))
    lo = np.degrees(np.arctan2(p[:, 1], p[:, 0]))
    return la, lo


def _unit_of(crs):
    """The unit of a system's first axis, in pyproj's words: "metre",
    "degree", "US survey foot" ... - None when pyproj cannot read the
    system (a door has then checked its unit with the GIS's words)."""
    from pyproj import CRS
    try:
        c = CRS.from_user_input(crs)
    except Exception:
        return None
    if c.is_geographic:
        return "degree"
    try:
        return str(c.axis_info[0].unit_name)
    except Exception:                               # pragma: no cover
        return "metre"
