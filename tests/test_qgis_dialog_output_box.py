# -*- coding: utf-8 -*-
"""BACKLOG 561 - from the dialog, QGIS's shapefile check sees the shapefile.

The Processing DIALOG hands an output box over as an object, a
QgsProcessingOutputLayerDefinition; a script (processing.run) passes a
string. Turned into text, the object holds the path and is not the
path (read off a real QGIS 3.38, 3.44 and 4):

    <QgsProcessingOutputLayerDefinition {'sink':C:/x/out.shp,
    'createOptions': {}}>

The ten-character check for a shapefile read the box with str() and
asked whether the text ENDS in .shp (BACKLOG 489). From a script it
does. From the dialog it ends in "'createOptions': {}}>", so the check
saw no shapefile: a run that a script was refused went through, and a
field called T_a_long_group_name_20 went to a file whose names OGR cuts
to ten characters on its own terms.

Found on 25 December 2026 while building 560, once the stand-in had the
dialog's class and printed it as QGIS does. Every test here runs both
ways: as a script fills the box, and as the dialog fills it.
"""
import os
import re
import sys

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.join(ROOT, "tests"), os.path.join(ROOT, "qgis")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import qgis_stub                                           # noqa: E402

qgis_stub.install()

from qgis.core import (QgsProcessingException,             # noqa: E402
                       QgsProcessingFeedback,
                       QgsProcessingOutputLayerDefinition)
from equipop_qgis.alg_counts import CountsAndShares        # noqa: E402
from equipop_qgis.alg_stats import ValueStatistics         # noqa: E402
from test_qgis_door import _run                            # noqa: E402

BOX = {
    "a script": lambda path: path,
    "the dialog": lambda path: QgsProcessingOutputLayerDefinition(path),
}
WAYS = sorted(BOX)


def _people():
    return qgis_stub.source_from(pd.DataFrame({
        "x": [0.0, 1, 2, 3], "y": [0.0, 1, 2, 3],
        "pop": [1.0, 1, 1, 1],
        "some_long_group_name": [1.0, 0, 1, 0],
        "sg": [1.0, 0, 1, 0],
        "fclass": ["school", "bar", "school", "shop"]}))


@pytest.fixture
def no_engine(monkeypatch):
    """A refusal BEFORE the run: the engine must never be reached."""
    import equipop.stata_bridge as sb

    def boom(*a, **k):
        raise AssertionError("the engine ran before the refusal")
    monkeypatch.setattr(sb, "dispatch", boom)


# ------------------------------------------------ tool 1, before the run
@pytest.mark.parametrize("way", WAYS)
def test_a_long_count_field_is_refused_for_a_shapefile(no_engine, way):
    """BROKEN WITH: `str(parameters.get(out or self.OUT) or "")` in
    refuse_long_names - the dialog's run goes through."""
    with pytest.raises(QgsProcessingException) as e:
        _run(CountsAndShares, _people(), pop="pop", treatmode=[1],
             treat=["some_long_group_name"], k="2",
             outfc=BOX[way]("/tmp/results.shp"))
    msg = str(e.value)
    assert "SHAPEFILE" in msg and "GeoPackage" in msg
    assert "T_some_long_group_name_2" in msg


@pytest.mark.parametrize("way", WAYS)
def test_a_long_group_name_is_refused_for_a_shapefile(no_engine, way):
    """Box 2c's names, known only once the table is read (489)."""
    with pytest.raises(QgsProcessingException) as e:
        _run(CountsAndShares, _people(), treatmode=[2],
             treatcatfield="fclass",
             treattable=["school", "some_long_group_name"], k="2",
             outfc=BOX[way]("/tmp/results.shp"))
    assert "SHAPEFILE" in str(e.value)


@pytest.mark.parametrize("way", WAYS)
def test_the_writer_refuses_too_and_makes_no_file(monkeypatch, way):
    """489's net under the predictions: with them blanked out, write()
    still refuses, before the file is made.
    BROKEN WITH: the same str() in refuse_long_names, which write()
    calls."""
    import equipop.doors.fields as fields
    monkeypatch.setattr(fields, "predict_result_fields",
                        lambda *a, **k: [])
    params = {}
    with pytest.raises(QgsProcessingException) as e:
        _run(CountsAndShares, _people(), treatmode=[2],
             treatcatfield="fclass",
             treattable=["school", "some_long_group_name"], k="2",
             outfc=BOX[way]("/tmp/results.shp"), _sinks=params)
    assert "SHAPEFILE" in str(e.value)
    assert "outfc" not in params, "the file was made before the refusal"


# ---------------------------------------------------------------- tool 2
@pytest.mark.parametrize("way", WAYS)
def test_value_statistics_are_refused_for_a_shapefile(no_engine, way):
    """Tool 2 goes through check_target as tool 1 does."""
    with pytest.raises(QgsProcessingException) as e:
        _run(ValueStatistics, _people(), pop="pop",
             values=["some_long_group_name"], measures=[0], k="2", r="",
             outfc=BOX[way]("/tmp/results.shp"))
    assert "SHAPEFILE" in str(e.value)


# ------------------------------- a tool whose output has its own name
@pytest.mark.parametrize("way", WAYS)
def test_tool_3d_is_refused_for_a_shapefile(way):
    """Tool 3d names its output box out_merged and makes its own sink.
    gis_osm_pois_free_1_name is more than a shapefile's ten characters."""
    from test_point_merge import _qgis
    alg, p, layers = _qgis(mergenames="",
                           out_merged=BOX[way]("C:/data/merged.shp"))
    with pytest.raises(QgsProcessingException, match="SHAPEFILE"):
        alg.processAlgorithm(p, None, QgsProcessingFeedback())
    assert "_sinks" not in p
    assert all(lyr.calls == [] for lyr in layers)


# ------------------------------------------------- what must still run
@pytest.mark.parametrize("way", WAYS)
def test_short_names_still_go_to_a_shapefile(way):
    out, _ = _run(CountsAndShares, _people(), pop="pop", treatmode=[1],
                  treat=["sg"], k="2", outfc=BOX[way]("/tmp/results.shp"))
    assert {"T_sg_2", "R_sg_2"} <= set(out.columns)


@pytest.mark.parametrize("way", WAYS)
def test_a_geopackage_takes_the_long_names(way):
    out, _ = _run(CountsAndShares, _people(), pop="pop", treatmode=[1],
                  treat=["some_long_group_name"], k="2",
                  outfc=BOX[way]("/tmp/results.gpkg"))
    assert "T_some_long_group_name_2" in out.columns


@pytest.mark.parametrize("way", WAYS)
def test_a_temporary_output_takes_the_long_names(way):
    out, _ = _run(CountsAndShares, _people(), pop="pop", treatmode=[1],
                  treat=["some_long_group_name"], k="2",
                  outfc=BOX[way]("TEMPORARY_OUTPUT"))
    assert "T_some_long_group_name_2" in out.columns


# ----------------------------------------------- the other reader, pinned
@pytest.mark.parametrize("way", WAYS)
def test_a_synced_folder_is_warned_about(way):
    """check_target's warning looked for a word anywhere in the text,
    so it saw the dialog's box too. It reads the box as the rest now;
    this holds it in place."""
    _, fb = _run(CountsAndShares, _people(), pop="pop", k="2",
                 outfc=BOX[way]("C:/Users/j/OneDrive - X/results.gpkg"))
    assert any("cloud-synced folder" in w for w in fb.warnings), \
        fb.warnings


# ---------------------------------------------------------- the source
def test_no_tool_reads_an_output_box_with_str():
    """BROKEN WITH: `str(parameters.get(self.OUT) or "")` anywhere in
    the plugin.

    An output box is read with asked_output(), which knows both forms.
    A text box may be read with str(): the one that is, is listed here.
    A new one is added here on purpose, having been checked not to be
    an output.
    """
    plugin = os.path.join(ROOT, "qgis", "equipop_qgis")
    found = set()
    for name in sorted(os.listdir(plugin)):
        if not name.endswith(".py"):
            continue
        with open(os.path.join(plugin, name), encoding="utf-8") as fh:
            src = fh.read()
        for m in re.finditer(r"str\(\s*parameters\.get\(([^)]*)\)", src):
            found.add((name, m.group(1).strip()))
    assert found == {("alg_areas.py", '"areasnap"')}, found
