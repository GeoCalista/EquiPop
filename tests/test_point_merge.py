# -*- coding: utf-8 -*-
"""Tool 3d, point layers into one layer (BACKLOG 549; rulings R-70 to
R-74): the shared half, equipop/pointmerge.py, and both GIS doors
writing its table.

John, 7 December 2026: "Let us start with points only, and these may be
of different projection and type, but when you merge them they all
become one layer - in this layer - the missing fields renders a 0".

The example he was shown and said yes to, used throughout:

    population points          places from OpenStreetMap
    x        y        people   x        y        fclass    name
    18.0042  59.3292  412      18.0071  59.3312  pharmacy  Apoteket
    18.0125  59.3292   37

    the result (R-70: one row per point; R-73: 0 and empty; R-74: the
    column `layer`):
    layer  population  fclass    name
    pop    412                   ...
    pop     37
    poi      0         pharmacy  Apoteket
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

from equipop import pointmerge as M                      # noqa: E402


def _pop():
    """Population points. `name` and `id` are in the places too."""
    return pd.DataFrame({"x": [18.0042, 18.0125], "y": [59.3292, 59.3292],
                         "population": [412.0, 37.0],
                         "name": ["cell a", "cell b"], "id": [1, 2]})


def _poi():
    return pd.DataFrame({"x": [18.0071], "y": [59.3312],
                         "fclass": ["pharmacy"], "name": ["Apoteket"],
                         "id": [77], "code": [2101]})


POP = [("population", "num"), ("name", "text"), ("id", "int")]
POI = [("fclass", "text"), ("name", "text"), ("id", "int"),
       ("code", "int")]
#: the result's columns for the example, in order
COLUMNS = ["layer", "population", "pop_name", "pop_id", "fclass",
           "poi_name", "poi_id", "code"]


# ----------------------------------------------------------------------
# the shared half
# ----------------------------------------------------------------------
def test_the_columns_are_all_the_layers_fields_together():
    """R-70 and R-74: a field only one layer has keeps its name; one
    that two layers have gets its layer's short name in front in
    both."""
    pl = M.plan([POP, POI], ["pop", "poi"])
    assert pl.names() == COLUMNS
    assert pl.kinds() == ["text", "num", "text", "int", "text", "text",
                          "int", "int"]
    assert pl.picks(0) == ["population", "name", "id", None, None, None,
                           None]
    assert pl.picks(1) == [None, None, None, "fclass", "name", "id",
                           "code"]
    assert dict(pl.renamed) == {"name": ("pop_name", "poi_name"),
                                "id": ("pop_id", "poi_id")}


def test_a_missing_number_is_0_and_a_missing_text_is_empty():
    """R-73, John: "the missing fields renders a 0"; and of a text,
    "good point . should be empty"."""
    pl = M.plan([POP, POI], ["pop", "poi"])
    fills = dict(zip(pl.names()[1:], pl.fills()))
    assert fills["population"] == 0.0 and isinstance(
        fills["population"], float)
    assert fills["code"] == 0 and isinstance(fills["code"], int)
    assert fills["fclass"] == "" and fills["pop_name"] == ""
    # a date has no zero
    pl = M.plan([POP + [("built", "date")], POI], ["pop", "poi"])
    assert dict(zip(pl.names()[1:], pl.fills()))["built"] is None


def test_names_that_differ_only_in_capitals_are_one_name():
    pl = M.plan([[("Name", "text")], [("name", "text")]], ["a", "b"])
    assert pl.names() == ["layer", "a_Name", "b_name"]
    with pytest.raises(M.MergeError, match="differ only in their"):
        M.plan([[("Name", "text"), ("NAME", "text")], POI], ["a", "b"])


def test_a_field_called_layer_does_not_take_the_result_s_own_column():
    """A number called `layer` is a field like another and gets its
    short name; a TEXT `layer` marks an earlier result of this tool
    and is carried into the result's own column."""
    pl = M.plan([[("layer", "int"), ("v", "num")], [("w", "num")]],
                ["a", "b"])
    assert pl.names() == ["layer", "a_layer", "v", "w"]
    assert pl.carried == (None, None)
    pl = M.plan([[("layer", "text"), ("v", "num")], [("w", "num")]],
                ["merged", "schools"])
    assert pl.names() == ["layer", "v", "w"]
    assert pl.carried == ("layer", None)
    assert "keep what it says" in " ".join(M.said_about_names(pl))


def test_two_columns_of_one_name_are_refused_not_written():
    with pytest.raises(M.MergeError, match="would be called 'poi_name'"):
        M.plan([[("poi_name", "text")],
                [("name", "text")], [("name", "text")]],
               ["old", "poi", "pop"])


def test_one_layer_is_not_a_merge():
    with pytest.raises(M.MergeError, match="at least two layers"):
        M.plan([POP], ["pop"])


def test_short_names_typed_or_the_layers_own():
    assert M.short_names(["points", "gis_osm_pois_free_1"]) == [
        "points", "gis_osm_pois_free_1"]
    assert M.short_names(["2020 points (copy)", ""]) == [
        "L2020_points_copy", "layer2"]
    assert M.short_names(["a", "b"], " pop , poi ") == ["pop", "poi"]
    assert M.short_names(["a", "b"], "pop; poi") == ["pop", "poi"]


def test_a_layer_s_own_name_is_read_as_its_program_calls_it():
    """BACKLOG 550. Pro calls a GeoPackage's tables main.workers and
    main.workplaces; everything after the last dot was taken for a
    file's ending, and both were 'main'."""
    assert M.layer_name("main.workers") == "workers"
    assert M.layer_name(r"C:\data\gridby.gpkg\main.workplaces") == \
        "workplaces"
    assert M.layer_name("points.shp") == "points"
    assert M.layer_name(r"C:\data\osm\gis_osm_pois_free_1.SHP") == \
        "gis_osm_pois_free_1"
    assert M.layer_name("C:/work/proj.gdb/grid_area") == "grid_area"
    # a dot that is no file's ending stays, and becomes an underscore
    assert M.layer_name("roads.2020") == "roads.2020"
    assert M.short_names(["main.workers", "main.workplaces",
                          "roads.2020"]) == ["workers", "workplaces",
                                             "roads_2020"]
    # a layer that is called main, or .shp, keeps its name
    assert M.layer_name("main") == "main"
    assert M.layer_name("main.") == "main."
    assert M.layer_name(".shp") == ".shp"


def test_the_refusal_of_one_short_name_for_two_says_whose():
    with pytest.raises(M.MergeError) as bad:
        M.short_names([r"C:\a\places.shp", "main.places"])
    assert r"'places': C:\a\places.shp and main.places" in str(bad.value)


@pytest.mark.parametrize("names, typed, words", [
    (["a", "b"], "pop", "1 names for 2 layers"),
    (["a", "b"], "pop, 2poi", "starts with a letter"),
    (["a", "b"], "pop, POP", "same short name"),
    (["points", "points"], "", "same short name"),
])
def test_short_names_that_cannot_work_are_refused(names, typed, words):
    with pytest.raises(M.MergeError, match=words):
        M.short_names(names, typed)


def test_a_layer_s_own_values_are_written_as_they_are():
    """A text without a value is empty, like every empty text of the
    result; a number without a value stays without one - 0 here means
    "this layer has no such field"."""
    assert M.own_value(None, "text") == ""
    assert M.own_value(None, "num") is None
    assert M.own_value(float("nan"), "num") is None
    assert M.own_value(None, "int") is None
    assert M.own_value(None, "date") is None
    assert M.own_value(7.0, "int") == 7 and isinstance(
        M.own_value(7.0, "int"), int)
    assert M.own_value(np.int64(3), "num") == 3.0
    assert M.own_value(12, "text") == "12"
    assert M.own_value(float("inf"), "num") is None


def test_the_last_sentences_count_what_was_written_and_left_out():
    pl = M.plan([POP, POI], ["pop", "poi"])
    said = M.said_at_the_end(pl, [2, 1], [0, 3], "the merged layer")
    assert said[0].startswith(
        "Wrote 3 points with 8 columns to the merged layer: 2 from "
        "'pop', 1 from 'poi'.")
    assert "a number is 0 and a text is empty" in said[0]
    assert said[-1] == ("LEFT OUT, because they have no point to "
                        "place: 3 rows of 'poi'.")


# ----------------------------------------------------------------------
# QGIS
# ----------------------------------------------------------------------
def _qgis(layers=None, **extra):
    from equipop_qgis.alg_mergepoints import MergePoints
    alg = MergePoints()
    alg.initAlgorithm()
    if layers is None:
        layers = [qgis_stub.FakeVectorLayer(_pop(), name="points"),
                  qgis_stub.FakeVectorLayer(_poi(),
                                            name="gis_osm_pois_free_1")]
    p = {"mergelayers": layers, "mergenames": "pop, poi",
         "out_merged": "memory:"}
    p.update(extra)
    return alg, p, layers


def _run(alg, p):
    fb = QgsProcessingFeedback()
    alg.processAlgorithm(p, None, fb)
    return p["_sinks"]["out_merged"], fb


# ------- the merged layer where one of its layers is (BACKLOG 556)
def test_writes_over_says_when_an_output_is_one_of_the_layers(tmp_path):
    """BACKLOG 556, the external review of 1.69.0.dev20 - and, tried in
    a real QGIS the same day, worse there: the bare path of the
    GeoPackage a layer came from REPLACED THE WHOLE FILE."""
    from equipop.pointmerge import writes_over
    g = tmp_path / "gridby.gpkg"
    g.write_bytes(b"x")
    shp = tmp_path / "pois.shp"
    shp.write_bytes(b"x")
    workers = f"{g}|layername=workers"
    assert writes_over(str(g), workers)                       # the file
    assert writes_over(f"ogr:dbname='{g}' table=\"workers\" (geom)",
                       workers)                               # its table
    assert writes_over(f"{g}|layername=WORKERS", workers)     # spelt so
    assert writes_over(str(shp), str(shp))                    # one layer
    assert not writes_over(f"ogr:dbname='{g}' table=\"merged\" (geom)",
                           workers)                           # a new one
    assert not writes_over(str(tmp_path / "new.gpkg"), workers)
    assert not writes_over("memory:", workers)
    assert not writes_over("TEMPORARY_OUTPUT", "Point?crs=EPSG:4326")
    # a GeoPackage opened without a layer name: its tables are read
    import sqlite3
    real = tmp_path / "two.gpkg"
    con = sqlite3.connect(real)
    con.execute("create table gpkg_contents (table_name text)")
    con.executemany("insert into gpkg_contents values (?)",
                    [("workers",), ("Places",)])
    con.commit()
    con.close()
    assert writes_over(f"ogr:dbname='{real}' table=\"places\"", str(real))
    assert not writes_over(f"ogr:dbname='{real}' table=\"merged\"",
                           str(real))
    assert writes_over(str(real), str(real))


def test_qgis_the_merged_layer_is_never_where_one_of_its_layers_is(
        tmp_path):
    """BROKEN WITH: the guard removed from alg_mergepoints."""
    g = tmp_path / "gridby.gpkg"
    g.write_bytes(b"x")
    alg, p, layers = _qgis(out_merged=str(g))
    layers[1].source = lambda: f"{g}|layername=workplaces"
    with pytest.raises(Exception, match="where layer 2 .* is"):
        _run(alg, p)
    assert "_sinks" not in p or "out_merged" not in p.get("_sinks", {})
    # a new layer in that GeoPackage is a new layer
    alg, p, layers = _qgis(
        out_merged=f"ogr:dbname='{g}' table=\"merged\" (geom)")
    layers[1].source = lambda: f"{g}|layername=workplaces"
    sink, _fb = _run(alg, p)
    assert sink is not None


def test_qgis_writes_john_s_example():
    alg, p, layers = _qgis()
    before = [lyr.to_frame() for lyr in layers]
    sink, fb = _run(alg, p)
    got = sink.to_frame()
    assert got.columns.tolist() == COLUMNS + ["x", "y"]
    assert got.layer.tolist() == ["pop", "pop", "poi"]
    assert got.population.tolist() == [412.0, 37.0, 0.0]
    assert got.fclass.tolist() == ["", "", "pharmacy"]
    assert got.pop_name.tolist() == ["cell a", "cell b", ""]
    assert got.poi_name.tolist() == ["", "", "Apoteket"]
    assert got.pop_id.tolist() == [1, 2, 0]
    assert got.poi_id.tolist() == [0, 0, 77]
    assert got.code.tolist() == [0, 0, 2101]
    assert (got.x.tolist(), got.y.tolist()) == (
        [18.0042, 18.0125, 18.0071], [59.3292, 59.3292, 59.3312])
    # whole numbers stay whole, and the gaps are real values, not NULL
    raw = sink.features[0].attributes()
    assert raw[COLUMNS.index("code")] == 0 and isinstance(
        raw[COLUMNS.index("code")], int)
    assert raw[COLUMNS.index("fclass")] == ""
    kinds = [f.type() for f in sink._fields]
    assert kinds[COLUMNS.index("code")] == qgis_stub._MetaTypes.Int
    assert kinds[COLUMNS.index("population")] == qgis_stub._MetaTypes.Double
    # a NEW point layer in the first layer's system; the layers as
    # they were (R-71)
    assert sink.crs.authid() == "EPSG:4326"
    assert sink.wkb == qgis_stub.Qgis.WkbType.Point
    for lyr, was in zip(layers, before):
        pd.testing.assert_frame_equal(lyr.to_frame(), was)
        assert lyr.calls == []
    said = " ".join(fb.info)
    assert "Wrote 3 points with 8 columns" in said
    assert "pop_name and poi_name" in said


def test_qgis_the_first_layer_gives_the_coordinate_system():
    """R-72. The stand-in's projection is degrees times a constant:
    what is checked is which layer was moved, and into what."""
    a = qgis_stub.FakeVectorLayer(_pop(), crs="EPSG:3006", name="points")
    b = qgis_stub.FakeVectorLayer(_poi(), crs="EPSG:4326", name="pois")
    alg, p, _ = _qgis([a, b])
    sink, fb = _run(alg, p)
    got = sink.to_frame()
    assert sink.crs.authid() == "EPSG:3006"
    assert got.x.tolist()[:2] == [18.0042, 18.0125]        # as they were
    assert got.x.tolist()[2] == pytest.approx(18.0071 * 111320.0)
    assert got.y.tolist()[2] == pytest.approx(59.3312 * 110540.0)
    assert any("placed in EPSG:3006 by QGIS" in m for m in fb.info)
    # the other way round nothing of the first layer moves either
    alg, p, _ = _qgis([b, a])
    sink, _fb = _run(alg, p)
    assert sink.crs.authid() == "EPSG:4326"
    assert sink.to_frame().x.tolist()[0] == 18.0071


def test_qgis_the_layers_own_names_when_the_box_is_empty():
    alg, p, _ = _qgis(mergenames="")
    sink, _fb = _run(alg, p)
    got = sink.to_frame()
    assert got.layer.tolist() == ["points", "points",
                                  "gis_osm_pois_free_1"]
    assert "gis_osm_pois_free_1_name" in got.columns


def test_qgis_a_format_s_own_row_number_is_not_a_column():
    pop = _pop()
    pop.insert(2, "fid", [10, 11])
    a = qgis_stub.FakeVectorLayer(pop, name="points", pk=("fid",))
    b = qgis_stub.FakeVectorLayer(_poi(), name="pois")
    alg, p, _ = _qgis([a, b])
    sink, _fb = _run(alg, p)
    assert sink.to_frame().columns.tolist() == COLUMNS + ["x", "y"]


def test_qgis_a_row_without_a_point_is_left_out_and_said():
    poi = pd.concat([_poi(), pd.DataFrame({
        "x": [np.nan], "y": [np.nan], "fclass": ["cafe"],
        "name": ["nowhere"], "id": [78], "code": [2301]})],
        ignore_index=True)
    alg, p, _ = _qgis([qgis_stub.FakeVectorLayer(_pop(), name="points"),
                       qgis_stub.FakeVectorLayer(poi, name="pois")])
    sink, fb = _run(alg, p)
    assert len(sink.to_frame()) == 3
    assert any("LEFT OUT" in m and "1 rows of 'poi'" in m for m in fb.info)


def test_qgis_a_layer_s_own_gaps_are_not_filled_with_numbers():
    pop = _pop()
    pop.loc[1, "population"] = np.nan
    pop["name"] = pop["name"].astype(object)
    pop.loc[0, "name"] = None
    alg, p, _ = _qgis([qgis_stub.FakeVectorLayer(pop, name="points"),
                       qgis_stub.FakeVectorLayer(_poi(), name="pois")])
    sink, _fb = _run(alg, p)
    rows = [f.attributes() for f in sink.features]
    assert rows[1][COLUMNS.index("population")] is None    # its own gap
    assert rows[2][COLUMNS.index("population")] == 0.0     # no such field
    assert rows[0][COLUMNS.index("pop_name")] == ""


def test_qgis_one_more_layer_is_added_to_an_earlier_result():
    """R-71: adding a dataset later is merging the result with it; the
    result's points keep what `layer` says."""
    alg, p, _ = _qgis()
    sink, _fb = _run(alg, p)
    result = qgis_stub.FakeVectorLayer(sink.to_frame(), name="merged")
    schools = qgis_stub.FakeVectorLayer(pd.DataFrame({
        "x": [18.02], "y": [59.34], "pupils": [310]}), name="schools")
    alg, p, _ = _qgis([result, schools], mergenames="")
    sink, fb = _run(alg, p)
    got = sink.to_frame()
    assert got.layer.tolist() == ["pop", "pop", "poi", "schools"]
    assert got.columns.tolist() == COLUMNS + ["pupils", "x", "y"]
    assert got.pupils.tolist() == [0, 0, 0, 310]
    assert got.population.tolist() == [412.0, 37.0, 0.0, 0.0]
    assert got.fclass.tolist() == ["", "", "pharmacy", ""]
    assert any("keep what it says" in m for m in fb.info)


def test_qgis_dates_and_true_false_travel_and_other_kinds_are_named():
    import datetime as dt
    T = qgis_stub._MetaTypes
    pop = _pop()
    pop["built"] = [dt.date(2020, 1, 2), dt.date(2021, 3, 4)]
    pop["urban"] = [True, False]
    pop["tags"] = ["{}", "{}"]
    a = qgis_stub.FakeVectorLayer(pop, name="points", types={
        "built": T.QDate, "urban": T.Bool, "tags": T.QVariantMap})
    alg, p, _ = _qgis([a, qgis_stub.FakeVectorLayer(_poi(), name="pois")])
    sink, fb = _run(alg, p)
    names = sink._fields.names()
    assert "tags" not in names
    assert any("pop's tags" in w for w in fb.warnings)
    rows = [f.attributes() for f in sink.features]
    assert rows[0][names.index("built")] == dt.date(2020, 1, 2)
    assert rows[2][names.index("built")] is None           # no zero date
    assert rows[2][names.index("urban")] == 0
    assert any("A date has no zero" in m for m in fb.info)


@pytest.mark.parametrize("change, words", [
    (dict(mergenames="pop"), "1 names for 2 layers"),
    (dict(mergenames="pop, pop"), "same short name"),
    # gis_osm_pois_free_1_name is more than a shapefile's ten characters
    (dict(mergenames="", out_merged="C:/data/merged.shp"), "SHAPEFILE"),
])
def test_qgis_refusals_come_before_anything_is_written(change, words):
    from qgis.core import QgsProcessingException
    alg, p, layers = _qgis(**change)
    with pytest.raises(QgsProcessingException, match=words):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())
    assert "_sinks" not in p
    assert all(lyr.calls == [] for lyr in layers)


def test_qgis_needs_two_layers_of_points():
    from qgis.core import QgsProcessingException
    alg, p, layers = _qgis()
    p["mergelayers"] = layers[:1]
    with pytest.raises(QgsProcessingException, match="at least two"):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())
    nowhere = qgis_stub.FakeVectorLayer(_poi(), crs="", name="pois")
    alg, p, _ = _qgis([layers[0], nowhere])
    with pytest.raises(QgsProcessingException,
                       match="NO COORDINATE SYSTEM"):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())


def test_qgis_a_refused_point_stops_the_run_with_the_fix():
    from qgis.core import QgsProcessingException
    alg, p, _ = _qgis()
    old = qgis_stub._Sink.refuse_rows
    qgis_stub._Sink.refuse_rows = (2,)
    try:
        with pytest.raises(QgsProcessingException,
                           match="refused a point of 'poi' after 2"):
            alg.processAlgorithm(p, None, QgsProcessingFeedback())
    finally:
        qgis_stub._Sink.refuse_rows = old


def test_qgis_cancel_says_what_is_and_is_not_done():
    from qgis.core import QgsProcessingException
    alg, p, _ = _qgis()
    fb = QgsProcessingFeedback()
    fb.cancel()
    with pytest.raises(QgsProcessingException,
                       match="layers are as they were"):
        alg.processAlgorithm(p, None, fb)


# ----------------------------------------------------------------------
# Pro
# ----------------------------------------------------------------------
def _pro(pop=None, poi=None):
    from test_arcgis_stub import _install_fake_arcpy, _load_pyt, _Messages
    pop = _pop() if pop is None else pop
    poi = _poi() if poi is None else poi

    def as_arc(t):
        out = t.rename(columns={"x": "SHAPE@X", "y": "SHAPE@Y"})
        out.insert(0, "OBJECTID", np.arange(1, len(out) + 1))
        return out
    state = _install_fake_arcpy(as_arc(pop))
    state["layers"] = {"pois": as_arc(poi)}
    state["crs_codes"] = {"points": 4326, "pois": 4326}
    state["crs_types"] = {"points": "Geographic", "pois": "Geographic"}
    state["list_field_types"] = {
        "points": {"id": "Integer", "name": ("String", 40)},
        "pois": {"id": "Integer", "code": "SmallInteger"}}
    return _load_pyt(), state, _Messages()


def _pro_run(tool, msg, **extra):
    vals = {"mergelayers": "points;pois", "mergenames": "pop, poi",
            "out_merged": "memory/merged"}
    vals.update(extra)
    ps = tool.getParameterInfo()
    for p in ps:
        if p.name in vals:
            p.value = vals[p.name]
    tool.execute(ps, msg)
    return ps


def test_pro_writes_john_s_example():
    pyt, state, msg = _pro()
    before = state["table"].copy(), state["layers"]["pois"].copy()
    _pro_run(pyt.MergePoints(), msg)
    got = state["created"]["memory/merged"]
    assert [c for c in got.columns if "@" not in c] == \
        ["OBJECTID"] + COLUMNS
    assert got.layer.tolist() == ["pop", "pop", "poi"]
    assert got.population.tolist() == [412.0, 37.0, 0.0]
    assert got.fclass.tolist() == ["", "", "pharmacy"]
    assert got.pop_name.tolist() == ["cell a", "cell b", ""]
    assert got.poi_name.tolist() == ["", "", "Apoteket"]
    assert got.pop_id.tolist() == [1, 2, 0]
    assert got.code.tolist() == [0, 0, 2101]
    assert (got["SHAPE@X"].tolist(), got["SHAPE@Y"].tolist()) == (
        [18.0042, 18.0125, 18.0071], [59.3292, 59.3292, 59.3312])
    made = state["field_types"]["memory/merged"]
    assert made["layer"][0] == "TEXT" and made["layer"][1] >= 64
    assert made["population"][0] == "DOUBLE"
    assert made["pop_id"][0] == made["code"][0] == "LONG"
    assert made["pop_name"] == ("TEXT", 40)       # the layer's own width
    assert made["fclass"] == ("TEXT", 255)
    # the layers themselves were only read (R-71)
    pd.testing.assert_frame_equal(state["table"], before[0])
    pd.testing.assert_frame_equal(state["layers"]["pois"], before[1])
    said = " ".join(msg.log)
    assert "Wrote 3 points with 8 columns to memory/merged" in said
    assert "pop_name and poi_name" in said


def test_pro_the_first_layer_gives_the_coordinate_system():
    """R-72: arcpy places the other layers as they are read. The
    stand-in's cursor turns degrees into metres when it is handed a
    spatial reference, and leaves them alone when it is not."""
    pyt, state, msg = _pro()
    state["crs_codes"] = {"points": 3006, "pois": 4326}
    state["crs_types"] = {"points": "Projected", "pois": "Geographic"}
    _pro_run(pyt.MergePoints(), msg)
    got = state["created"]["memory/merged"]
    assert got["SHAPE@X"].tolist()[:2] == [18.0042, 18.0125]
    assert got["SHAPE@Y"].tolist()[2] == pytest.approx(59.3312 * 110540.0)
    assert any("placed in" in m and "by Pro" in m for m in msg.log)
    # the new feature class is made in the first layer's system
    assert state["created_sr"]["memory/merged"].factoryCode == 3006
    assert state["geometry_types"]["memory/merged"] == "POINT"


def test_pro_only_a_layer_s_selected_rows_are_merged():
    pyt, state, msg = _pro()
    state["selections"] = {"points": {1}}          # the second row
    _pro_run(pyt.MergePoints(), msg)
    got = state["created"]["memory/merged"]
    assert got.layer.tolist() == ["pop", "poi"]
    assert got.population.tolist() == [37.0, 0.0]


def test_pro_a_second_run_replaces_the_first_whole():
    """BACKLOG 541's rule for every new feature class: the new one is
    written beside the old and takes its name when complete."""
    pyt, state, msg = _pro()
    _pro_run(pyt.MergePoints(), msg)
    _pro_run(pyt.MergePoints(), msg, mergenames="people, places")
    got = state["created"]["memory/merged"]
    assert got.layer.tolist() == ["people", "people", "places"]
    assert not [k for k in state["created"] if "_eqp_new" in k]
    assert any("existed and was replaced" in m for m in msg.log)


@pytest.mark.parametrize("out,paths", [
    ("memory/points", {}),                                   # by name
    ("MEMORY\\Points", {}),                                 # spelt so
    ("C:/data/gridby.gpkg/workers",                           # 'main.'
     {"points": "C:/data/gridby.gpkg/main.workers"}),
    ("C:/data/points", {"points": "C:/data/points.shp"}),     # .shp
])
def test_pro_the_merged_layer_is_never_one_of_its_layers(out, paths):
    """BACKLOG 556, the external review of 1.69.0.dev20: the merged
    layer named as one of the layers merged was written over it - a
    two-row layer replaced by the three rows of the merge, and "existed
    and was replaced" said. R-71: the layers merged are left as they
    are. Refused before anything is written, whatever the spelling.
    BROKEN WITH: the guard removed (the input is replaced)."""
    pyt, state, msg = _pro()
    state["catalog_paths"] = paths
    before = state["table"].copy()
    with pytest.raises(Exception, match="one of the layers it merges"):
        _pro_run(pyt.MergePoints(), msg, out_merged=out)
    pd.testing.assert_frame_equal(state["table"], before)
    assert not state.get("created")
    assert not any("was replaced" in m for m in msg.log)


def test_pro_a_geopackage_s_layers_need_no_short_names():
    """BACKLOG 550 - John's first run in Pro, 7 December 2026: Gridby's
    workers and workplaces, the short names box empty, refused with
    "Two layers would have the same short name ('main')"."""
    from test_arcgis_stub import _install_fake_arcpy, _load_pyt, _Messages
    pop, poi = _pop(), _poi()

    def as_arc(t):
        out = t.rename(columns={"x": "SHAPE@X", "y": "SHAPE@Y"})
        out.insert(0, "OBJECTID", np.arange(1, len(out) + 1))
        return out
    state = _install_fake_arcpy(as_arc(pop))
    state["layers"] = {"main.workplaces": as_arc(poi)}
    state["crs_codes"] = {"main.workers": 25833, "main.workplaces": 25833}
    pyt, msg = _load_pyt(), _Messages()
    _pro_run(pyt.MergePoints(), msg,
             mergelayers="main.workers;main.workplaces", mergenames=None)
    got = state["created"]["memory/merged"]
    assert got.layer.tolist() == ["workers", "workers", "workplaces"]
    assert "workers_name" in got.columns
    assert "workplaces_name" in got.columns
    assert any("Layer 1, 'workers' (main.workers)" in m for m in msg.log)


def test_pro_dates_travel_and_other_kinds_are_named():
    import datetime as dt
    pop = _pop()
    pop["built"] = [dt.datetime(2020, 1, 2), dt.datetime(2021, 3, 4)]
    pop["photo"] = ["x", "y"]
    pop["big"] = [2 ** 40, 2 ** 41]
    pyt, state, msg = _pro(pop=pop)
    state["list_field_types"]["points"].update(
        built="Date", photo="Blob", big="BigInteger")
    _pro_run(pyt.MergePoints(), msg)
    got = state["created"]["memory/merged"]
    made = state["field_types"]["memory/merged"]
    assert "photo" not in got.columns and made["built"][0] == "DATE"
    assert made["big"][0] == "DOUBLE"
    assert got.built.tolist()[0] == dt.datetime(2020, 1, 2)
    assert got.built.tolist()[2] is None or pd.isna(got.built.tolist()[2])
    said = " ".join(msg.log)
    assert "pop's photo" in said and "pop's big" in said


@pytest.mark.parametrize("change, words", [
    (dict(mergelayers="points"), "at least two point layers"),
    (dict(mergenames="pop"), "1 names for 2 layers"),
    (dict(mergenames="pop, pop"), "same short name"),
    # points_name is eleven characters, a shapefile holds ten
    (dict(mergenames="", out_merged="C:/data/merged.shp"), "SHAPEFILE"),
    (dict(out_merged=None), "where the merged layer is written"),
])
def test_pro_refusals_come_before_anything_is_written(change, words):
    pyt, state, msg = _pro()
    with pytest.raises(Exception, match=words) as bad:
        _pro_run(pyt.MergePoints(), msg, **change)
    assert not state.get("created")
    # the refusal alone, without the engine's traceback above it
    assert bad.value.__context__ is None or bad.value.__suppress_context__


def test_pro_takes_points_with_a_coordinate_system_only():
    pyt, state, msg = _pro()
    state["shape_types"] = {"pois": "Polyline"}
    with pytest.raises(Exception, match="POINT layers only"):
        _pro_run(pyt.MergePoints(), msg)
    pyt, state, msg = _pro()
    state["shape_types"] = {"pois": "Multipoint"}
    with pytest.raises(Exception, match="Multipart To Singlepart"):
        _pro_run(pyt.MergePoints(), msg)


# ----------------------------------------------------------------------
# both doors
# ----------------------------------------------------------------------
def test_both_doors_have_the_same_boxes_and_help():
    from equipop_qgis.alg_mergepoints import MergePoints
    from equipop.doors.help import HELP, LABELS, SUMMARY, USAGE
    from equipop.doors.toolset import EXTENDED, GROUPS
    alg = MergePoints()
    alg.initAlgorithm()
    q = {x.name() for x in alg.parameterDefinitions()}
    pyt, _, _ = _pro()
    tool = pyt.MergePoints()
    assert q == {p.name for p in tool.getParameterInfo()}
    assert q == {"mergelayers", "mergenames", "out_merged"}
    assert tool.label == LABELS["MergePoints"] == alg.displayName()
    assert tool.category == GROUPS["MergePoints"] == MergePoints.EQP_GROUP
    assert tool.description == SUMMARY["MergePoints"]
    assert "MergePoints" in EXTENDED and "MergePoints" in USAGE
    assert not [n for n in q if n not in HELP]
    from equipop_qgis.provider import EquipopProvider
    prov = EquipopProvider()
    prov.loadAlgorithms()
    assert MergePoints in [type(a) for a in prov.algorithms()]
    assert pyt.MergePoints in pyt.Toolbox().all_tools


def test_both_doors_write_the_same_table():
    alg, p, _ = _qgis()
    sink, _fb = _run(alg, p)
    q = sink.to_frame()
    pyt, state, msg = _pro()
    _pro_run(pyt.MergePoints(), msg)
    a = state["created"]["memory/merged"]
    assert [c for c in a.columns if "@" not in c][1:] == \
        q.columns.tolist()[:-2]
    for c in COLUMNS:
        assert a[c].tolist() == q[c].tolist(), c
    assert a["SHAPE@X"].tolist() == q.x.tolist()
    assert a["SHAPE@Y"].tolist() == q.y.tolist()
