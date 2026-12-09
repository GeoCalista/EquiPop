# -*- coding: utf-8 -*-
"""Tool 3c, layers onto the population grid (BACKLOG 548; rulings R-66
to R-69): the shared door half, and both GIS doors writing its numbers
INTO the grid table.

The little country used throughout, in degrees. Cells are 0.01 across;
column 0 is centred on 30.005 E, row 0 (the top one, as tool 3 counts)
on 2.995 S. Five cells have people:

    gx gy   people
     0  0     10      c0
     1  0     20      c1
     2  0     30      c2
     0  1     40      c3
     2  2     50      c4

The points of interest, by hand:
    two pharmacies and a school in c0, a school in c2, a cafe in c1,
    a pharmacy in the EMPTY cell gx 1, gy 1 (inside the table's
    rectangle), and a school far outside it.
So, for "pharmacy, school" (R-66, R-67, R-68):
    pois_pharmacy  c0 2, others 0;  a NEW row (1, 1) with 1
    pois_school    c0 1, c2 1, others 0; the new row 0
    the cafe is in no column; the school outside is left out.
"""
import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "qgis"))

import qgis_stub                                         # noqa: E402
qgis_stub.install()

from qgis.core import QgsProcessingFeedback              # noqa: E402

from equipop.doors import griddoor as D                  # noqa: E402
from equipop.gridmerge import GridMergeError             # noqa: E402

A = 0.01
QUIET = dict(say=lambda *a: None, warn=lambda *a: None)


def _xy(gx, gy):
    return 30.0 + (gx + 0.5) * A, -2.99 - (gy + 0.5) * A + A / 2 - A / 2


def _table():
    gx = np.array([0, 1, 2, 0, 2])
    gy = np.array([0, 0, 0, 1, 2])
    x, y = _xy(gx, gy)
    return pd.DataFrame({"x": x, "y": y, "CellId": np.arange(5),
                         "gx": gx.astype(float), "gy": gy.astype(float),
                         "ppp_2020": [10.0, 20, 30, 40, 50],
                         "iso3": ["BDI"] * 5})


def _pois():
    """x, y, class - see the docstring."""
    def at(gx, gy, dx=0.0, dy=0.0):
        x, y = _xy(gx, gy)
        return x + dx * A, y + dy * A
    rows = [at(0, 0, -0.3, 0.2) + ("pharmacy",),
            at(0, 0, 0.4, -0.4) + ("pharmacy",),
            at(0, 0, 0.0, 0.0) + ("school",),
            at(2, 0, 0.1, 0.1) + ("school",),
            at(1, 0, 0.2, 0.2) + ("cafe",),
            at(1, 1, 0.0, 0.3) + ("pharmacy",),
            at(40, 40) + ("school",)]
    return pd.DataFrame(rows, columns=["x", "y", "fclass"])


def _columns(t):
    return {c: (t[c].to_numpy(float) if c != "iso3"
                else t[c].to_numpy(object))
            for c in t.columns if c not in ("x", "y")}


def _shared(classes="pharmacy, school", short="pois", how="auto",
            table=None, said=None):
    t = _table() if table is None else table
    p = _pois()
    pl = D.plan("fclass", classes, short, list(_columns(t)))
    counts = p.fclass.value_counts().to_dict()
    D.check_found(pl, counts, "fclass")
    keep = p[[pl.wants(c) for c in p.fclass]]
    kw = dict(QUIET)
    if said is not None:
        kw = dict(say=said.append, warn=said.append)
    return t, D.run(pl, t.x, t.y, _columns(t), "point",
                    (keep.x.to_numpy(), keep.y.to_numpy()),
                    keep.fclass.tolist(), how=how, crs="EPSG:4326",
                    counts=counts, **kw)


# --------------------------------------------------- the shared half
def test_one_row_per_cell_with_zeros_and_the_cell_that_is_new():
    """R-66, R-67. BROKEN WITH: a left join that drops the pharmacy
    where nobody lives; an empty value instead of 0."""
    said = []
    t, res = _shared(said=said)
    assert res.names == ["pois_pharmacy", "pois_school"]
    assert res.old["pois_pharmacy"].tolist() == [2.0, 0, 0, 0, 0]
    assert res.old["pois_school"].tolist() == [1.0, 0, 1, 0, 0]
    nx, ny = _xy(1, 1)
    assert res.new_x.tolist() == pytest.approx([nx])
    assert res.new_y.tolist() == pytest.approx([ny])
    assert res.rows["pois_pharmacy"].tolist() == [1.0]
    assert res.rows["pois_school"].tolist() == [0.0]
    # the table's own columns in the new row
    assert res.rows["ppp_2020"].tolist() == [0.0]
    assert res.rows["CellId"].tolist() == [5.0]
    assert (res.rows["gx"].tolist(), res.rows["gy"].tolist()) == ([1.0],
                                                                  [1.0])
    assert res.rows["iso3"].tolist() == [""]
    text = " ".join(said)
    assert "1 cells got a NEW ROW" in text
    assert "1 points lie outside the rectangle" in text
    assert "1 points of other classes" in text
    assert "the table's own numbers - ppp_2020 - are 0" in text


def test_only_the_classes_listed_become_columns():
    """R-68. BROKEN WITH: a column per class found (the cafe)."""
    _t, res = _shared("school")
    assert res.names == ["pois_school"]
    _t, res = _shared("care=pharmacy+school, cafe")
    assert res.names == ["pois_care", "pois_cafe"]
    assert res.old["pois_care"].tolist() == [3.0, 0, 1, 0, 0]
    assert res.old["pois_cafe"].tolist() == [0.0, 1, 0, 0, 0]


def test_an_empty_classes_box_is_refused_with_what_the_layer_holds():
    with pytest.raises(GridMergeError) as e:
        _shared("")
    assert "classes box is empty" in str(e.value)
    assert "pharmacy (3), school (3), cafe (1)" in str(e.value)


def test_a_class_the_layer_does_not_hold_is_refused_not_zeroed():
    with pytest.raises(GridMergeError, match="'Pharmacy'.*does not "
                                             "hold"):
        _shared("Pharmacy, school")


def test_a_second_layer_adds_columns_and_leaves_the_old_alone():
    """R-69. BROKEN WITH: a taken name silently replaced."""
    t, res = _shared()
    t2 = pd.concat([t, pd.DataFrame({
        "x": res.new_x, "y": res.new_y,
        **{c: res.rows[c] for c in _columns(t)}})], ignore_index=True)
    for n in res.names:
        t2[n] = np.concatenate([res.old[n], res.rows[n]])
    with pytest.raises(GridMergeError, match="already has columns "
                                             "'pois_pharmacy', "
                                             "'pois_school'"):
        _shared(table=t2)
    t3, again = _shared("school, cafe", short="osm", table=t2)
    assert again.names == ["osm_school", "osm_cafe"]
    assert again.old["osm_school"].tolist() == [1.0, 0, 1, 0, 0, 0]
    assert len(again.new_x) == 0            # the cell is in the table now
    assert t3["pois_pharmacy"].tolist() == [2.0, 0, 0, 0, 0, 1]


def test_count_and_present_and_the_layer_whole():
    _t, res = _shared(how="present")
    assert res.old["pois_pharmacy"].tolist() == [1.0, 0, 0, 0, 0]
    t = _table()
    p = _pois()
    pl = D.plan("", "", "pois", list(_columns(t)))
    assert pl.single and pl.names == ["pois"] and pl.wants("anything")
    res = D.run(pl, t.x, t.y, _columns(t), "point",
                (p.x.to_numpy(), p.y.to_numpy()), None, **QUIET)
    assert res.old["pois"].tolist() == [3.0, 1, 1, 0, 0]


@pytest.mark.parametrize("boxes, words", [
    (("", "school", "pois"), "no class field is chosen"),
    (("fclass", "school", ""), "short name box is empty"),
    (("fclass", "a+b", "pois"), "without a name"),
    (("fclass", "school", "my pois"), "cannot start a field name"),
])
def test_boxes_that_contradict_each_other_are_refused(boxes, words):
    assert words in D.box_problem(*boxes)
    with pytest.raises(GridMergeError, match=words):
        D.plan(*boxes, taken=[])


def test_the_boxes_read_as_typed():
    assert D.box_problem("fclass", "school, food=cafe+bar", "pois") is None
    assert D.box_problem("fclass", "", "pois") is None   # asks for the list
    assert [D.how_of(v) for v in (0, 2, "count", D.HOW_LABELS[1], "",
                                  None)] == [
        "auto", "present", "count", "count", "auto", "auto"]
    with pytest.raises(GridMergeError, match="not one of its choices"):
        D.how_of("something else")
    assert [D.class_text(v) for v in (None, float("nan"), 7.0, 7.5,
                                      " bar ", 12)] == [
        "", "", "7", "7.5", "bar", "12"]


def test_the_list_of_classes_names_the_features_without_one():
    text = D.found_text({"school": 2, "": 5, "bar": 2, "x": 1}, limit=3)
    assert text == "[no class] (5), bar (2), school (2), and 1 more"


def test_a_table_in_metres_says_its_cells_in_metres():
    t = pd.DataFrame({"x": [500.0, 1500, 500], "y": [500.0, 500, 1500],
                      "pop": [1.0, 2, 3]})
    said = []
    pl = D.plan("", "", "roads", ["pop"])
    res = D.run(pl, t.x, t.y, {"pop": t["pop"].to_numpy()}, "line",
                [[[(0.0, 100.0), (2500.0, 100.0)]]], None,
                crs="EPSG:3006", say=said.append, warn=said.append)
    assert res.old["roads"].tolist() == [1000.0, 1000.0, 0.0]
    assert "each 1,000 by 1,000 m" in said[0]
    assert any("reach outside the rectangle" in s for s in said)
    assert any("roads: 1 lines (all of it) -> 2 cells; metres of line"
               in s for s in said)


# ------------------------------------------------------------ QGIS
def _qgis(layer=None, source=None, **extra):
    from equipop_qgis.alg_gridlayers import GridLayers
    alg = GridLayers()
    alg.initAlgorithm()
    layer = layer if layer is not None else qgis_stub.FakeVectorLayer(
        _table())
    source = source if source is not None else qgis_stub._Source(
        _pois(), crs="EPSG:4326", name="pois")
    p = {"gridtable": layer, "gridlayer": source, "gridclass": "fclass",
         "gridclasses": "pharmacy, school", "gridname": "pois",
         "gridhow": 0}
    p.update(extra)
    return alg, p, layer


def test_qgis_writes_the_shared_numbers_into_the_table_itself():
    alg, p, layer = _qgis()
    fb = QgsProcessingFeedback()
    out = alg.processAlgorithm(p, None, fb)
    assert out == {"OUTPUT": layer.id()}
    got = layer.to_frame()
    _t, want = _shared()
    assert got.columns.tolist() == ["x", "y", "CellId", "gx", "gy",
                                    "ppp_2020", "iso3", "pois_pharmacy",
                                    "pois_school"]
    assert got.pois_pharmacy.tolist() == [2.0, 0, 0, 0, 0, 1]
    assert got.pois_school.tolist() == [1.0, 0, 1, 0, 0, 0]
    new = got.iloc[5]
    assert (new.x, new.y) == pytest.approx(
        (want.new_x[0], want.new_y[0]))
    assert (new.gx, new.gy, new.ppp_2020) == (1.0, 1.0, 0.0)
    raw = dict(zip(layer.fields().names(), layer._rows[5]["attrs"]))
    assert raw["CellId"] == 5 and isinstance(raw["CellId"], int)
    assert raw["iso3"] is None                # no text is NULL, not ""
    assert got.ppp_2020.tolist()[:5] == [10.0, 20, 30, 40, 50]
    # the layer's own view was refreshed, and the map told to redraw
    assert layer.fields().names()[-2:] == ["pois_pharmacy",
                                           "pois_school"]
    assert layer.repaints == 1 and layer.reloads == 1
    assert layer.calls == ["addAttributes", "changeAttributeValues",
                           "addFeatures"]


def test_qgis_adds_roads_in_metres_to_the_same_table():
    """R-69 through the door, and R-68's metres on a degree grid."""
    from pyproj import Geod
    alg, p, layer = _qgis()
    alg.processAlgorithm(p, None, QgsProcessingFeedback())
    x0, y0 = _xy(0, 0)
    x2, _ = _xy(2, 0)
    roads = qgis_stub._ShapeSource(
        [([[(x0, y0), (x2, y0)]], {"fclass": "primary"}),
         ([[(x0, y0), (x0, y0 - A)]], {"fclass": "track"})],
        [("fclass", False)], kind="line", crs="EPSG:4326")
    alg, p, _ = _qgis(layer=layer, source=roads, gridclasses="primary",
                      gridname="roads")
    alg.processAlgorithm(p, None, QgsProcessingFeedback())
    got = layer.to_frame()
    true = Geod(ellps="WGS84").line_length([x0, x2], [y0, y0])
    assert got.roads_primary.sum() == pytest.approx(true, rel=1e-9)
    assert got.roads_primary.tolist()[:3] == pytest.approx(
        [true / 4, true / 2, true / 4], rel=1e-6)
    assert got.roads_primary.tolist()[3:] == [0.0, 0.0, 0.0]
    assert got.pois_pharmacy.tolist() == [2.0, 0, 0, 0, 0, 1]   # kept
    assert len(got) == 6


@pytest.mark.parametrize("extra, words", [
    (dict(gridclasses=""), "pharmacy \\(3\\), school \\(3\\), cafe"),
    (dict(gridclasses="hospital"), "'hospital'.*does not hold"),
    (dict(gridname="ppp"), None),
    (dict(gridclass="", gridclasses="", gridname="ppp_2020"),
     "already has a column 'ppp_2020'"),
])
def test_qgis_refusals_leave_the_table_as_it_was(extra, words):
    from qgis.core import QgsProcessingException
    alg, p, layer = _qgis(**extra)
    before = layer.to_frame()
    if words is None:                       # a free name: it runs
        alg.processAlgorithm(p, None, QgsProcessingFeedback())
        assert "ppp_school" in layer.to_frame().columns
        return
    with pytest.raises(QgsProcessingException, match=words):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())
    pd.testing.assert_frame_equal(layer.to_frame(), before)
    assert layer.calls == []


def test_qgis_refuses_a_table_that_is_being_edited_or_is_not_points():
    from qgis.core import QgsProcessingException
    layer = qgis_stub.FakeVectorLayer(_table(), editable=True)
    alg, p, _ = _qgis(layer=layer)
    with pytest.raises(QgsProcessingException, match="being edited"):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())
    # a feature SOURCE is not a layer the tool can write into
    alg, p, _ = _qgis()
    p["gridtable"] = qgis_stub.source_from(_table(), crs="EPSG:4326")
    with pytest.raises(QgsProcessingException, match="Box 1"):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())


def test_qgis_a_shapefile_table_refuses_names_it_would_cut():
    from qgis.core import QgsProcessingException
    layer = qgis_stub.FakeVectorLayer(_table(), storage="ESRI Shapefile")
    alg, p, _ = _qgis(layer=layer)
    with pytest.raises(QgsProcessingException,
                       match="at most 10 characters"):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())
    assert layer.calls == []
    alg, p, _ = _qgis(layer=layer, gridclasses="ph=pharmacy",
                      gridname="poi")
    alg.processAlgorithm(p, None, QgsProcessingFeedback())
    assert layer.to_frame().poi_ph.tolist() == [2.0, 0, 0, 0, 0, 1]


@pytest.mark.parametrize("knob, calls, words", [
    ("can_add_fields", ["addAttributes"], "does not take new columns"),
    ("refuse_values", ["addAttributes", "changeAttributeValues",
                       "deleteAttributes"], "could not write"),
    ("refuse_rows", ["addAttributes", "changeAttributeValues",
                     "addFeatures", "deleteAttributes"],
     "could not add the 1 new rows"),
])
def test_qgis_a_write_that_fails_takes_the_new_columns_away(knob, calls,
                                                            words):
    """BROKEN WITH: the columns left half-filled after a failure."""
    from qgis.core import QgsProcessingException
    alg, p, layer = _qgis()
    setattr(layer, knob, knob != "can_add_fields")
    before = layer.to_frame()
    with pytest.raises(QgsProcessingException, match=words):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())
    assert layer.calls == calls
    pd.testing.assert_frame_equal(layer.to_frame(), before)
    assert layer.fields().names() == ["CellId", "gx", "gy", "ppp_2020",
                                      "iso3"]


def test_qgis_leaves_a_geopackage_s_own_row_number_to_the_format():
    """A GeoPackage's fid is a field in QGIS. BROKEN WITH: 0 written
    as the fid of every new row - the format refuses the second."""
    t = _table()
    t.insert(2, "fid", np.arange(1, 6))
    layer = qgis_stub.FakeVectorLayer(t, pk=("fid",))
    pois = _pois()
    x, y = _xy(1, 2)                         # a second empty cell
    pois.loc[len(pois)] = [x, y, "school"]
    said = QgsProcessingFeedback()
    alg, p, _ = _qgis(layer=layer, source=qgis_stub.source_from(
        pois, crs="EPSG:4326"))
    alg.processAlgorithm(p, None, said)
    got = layer.to_frame()
    assert got.fid.tolist() == [1, 2, 3, 4, 5, 6, 7]
    # the new rows come south to north: (1, 2) with the school first
    assert got.pois_school.tolist() == [1.0, 0, 1, 0, 0, 1, 0]
    assert got.pois_pharmacy.tolist() == [2.0, 0, 0, 0, 0, 0, 1]
    assert not any("fid" in m for m in said.info)


def test_qgis_places_a_layer_from_another_system_in_the_table_s():
    fb = QgsProcessingFeedback()
    alg, p, layer = _qgis(source=qgis_stub.source_from(
        _pois(), crs="EPSG:32735"))
    alg.processAlgorithm(p, None, fb)
    assert any("placed in the table's system (EPSG:4326)" in m
               for m in fb.info)
    assert layer.to_frame().pois_pharmacy.tolist() == [2.0, 0, 0, 0, 0, 1]


def test_qgis_says_a_temporary_table_must_be_saved():
    fb = QgsProcessingFeedback()
    alg, p, layer = _qgis(layer=qgis_stub.FakeVectorLayer(
        _table(), storage="Memory storage"))
    alg.processAlgorithm(p, None, fb)
    assert any("TEMPORARY layer" in m for m in fb.warnings)


def test_qgis_refuses_a_box_while_the_dialog_is_open():
    alg, p, _ = _qgis(gridclass="")
    ok, text = alg.checkParameterValues(p, None)
    assert not ok and "no class field is chosen" in text
    alg, p, _ = _qgis()
    assert alg.checkParameterValues(p, None)[0]


def test_qgis_writes_its_choices_down_as_the_shared_ones():
    from equipop_qgis.alg_gridlayers import GridLayers
    from equipop.doors.help import HELP, LABELS
    from equipop.doors.toolset import EXTENDED, GROUPS, WITHHELD
    assert GridLayers.HOW_LABELS == D.HOW_LABELS
    assert GridLayers.EQP_LABEL == LABELS["GridLayers"]
    assert GridLayers.EQP_GROUP == GROUPS["GridLayers"]
    # withheld from 1.70.0 (John, 9 December 2026); EXTENDED again
    # the day it comes back
    assert "GridLayers" in WITHHELD and "GridLayers" not in EXTENDED
    alg = GridLayers()
    alg.initAlgorithm()
    q = {x.name() for x in alg.parameterDefinitions()}
    assert not [n for n in q if n not in HELP]
    # on the main thread: it writes into a layer the project holds
    from qgis.core import Qgis
    assert alg.flags() & Qgis.ProcessingAlgorithmFlag.NoThreading


# ------------------------------------------------------------- Pro
def _pro(pois=None):
    from test_arcgis_stub import _install_fake_arcpy, _load_pyt, _Messages
    t = _table()
    grid = pd.DataFrame({"OBJECTID": np.arange(11, 16), "SHAPE@X": t.x,
                         "SHAPE@Y": t.y, "CellId": t.CellId.astype(float),
                         "gx": t.gx, "gy": t.gy, "ppp_2020": t.ppp_2020,
                         "iso3": t.iso3})
    p = _pois() if pois is None else pois
    state = _install_fake_arcpy(grid)
    state["layers"] = {"pois": pd.DataFrame({
        "OBJECTID": np.arange(1, len(p) + 1), "SHAPE@X": p.x,
        "SHAPE@Y": p.y, "fclass": p.fclass})}
    state["crs_codes"] = {"grid": 4326, "pois": 4326, "roads": 4326}
    state["crs_types"] = {k: "Geographic" for k in ("grid", "pois",
                                                    "roads")}
    return _load_pyt(), state, _Messages()


def _pro_run(tool, msg, **extra):
    vals = {"gridtable": "grid", "gridlayer": "pois",
            "gridclass": "fclass", "gridclasses": "pharmacy, school",
            "gridname": "pois", "gridhow": D.HOW_LABELS[0]}
    vals.update(extra)
    ps = tool.getParameterInfo()
    for p in ps:
        if p.name in vals:
            p.value = vals[p.name]
    tool.execute(ps, msg)
    return ps


def test_pro_writes_the_shared_numbers_into_the_table_itself():
    pyt, state, msg = _pro()
    _pro_run(pyt.GridLayers(), msg)
    got = state["table"]
    _t, want = _shared()
    assert got.columns.tolist() == ["OBJECTID", "SHAPE@X", "SHAPE@Y",
                                    "CellId", "gx", "gy", "ppp_2020",
                                    "iso3", "pois_pharmacy",
                                    "pois_school"]
    assert got.pois_pharmacy.tolist() == [2.0, 0, 0, 0, 0, 1]
    assert got.pois_school.tolist() == [1.0, 0, 1, 0, 0, 0]
    new = got.iloc[5]
    assert new.OBJECTID == 16                 # the table's own next id
    assert (new["SHAPE@X"], new["SHAPE@Y"]) == pytest.approx(
        (want.new_x[0], want.new_y[0]))
    assert (new.CellId, new.gx, new.gy, new.ppp_2020) == (5, 1.0, 1.0, 0)
    assert state["inserted"][0]["iso3"] is None      # NULL, not ""
    assert got.ppp_2020.tolist()[:5] == [10.0, 20, 30, 40, 50]
    text = " ".join(msg.log)
    assert "Written into the table itself: 2 new columns" in text
    assert "1 cells got a NEW ROW" in text


def test_pro_adds_roads_in_metres_to_the_same_table():
    from pyproj import Geod
    from test_arcgis_stub import _geom
    pyt, state, msg = _pro()
    _pro_run(pyt.GridLayers(), msg)
    x0, y0 = _xy(0, 0)
    x2, _ = _xy(2, 0)
    state["shape_types"] = {"roads": "Polyline"}
    state["geom_layers"] = {"roads": [
        (_geom([[(x0, y0), (x2, y0)]]), "primary"),
        (_geom([[(x0, y0), (x0, y0 - A)]]), "track")]}
    _pro_run(pyt.GridLayers(), msg, gridlayer="roads",
             gridclasses="primary", gridname="roads")
    got = state["table"]
    true = Geod(ellps="WGS84").line_length([x0, x2], [y0, y0])
    assert got.roads_primary.sum() == pytest.approx(true, rel=1e-9)
    assert got.roads_primary.tolist()[3:] == [0.0, 0.0, 0.0]
    assert got.pois_pharmacy.tolist() == [2.0, 0, 0, 0, 0, 1]
    assert any("1 lines of other classes" in m for m in msg.log)


@pytest.mark.parametrize("extra, words", [
    (dict(gridclasses=""), "pharmacy \\(3\\), school \\(3\\), cafe"),
    (dict(gridclasses="hospital"), "'hospital'.*does not hold"),
    (dict(gridclass=None, gridclasses=None, gridname="PPP_2020"),
     "already has a column 'ppp_2020'"),
    (dict(gridhow="something else"), "not one of its choices"),
])
def test_pro_refusals_leave_the_table_as_it_was(extra, words):
    pyt, state, msg = _pro()
    before = state["table"].copy()
    with pytest.raises(Exception, match=words):
        _pro_run(pyt.GridLayers(), msg, **extra)
    pd.testing.assert_frame_equal(state["table"], before)


def test_pro_a_failed_write_takes_its_rows_and_columns_away():
    """BROKEN WITH: 'nothing was changed' said over a table that kept
    one of two new rows and both new columns."""
    pois = _pois()
    x, y = _xy(1, 2)
    pois.loc[len(pois)] = [x, y, "school"]          # two new cells
    pyt, state, msg = _pro(pois)
    before = state["table"].copy()
    state["fail_insert_at"] = 2
    with pytest.raises(Exception, match="add the new rows"):
        _pro_run(pyt.GridLayers(), msg)
    assert len(state["inserted"]) == 1              # one got in, then out
    pd.testing.assert_frame_equal(
        state["table"].reset_index(drop=True), before, check_dtype=False)


def test_pro_a_shapefile_table_refuses_names_it_would_cut():
    pyt, state, msg = _pro()
    state["catalog_paths"] = {"grid": "C:/data/grid.shp"}
    with pytest.raises(Exception, match="at most 10 characters"):
        _pro_run(pyt.GridLayers(), msg)
    assert "pois_pharmacy" not in state["table"].columns


def test_pro_refuses_a_box_on_the_box():
    pyt, state, msg = _pro()
    tool = pyt.GridLayers()
    ps = tool.getParameterInfo()
    pm = {p.name: p for p in ps}
    pm["gridclasses"].value = "school"
    pm["gridname"].value = "pois"
    tool.updateMessages(ps)
    assert "no class field is chosen" in pm["gridclass"].messages[0][1]
    for p in ps:
        p.clearMessage()
    pm["gridclass"].value = "fclass"
    pm["gridname"].value = "my pois"
    tool.updateMessages(ps)
    assert "cannot start a field name" in pm["gridname"].messages[0][1]
    assert not pm["gridclass"].messages


def test_both_doors_have_the_same_boxes_and_help():
    from equipop_qgis.alg_gridlayers import GridLayers
    from equipop.doors.help import HELP, LABELS
    alg = GridLayers()
    alg.initAlgorithm()
    q = {x.name() for x in alg.parameterDefinitions()}
    pyt, _, _ = _pro()
    tool = pyt.GridLayers()
    assert q == {p.name for p in tool.getParameterInfo()}
    assert tool.label == LABELS["GridLayers"] == alg.displayName()
    how = {p.name: p for p in tool.getParameterInfo()}["gridhow"]
    assert tuple(how.filter.list) == D.HOW_LABELS == GridLayers.HOW_LABELS
    assert not [n for n in q if n not in HELP]
    # and, withheld from 1.70.0 (John, 9 December 2026: "leave the 3c
    # out for now"), neither toolbox lists it
    from equipop_qgis.provider import EquipopProvider
    prov = EquipopProvider()
    prov.loadAlgorithms()
    assert GridLayers not in [type(a) for a in prov.algorithms()]
    assert pyt.GridLayers not in pyt.Toolbox().all_tools


def test_both_doors_write_the_same_table():
    alg, p, layer = _qgis()
    alg.processAlgorithm(p, None, QgsProcessingFeedback())
    q = layer.to_frame()
    pyt, state, msg = _pro()
    _pro_run(pyt.GridLayers(), msg)
    a = state["table"]
    for c in ("CellId", "gx", "gy", "ppp_2020", "pois_pharmacy",
              "pois_school"):
        assert q[c].astype(float).tolist() == a[c].astype(float).tolist()
    assert q.x.tolist() == pytest.approx(a["SHAPE@X"].tolist())
    assert q.y.tolist() == pytest.approx(a["SHAPE@Y"].tolist())
