# -*- coding: utf-8 -*-
"""Tool 3c's arithmetic, equipop/gridmerge.py (BACKLOG 548; rulings
R-66 to R-69): layers onto a grid table - one row per cell, a column
per listed class, a real 0 where a cell has none, and the cells that
are new."""
import numpy as np
import pandas as pd
import pytest

from equipop import gridmerge as gm
from equipop.friction import feature_cells

A = 1.0 / 120.0          # WorldPop's 30 arc-seconds


def _table(seed=1, share=0.6, cols=40, rows=30):
    """Points of a degree lattice like tool 3 writes them: gy counts
    DOWN from the top, so latitude falls as gy grows."""
    rng = np.random.default_rng(seed)
    gx, gy = np.meshgrid(np.arange(cols), np.arange(rows))
    gx, gy = gx.ravel(), gy.ravel()
    keep = rng.random(gx.size) < share
    gx, gy = gx[keep], gy[keep]
    lon = 29.0 + (gx + 0.5) * A
    lat = -2.0 - (gy + 0.5) * A
    return lon, lat, gx, gy


# ----------------------------------------------------------------------
# the grid
# ----------------------------------------------------------------------
def test_the_grid_is_read_from_the_points_themselves():
    lon, lat, gx, gy = _table()
    order = np.random.default_rng(2).permutation(lon.size)
    g, i, j = gm.grid_of(lon[order], lat[order])
    assert g.dx == pytest.approx(A, rel=1e-12)
    assert g.dy == pytest.approx(A, rel=1e-12)
    # columns follow gx; rows count UP while gy counts down
    assert np.array_equal(i - i.min(), gx[order] - gx.min())
    assert np.array_equal(j.max() - j, gy[order] - gy.min())
    x, y = g.centre(i, j)
    assert np.abs(x - lon[order]).max() < 1e-9
    assert np.abs(y - lat[order]).max() < 1e-9


def test_a_geodatabase_sized_nudge_does_not_move_a_point_off_its_cell():
    lon, lat, _gx, _gy = _table()
    rng = np.random.default_rng(3)
    g0, i0, j0 = gm.grid_of(lon, lat)
    g, i, j = gm.grid_of(lon + rng.uniform(-5e-10, 5e-10, lon.size),
                         lat + rng.uniform(-5e-10, 5e-10, lat.size))
    assert np.array_equal(i, i0) and np.array_equal(j, j0)
    assert g.dx == pytest.approx(g0.dx, rel=1e-6)


def test_points_that_are_not_a_grid_are_refused():
    lon, lat, _gx, _gy = _table()
    lon = lon.copy()
    lon[5] += 0.3 * A
    with pytest.raises(gm.GridMergeError, match="not on a regular grid"):
        gm.grid_of(lon, lat)


def test_two_rows_in_one_cell_are_refused():
    lon, lat, _gx, _gy = _table()
    with pytest.raises(gm.GridMergeError, match="one row per cell"):
        gm.grid_of(np.append(lon, lon[0]), np.append(lat, lat[0]))


def test_one_column_of_cells_is_refused():
    with pytest.raises(gm.GridMergeError, match="two columns and two"):
        gm.grid_of(np.full(5, 29.0), -2.0 - np.arange(5) * A)


# ----------------------------------------------------------------------
# the classes box and the names
# ----------------------------------------------------------------------
def test_the_classes_box_is_read_in_the_order_typed():
    got = gm.read_classes(" pharmacy, school ,food = cafe + restaurant,")
    assert got == [("pharmacy", ("pharmacy",)), ("school", ("school",)),
                   ("food", ("cafe", "restaurant"))]


@pytest.mark.parametrize("text, says", [
    ("cafe+restaurant", "without a name"),
    ("food=", "is not read"),
    ("=cafe", "is not read"),
    ("school, School", "twice"),
    ("food=cafe+bar, drink=bar", "two places"),
])
def test_the_classes_box_refuses_what_it_cannot_read(text, says):
    with pytest.raises(gm.GridMergeError, match=says):
        gm.read_classes(text)


def test_column_names_are_short_name_underscore_class():
    wanted = gm.read_classes("pharmacy, bus stop, food=cafe+restaurant")
    assert gm.column_names("pois", wanted, ["ppp_2020"]) == [
        "pois_pharmacy", "pois_bus_stop", "pois_food"]
    assert gm.column_names("clinics", [], [], single=True) == ["clinics"]


@pytest.mark.parametrize("short, classes, taken, cap, says", [
    ("", "school", [], None, "short name box is empty"),
    ("2pois", "school", [], None, "cannot start a field name"),
    ("po is", "school", [], None, "cannot start a field name"),
    ("pois", "school", ["POIS_School"], None, "already has a column"),
    ("pois", "bus stop, bus_stop", [], None, "both become the column"),
    ("pois", "pharmacy", [], 10, "at most 10 characters"),
    ("pois", "x=???", [], None, None),          # a name of one's own
    ("pois", "???", [], None, "no letter or digit"),
])
def test_column_names_refuse_and_never_change_a_name(short, classes,
                                                     taken, cap, says):
    wanted = gm.read_classes(classes)
    if says is None:
        assert gm.column_names(short, wanted, taken, cap) == ["pois_x"]
        return
    with pytest.raises(gm.GridMergeError, match=says):
        gm.column_names(short, wanted, taken, cap)


# ----------------------------------------------------------------------
# points
# ----------------------------------------------------------------------
def test_points_are_counted_in_their_cell_per_class():
    lon, lat, _gx, _gy = _table()
    g, i, j = gm.grid_of(lon, lat)
    # three pharmacies in the first table cell, one school in it, one
    # school elsewhere, one cafe nobody asked for
    x0, y0 = g.centre(i[0], j[0])
    x1, y1 = g.centre(i[7], j[7])
    px = [x0 - 0.4 * A, x0, x0 + 0.49 * A, x0, x1, x1]
    py = [y0, y0 + 0.4 * A, y0 - 0.49 * A, y0, y1, y1]
    cls = ["pharmacy"] * 3 + ["school", "school", "cafe"]
    wanted = gm.read_classes("pharmacy, school")
    names = gm.column_names("pois", wanted, [])
    got, facts = gm.charge(g, "point", (px, py), cls, wanted, names)
    assert facts["used"] == {"pois_pharmacy": 3, "pois_school": 2}
    assert facts["not_wanted"] == 1
    got = got.set_index(["i", "j"])
    assert got.loc[(i[0], j[0])].tolist() == [3.0, 1.0]
    assert got.loc[(i[7], j[7])].tolist() == [0.0, 1.0]
    assert len(got) == 2


def test_a_whole_layer_is_one_column_and_present_is_one():
    g = gm.Grid(0.5, 0.5, 1.0, 1.0)
    x, y = [0.2, 0.3, 5.5], [0.2, 0.9, 2.5]
    got, _ = gm.charge(g, "point", (x, y), None, [], ["clinics"])
    assert got.set_index(["i", "j"])["clinics"].to_dict() == {
        (0, 0): 2.0, (5, 2): 1.0}
    got, facts = gm.charge(g, "point", (x, y), None, [], ["clinics"],
                           how="present")
    assert got["clinics"].tolist() == [1.0, 1.0]
    assert facts["unit"] == {"clinics": "1 = present"}


def test_what_lies_outside_the_tables_rectangle_is_left_out_and_counted():
    g = gm.Grid(0.5, 0.5, 1.0, 1.0)
    x, y = [0.5, 3.5, 9.5, -0.5], [0.5, 2.5, 0.5, 0.5]
    got, facts = gm.charge(g, "point", (x, y), None, [], ["n"],
                           inside=(0, 3, 0, 2))
    assert facts["outside"] == 2
    assert got["n"].sum() == 2.0


# ----------------------------------------------------------------------
# lines
# ----------------------------------------------------------------------
def _random_lines(n=200, seed=4):
    rng = np.random.default_rng(seed)
    shapes = []
    for _ in range(n):
        m = int(rng.integers(2, 8))
        start = [rng.uniform(29.0, 29.33), rng.uniform(-2.25, -2.0)]
        shapes.append([(np.cumsum(rng.normal(0, 0.004, (m, 2)), axis=0)
                        + start).tolist()])
    return shapes


def test_cutting_lines_agrees_with_the_barrier_code_cell_by_cell():
    """One cutting rule in two places has to stay one rule (BACKLOG
    120): this module's is held to friction.feature_cells."""
    lon, lat, _gx, _gy = _table()
    g, _i, _j = gm.grid_of(lon, lat)
    shapes = _random_lines()
    unit = gm.Grid(0.5, 0.5, 1.0, 1.0)
    in_cells = []
    ref = {}
    for parts in shapes:
        p = np.asarray(parts[0])
        u, v = g.to_grid(p[:, 0], p[:, 1])
        in_cells.append([list(zip(u, v))])
        for cell, length in feature_cells(
                {"type": "line", "parts": in_cells[-1]}, 1.0).items():
            ref[cell] = ref.get(cell, 0.0) + length
    got, _ = gm.charge(unit, "line", in_cells, None, [], ["m"])
    mine = {(r.i, r.j): r.m for r in got.itertuples()}
    assert set(mine) == set(ref)
    assert max(abs(mine[c] - ref[c]) for c in ref) < 1e-9


def test_the_metres_in_the_cells_add_up_to_the_length_of_the_lines():
    from pyproj import Geod
    lon, lat, _gx, _gy = _table()
    g, _i, _j = gm.grid_of(lon, lat)
    shapes = _random_lines()
    got, facts = gm.charge(g, "line", shapes, None, [], ["roads"],
                           measure=gm.Measure.of("EPSG:4326"))
    geod = Geod(ellps="WGS84")
    true = sum(geod.line_length(np.asarray(s[0])[:, 0],
                                np.asarray(s[0])[:, 1]) for s in shapes)
    assert got["roads"].sum() == pytest.approx(true, rel=1e-9)
    assert facts["unit"] == {"roads": "metres"}
    assert got["roads"].max() < 60_000        # nothing absurd in a cell


def test_a_line_in_a_projection_in_feet_is_still_metres():
    g = gm.Grid(500.0, 500.0, 1000.0, 1000.0)
    line = [[[(0.0, 100.0), (2500.0, 100.0)]]]
    got, _ = gm.charge(g, "line", line, None, [], ["m"],
                       measure=gm.Measure.of("EPSG:2263"))  # US feet
    foot = 1200.0 / 3937.0
    assert got.sort_values("i")["m"].tolist() == pytest.approx(
        [1000 * foot, 1000 * foot, 500 * foot])


def test_a_line_along_a_cell_edge_is_counted_once():
    g = gm.Grid(0.5, 0.5, 1.0, 1.0)
    got, _ = gm.charge(g, "line", [[[(1.0, 0.2), (1.0, 0.8)]]], None,
                       [], ["m"])
    assert got[["i", "j"]].values.tolist() == [[1, 0]]
    assert got["m"].tolist() == pytest.approx([0.6])


def test_present_and_midpoint_for_lines():
    g = gm.Grid(0.5, 0.5, 1.0, 1.0)
    line = [[[(0.5, 0.5), (3.5, 0.5)]]]          # through four cells
    got, _ = gm.charge(g, "line", line, None, [], ["m"], how="present")
    assert got["m"].tolist() == [1.0, 1.0, 1.0, 1.0]
    got, _ = gm.charge(g, "line", line, None, [], ["m"], how="count")
    assert got[["i", "j", "m"]].values.tolist() == [[2, 0, 1.0]]


# ----------------------------------------------------------------------
# areas
# ----------------------------------------------------------------------
def _square(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def test_an_area_gives_the_share_of_each_cell_it_covers():
    g = gm.Grid(0.5, 0.5, 1.0, 1.0)
    area = [[[_square(0.5, 0.0, 2.0, 1.0)]]]       # half, whole
    got, facts = gm.charge(g, "polygon", area, None, [], ["forest"])
    assert got.sort_values("i")["forest"].tolist() == pytest.approx(
        [0.5, 1.0])
    assert facts["unit"] == {"forest": "share of the cell, 0 to 1"}


def test_a_hole_is_not_covered_and_overlaps_stop_at_the_whole_cell():
    g = gm.Grid(0.5, 0.5, 1.0, 1.0)
    holed = [[[_square(0, 0, 1, 1), _square(0.25, 0.25, 0.75, 0.75)]]]
    got, _ = gm.charge(g, "polygon", holed, None, [], ["a"])
    assert got["a"].tolist() == pytest.approx([0.75])
    twice = [[[_square(0, 0, 1, 1)]], [[_square(0, 0, 1, 0.5)]]]
    got, _ = gm.charge(g, "polygon", twice, None, [], ["a"])
    assert got["a"].tolist() == [1.0]


def test_areas_counted_by_midpoint_and_as_present():
    g = gm.Grid(0.5, 0.5, 1.0, 1.0)
    houses = [[[_square(0.1, 0.1, 0.3, 0.3)]],
              [[_square(0.6, 0.6, 1.2, 0.9)]],     # midpoint in cell 0
              [[_square(2.2, 0.2, 2.4, 0.4)]]]
    got, _ = gm.charge(g, "polygon", houses, None, [], ["b"],
                       how="count")
    assert got.set_index(["i", "j"])["b"].to_dict() == {
        (0, 0): 2.0, (2, 0): 1.0}
    got, _ = gm.charge(g, "polygon", houses, None, [], ["b"],
                       how="present")
    assert got.set_index(["i", "j"])["b"].to_dict() == {
        (0, 0): 1.0, (1, 0): 1.0, (2, 0): 1.0}


def test_a_degree_grid_gives_shares_too():
    lon, lat, _gx, _gy = _table()
    g, i, j = gm.grid_of(lon, lat)
    x, y = g.centre(i[0], j[0])
    h = A / 2
    area = [[[_square(x - h, y - h, x, y + h)]]]   # the cell's west half
    got, _ = gm.charge(g, "polygon", area, None, [], ["w"])
    assert got[["i", "j"]].values.tolist() == [[i[0], j[0]]]
    assert got["w"].tolist() == pytest.approx([0.5])


# ----------------------------------------------------------------------
# against the table: zeros, and the cells that are new
# ----------------------------------------------------------------------
def test_every_cell_with_people_or_a_feature_is_a_row_with_real_zeros():
    lon, lat, gx, gy = _table()
    g, i, j = gm.grid_of(lon, lat)
    have = set(zip(i.tolist(), j.tolist()))
    empty = next((a, b) for a in range(i.min(), i.max() + 1)
                 for b in range(j.min(), j.max() + 1)
                 if (a, b) not in have)
    ex, ey = g.centre(*empty)
    x0, y0 = g.centre(i[3], j[3])
    wanted = gm.read_classes("school")
    names = gm.column_names("pois", wanted, [])
    charged, _ = gm.charge(g, "point", ([x0, x0, ex], [y0, y0, ey]),
                           ["school"] * 3, wanted, names)
    m = gm.merge(g, i, j, charged, names)
    old = m.old["pois_school"]
    assert old.shape == lon.shape
    assert old[3] == 2.0 and old.sum() == 2.0       # 0 everywhere else
    assert (m.new_i.tolist(), m.new_j.tolist()) == ([empty[0]],
                                                    [empty[1]])
    assert m.new["pois_school"].tolist() == [1.0]
    assert m.new_x[0] == pytest.approx(ex) and \
        m.new_y[0] == pytest.approx(ey)

    pop = np.random.default_rng(5).uniform(1, 900, lon.size)
    cols = {"CellId": np.arange(lon.size, dtype=float),
            "gx": gx.astype(float), "gy": gy.astype(float),
            "lon": lon, "ppp_2020": pop,
            "iso3": np.full(lon.size, "BDI", object)}
    new, said = gm.continue_columns(cols, i, j, m.new_i, m.new_j)
    assert new["ppp_2020"].tolist() == [0.0]         # nobody counted
    assert new["CellId"].tolist() == [float(lon.size)]
    # gx and gy go on in step with the grid - gy the other way round
    assert new["gx"].tolist() == [float(gx.min() + empty[0] - i.min())]
    assert new["gy"].tolist() == [float(gy.min() + j.max() - empty[1])]
    assert new["lon"][0] == pytest.approx(ex)
    assert new["iso3"].tolist() == [""]
    assert said == {"CellId": "numbered on",
                    "gx": "in step with the grid",
                    "gy": "in step with the grid",
                    "lon": "in step with the grid",
                    "ppp_2020": "0", "iso3": "empty"}


def test_a_number_that_only_looks_like_a_position_is_not_continued():
    lon, lat, _gx, _gy = _table()
    g, i, j = gm.grid_of(lon, lat)
    wobble = 3.0 * i + 1.0
    wobble[10] += 0.5                     # one row off the line
    new, said = gm.continue_columns(
        {"almost": wobble, "flat": np.full(lon.size, 7.0),
         "hole": np.where(np.arange(lon.size) == 2, np.nan, 1.0 * j)},
        i, j, np.array([i.max()]), np.array([j.max()]))
    assert said == {"almost": "0", "flat": "0", "hole": "0"}
    assert all(v.tolist() == [0.0] for v in new.values())
