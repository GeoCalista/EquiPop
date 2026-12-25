# -*- coding: utf-8 -*-
"""BACKLOG 560 - a temporary output in QGIS still leaves its record.

GitHub issue 72 (Marina Toger, 9 December 2026; 1.70.0 in QGIS 3.44 on
macOS). Tool 1 with the default output, a temporary layer, ended:

    Could not write the run provenance ([Errno 30] Read-only file
    system: 'Results_<id>.meta.txt'). The results above are unaffected.

No record was written and none was printed. R-33: every run leaves a
record where the user can find it.

THE CAUSE WAS IN THE STAND-IN FIRST (house rule 8). For a temporary
output a real QGIS hands the door the id of the layer it made,
"Results_1f0c...": a bare name. tests/qgis_stub.py returned
"memory:<name>", which QGIS never does, so the door's test for "nothing
to write beside" passed here on a string it would never meet. In a real
QGIS the bare name read as a file in the working folder: the record was
written there, or lost where that folder cannot be written.

So: the stand-in now hands back what QGIS hands back, the rule for "no
file" lives in one place (equipop.meta.sidecar_for), and the door reads
its output box as the dialog fills it - an object, not a string.
tests_real_qgis/ runs the same cases in a real QGIS, and it is what
holds this file's stand-in to QGIS: the id handed back for a temporary
output, and the text an output box prints as.
"""
import os
import re
import sys

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "qgis"))

import qgis_stub                                           # noqa: E402

qgis_stub.install()

from qgis.core import (QgsProcessingFeedback,              # noqa: E402
                       QgsProcessingOutputLayerDefinition)
from equipop_qgis.alg_counts import CountsAndShares        # noqa: E402
from equipop_qgis.alg_stats import ValueStatistics         # noqa: E402
from equipop.meta import sidecar_for                       # noqa: E402

LAYER_ID = re.compile(r"Results_[0-9a-f]{8}(_[0-9a-f]{4}){3}_[0-9a-f]{12}")


def _town(folder):
    t = pd.DataFrame([(i * 100 + 50.0, j * 100 + 50.0, 10.0)
                      for i in range(3) for j in range(3)],
                     columns=["x", "y", "Population"])
    return qgis_stub._Source(
        t, "EPSG:32633",
        source=os.path.join(str(folder), "in.gpkg|layername=pts"),
        name="my points")


def _run(alg_cls, asked, folder, **more):
    alg = alg_cls()
    alg.initAlgorithm()
    p = {"layer": _town(folder), "unit": 100.0, "outfc": asked,
         "k": "20", "pop": ["Population"], "refmode": [1]}
    p.update(more)
    fb = QgsProcessingFeedback()
    alg.processAlgorithm(p, None, fb)
    return fb, p


def _dialog(text):
    """An output box as the Processing dialog hands it over."""
    return QgsProcessingOutputLayerDefinition(text)


TEMPORARY = {
    "a script, TEMPORARY_OUTPUT": lambda: "TEMPORARY_OUTPUT",
    "a script, memory:": lambda: "memory:",
    "a script, the box left out": lambda: None,
    "the dialog, TEMPORARY_OUTPUT": lambda: _dialog("TEMPORARY_OUTPUT"),
    "the dialog, memory:": lambda: _dialog("memory:"),
}


# -------------------------------------------------- the stand-in first
@pytest.mark.parametrize("how", sorted(TEMPORARY))
def test_the_stand_in_hands_back_a_layer_id_for_a_temporary_output(how):
    """BROKEN WITH: the stand-in's `return sink, f"memory:{name}"`.

    What a real QGIS returns is checked in tests_real_qgis/, by the
    same pattern: the name of the box, an underscore, a UUID with
    underscores. No folder, no extension, and none of the spellings a
    door can recognise by its first letters.
    """
    alg = CountsAndShares()
    alg.initAlgorithm()
    _sink, dest = alg.parameterAsSink({"outfc": TEMPORARY[how]()},
                                      "outfc", None, [], None, None)
    assert LAYER_ID.fullmatch(dest), dest
    assert not os.path.dirname(dest) and not os.path.splitext(dest)[1]


def test_the_stand_in_hands_back_the_file_the_dialog_named(tmp_path):
    alg = CountsAndShares()
    alg.initAlgorithm()
    out = str(tmp_path / "town.gpkg")
    for asked in (out, _dialog(out)):
        assert alg.parameterAsSink({"outfc": asked}, "outfc", None, [],
                                   None, None)[1] == out
    # turned into text, the dialog's object holds the path and is not
    # the path - PyQGIS's own wording, which tests_real_qgis reads off
    # a real QGIS. It is why the door may not read the box with str().
    assert str(_dialog(out)) == (
        "<QgsProcessingOutputLayerDefinition {'sink':%s, "
        "'createOptions': {}}>" % out)


# ----------------------------------------------------------- the rule
def test_a_bare_name_is_a_layer_and_a_named_file_still_gets_its_record(
        tmp_path, monkeypatch):
    """BROKEN WITH: sidecar_for() without the bare-name rule, and with
    one that also turns away a file named without a folder.

    John's own testing writes relative paths (tests/conftest.py says
    why no rule on the folder alone would do): `out.gpkg` in the
    working folder is a file and keeps its sidecar beside it.
    """
    monkeypatch.chdir(tmp_path)
    assert sidecar_for("Results_1f0c2d3e_4a5b_6c7d_8e9f_0a1b2c3d4e5f") \
        is None
    assert sidecar_for("out_1f0c2d3e_4a5b_6c7d_8e9f_0a1b2c3d4e5f") is None
    assert sidecar_for("out.gpkg") == "out.meta.json"
    assert sidecar_for("out.gpkg|layername=k20") == "out.k20.meta.json"
    assert sidecar_for("out.shp") == "out.meta.json"


# ------------------------------------------------- the run, both tools
@pytest.mark.parametrize("alg_cls", [CountsAndShares, ValueStatistics])
@pytest.mark.parametrize("how", sorted(TEMPORARY))
def test_a_temporary_output_prints_its_record_and_writes_no_file(
        tmp_path, monkeypatch, alg_cls, how):
    """BROKEN WITH: write_provenance's own list of in-memory spellings
    (memory:, ogr:, TEMPORARY) in place of sidecar_for(), or
    `destination=str(parameters.get(self.OUT) or "")` when the record
    is opened.

    Issue 72. The working folder is where the record went, so the run
    is made from an empty one: it must stay empty, the record must be
    in the log, and the run must not say it could not write.
    """
    work = tmp_path / "working folder"
    work.mkdir()
    monkeypatch.chdir(work)
    more = {} if alg_cls is CountsAndShares else {
        "values": ["Population"], "measures": [0], "r": ""}
    fb, _ = _run(alg_cls, TEMPORARY[how](), tmp_path, **more)
    said = "\n".join(fb.info + fb.warnings)
    assert "Could not write the run provenance" not in said, said
    assert "No file destination, so no provenance sidecar" in said
    assert "SETTINGS:" in said and "OUTPUT:" in said
    assert re.search(r"destination = Results_[0-9a-f_]+", said), said
    assert "status completed" in said and "? s" not in said, said
    assert os.listdir(work) == [], (
        "the record of a temporary output was written into the "
        f"working folder: {os.listdir(work)}")
    assert [f for f in os.listdir(tmp_path) if ".meta." in f] == []


def test_a_file_named_in_the_dialog_gets_its_record_beside_it(
        tmp_path, monkeypatch):
    """The dialog's form of the box, with a file in it: the record is
    beside the output and nowhere else."""
    work = tmp_path / "working folder"
    out = tmp_path / "results"
    work.mkdir()
    out.mkdir()
    monkeypatch.chdir(work)
    fb, _ = _run(CountsAndShares, _dialog(str(out / "town.gpkg")),
                 tmp_path)
    said = "\n".join(fb.info)
    assert "Run provenance written to town.meta.json" in said, said
    assert sorted(os.listdir(out)) == ["town.meta.json", "town.meta.txt"]
    assert os.listdir(work) == [], os.listdir(work)


@pytest.mark.parametrize("alg_cls", [CountsAndShares, ValueStatistics])
def test_the_record_is_opened_at_what_the_user_asked_for(
        tmp_path, monkeypatch, alg_cls):
    """BROKEN WITH: `destination=str(parameters.get(self.OUT) or "")`.

    BACKLOG 159 opens the record BEFORE the run, at the output, so
    that a run which dies leaves it behind saying "running". From the
    dialog it was opened at str() of the box - "<QgsProcessingOutput
    LayerDefinition {'sink':..., 'createOptions': {}}>". For a file
    that names no folder that exists, so nothing was open during the
    run; for a temporary output it named a file in the working folder.
    """
    import equipop.meta as meta
    asked = []
    real = meta.record

    def spy(*a, **kw):
        asked.append(kw.get("destination"))
        return real(*a, **kw)

    monkeypatch.setattr(meta, "record", spy)
    work = tmp_path / "working folder"
    out = tmp_path / "results"
    work.mkdir()
    out.mkdir()
    monkeypatch.chdir(work)
    more = {} if alg_cls is CountsAndShares else {
        "values": ["Population"], "measures": [0], "r": ""}
    town = str(out / "town.gpkg")
    _run(alg_cls, _dialog(town), tmp_path, **more)
    _run(alg_cls, _dialog("TEMPORARY_OUTPUT"), tmp_path, **more)
    _run(alg_cls, town, tmp_path, **more)
    assert asked == [town, "TEMPORARY_OUTPUT", town]
    assert os.listdir(work) == [], os.listdir(work)


def test_the_door_reads_the_box_as_the_user_filled_it(tmp_path):
    """BROKEN WITH: asked_output() returning str(value)."""
    read = CountsAndShares.asked_output
    out = str(tmp_path / "town.gpkg")
    assert read({"outfc": out}, "outfc") == out
    assert read({"outfc": _dialog(out)}, "outfc") == out
    assert read({"outfc": _dialog("TEMPORARY_OUTPUT")}, "outfc") == \
        "TEMPORARY_OUTPUT"
    assert read({}, "outfc") == ""
    assert read({"outfc": None}, "outfc") == ""
    assert read({"outfc": _dialog(None)}, "outfc") == ""
