# -*- coding: utf-8 -*-
"""The QGIS plugin in a REAL QGIS: the stand-in audited, the tools run
through Processing, the numbers held to the engine's.

What these catch that tests/ cannot: a method or enum the stand-in
invented (stub_audit), a parameter QGIS reads differently from the
stand-in (a list where QGIS gives an int), the real OGR writer
(GeoPackage and shapefile), and anything QGIS 4 dropped. Each test
says which past failure it guards.
"""
import os
import runpy
import sys

import numpy as np
import pytest
from qgis.core import (Qgis, QgsApplication, QgsFeature, QgsGeometry,
                       QgsProcessingException, QgsPointXY,
                       QgsVectorLayer)
import processing

from equipop import stata_bridge as sb

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALG_COUNTS = "equipop:countsandshares"
ALG_STATS = "equipop:valuestatistics"


# ------------------------------------------------------------ data
def _points(n=240, seed=7):
    """A small town in SWEREF99 TM: pid, pop, grp (a count inside
    pop), income, a type field, and a group that holds nobody."""
    rng = np.random.RandomState(seed)
    x = 674000 + rng.uniform(0, 3000, n)
    y = 6580000 + rng.uniform(0, 3000, n)
    pop = rng.randint(0, 21, n).astype(float)
    grp = np.floor(pop * rng.uniform(0, 1, n))
    income = np.round(rng.lognormal(10, 0.5, n), 2)
    types = np.array(["school", "bar", "shop"])[rng.randint(0, 3, n)]
    lyr = QgsVectorLayer(
        "Point?crs=EPSG:3006&field=pid:integer&field=pop:double"
        "&field=grp:double&field=income:double&field=none_here:double"
        "&field=fclass:string(20)", "town", "memory")
    feats = []
    for i in range(n):
        f = QgsFeature(lyr.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x[i], y[i])))
        f.setAttributes([i, float(pop[i]), float(grp[i]),
                         float(income[i]), 0.0, str(types[i])])
        feats.append(f)
    assert lyr.dataProvider().addFeatures(feats)
    lyr.updateExtents()
    return lyr, dict(x=x, y=y, pop=pop, grp=grp, income=income,
                     types=types)


def _river():
    """A line barrier across the town, friction 6."""
    lyr = QgsVectorLayer("LineString?crs=EPSG:3006&field=cost:double",
                         "river", "memory")
    f = QgsFeature(lyr.fields())
    f.setGeometry(QgsGeometry.fromPolylineXY(
        [QgsPointXY(675500, 6579900), QgsPointXY(675500, 6583100)]))
    f.setAttributes([6.0])
    assert lyr.dataProvider().addFeatures([f])
    return lyr


def _read(path):
    """The written file, read back through OGR: {field: array by pid}."""
    lyr = QgsVectorLayer(str(path), "out", "ogr")
    assert lyr.isValid(), f"QGIS cannot open what it wrote: {path}"
    names = lyr.fields().names()
    rows = sorted((f.attributes() for f in lyr.getFeatures()),
                  key=lambda a: a[names.index("pid")])
    return {n: np.array([r[i] for r in rows], dtype=object)
            for i, n in enumerate(names)}


def _num(col):
    """Numbers as read back; an empty value is NaN. QGIS 4 reads an
    empty field as None, QGIS 3 as a NULL QVariant (seen in 1.66.0's
    tool 3b, whose Dist_ and R_ can be empty)."""
    def one(v):
        if v is None or (hasattr(v, "isNull") and v.isNull()):
            return np.nan
        return float(v)
    return np.array([one(v) for v in col])


# Settings named explicitly on both sides, so a changed default fails
# here as a changed default and not as a mystery.
SETTINGS = dict(overshoot=1, selfpot=2, originrule=0)
ENGINE = dict(overshoot_mode="proportional", self_potential=1.0,
              self_rule="include", treat_are_counts=True)


# ------------------------------------------------------ the stand-in
def test_the_stand_in_promises_nothing_this_qgis_lacks():
    """BACKLOG 80, 472: tools/stub_audit.py, the check John used to
    paste into the QGIS console by hand, on every QGIS this runs on."""
    ns = runpy.run_path(os.path.join(ROOT, "tools", "stub_audit.py"),
                        run_name="stub_audit")
    assert ns["checked"] > 50
    assert not ns["gaps"], f"the stand-in invents: {sorted(set(ns['gaps']))}"


def test_the_plugin_says_it_runs_on_this_qgis():
    with open(os.path.join(ROOT, "qgis", "equipop_qgis", "metadata.txt"),
              encoding="utf-8") as fh:
        meta = fh.read()
    field = {k.strip(): v.strip() for k, v in
             (line.split("=", 1) for line in meta.splitlines()
              if "=" in line and not line.startswith("#"))}

    def num(text):
        parts = [int(p) for p in text.split(".")] + [0, 0]
        return parts[0] * 10000 + parts[1] * 100 + parts[2]

    here = Qgis.versionInt()
    assert num(field["qgisMinimumVersion"]) <= here
    assert here <= num(field["qgisMaximumVersion"]) + 99


def test_every_tool_is_registered(provider):
    ids = {a.id() for a in provider.algorithms()}
    assert {ALG_COUNTS, ALG_STATS} <= ids, ids


# BACKLOG 517: the groups John set, as the real registry reports them.
# Tool 0 has an empty group, which puts it at the top of the toolbox.
GROUP_OF = {
    "showtools": "",
    "countsandshares": "A. Neighbourhoods",
    "areasummaries": "A. Neighbourhoods",
    "valuestatistics": "B. Statistics",
    "continentalrasters": "C. Rasters and pixels",
    "pixelreach": "C. Rasters and pixels",
    # "gridlayers" (BACKLOG 548) is withheld from 1.70.0: John, 9
    # December 2026. Its tests below run the algorithm directly.
    "mergepoints": "C. Rasters and pixels",      # BACKLOG 549
    "spatialdemography": "D. Demography",
    "worldpopcatalogue": "E. Finding and fetching data",
    "osmcatalogue": "E. Finding and fetching data",
    "fetchselected": "E. Finding and fetching data",
    "spatialdatafetch": "E. Finding and fetching data",
    "folderinventory": "E. Finding and fetching data",
    "assignment": "F. Simulation",
    "day": "F. Simulation",                       # BACKLOG 534
}


def test_every_tool_sits_in_its_group(provider):
    reg = QgsApplication.processingRegistry()
    got = {}
    for a in provider.algorithms():
        alg = reg.algorithmById(a.id()) or a
        got[alg.name()] = (alg.group(), alg.groupId())
    assert set(got) == set(GROUP_OF), sorted(got)
    for name, (group, gid) in got.items():
        assert group == GROUP_OF[name], name
        assert gid == "".join(c for c in group.lower() if c.isalnum())


# --------------------------------------------------- counts, parity
def test_counts_match_the_engine(tmp_path):
    """The door adds nothing to the numbers: tool 1 through real
    Processing gives what dispatch() gives for the same question."""
    lyr, d = _points()
    out = tmp_path / "counts.gpkg"
    processing.run(ALG_COUNTS, dict(
        layer=lyr, refmode=1, pop="pop", treatmode=1, treat=["grp"],
        k="10 50", unit=100, outfc=str(out), **SETTINGS))
    got = _read(out)
    want = sb.dispatch("counts", d["x"], d["y"], unit_size=100.0,
                       weight=d["pop"], treat={"grp": d["grp"]},
                       k_values=[10, 50], **ENGINE)
    for col in ("N_10", "Dist_10", "T_grp_10", "R_grp_10",
                "N_50", "Dist_50", "T_grp_50", "R_grp_50"):
        assert col in got, f"{col} missing; wrote {sorted(got)}"
        np.testing.assert_allclose(_num(got[col]), want[col],
                                   rtol=1e-9, atol=1e-9, err_msg=col)


def test_a_shapefile_gets_the_same_numbers(tmp_path):
    """The real shapefile writer: short names survive and carry the
    same values as the GeoPackage."""
    lyr, _ = _points()
    gpkg, shp = tmp_path / "a.gpkg", tmp_path / "a.shp"
    for target in (gpkg, shp):
        processing.run(ALG_COUNTS, dict(
            layer=lyr, refmode=1, pop="pop", treatmode=1, treat=["grp"],
            k="10", unit=100, outfc=str(target), **SETTINGS))
    a, b = _read(gpkg), _read(shp)
    for col in ("N_10", "Dist_10", "T_grp_10", "R_grp_10"):
        assert col in b, f"{col} missing from the shapefile: {sorted(b)}"
        np.testing.assert_allclose(_num(b[col]), _num(a[col]),
                                   rtol=1e-9, err_msg=col)


def test_a_long_group_name_is_refused_for_a_shapefile(tmp_path):
    """BACKLOG 489 in a real QGIS: refused before anything is written.

    BACKLOG 561: and refused both ways - as a script fills the output
    box, with a string, and as the DIALOG fills it, with an object
    whose text does not end in .shp. From the dialog the check saw no
    shapefile, and the run went through."""
    from qgis.core import QgsProcessingOutputLayerDefinition
    lyr, _ = _points()
    shp = tmp_path / "long.shp"
    for box in (str(shp), QgsProcessingOutputLayerDefinition(str(shp))):
        with pytest.raises(QgsProcessingException) as e:
            processing.run(ALG_COUNTS, dict(
                layer=lyr, refmode=1, pop="pop", treatmode=2,
                treatcatfield="fclass",
                treattable=["school", "some_long_group_name"],
                k="10", unit=100, outfc=box, **SETTINGS))
        assert "GeoPackage" in str(e.value)
        assert not shp.exists()


def test_grouped_types_match_count_columns(tmp_path):
    """Grouped types (box 2c) are the same question as a count column
    per type (box 2a): one person per point, k = 20."""
    lyr, d = _points()
    out = tmp_path / "typed.gpkg"
    processing.run(ALG_COUNTS, dict(
        layer=lyr, refmode=0, treatmode=2, treatcatfield="fclass",
        treattable=["school", "edu"], k="20", unit=100,
        outfc=str(out), **SETTINGS))
    got = _read(out)
    want = sb.dispatch("counts", d["x"], d["y"], unit_size=100.0,
                       treat={"edu": (d["types"] == "school").astype(float)},
                       k_values=[20], **ENGINE)
    np.testing.assert_allclose(_num(got["T_edu_20"]), want["T_edu_20"],
                               rtol=1e-9, atol=1e-9)


def test_typed_places_counted_one_per_row_match_a_column_of_ones(tmp_path):
    """BACKLOG 553, R-75 in a real QGIS: with a count field, box 2e
    'one per row' counts each typed row once - the same question as a
    column of ones per type - and the default still counts the
    type in the count field."""
    lyr, d = _points()
    out, plain = tmp_path / "places.gpkg", tmp_path / "people.gpkg"
    typed = dict(layer=lyr, refmode=1, pop="pop", treatmode=2,
                 treatcatfield="fclass", treattable=["school", "edu"],
                 k="20", unit=100, **SETTINGS)
    processing.run(ALG_COUNTS, dict(typed, typecount=1, outfc=str(out)))
    processing.run(ALG_COUNTS, dict(typed, outfc=str(plain)))
    school = (d["types"] == "school").astype(float)
    want = sb.dispatch("counts", d["x"], d["y"], unit_size=100.0,
                       weight=d["pop"], treat={"edu": school},
                       k_values=[20], **ENGINE)
    np.testing.assert_allclose(_num(_read(out)["T_edu_20"]),
                               want["T_edu_20"], rtol=1e-9, atol=1e-9)
    people = sb.dispatch("counts", d["x"], d["y"], unit_size=100.0,
                         weight=d["pop"], treat={"edu": school * d["pop"]},
                         k_values=[20], **ENGINE)
    np.testing.assert_allclose(_num(_read(plain)["T_edu_20"]),
                               people["T_edu_20"], rtol=1e-9, atol=1e-9)


def test_a_group_outside_the_reference_is_written_and_said(tmp_path):
    """BACKLOG 555, R-76 in a real QGIS: a typed group whose rows all lie
    outside the reference population is 0 in every row - written so,
    with a warning that QGIS shows. The engine's own line about it went
    nowhere a person sees in a real QGIS (found 9 December 2026)."""
    from qgis.core import QgsProcessingFeedback
    from equipop.doors import rungs

    class Heard(QgsProcessingFeedback):
        def __init__(self):
            super().__init__()
            self.warned = []

        def pushWarning(self, text):
            self.warned.append(text)

    lyr, d = _points()
    out = tmp_path / "outside.gpkg"
    fb = Heard()
    processing.run(ALG_COUNTS, dict(
        layer=lyr, refmode=2, pop="pop", catfield="fclass",
        reftable=["bar", "shop"], treatmode=2, treatcatfield="fclass",
        treattable=["school", "edu"], typecount=1, k="20", unit=100,
        outfc=str(out), **SETTINGS), feedback=fb)
    assert np.nansum(_num(_read(out)["T_edu_20"])) == 0
    n = int((d["types"] == "school").sum())
    assert rungs.typed_group_zero("edu", n, "outside") in fb.warned


def test_the_cell_size_advice_names_the_box_of_this_dialog(tmp_path):
    """BACKLOG 559, GitHub issue 73, found in a real QGIS (3.44 on
    macOS, Marina Toger): tool 1 ended with advice in Stata's words -
    "unit() was not given ... set unit() yourself ... `equipop unit`
    shows the whole table". This dialog has a Cell size box, under
    Advanced parameters, and no table command. A town of 1,600 people,
    one every 100 m, the cell size left at the dialog's default."""
    from qgis.core import QgsProcessingFeedback

    class Heard(QgsProcessingFeedback):
        def __init__(self):
            super().__init__()
            self.said = []

        def pushInfo(self, text):
            self.said.append(text)

        def pushWarning(self, text):
            self.said.append(text)

    lyr = QgsVectorLayer("Point?crs=EPSG:3006&field=pop:double",
                         "grid town", "memory")
    feats = []
    for gx in range(40):
        for gy in range(40):
            f = QgsFeature(lyr.fields())
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(
                674050.0 + 100.0 * gx, 6580050.0 + 100.0 * gy)))
            f.setAttributes([1.0])
            feats.append(f)
    assert lyr.dataProvider().addFeatures(feats)
    lyr.updateExtents()
    fb = Heard()
    processing.run(ALG_COUNTS, dict(
        layer=lyr, refmode=1, pop="pop", k="100",
        outfc=str(tmp_path / "advice.gpkg"), **SETTINGS), feedback=fb)
    text = "\n".join(fb.said)
    assert ("[unitsize] The Cell size box is at its default, 100 m. "
            "This data may want another size:") in text, text
    assert "a cell size of 500 is coarser, so cheaper" in text, text
    assert ("NOTHING IS CHANGED BY THIS - change the Cell size box "
            "(under Advanced parameters) yourself if you want it."
            ) in text, text
    assert "unit(" not in text and "equipop unit" not in text, text


def test_a_temporary_output_prints_its_record(tmp_path, monkeypatch):
    """BACKLOG 560, GitHub issue 72, found in a real QGIS (3.44 on
    macOS, Marina Toger): tool 1 with the default output, a temporary
    layer, ended "Could not write the run provenance ([Errno 30]
    Read-only file system: 'Results_<id>.meta.txt')" - no record
    written, none printed. For a temporary output QGIS hands the door
    the id of the layer it made, a bare name, which read as a file in
    the working folder. The stand-in returned "memory:<name>", which
    QGIS never does; this test is what holds the stand-in to QGIS.

    Run from an empty working folder, as a script passes the box (a
    string) and as the dialog passes it (an object): the record is in
    the log, the folder stays empty, and nothing says it could not
    write."""
    import re
    from qgis.core import (QgsProcessingFeedback,
                           QgsProcessingOutputLayerDefinition)

    class Heard(QgsProcessingFeedback):
        def __init__(self):
            super().__init__()
            self.said = []

        def pushInfo(self, text):
            self.said.append(text)

        def pushWarning(self, text):
            self.said.append(text)

    work = tmp_path / "working folder"
    work.mkdir()
    monkeypatch.chdir(work)
    lyr, _d = _points()
    for asked in ("TEMPORARY_OUTPUT",
                  QgsProcessingOutputLayerDefinition("TEMPORARY_OUTPUT")):
        fb = Heard()
        got = processing.run(ALG_COUNTS, dict(
            layer=lyr, refmode=1, pop="pop", k="10", unit=100,
            outfc=asked, **SETTINGS), feedback=fb)
        text = "\n".join(fb.said)
        assert "Could not write the run provenance" not in text, text
        assert "No file destination, so no provenance sidecar" in text
        assert "SETTINGS:" in text and "OUTPUT:" in text, text
        assert "status completed" in text and "? s" not in text, text
        # what QGIS handed the door: the new layer's id, a bare name
        out = got["outfc"]
        lid = out.id() if hasattr(out, "id") else str(out)
        assert re.fullmatch(
            r"\w+_[0-9a-f]{8}(_[0-9a-f]{4}){3}_[0-9a-f]{12}", lid), lid
        assert not os.path.dirname(lid) and not os.path.splitext(lid)[1]
        assert f"destination = {lid}" in text, (lid, text)
        assert os.listdir(work) == [], os.listdir(work)


def test_a_file_named_as_the_dialog_names_it_has_its_record_beside_it(
        tmp_path, monkeypatch):
    """BACKLOG 560. The dialog hands an output box over as a
    QgsProcessingOutputLayerDefinition, and str() of one holds its
    path without being it. The record was opened at that text before
    the run. It must be beside the output, complete, and nowhere
    else."""
    import json
    from qgis.core import QgsProcessingOutputLayerDefinition

    work = tmp_path / "working folder"
    res = tmp_path / "results"
    work.mkdir()
    res.mkdir()
    monkeypatch.chdir(work)
    town = str(res / "town.gpkg")
    box = QgsProcessingOutputLayerDefinition(town)
    # what the stand-in's class is held to: the path is in `sink`, and
    # str() of the box holds the path without being it
    assert box.sink.staticValue() == town
    assert str(box) == ("<QgsProcessingOutputLayerDefinition {'sink':%s, "
                        "'createOptions': {}}>" % town), str(box)
    lyr, _d = _points()
    processing.run(ALG_COUNTS, dict(
        layer=lyr, refmode=1, pop="pop", k="10", unit=100, outfc=box,
        **SETTINGS))
    assert (res / "town.gpkg").exists()
    assert (res / "town.meta.txt").exists()
    with open(res / "town.meta.json", encoding="utf-8") as fh:
        doc = json.load(fh)
    assert doc["run"]["status"] == "completed"
    assert "moved_from" not in doc["run"], doc["run"]
    assert os.listdir(work) == [], os.listdir(work)


def test_a_barrier_run_keeps_an_empty_groups_columns(tmp_path):
    """BACKLOG 488 in a real QGIS: a group asked for and holding nobody
    keeps T_ and R_ (zeros) on the effort engine."""
    lyr, _ = _points()
    out = tmp_path / "effort.gpkg"
    processing.run(ALG_COUNTS, dict(
        layer=lyr, refmode=1, pop="pop", treatmode=1,
        treat=["none_here"], k="20", unit=100, barrier=_river(),
        barrierfield="cost", outfc=str(out), **SETTINGS))
    got = _read(out)
    assert {"T_none_here_20", "R_none_here_20", "Rounds_20"} <= set(got)
    assert np.nansum(_num(got["T_none_here_20"])) == 0


# ---------------------------------------------------- stats, parity
def test_value_statistics_match_the_engine(tmp_path):
    lyr, d = _points()
    out = tmp_path / "stats.gpkg"
    processing.run(ALG_STATS, dict(
        layer=lyr, refmode=1, pop="pop", values=["income"],
        measures=[0, 1], k="25", unit=100, outfc=str(out), **SETTINGS))
    got = _read(out)
    want = sb.dispatch("stats", d["x"], d["y"], unit_size=100.0,
                       weight=d["pop"], values={"income": d["income"]},
                       stats={"income": ["mean", "median"]},
                       k_values=[25], overshoot_mode="proportional",
                       self_potential=1.0, self_rule="include")
    cols = [c for c in want if c.startswith(("Mean_income", "Median_income",
                                              "Med_income"))]
    assert cols, sorted(want)
    for col in cols:
        assert col in got, f"{col} missing; wrote {sorted(got)}"
        np.testing.assert_allclose(_num(got[col]), want[col],
                                   rtol=1e-9, atol=1e-9, err_msg=col)


# ---------------------------------------------- tool 3b, pixels as mass
def test_pixel_reach_matches_the_shared_run(tmp_path):
    """BACKLOG 509 and 510 in a real QGIS: the raster read by QGIS's own
    GDAL (never rasterio), the chain's boxes as real Processing gives
    them, the tool hidden from the toolbox yet run by processing.run,
    and the numbers those of pixelsdoor.run for the same band."""
    from osgeo import gdal, osr

    from equipop.doors.pixelsdoor import run
    a = np.zeros((300, 300), dtype=np.uint8)
    a[100:150, 100:150] = 10                  # 25 ha of trees at 10 m
    a[250:300, 0:60] = 20                     # 30 ha of grass
    a[:, 299] = 255
    tif = tmp_path / "cover.tif"
    ds = gdal.GetDriverByName("GTiff").Create(str(tif), 300, 300, 1,
                                              gdal.GDT_Byte)
    ds.SetGeoTransform((674000.0, 10.0, 0.0, 6583000.0, 0.0, -10.0))
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(3006)
    ds.SetProjection(srs.ExportToWkt())
    band = ds.GetRasterBand(1)
    band.WriteArray(a)
    band.SetNoDataValue(255)
    ds.FlushCache()
    ds = None
    lyr, d = _points()
    out = tmp_path / "pixels.gpkg"
    processing.run("equipop:pixelreach", dict(
        layer=lyr, rasters=[str(tif)], value="", base="10 20",
        treatment="10", hectares="1 20", radius="300", cell="",
        outfc=str(out)))
    got = _read(out)
    payload = {"array": a, "x_min": 674000.0, "y_max": 6583000.0,
               "cell_w": 10.0, "cell_h": 10.0, "nodata": 255,
               "geographic": False}
    import pandas as pd
    want = run(pd.DataFrame({"x": d["x"], "y": d["y"]}), payload,
               value="1", base="10 20", treatment="10", hectares="1 20",
               radius="300", say=lambda *x: None)
    for col in ("Dist_1", "T_1", "R_1", "Dist_20", "T_20", "R_20",
                "B_r300", "T_r300", "R_r300"):
        assert col in got, f"{col} missing; wrote {sorted(got)}"
        np.testing.assert_allclose(_num(got[col]), want[col].to_numpy(),
                                   rtol=1e-9, atol=1e-9, err_msg=col)


def _tif3006(path, a, nodata=0):
    from osgeo import gdal, osr
    ds = gdal.GetDriverByName("GTiff").Create(str(path), a.shape[1],
                                              a.shape[0], 1,
                                              gdal.GDT_UInt16)
    ds.SetGeoTransform((674000.0, 10.0, 0.0, 6583000.0, 0.0, -10.0))
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(3006)
    ds.SetProjection(srs.ExportToWkt())
    band = ds.GetRasterBand(1)
    band.WriteArray(a)
    band.SetNoDataValue(nodata)
    ds.FlushCache()


def test_pixel_reach_names_two_files_by_their_layer_names(tmp_path):
    """BACKLOG 510 (John, 22 November 2026): two single-band files in
    the rasters box, listed NIR first, named in the formula by the
    layer names QGIS gives them - the files' names - with the ending
    left out. The numbers are pixelsdoor.run's for the same bands."""
    from equipop.doors.pixelsdoor import run
    red = np.full((300, 300), 1000, np.uint16)
    nir = np.full((300, 300), 1222, np.uint16)
    nir[100:150, 100:150] = 9000                   # 25 ha of NDVI 0.8
    _tif3006(tmp_path / "T33_B04_10m.tif", red)
    _tif3006(tmp_path / "T33_B08_10m.tif", nir)
    lyr, d = _points()
    out = tmp_path / "ndvi.gpkg"
    boxes = dict(value='ndvi("T33_B08_10m", "T33_B04_10m.tif")',
                 base="0,05 to 1", treatment="0,5 to 1",
                 hectares="1 20", radius="300", cell="")
    processing.run("equipop:pixelreach", dict(
        layer=lyr, rasters=[str(tmp_path / "T33_B08_10m.tif"),
                            str(tmp_path / "T33_B04_10m.tif")],
        outfc=str(out), **boxes))
    got = _read(out)
    pay = lambda a, name: {"bands": {1: a}, "x_min": 674000.0,
                           "y_max": 6583000.0, "cell_w": 10.0,
                           "cell_h": 10.0, "nodata": 0,
                           "geographic": False, "source": name}
    import pandas as pd
    want = run(pd.DataFrame({"x": d["x"], "y": d["y"]}),
               rasters=[("T33_B04_10m", pay(red, "T33_B04_10m.tif")),
                        ("T33_B08_10m", pay(nir, "T33_B08_10m.tif"))],
               say=lambda *x: None, **boxes)
    for col in ("Dist_1", "T_1", "R_1", "Dist_20", "B_r300", "R_r300"):
        assert col in got, f"{col} missing; wrote {sorted(got)}"
        np.testing.assert_allclose(_num(got[col]), want[col].to_numpy(),
                                   rtol=1e-9, atol=1e-9, err_msg=col)


def test_pixel_reach_honours_a_gdal_mask(tmp_path):
    """BACKLOG 512 c: a GeoTIFF whose west half is masked by the file's
    own mask, with NO nodata value. QGIS reads it through GDAL, and the
    masked pixels must have no value - the numbers are pixelsdoor.run's
    for the same band with the west half empty. BROKEN WITH: the mask
    band left unread - every pixel then counts."""
    from osgeo import gdal, osr
    from equipop.doors.pixelsdoor import run
    import pandas as pd
    a = np.ones((300, 300), np.uint8)
    path = str(tmp_path / "masked.tif")
    ds = gdal.GetDriverByName("GTiff").Create(path, 300, 300, 1,
                                              gdal.GDT_Byte)
    ds.SetGeoTransform((674000.0, 10.0, 0.0, 6583000.0, 0.0, -10.0))
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(3006)
    ds.SetProjection(srs.ExportToWkt())
    ds.GetRasterBand(1).WriteArray(a)
    ds.CreateMaskBand(gdal.GMF_PER_DATASET)
    m = np.full((300, 300), 255, np.uint8)
    m[:, :150] = 0
    ds.GetRasterBand(1).GetMaskBand().WriteArray(m)
    ds.FlushCache()
    ds = None
    lyr, d = _points()
    out = tmp_path / "masked.gpkg"
    boxes = dict(value="", base="", treatment="", hectares="1 20",
                 radius="300", cell="")
    processing.run("equipop:pixelreach", dict(
        layer=lyr, rasters=[path], outfc=str(out), **boxes))
    got = _read(out)
    west = a.astype(np.float32)
    west[:, :150] = np.nan
    want = run(pd.DataFrame({"x": d["x"], "y": d["y"]}),
               {"bands": {1: west}, "x_min": 674000.0,
                "y_max": 6583000.0, "cell_w": 10.0, "cell_h": 10.0,
                "nodata": None, "geographic": False},
               say=lambda *x: None, **boxes)
    for col in ("Dist_1", "Dist_20", "B_r300"):
        np.testing.assert_allclose(_num(got[col]), want[col].to_numpy(),
                                   rtol=1e-9, atol=1e-9, err_msg=col)


def test_pixel_reach_takes_a_raster_in_degrees(tmp_path):
    """R-59 (decision d, John, 26 November 2026: "(b)"): a WGS84
    GeoTIFF under people in SWEREF99 TM. QGIS places each counting
    pixel's centre with its own QgsCoordinateTransform; the numbers are
    those of the shared run placing them with pyproj, to well under a
    metre. Nothing is resampled. BROKEN WITH: a raster in degrees still
    counted as another system (the run is refused)."""
    from osgeo import gdal, osr
    from pyproj import Transformer
    from equipop.doors.pixelsdoor import run
    import pandas as pd
    lyr, d = _points()
    to_deg = Transformer.from_crs("EPSG:3006", "EPSG:4326", always_xy=True)
    lon, lat = to_deg.transform([673500.0, 677500.0], [6579500.0, 6583500.0])
    step = 0.0001
    w = int(np.ceil((lon[1] - lon[0]) / step))
    h = int(np.ceil((lat[1] - lat[0]) / step))
    rng = np.random.RandomState(11)
    a = (rng.uniform(0, 1, (h, w)) < 0.2).astype(np.uint8)   # 20% green
    path = str(tmp_path / "green_wgs84.tif")
    ds = gdal.GetDriverByName("GTiff").Create(path, w, h, 1, gdal.GDT_Byte)
    ds.SetGeoTransform((lon[0], step, 0.0, lat[1], 0.0, -step))
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)
    ds.SetProjection(srs.ExportToWkt())
    ds.GetRasterBand(1).WriteArray(a)
    ds.FlushCache()
    ds = None
    out = tmp_path / "deg.gpkg"
    boxes = dict(value="", base="1", treatment="", hectares="1 5",
                 radius="300", cell="")
    processing.run("equipop:pixelreach", dict(
        layer=lyr, rasters=[path], outfc=str(out), **boxes))
    got = _read(out)
    to_m = Transformer.from_crs("EPSG:4326", "EPSG:3006", always_xy=True)
    want = run(pd.DataFrame({"x": d["x"], "y": d["y"]}),
               {"bands": {1: a.astype(np.float32)}, "x_min": lon[0],
                "y_max": lat[1], "cell_w": step, "cell_h": step,
                "nodata": None, "geographic": True,
                "to_people": lambda x, y: to_m.transform(x, y)},
               say=lambda *x: None, **boxes)
    for col in ("Dist_1", "Dist_5", "B_r300"):
        np.testing.assert_allclose(_num(got[col]), want[col].to_numpy(),
                                   rtol=1e-3, atol=0.5, err_msg=col)


def _schools(n=8, seed=3):
    """Destinations in the same town, with a capacity field."""
    rng = np.random.RandomState(seed)
    x = 674000 + rng.uniform(0, 3000, n)
    y = 6580000 + rng.uniform(0, 3000, n)
    places = rng.randint(30, 200, n).astype(float)
    lyr = QgsVectorLayer("Point?crs=EPSG:3006&field=sid:integer"
                         "&field=places:double", "schools", "memory")
    feats = []
    for i in range(n):
        f = QgsFeature(lyr.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x[i], y[i])))
        f.setAttributes([i, float(places[i])])
        feats.append(f)
    assert lyr.dataProvider().addFeatures(feats)
    lyr.updateExtents()
    return lyr, {"x": x, "y": y, "places": places}


@pytest.mark.parametrize("choose", [0, 1, 2, 3])
def test_assignment_through_processing_run(tmp_path, choose):
    """Tool 7 (BACKLOG 515) through processing.run, written to
    GeoPackages and read back: the numbers are equipop.assign's for the
    same points, and the trips are lines."""
    import pandas as pd
    from equipop.assign import assign
    from equipop.doors.assigndoor import METHOD_KEYS
    people, d = _points()
    schools, s = _schools()
    out = {k: str(tmp_path / f"{k}.gpkg") for k in ("o", "d", "t")}
    processing.run("equipop:assignment", dict(
        origins=people, peoplefield="pop", dests=schools,
        capfield="places", choose=choose, decayhalf="700", runs="3",
        out_origins=out["o"], out_dests=out["d"], out_trips=out["t"]))
    want = assign(pd.DataFrame({"x": d["x"], "y": d["y"],
                                "pop": d["pop"]}),
                  pd.DataFrame({"x": s["x"], "y": s["y"],
                                "places": s["places"]}),
                  method=METHOD_KEYS[choose], people="pop",
                  capacity="places", half_life=700.0, runs=3)
    got = _read(out["o"])
    np.testing.assert_allclose(_num(got["Sim_Placed"]),
                               want.origins.Sim_Placed.to_numpy(),
                               rtol=1e-9, atol=1e-9)
    lyr = QgsVectorLayer(out["d"], "d", "ogr")
    loads = sorted((f["sid"], f["Sim_Load"]) for f in lyr.getFeatures())
    np.testing.assert_allclose([v for _, v in loads],
                               want.destinations.Sim_Load.to_numpy(),
                               rtol=1e-9, atol=1e-9)
    trips = QgsVectorLayer(out["t"], "t", "ogr")
    assert trips.isValid() and trips.featureCount() == len(want.trips)
    f = next(trips.getFeatures())
    assert len(list(f.geometry().vertices())) == 2      # one straight line


def test_day_through_processing_run_and_its_own_chain(tmp_path):
    """Tool 7b (BACKLOG 534) through processing.run: tier 1, written to
    GeoPackages, then a stop started from the CHAIN GeoPackage QGIS
    wrote and read back - the numbers are the shared half's for the
    same points, so the chain survived the round trip (its texts, its
    NULLs, its whole numbers)."""
    import pandas as pd
    from equipop.doors.daydoor import run, tables
    people, d = _points()
    schools, s = _schools()
    work = {k: str(tmp_path / f"w{k}.gpkg") for k in "pdtc"}
    shop = {k: str(tmp_path / f"s{k}.gpkg") for k in "pdtc"}
    boxes = dict(who="shop", opens="08:00", hours="8", breakat="12:00",
                 breakmin="45", dayruns="3", runseed="4")
    processing.run("equipop:day", dict(
        start=people, peoplefield="pop", whofield="fclass", dests=schools,
        capfield="places", tier=0, days=0, out_people=work["p"],
        out_dests=work["d"], out_daytrips=work["t"],
        out_chain=work["c"], **boxes))
    chain = QgsVectorLayer(work["c"], "chain", "ogr")
    assert chain.isValid()
    processing.run("equipop:day", dict(
        start=chain, dests=schools, capfield="places", tier=1,
        opens="16:45", closes="19:00", hours="0.5", days=2,
        runseed="4", out_people=shop["p"], out_dests=shop["d"],
        out_daytrips=shop["t"], out_chain=shop["c"]))
    frame = pd.DataFrame({"x": d["x"], "y": d["y"], "pop": d["pop"],
                          "fclass": d["types"]})
    dests = pd.DataFrame({"x": s["x"], "y": s["y"]})
    quiet = dict(say=lambda *a: None)
    a = run(frame, dests, capacity=s["places"], people_field="pop",
            who_field="fclass", tier=0, opens="08:00", hours="8",
            break_at="12:00", break_minutes="45", runs="3", seed="4",
            who="shop", **quiet)
    b = run(tables(a)["chain"], dests, capacity=s["places"], tier=1,
            opens="16:45", closes="19:00", hours="0.5", days=2, seed="4",
            **quiet)
    lyr = QgsVectorLayer(shop["p"], "p", "ogr")
    got = sorted((f["Home"], f["Sim_Placed"], f["Sim_NoTime"])
                 for f in lyr.getFeatures())
    want = b.origins.sort_values("Home")
    np.testing.assert_allclose(_num([g[1] for g in got]),
                               want.Sim_Placed.to_numpy(), atol=1e-9)
    np.testing.assert_allclose(_num([g[2] for g in got]),
                               want.Sim_NoTime.to_numpy(), atol=1e-9)
    trips = QgsVectorLayer(shop["t"], "t", "ogr")
    assert trips.isValid() and trips.featureCount() == len(b.trips)
    f = next(trips.getFeatures())
    assert len(list(f.geometry().vertices())) == 3   # anchor, place, anchor


def _town_areas():
    """Tool 1b's town (tests/test_areas_doors.py): four squares, two
    levels, and five points - on a border, on a corner, outside."""
    x0, y0 = 670000.0, 6580000.0
    areas = QgsVectorLayer("Polygon?crs=EPSG:3006&field=name:string(5)"
                           "&field=level:string(10)", "areas", "memory")
    feats = []
    for (a, b), name, level in zip(
            [(0, 1000), (1000, 2000), (0, 2000), (3000, 4000)],
            ["A", "B", "C", "E"], ["muni", "muni", "county", "muni"]):
        f = QgsFeature(areas.fields())
        f.setGeometry(QgsGeometry.fromPolygonXY([[
            QgsPointXY(x0 + a, y0), QgsPointXY(x0 + b, y0),
            QgsPointXY(x0 + b, y0 + 1000), QgsPointXY(x0 + a, y0 + 1000)]]))
        f.setAttributes([name, level])
        feats.append(f)
    assert areas.dataProvider().addFeatures(feats)
    pts = QgsVectorLayer("Point?crs=EPSG:3006&field=pid:integer"
                         "&field=pop:double&field=old:double"
                         "&field=inc:double", "pts", "memory")
    xy = [(500, 500), (1000, 500), (1500, 500), (2050, 500), (1000, 1000)]
    vals = [(10, 2, 100), (4, 1, 200), (6, 3, 300), (3, 0, 400),
            (1, 0, 500)]
    feats = []
    for i, ((x, y), v) in enumerate(zip(xy, vals)):
        f = QgsFeature(pts.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x0 + x, y0 + y)))
        f.setAttributes([i] + [float(a) for a in v])
        feats.append(f)
    assert pts.dataProvider().addFeatures(feats)
    return areas, pts


def test_summaries_by_area_through_processing_run(tmp_path):
    """Tool 1b (BACKLOG 521, R-61, R-62) through processing.run, written
    to GeoPackages and read back: the areas' numbers are worked by hand
    in tests/test_areas_doors.py, and the points carry their area's
    name as text, one set per level."""
    areas, pts = _town_areas()
    out_a, out_p = str(tmp_path / "a.gpkg"), str(tmp_path / "p.gpkg")
    processing.run("equipop:areasummaries", dict(
        areapoints=pts, areas=areas, areaname="name", arealevel="level",
        areapeople="pop", areacounts=["old"], areavalues=["inc"],
        areastats=[0, 1], areaoutside=0, out_areas=out_a,
        out_points=out_p))
    lyr = QgsVectorLayer(out_a, "a", "ogr")
    got = {f["name"]: (f["N"], f["Npts"], f["Mean_inc"])
           for f in lyr.getFeatures()}
    assert {k: v[:2] for k, v in got.items()} == {
        "A": (15, 3), "B": (9, 2), "C": (24, 5), "E": (0, 0)}
    assert got["A"][2] == pytest.approx(2300 / 15)
    p = _read(out_p)
    assert list(p["Area_muni"]) == ["A", "A", "B", "B", "A"]
    assert list(p["Area_county"]) == ["C"] * 5
    np.testing.assert_allclose(_num(p["N_muni"]), [15, 15, 9, 9, 15])


def test_summaries_by_area_refuse_points_for_overlapping_areas(tmp_path):
    areas, pts = _town_areas()
    with pytest.raises(QgsProcessingException, match="level field"):
        processing.run("equipop:areasummaries", dict(
            areapoints=pts, areas=areas, areapeople="pop",
            out_areas=str(tmp_path / "a.gpkg"),
            out_points=str(tmp_path / "p.gpkg")))


# ------------------------------------- tool 3c: layers onto the grid
A_CELL = 0.01


def _cell(gx, gy):
    """Centre of the little country's cell (tests/test_grid_doors.py):
    column gx from 30 E, row gy counted DOWN from 2.99 S."""
    return 30.0 + (gx + 0.5) * A_CELL, -2.99 - (gy + 0.5) * A_CELL


def _grid_file(path, driver="GPKG"):
    """Tool 3's points for five cells, written to a real file and
    opened from it - so the layer tool 3c writes into is OGR's, with a
    GeoPackage's own fid, not a memory layer."""
    from qgis.core import QgsCoordinateTransformContext, QgsVectorFileWriter
    mem = QgsVectorLayer(
        "Point?crs=EPSG:4326&field=CellId:integer&field=gx:double"
        "&field=gy:double&field=ppp_2020:double&field=iso3:string(3)",
        "grid", "memory")
    feats = []
    for k, ((gx, gy), pop) in enumerate(zip(
            [(0, 0), (1, 0), (2, 0), (0, 1), (2, 2)],
            [10.0, 20.0, 30.0, 40.0, 50.0])):
        f = QgsFeature(mem.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(*_cell(gx, gy))))
        f.setAttributes([k, float(gx), float(gy), pop, "BDI"])
        feats.append(f)
    assert mem.dataProvider().addFeatures(feats)
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = driver
    err = QgsVectorFileWriter.writeAsVectorFormatV3(
        mem, str(path), QgsCoordinateTransformContext(), opts)
    assert err[0] == QgsVectorFileWriter.WriterError.NoError, err
    lyr = QgsVectorLayer(str(path), "grid", "ogr")
    assert lyr.isValid() and lyr.featureCount() == 5
    return lyr


def _pois_utm():
    """The points of interest of tests/test_grid_doors.py, in UTM 35 S:
    QGIS has to place them on the degree grid itself."""
    from pyproj import Transformer
    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32735",
                                  always_xy=True)
    lyr = QgsVectorLayer("Point?crs=EPSG:32735&field=fclass:string(20)",
                         "pois", "memory")
    feats = []
    for (gx, gy, dx, dy), cls in zip(
            [(0, 0, -0.3, 0.2), (0, 0, 0.4, -0.4), (0, 0, 0, 0),
             (2, 0, 0.1, 0.1), (1, 0, 0.2, 0.2), (1, 1, 0, 0.3),
             (40, 40, 0, 0)],
            ["pharmacy", "pharmacy", "school", "school", "cafe",
             "pharmacy", "school"]):
        x, y = _cell(gx, gy)
        f = QgsFeature(lyr.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(*to_utm.transform(
            x + dx * A_CELL, y + dy * A_CELL))))
        f.setAttributes([cls])
        feats.append(f)
    assert lyr.dataProvider().addFeatures(feats)
    return lyr


def _grid_rows(path):
    """The file as it is on disk now: rows in file order."""
    lyr = QgsVectorLayer(str(path), "back", "ogr")
    assert lyr.isValid()
    names = lyr.fields().names()
    rows = []
    for f in lyr.getFeatures():
        p = f.geometry().asPoint()
        row = dict(zip(names, f.attributes()))
        row["x"], row["y"] = p.x(), p.y()
        rows.append(row)
    return names, rows


def _gridlayers():
    """Tool 3c is withheld from 1.70.0 (John, 9 December 2026: "leave
    the 3c out for now"), so the provider does not register it and
    "equipop:gridlayers" does not resolve. Its tests run it directly."""
    from equipop_qgis.alg_gridlayers import GridLayers
    return GridLayers().create()


def test_layers_onto_the_grid_write_into_the_geopackage_itself(tmp_path):
    """Tool 3c (BACKLOG 548; R-66 to R-69) through processing.run on a
    real GeoPackage: the classes listed become columns of the SAME
    file, a real 0 where a cell has none, and the pharmacy where nobody
    lives becomes a new row - numbered by the GeoPackage, with tool 3's
    CellId, gx and gy continued. The layer comes in UTM and is placed
    by QGIS. Then roads are added to the same file, in metres."""
    from pyproj import Geod
    path = tmp_path / "grid.gpkg"
    grid = _grid_file(path)
    out = processing.run(_gridlayers(), dict(
        gridtable=grid, gridlayer=_pois_utm(), gridclass="fclass",
        gridclasses="pharmacy, school", gridname="pois", gridhow=0))
    assert out["OUTPUT"] == grid.id()
    del grid
    names, rows = _grid_rows(path)
    assert names[-2:] == ["pois_pharmacy", "pois_school"]
    assert [r["pois_pharmacy"] for r in rows] == [2.0, 0, 0, 0, 0, 1]
    assert [r["pois_school"] for r in rows] == [1.0, 0, 1, 0, 0, 0]
    assert [r["ppp_2020"] for r in rows] == [10.0, 20, 30, 40, 50, 0]
    new = rows[5]
    assert (new["CellId"], new["gx"], new["gy"]) == (5, 1.0, 1.0)
    assert (new["x"], new["y"]) == pytest.approx(_cell(1, 1), abs=1e-9)
    v = new["iso3"]                   # no text: NULL, not the word
    assert v is None or (hasattr(v, "isNull") and v.isNull())
    fids = [r["fid"] for r in rows]
    assert len(set(fids)) == 6 and all(isinstance(i, int) for i in fids)

    # a second layer into the same file: a road along the top row
    x0, y0 = _cell(0, 0)
    x2, _ = _cell(2, 0)
    roads = QgsVectorLayer("LineString?crs=EPSG:4326"
                           "&field=fclass:string(20)", "roads", "memory")
    feats = []
    for line, cls in (([(x0, y0), (x2, y0)], "primary"),
                      ([(x0, y0), (x0, y0 - A_CELL)], "track")):
        f = QgsFeature(roads.fields())
        f.setGeometry(QgsGeometry.fromPolylineXY(
            [QgsPointXY(*p) for p in line]))
        f.setAttributes([cls])
        feats.append(f)
    assert roads.dataProvider().addFeatures(feats)
    grid = QgsVectorLayer(str(path), "grid", "ogr")
    processing.run(_gridlayers(), dict(
        gridtable=grid, gridlayer=roads, gridclass="fclass",
        gridclasses="primary", gridname="roads", gridhow=0))
    del grid
    names, rows = _grid_rows(path)
    true = Geod(ellps="WGS84").line_length([x0, x2], [y0, y0])
    got = [r["roads_primary"] for r in rows]
    assert sum(got) == pytest.approx(true, rel=1e-9)
    assert got[:3] == pytest.approx([true / 4, true / 2, true / 4],
                                    rel=1e-6)
    assert got[3:] == [0.0, 0.0, 0.0]
    assert [r["pois_pharmacy"] for r in rows] == [2.0, 0, 0, 0, 0, 1]


def test_layers_onto_the_grid_refuse_without_touching_the_file(tmp_path):
    """Refusals leave the file as it was: an empty classes box (answered
    with what the layer holds), a column name the table has, a table
    being edited."""
    path = tmp_path / "grid.gpkg"
    grid = _grid_file(path)
    before = _grid_rows(path)
    with pytest.raises(QgsProcessingException,
                       match=r"pharmacy \(3\), school \(3\), cafe \(1\)"):
        processing.run(_gridlayers(), dict(
            gridtable=grid, gridlayer=_pois_utm(), gridclass="fclass",
            gridclasses="", gridname="pois", gridhow=0))
    with pytest.raises(QgsProcessingException,
                       match="already has a column 'ppp_2020'"):
        processing.run(_gridlayers(), dict(
            gridtable=grid, gridlayer=_pois_utm(), gridclass="",
            gridclasses="", gridname="PPP_2020", gridhow=0))
    assert grid.startEditing()
    with pytest.raises(QgsProcessingException, match="being edited"):
        processing.run(_gridlayers(), dict(
            gridtable=grid, gridlayer=_pois_utm(), gridclass="fclass",
            gridclasses="school", gridname="pois", gridhow=0))
    grid.rollBack()
    del grid
    assert _grid_rows(path) == before


def test_layers_onto_the_grid_in_a_shapefile(tmp_path):
    """A shapefile holds ten characters of field name: a longer one is
    refused before anything is written, a short one goes in - and the
    new row with it."""
    path = tmp_path / "grid.shp"
    grid = _grid_file(path, driver="ESRI Shapefile")
    with pytest.raises(QgsProcessingException,
                       match="at most 10 characters"):
        processing.run(_gridlayers(), dict(
            gridtable=grid, gridlayer=_pois_utm(), gridclass="fclass",
            gridclasses="pharmacy, school", gridname="pois", gridhow=0))
    assert "pois_pharm" not in grid.fields().names()
    processing.run(_gridlayers(), dict(
        gridtable=grid, gridlayer=_pois_utm(), gridclass="fclass",
        gridclasses="ph=pharmacy, school", gridname="p", gridhow=1))
    del grid
    names, rows = _grid_rows(path)
    assert names[-2:] == ["p_ph", "p_school"]
    assert [r["p_ph"] for r in rows] == [2.0, 0, 0, 0, 0, 1]
    assert [r["p_school"] for r in rows] == [1.0, 0, 1, 0, 0, 0]
    assert rows[5]["CellId"] == 5 and rows[5]["ppp_2020"] == 0.0


# ------------------------------- tool 3d: point layers into one layer
def _merged_rows(path):
    lyr = QgsVectorLayer(str(path), "back", "ogr")
    assert lyr.isValid(), path
    names = lyr.fields().names()
    rows = []
    for f in lyr.getFeatures():
        p = f.geometry().asPoint()
        row = dict(zip(names, f.attributes()))
        row["x"], row["y"] = p.x(), p.y()
        rows.append(row)
    return lyr.crs().authid(), names, rows


def _empty(v):
    return v is None or (hasattr(v, "isNull") and v.isNull())


def test_the_merged_layer_never_replaces_the_file_of_its_layers(
        tmp_path):
    """BACKLOG 556 in a real QGIS: tool 3d given the bare path of the
    GeoPackage its layers came from replaced the whole file - every
    layer in it - before this guard (found 9 December 2026). Refused;
    a new layer in that GeoPackage is still written."""
    from osgeo import ogr
    grid_path = tmp_path / "grid.gpkg"
    grid = _grid_file(grid_path)
    pois = _pois_utm()
    from qgis.core import QgsProcessingOutputLayerDefinition
    before = [lyr.GetName() for lyr in ogr.Open(str(grid_path))]
    # as a script names the file, and as the dialog does (BACKLOG 561:
    # the stand-in cannot try this guard with the dialog's object)
    for box in (str(grid_path),
                QgsProcessingOutputLayerDefinition(str(grid_path))):
        with pytest.raises(Exception, match="where layer 1"):
            processing.run("equipop:mergepoints", dict(
                mergelayers=[grid, pois], mergenames="pop, poi",
                out_merged=box))
        assert [lyr.GetName()
                for lyr in ogr.Open(str(grid_path))] == before
        assert _grid_rows(grid_path)
    processing.run("equipop:mergepoints", dict(
        mergelayers=[grid, pois], mergenames="pop, poi",
        out_merged=f"ogr:dbname='{grid_path}' table=\"merged\" (geom)"))
    after = [lyr.GetName() for lyr in ogr.Open(str(grid_path))]
    assert set(before) | {"merged"} == set(after)


def test_point_layers_become_one_layer_in_the_first_one_s_system(tmp_path):
    """Tool 3d (BACKLOG 549; R-70 to R-74) through processing.run: the
    five population points of a GeoPackage in degrees and seven places
    in UTM 35 S become twelve rows of a NEW GeoPackage in degrees.
    Each has its own values; where its layer has no such field a
    number is 0 and a text is empty - values, not NULL. The places are
    placed by QGIS, to where pyproj puts them. The two layers are as
    they were. Then a third layer is added to the result."""
    from pyproj import Transformer
    grid_path = tmp_path / "grid.gpkg"
    grid = _grid_file(grid_path)
    pois = _pois_utm()
    before = _grid_rows(grid_path)
    out = tmp_path / "merged.gpkg"
    got = processing.run("equipop:mergepoints", dict(
        mergelayers=[grid, pois], mergenames="pop, poi",
        out_merged=str(out)))
    assert str(got["out_merged"]).startswith(str(out))
    crs, names, rows = _merged_rows(out)
    assert crs == "EPSG:4326"
    assert names == ["fid", "layer", "CellId", "gx", "gy", "ppp_2020",
                     "iso3", "fclass"]
    assert [r["layer"] for r in rows] == ["pop"] * 5 + ["poi"] * 7
    assert [r["ppp_2020"] for r in rows] == [10.0, 20, 30, 40, 50] + [0.0] * 7
    assert [r["CellId"] for r in rows] == [0, 1, 2, 3, 4] + [0] * 7
    assert all(isinstance(r["CellId"], int) for r in rows)
    assert [r["fclass"] for r in rows] == [""] * 5 + [
        "pharmacy", "pharmacy", "school", "school", "cafe", "pharmacy",
        "school"]
    assert [r["iso3"] for r in rows] == ["BDI"] * 5 + [""] * 7
    assert not [r for r in rows if _empty(r["fclass"]) or _empty(r["iso3"])]
    # the population points where they were; the places where pyproj
    # puts them
    assert (rows[0]["x"], rows[0]["y"]) == pytest.approx(_cell(0, 0),
                                                         abs=1e-12)
    back = Transformer.from_crs("EPSG:32735", "EPSG:4326", always_xy=True)
    for r, f in zip(rows[5:], pois.getFeatures()):
        p = f.geometry().asPoint()
        assert (r["x"], r["y"]) == pytest.approx(
            back.transform(p.x(), p.y()), abs=1e-8)
    # the layers themselves were only read
    assert _grid_rows(grid_path) == before
    assert pois.featureCount() == 7 and pois.fields().names() == ["fclass"]
    assert pois.crs().authid() == "EPSG:32735"

    # one more layer, into a new result: the earlier rows keep `layer`
    schools = QgsVectorLayer("Point?crs=EPSG:4326&field=pupils:integer"
                             "&field=fclass:string(20)", "schools",
                             "memory")
    f = QgsFeature(schools.fields())
    f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(*_cell(1, 1))))
    f.setAttributes([310, "school"])
    assert schools.dataProvider().addFeatures([f])
    merged = QgsVectorLayer(str(out), "merged", "ogr")
    out2 = tmp_path / "merged2.gpkg"
    processing.run("equipop:mergepoints", dict(
        mergelayers=[merged, schools], mergenames="",
        out_merged=str(out2)))
    del merged
    _crs, names, rows = _merged_rows(out2)
    assert [r["layer"] for r in rows] == ["pop"] * 5 + ["poi"] * 7 + [
        "schools"]
    assert "merged_fclass" in names and "schools_fclass" in names
    assert [r["pupils"] for r in rows] == [0] * 12 + [310]
    assert rows[5]["merged_fclass"] == "pharmacy"
    assert rows[12]["schools_fclass"] == "school"
    assert rows[12]["merged_fclass"] == "" and rows[12]["ppp_2020"] == 0.0
    assert len(_merged_rows(out)[2]) == 12          # the first result kept


def test_point_layers_into_a_shapefile_and_a_multipoint(tmp_path):
    """A shapefile holds ten characters of field name: a longer one is
    refused before anything is written, short ones go in - 0 and empty
    as in a GeoPackage. And a multipoint of two points is one row at
    their middle, said in a warning."""
    grid = _grid_file(tmp_path / "grid.gpkg")
    multi = QgsVectorLayer("MultiPoint?crs=EPSG:4326&field=name:string(20)"
                           "&field=iso3:string(3)", "places", "memory")
    feats = []
    for wkt, name in (("MultiPoint ((30.0 -3.0),(30.02 -3.0))", "two"),
                      ("MultiPoint ((30.01 -3.01))", "one")):
        f = QgsFeature(multi.fields())
        f.setGeometry(QgsGeometry.fromWkt(wkt))
        f.setAttributes([name, "RWA"])
        feats.append(f)
    assert multi.dataProvider().addFeatures(feats)
    out = tmp_path / "merged.shp"
    with pytest.raises(QgsProcessingException, match="SHAPEFILE"):
        processing.run("equipop:mergepoints", dict(
            mergelayers=[grid, multi], mergenames="population, places",
            out_merged=str(out)))
    assert not out.exists()

    from qgis.core import QgsProcessingFeedback

    class Heard(QgsProcessingFeedback):
        def __init__(self):
            super().__init__()
            self.warned = []

        def pushWarning(self, text):
            self.warned.append(text)

    fb = Heard()
    processing.run("equipop:mergepoints", dict(
        mergelayers=[grid, multi], mergenames="pop, pl",
        out_merged=str(out)), feedback=fb)
    _crs, names, rows = _merged_rows(out)
    assert names == ["layer", "CellId", "gx", "gy", "ppp_2020",
                     "pop_iso3", "name", "pl_iso3"]
    assert [r["layer"] for r in rows] == ["pop"] * 5 + ["pl", "pl"]
    assert (rows[5]["x"], rows[5]["y"]) == pytest.approx((30.01, -3.0))
    assert (rows[6]["x"], rows[6]["y"]) == pytest.approx((30.01, -3.01))
    assert [r["ppp_2020"] for r in rows[5:]] == [0.0, 0.0]
    assert [r["pop_iso3"] for r in rows[:5]] == ["BDI"] * 5
    # a shapefile cannot tell an empty text from none: QGIS reads
    # either back
    assert all(_empty(r["pop_iso3"]) or r["pop_iso3"] == ""
               for r in rows[5:])
    assert any("1 features of 'pl' hold several points" in w
               for w in fb.warned)


# ---------------------------------------- the record's input (568, 591)
def _town_on_disk(folder):
    """The town as a GeoPackage on disk, opened under a LABEL that is
    not its name - as a layer is in anybody's layers panel."""
    from qgis.core import QgsProject
    mem, _ = _points(60)
    path = folder / "in.gpkg"
    processing.run(ALG_COUNTS, dict(
        layer=mem, refmode=1, pop="pop", k="10", unit=100,
        outfc=str(path), **SETTINGS))
    lyr = QgsVectorLayer(str(path), "the label in the panel", "ogr")
    assert lyr.isValid()
    QgsProject.instance().addMapLayer(lyr)
    return lyr, path


def test_the_record_names_the_input_s_data_not_its_label(tmp_path):
    """BACKLOG 591, found here and nowhere else. What
    parameterAsSource() hands a tool has sourceName() - the label in
    the layers panel - and NO source(). The stand-in had invented one
    (BACKLOG 348), so every test passed and in QGIS the record named
    its input "the label in the panel" and measured nothing.

    The layer is reached through the parameter, in each of the ways a
    box can hold it: the layer, its id, and the definition the dialog
    makes for "selected features only".

    BROKEN WITH: source_uri(source) asked of the source alone."""
    import hashlib
    import json
    from qgis.core import (QgsProcessingFeatureSourceDefinition,
                           QgsProject)
    lyr, path = _town_on_disk(tmp_path)
    try:
        ways = {
            "layer": (ALG_COUNTS, lyr, {}),
            "id": (ALG_COUNTS, lyr.id(), {}),
            "definition": (ALG_COUNTS, QgsProcessingFeatureSourceDefinition(
                lyr.id(), False), {}),
            "tool2": (ALG_STATS, lyr, dict(values=["income"],
                                           measures=[0])),
        }
        for way, (alg, box, more) in ways.items():
            processing.run(alg, dict(
                layer=box, refmode=1, pop="pop", k="20", unit=100,
                outfc=str(tmp_path / f"{way}.gpkg"), **more, **SETTINGS))
            with open(tmp_path / f"{way}.meta.json",
                      encoding="utf-8") as fh:
                doc = json.load(fh)
            with open(path, "rb") as fh:
                md5 = hashlib.md5(fh.read()).hexdigest()
            named = doc["run"]["source"]
            assert os.path.normcase(os.path.normpath(
                named.partition("|")[0])) == os.path.normcase(
                os.path.normpath(str(path))), (way, named)
            got = doc["inputs"][0]
            assert got["md5"] == md5, way
            assert got["rows"] == 60 and got["crs_in"] == "EPSG:3006"
            assert "the label in the panel" not in json.dumps(
                doc["inputs"]), way
    finally:
        QgsProject.instance().removeMapLayer(lyr.id())


def test_a_layer_in_memory_still_goes_by_its_label(tmp_path):
    """A memory layer's "source" describes its fields and carries an
    id of the session. The label is what a reader can use."""
    import json
    lyr, _ = _points(60)
    processing.run(ALG_COUNTS, dict(
        layer=lyr, refmode=1, pop="pop", k="20", unit=100,
        outfc=str(tmp_path / "out.gpkg"), **SETTINGS))
    with open(tmp_path / "out.meta.json", encoding="utf-8") as fh:
        doc = json.load(fh)
    assert doc["run"]["source"] == "town"
    assert "uid=" not in json.dumps(doc)


def test_a_database_layer_s_password_is_not_what_the_door_records():
    """BACKLOG 568, the QGIS half, on REAL layers. The review had a
    stand-in whose source() carried a password. A real database layer
    does: source() holds it, publicSource() has it taken out, and the
    door asks for the second. No database is reached - the layers are
    not valid, and a layer that is not valid still says what it was
    asked to open.

    BROKEN WITH: source() asked before publicSource()."""
    from qgis.core import QgsProviderRegistry
    from equipop.meta import public_form
    from equipop_qgis.base import EquipopAlgorithm
    secret = "s3cret-pw"
    uri = ("dbname='gis' host=127.0.0.1 port=9 user='anna' "
           f"password='{secret}' sslmode=disable key='id' "
           'table="public"."people" (geom)')
    tried = 0
    for provider, text in (
            ("postgres", uri),
            ("ogr", "PG:dbname=gis host=127.0.0.1 port=9 user=anna "
                    f"password={secret}")):
        if QgsProviderRegistry.instance().providerMetadata(
                provider) is None:
            continue
        lyr = QgsVectorLayer(text, "people in the database", provider)
        if secret not in lyr.source():
            continue             # this QGIS does not keep it: nothing to test
        tried += 1
        got = EquipopAlgorithm.source_uri(None, lyr)
        assert secret not in got, (provider, got)
        assert "127.0.0.1" in got and "anna" in got, (provider, got)
        # it is QGIS's own public form that the door asks for, with the
        # record's rule over it - not the source with that rule alone.
        # And the rule is needed over it: QGIS's public form is not the
        # same in every version. 3.38 leaves the password of an OGR
        # "PG:" source in where it ends the text (seen in the checks);
        # 3.44 takes it out.
        assert got == public_form(lyr.publicSource()), (provider, got)
    if not tried:
        pytest.skip("no provider here keeps a password in a layer's source")


# ------------------------------------- a layer that is not whole (570)
def _cells(ids):
    """A results table as tools 3 and 4 hand it to their writer: three
    cells of 100, 200 and 300 people."""
    import pandas as pd
    n = len(ids)
    return pd.DataFrame({"EastWest": 674000.0 + 100.0 * np.arange(n),
                         "NorthSouth": np.full(n, 6583000.0),
                         "CellId": ids,
                         "pop": 100.0 * (1 + np.arange(n))})


_CELLS_MAN = {"projection": {"epsg": 3006}, "crs": "EPSG:3006"}


def _table_tool(which):
    from equipop_qgis.alg_continental import ContinentalRasters
    from equipop_qgis.alg_demography import SpatialDemography
    alg = {3: ContinentalRasters, 4: SpatialDemography}[which]()
    alg.initAlgorithm()
    return alg


def _held(path):
    """(rows, people) in the file, read back through OGR."""
    lyr = QgsVectorLayer(str(path), "out", "ogr")
    assert lyr.isValid(), f"QGIS cannot open what it wrote: {path}"
    feats = list(lyr.getFeatures())
    return len(feats), sum(float(f["pop"]) for f in feats)


def _write_cells(which, out, ids=(1, 2, 3), feedback=None, sink=None):
    """Tool 3's or tool 4's own writer, on a real context, feedback and
    GeoPackage. Returns (the destination or None, the refusal or "").

    The tools are not run whole: a folder of rasters needs rasterio,
    which this QGIS environment does not have. What BACKLOG 570 is
    about is the writing, and that is all of QGIS's own here.

    Nothing of the run is kept alive when this returns - a sink that
    is still referenced has not closed its file."""
    import gc
    from qgis.core import QgsProcessingContext, QgsProcessingFeedback
    alg = _table_tool(which)
    if sink is not None:
        real = alg.parameterAsSink

        def wrapped(*a, **kw):
            s, dest = real(*a, **kw)
            return sink(s), dest
        alg.parameterAsSink = wrapped
    ctx = QgsProcessingContext()
    fb = feedback or QgsProcessingFeedback()
    dest, said = None, ""
    try:
        dest = alg._write(_cells(list(ids)), _CELLS_MAN,
                          {"OUTPUT": str(out), "outcrs": None}, ctx, fb)
    except QgsProcessingException as e:
        said = str(e)
    del alg, ctx
    gc.collect()
    return dest, said


@pytest.mark.parametrize("which", [3, 4])
def test_tools_3_and_4_write_a_whole_layer(tmp_path, which):
    """The shared writer in a real QGIS: three cells, 600 people, and
    QGIS's own last flush says yes (BACKLOG 570)."""
    out = tmp_path / "cells.gpkg"
    dest, said = _write_cells(which, out)
    assert said == "" and dest
    assert _held(out) == (3, 600.0)


@pytest.mark.parametrize("which", [3, 4])
def test_a_row_the_geopackage_refuses_is_never_a_finished_layer(
        tmp_path, which):
    """THE REVIEW'S CASE, WITH NOTHING STANDING IN. The second cell has
    a number past 32 bits, which the layer's whole-number field cannot
    hold. QGIS 3.44 refuses that row (addFeature answers False) - and
    until BACKLOG 570 both tools went on and returned the GeoPackage,
    holding two cells and 400 people of three and 600.

    Whatever this QGIS does with such a row, a destination that comes
    back holds every row; and where the row is refused, the run stops
    at it, in QGIS's own words, with one row in the file."""
    out = tmp_path / "cells.gpkg"
    dest, said = _write_cells(which, out, ids=(1, 2 ** 40, 3))
    rows, people = _held(out)
    if dest:
        assert (rows, people) == (3, 600.0), (
            "a layer short of rows was returned as finished")
        return
    assert said.startswith("The writing stopped at row 2 of 3: "), said
    assert f"{out} holds the first 1 row only: delete it" in said, said
    assert (rows, people) == (1, 100.0)
    if Qgis.versionInt() >= 34400:
        assert "CellId" in said, said          # QGIS names the field


class _RefusesSecond:
    """A real sink, with one answer changed: the second row is not
    kept, and False is the answer - what a full disk gives. So the
    stop is seen on every QGIS, whatever each does with a large
    number."""

    def __init__(self, real):
        self.real, self.asked = real, 0

    def addFeature(self, f, *a):
        self.asked += 1
        if self.asked == 2:
            return False
        return self.real.addFeature(f, *a)

    def flushBuffer(self):
        return self.real.flushBuffer()

    def lastError(self):
        return "No space left on device."


class _RefusesFlush(_RefusesSecond):
    def addFeature(self, f, *a):
        return self.real.addFeature(f, *a)

    def flushBuffer(self):
        self.real.flushBuffer()
        return False


@pytest.mark.parametrize("which", [3, 4])
def test_a_refusal_stops_the_run_with_the_rows_counted(tmp_path, which):
    out = tmp_path / "cells.gpkg"
    dest, said = _write_cells(which, out, sink=_RefusesSecond)
    assert dest is None
    assert said.startswith(
        "The writing stopped at row 2 of 3: No space left on device. ")
    assert "holds the first 1 row only: delete it, and run again." in said
    assert _held(out) == (1, 100.0)


@pytest.mark.parametrize("which", [3, 4])
def test_a_last_flush_that_fails_stops_the_run(tmp_path, which):
    out = tmp_path / "cells.gpkg"
    dest, said = _write_cells(which, out, sink=_RefusesFlush)
    assert dest is None
    assert said.startswith("The last rows did not reach "), said
    assert "No space left on device. " in said
    assert said.endswith("NOTHING HAS BEEN REPORTED AS SUCCESSFUL.")


@pytest.mark.parametrize("which", [3, 4])
def test_cancel_while_writing_stops_the_run(tmp_path, which):
    """Cancel used to be answered by returning the destination, with
    one cell and 100 people in it (seen in QGIS 3.44)."""
    from qgis.core import QgsProcessingFeedback

    class Pressed(QgsProcessingFeedback):
        asked = 0

        def isCanceled(self):
            self.asked += 1
            return self.asked > 1

    out = tmp_path / "cells.gpkg"
    dest, said = _write_cells(which, out, feedback=Pressed())
    assert dest is None
    assert said.startswith("Cancelled at row 2 of 3. "), said
    assert said.endswith("holds the first 1 row only: delete it, and "
                         "run again.")
    assert _held(out) == (1, 100.0)
