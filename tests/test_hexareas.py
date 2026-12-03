# -*- coding: utf-8 -*-
"""Hexagons as tool 1b's areas (BACKLOG 533, ruling R-64).

John, 3 December 2026: tool 1b offers hexagons as output - H3 at a
resolution chosen from a list, and EquiPop's own, 107.5 m across (about
the area of a 100 m square) - "this way we can push anything we
generate onto a hexagon system". A point counts in the one hexagon it
lies in, by its location ("1. agree - centre"); only hexagons that hold
a point are made; what each reports is R-62's.
"""
import builtins
import math
import os
import sys

import numpy as np
import pandas as pd
import pytest

from equipop import hexareas as H
from equipop.doors import areasdoor as D
from equipop.doors.numbers import BadNumber
from equipop.hex import build_hex_cells
from equipop.zones import Areas


def _pts(n=500, seed=3):
    """Random points in a 3 km square of Uppsala, SWEREF99 TM."""
    rng = np.random.default_rng(seed)
    return (647_000 + rng.uniform(0, 3000, n),
            6_637_000 + rng.uniform(0, 3000, n))


def _quiet(_):
    pass


def _owners(hx, x, y):
    """For each point, every hexagon whose written outline holds it -
    read back with tool 1b's own geometry."""
    p, a, _ = Areas([[r] for r in hx.rings]).locate(x, y)
    got = {}
    for i, j in zip(p, a):
        got.setdefault(int(i), set()).add(int(j))
    return got


# ---------------------------------------------------- own hexagons
def test_own_hexagons_are_the_ones_build_hex_cells_lays():
    """The same tessellation as build_hex_cells (equipop/hex.py): the
    same q|r ids holding the same points, so a 1b hexagon and an engine
    hexagon of one width are one hexagon."""
    x, y = _pts()
    hx = H.locate(x, y, H.Grid.own(107.5))
    cd = build_hex_cells(pd.DataFrame({"x": x, "y": y}), "x", "y",
                         hex_size=107.5)
    mine = pd.Series(np.asarray(hx.ids)[hx.code]).value_counts().to_dict()
    assert mine == dict(zip(cd.labels, cd.n.tolist()))
    np.testing.assert_allclose(
        hx.centres, np.column_stack([cd.E, cd.N])[
            np.argsort(cd.labels)][np.argsort(np.argsort(hx.ids))])


def test_each_point_lies_in_the_outline_written_for_its_hexagon():
    """The rings a door writes are the hexagons the points were counted
    in: each point is inside (or on) its own hexagon's outline."""
    x, y = _pts()
    for grid in (H.Grid.own(107.5), H.Grid.own(1074.6)):
        hx = H.locate(x, y, grid)
        got = _owners(hx, x, y)
        assert all(int(hx.code[i]) in got[i] for i in range(len(x)))
        area = []
        for r in hx.rings:
            c = r - r[:-1].mean(axis=0)      # national grid figures are big
            area.append(0.5 * abs(np.dot(c[:-1, 0], c[1:, 1])
                                  - np.dot(c[1:, 0], c[:-1, 1])))
        np.testing.assert_allclose(area, grid.area_m2, rtol=1e-9)


def test_a_point_on_an_edge_or_a_corner_counts_once():
    """R-64: no point is shared. The corners of the hexagon at the
    origin touch three hexagons and the middles of its edges two."""
    w = 107.5
    R = w / math.sqrt(3)
    ang = np.radians(30 + 60 * np.arange(6))
    cx, cy = R * np.cos(ang), R * np.sin(ang)
    mx, my = (cx + np.roll(cx, -1)) / 2, (cy + np.roll(cy, -1)) / 2
    x, y = np.r_[cx, mx], np.r_[cy, my]
    table, hx, _, _ = D.run_hexagons(pd.DataFrame(index=range(len(x))),
                                     x, y, H.Grid.own(w), say=_quiet)
    assert (hx.code >= 0).all()
    assert table.N.sum() == len(x) and table.Npts.sum() == len(x)


def test_only_hexagons_that_hold_a_point_are_made():
    x = np.array([0.0, 5.0, 1000.0, np.nan])
    y = np.array([0.0, 5.0, 0.0, 1.0])
    hx = H.locate(x, y, H.Grid.own(107.5))
    assert hx.ids == ["0|0", "9|0"]
    assert hx.code.tolist() == [0, 0, 1, -1]
    assert [len(r) for r in hx.rings] == [7, 7]          # closed rings


def test_own_hexagons_are_in_metres():
    with pytest.raises(H.HexagonError, match="metres"):
        H.locate([17.6], [59.8], H.Grid.own(107.5), crs="EPSG:4326")
    with pytest.raises(BadNumber, match="metres"):
        D.run_hexagons(pd.DataFrame(index=range(1)), [1.0], [1.0],
                       H.Grid.own(107.5), unit="ft", say=_quiet)


# ------------------------------------------------------------- H3
def test_h3_cells_are_h3_s_own():
    """An H3 id is the index h3 itself gives the point's place on the
    earth, so it joins to anyone else's H3 layer."""
    h3 = pytest.importorskip("h3")
    from pyproj import Transformer
    x, y = _pts()
    hx = H.locate(x, y, H.Grid.h3(9), crs="EPSG:3006")
    lon, lat = Transformer.from_crs(3006, 4326, always_xy=True).transform(
        x, y)
    want = [h3.latlng_to_cell(la, lo, 9) for lo, la in zip(lon, lat)]
    assert [hx.ids[c] for c in hx.code] == want
    assert hx.ids == sorted(set(want))


def test_h3_outlines_hold_their_points_in_the_points_system():
    pytest.importorskip("h3")
    x, y = _pts()
    for res in (7, 9, 10):
        hx = H.locate(x, y, H.Grid.h3(res), crs="EPSG:3006")
        got = _owners(hx, x, y)
        assert all(int(hx.code[i]) in got[i] for i in range(len(x)))


def test_big_h3_cells_are_drawn_along_h3_s_own_edges():
    """A straight line between two corners of a big cell, in a map's
    own system, runs off H3's edge (by about 40 m for resolution 4 in
    web mercator at Uppsala's latitude): points are put along each
    edge, so a point near an edge is drawn on the side it was counted
    on."""
    h3 = pytest.importorskip("h3")
    from pyproj import Transformer
    rng = np.random.default_rng(5)
    lon = 17.0 + rng.uniform(-1.5, 1.5, 4000)
    lat = 59.8 + rng.uniform(-0.8, 0.8, 4000)
    x, y = Transformer.from_crs(4326, 3857, always_xy=True).transform(
        lon, lat)
    hx = H.locate(x, y, H.Grid.h3(4), crs="EPSG:3857")
    assert min(len(r) for r in hx.rings) > 7 * 6        # edges densified
    got = _owners(hx, x, y)
    assert all(int(hx.code[i]) in got[i] for i in range(len(x)))


def test_h3_needs_the_points_system_and_says_how_to_get_h3(monkeypatch):
    x, y = _pts(10)
    with pytest.raises(H.HexagonError, match="coordinate system"):
        H.locate(x, y, H.Grid.h3(8), crs=None)
    real = builtins.__import__

    def no_h3(name, *a, **k):
        if name == "h3" or name.startswith("h3."):
            raise ImportError("No module named 'h3'")
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_h3)
    monkeypatch.delitem(sys.modules, "h3", raising=False)
    with pytest.raises(H.HexagonError) as said:
        H.locate(x, y, H.Grid.h3(8), crs="EPSG:3006")
    assert H.h3_install_line() in str(said.value)
    # own hexagons need nothing more
    assert len(H.locate(x, y, H.Grid.own(107.5), crs="EPSG:3006"))


def test_h3_installs_from_a_ready_built_package_on_every_computer():
    """h3 has made no ready-built package for Intel Macs since 4.4
    (December 2025); there pip would try to compile it, and an install
    of the assistant's extra could fail on a Mac without Xcode. So an
    Intel Mac is given 4.3 - by the extras, and by the line the message
    gives - and every other computer any h3 from 4 on. BROKEN WITH: a
    plain "h3>=4" in an extra or in the message."""
    import tomllib
    from packaging.markers import default_environment
    from packaging.requirements import Requirement
    from packaging.version import Version
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "pyproject.toml"), "rb") as f:
        extras = tomllib.load(f)["project"]["optional-dependencies"]
    computers = {("darwin", "x86_64"): False, ("darwin", "arm64"): True,
                 ("win32", "AMD64"): True, ("linux", "x86_64"): True}
    for (system, machine), newest in computers.items():
        env = dict(default_environment(), sys_platform=system,
                   platform_machine=machine)
        for name in ("h3", "mcp", "test"):
            live = [Requirement(r) for r in extras[name]
                    if Requirement(r).name == "h3"]
            live = [r for r in live if r.marker is None
                    or r.marker.evaluate(env)]
            assert len(live) == 1, (name, system, machine)
            spec = live[0].specifier
            assert spec.contains(Version("4.3.1"))
            assert spec.contains(Version("4.5.1")) is newest
            assert not spec.contains(Version("3.7.7"))
        line = H.h3_install_line(machine=machine, system=system)
        assert Requirement(line.split('"')[1]).specifier == spec


def test_the_written_h3_sizes_are_h3_s():
    """The sizes in the words and the edges are typed into hexareas so
    that they need no h3; held here to h3's own."""
    h3 = pytest.importorskip("h3")
    for r in range(16):
        assert math.isclose(H._H3_AREA_M2[r],
                            h3.average_hexagon_area(r, unit="m^2"),
                            rel_tol=1e-9)
        assert math.isclose(H._H3_EDGE_M[r],
                            h3.average_hexagon_edge_length(r, unit="m"),
                            rel_tol=1e-6)


# ------------------------------------------------- the door's boxes
@pytest.mark.parametrize("choice, typed, want", [
    ("", "", None),
    (D.HEX_LABELS[0], "", None),
    (D.HEX_LABELS[1], "", H.Grid.own(107.5)),
    (D.HEX_LABELS[4], "", H.Grid.own(1074.6)),
    ("own:typed", "200", H.Grid.own(200.0)),
    ("own:typed", "1 074,6", H.Grid.own(1074.6)),
    (D.HEX_LABELS[9], "", H.Grid.h3(8)),
    ("h3:8", "", H.Grid.h3(8)),
    ("H3 12", "", H.Grid.h3(12)),
    ("107,5", "", H.Grid.own(107.5)),
])
def test_the_hexagon_boxes_read_as_typed(choice, typed, want):
    assert D.hex_of(choice, typed) == want


@pytest.mark.parametrize("choice, typed, words", [
    ("own:typed", "", "Type the width"),
    ("own:typed", "-5", "above 0"),
    ("own:typed", "wide", "not a number"),
    ("h3:8", "200", "read only with"),
    ("", "200", "read only with"),
    ("h3:16", "", "0 to 15"),
    ("hexes", "", "not a hexagon choice"),
    ("0", "", "above 0"),
])
def test_hexagon_boxes_that_cannot_be_read_are_refused(choice, typed, words):
    with pytest.raises(BadNumber, match=words):
        D.hex_of(choice, typed)


def test_the_offered_sizes_are_what_their_words_say():
    """Each own line is within 0.1 % of the area of the square it names,
    and each H3 line names H3's average to the nearest round number."""
    import re
    for key, words in D.HEX_CHOICES:
        if key in ("", "own:typed"):
            assert D.hex_of(key, "200" if key else "") == (
                H.Grid.own(200.0) if key else None)
            continue
        g = D.hex_of(key)
        m = re.search(r"area of an? ([\d.]+) (k?m) square", words)
        side = float(m.group(1)) * (1000 if m.group(2) == "km" else 1)
        if key.startswith("own:"):
            assert abs(g.area_m2 / side ** 2 - 1) < 0.001, words
            assert f"{g.width:,.1f}" in words, words
        else:
            assert abs(math.sqrt(g.area_m2) / side - 1) < 0.07, words


# ------------------------------------------ what a hexagon reports
def test_hexagons_report_per_person_and_hide_thin_ones():
    """R-62 on hexagons: per person, and a hexagon of fewer people than
    the threshold keeps N and hides the rest."""
    x = np.array([10.0, 20.0, 30.0, 500.0, 510.0])
    y = np.zeros(5)
    pts = pd.DataFrame({"pop": [5, 5, 10, 1, 1],
                        "old": [1, 2, 3, 1, 0],
                        "inc": [100, 200, 300, 50, 60.0]})
    said = []
    table, hx, out, rep = D.run_hexagons(
        pts, x, y, H.Grid.own(107.5), people="pop", counts=["old"],
        values=["inc"], min_people=3, want_points=True, say=said.append)
    assert hx.ids == ["0|0", "5|0"]
    assert table.N.tolist() == [20, 2]
    assert table.T_old.iloc[0] == 6 and table.R_old.iloc[0] == 6 / 20
    assert table.Mean_inc.iloc[0] == pytest.approx(225.0)
    assert table.Hidden.tolist() == [0, 1]
    assert np.isnan(table.Mean_inc.iloc[1]) and np.isnan(table.Npts.iloc[1])
    assert out.Hexagon.tolist() == ["0|0"] * 3 + ["5|0"] * 2
    assert out.N.tolist() == [20.0] * 3 + [2.0] * 2
    assert any("107.5 m across the flats" in s for s in said)
    assert any("2 hexagons" in s for s in said)


def test_hexagons_give_what_tool_1b_gives_on_their_own_outlines():
    """The hexagon run and the areas run agree: summarising over the
    written rings as a polygon layer gives the very same table.

    Points within R-61's few millimetres of an edge are left out of the
    comparison: R-61 gives such a point to the first area in the layer,
    and R-64 to the hexagon H3 or the rounding puts it in - each rule
    right for its kind of area, and they need not agree there."""
    x, y = _pts(800)
    rng = np.random.default_rng(1)
    pts = pd.DataFrame({"pop": rng.integers(0, 30, len(x)).astype(float),
                        "old": rng.integers(0, 5, len(x)).astype(float),
                        "inc": rng.normal(300, 50, len(x))})
    grids = [H.Grid.own(268.6)]
    try:
        import h3  # noqa: F401
        grids.append(H.Grid.h3(8))
    except ImportError:
        pass
    for grid in grids:
        hx = H.locate(x, y, grid, crs="EPSG:3006")
        p, _, ins = Areas([[r] for r in hx.rings]).locate(x, y)
        clear = np.bincount(p[ins], minlength=len(x)) == 1
        clear &= np.bincount(p, minlength=len(x)) == 1
        sub = pts[clear].reset_index(drop=True)
        xs, ys = x[clear], y[clear]
        t1, hx, _, _ = D.run_hexagons(
            sub, xs, ys, grid, crs="EPSG:3006", people="pop",
            counts=["old"], values=["inc"],
            stats=["mean", "median", "p90"], min_people=40, say=_quiet)
        t2, _, _ = D.run(sub, xs, ys, Areas([[r] for r in hx.rings]),
                         people="pop", counts=["old"], values=["inc"],
                         stats=["mean", "median", "p90"], min_people=40,
                         say=_quiet)
        pd.testing.assert_frame_equal(t1, t2)


def test_points_without_coordinates_count_in_no_hexagon():
    x = np.array([10.0, np.nan, 20.0])
    y = np.array([0.0, 0.0, np.nan])
    said = []
    table, hx, out, _ = D.run_hexagons(
        pd.DataFrame(index=range(3)), x, y, H.Grid.own(107.5),
        want_points=True, say=said.append)
    assert table.N.tolist() == [1]
    assert out.Hexagon.tolist() == ["0|0", None, None]
    assert any("count in no hexagon" in s for s in said)
    with pytest.raises(BadNumber, match="no hexagon"):
        D.run_hexagons(pd.DataFrame(index=range(1)), [np.nan], [np.nan],
                       H.Grid.own(107.5), say=_quiet)
