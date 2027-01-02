# -*- coding: utf-8 -*-
"""test_qgis_partly_written.py - a layer that is not whole is not done.

BACKLOG 570, the external review of 1.71.0.dev8 (its G3). QGIS does
not stop a tool whose output stops taking rows: a sink's addFeature()
answers False for a row it cannot keep, QGIS prints a line in red, and
the tool goes on. Tools 3 and 4 never looked at the answer, and
answered Cancel by returning the destination with the rows written so
far. With the stand-in sink refusing its second row each returned an
ordinary destination holding ONE row - and in a real QGIS 3.44, asked
on 2 January 2027, a GeoPackage of two rows and 400 people of three
and 600 (tests_real_qgis has that run).

Three things can leave an output short, and each stops the run now
(qgis/equipop_qgis/base.py: Writing, last_flush):

    a row the destination refuses       every row of tools 3 and 4
    Cancel while the rows are written   tools 3 and 4
    the LAST FLUSH                      every writer of the QGIS door

The last flush is where a destination that holds rows back - a
database, a GeoPackage's transaction - says that the last ones did not
arrive, after the last addFeature() has said yes. No writer of the
door asked it.

Each test's docstring names what it was BROKEN WITH, and each was.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "qgis"))
pytest.importorskip("rasterio")

import qgis_stub                                        # noqa: E402
qgis_stub.install()

from qgis.core import (QgsProcessingException,          # noqa: E402
                       QgsProcessingFeedback)

import test_qgis_continental as T3                      # noqa: E402
import test_qgis_demography as T4                       # noqa: E402
from equipop_qgis import alg_continental as Q3          # noqa: E402
from equipop_qgis import base as B                      # noqa: E402

#: tool 4's folder of rasters, made once by its own tests' fixture
folder4 = T4.folder


@pytest.fixture(autouse=True)
def _the_sink_as_it_was():
    """Whatever a test tells the stand-in sink to refuse, the next test
    starts with a sink that refuses nothing."""
    yield
    qgis_stub._Sink.refuse_rows = ()
    qgis_stub._Sink.refuse_flush = False


class _Pressing(T3._Feedback):
    """Cancel, pressed once the output holds `after` rows."""

    def __init__(self, params, after, box="OUTPUT"):
        super().__init__()
        self.params, self.after, self.box = params, after, box

    def isCanceled(self):
        sink = self.params.get("_sinks", {}).get(self.box)
        return sink is not None and len(sink.features) >= self.after


def _tool(which, folder4, **over):
    """(the algorithm, its parameters) for tool 3 or tool 4."""
    if which == 3:
        return T3._alg(), T3._params(k="", **over)
    return T4._alg(), T4._params(folder4, **over)


def _whole(which, folder4):
    alg, p = _tool(which, folder4)
    alg.processAlgorithm(p, {}, T3._Feedback())
    return p["_sinks"]["OUTPUT"].to_frame()


# =====================================================================
# tools 3 and 4: a row the destination refuses
# =====================================================================
@pytest.mark.parametrize("which", [3, 4])
def test_a_refused_row_stops_tools_3_and_4(which, folder4):
    """THE REVIEW'S CASE. The sink refuses its second row: the tool
    returned an ordinary destination that held one row. Now it stops,
    at that row, with QGIS's own words for it, and returns nothing.

    BROKEN WITH: the answer of addFeature() not looked at (as it was:
    the run ends normally and the layer holds one row)."""
    n = len(_whole(which, folder4))
    alg, p = _tool(which, folder4)
    qgis_stub._Sink.refuse_rows = (1,)
    with pytest.raises(QgsProcessingException) as e:
        alg.processAlgorithm(p, {}, T3._Feedback())
    said = str(e.value)
    assert said.startswith(f"The writing stopped at row 2 of {n:,}: the "
                           "stand-in was told to refuse this row. ")
    assert "The temporary layer was not finished, and is not a result" \
        in said
    assert len(p["_sinks"]["OUTPUT"].features) == 1


@pytest.mark.parametrize("which", [3, 4])
def test_a_failure_after_one_whole_batch_stops_them_too(which, folder4,
                                                        monkeypatch):
    """The table is written a batch of rows at a time. A destination
    that gives up at the first row of the SECOND batch is heard as
    well as one that gives up in the first, and the message counts the
    rows of the whole batch that did arrive.

    BROKEN WITH: the answer looked at in the first batch only."""
    monkeypatch.setattr(Q3, "_WRITE_BATCH", 10)
    monkeypatch.setattr(B, "WRITE_BATCH", 10)
    n = len(_whole(which, folder4))
    assert n > 20
    alg, p = _tool(which, folder4, OUTPUT="/data/out/cells.gpkg")
    qgis_stub._Sink.refuse_rows = (10,)
    with pytest.raises(QgsProcessingException) as e:
        alg.processAlgorithm(p, {}, T3._Feedback())
    said = str(e.value)
    assert f"The writing stopped at row 11 of {n:,}" in said
    assert ("/data/out/cells.gpkg holds the first 10 rows only: delete "
            "it, and run again.") in said
    assert len(p["_sinks"]["OUTPUT"].features) == 10


# =====================================================================
# tools 3 and 4: Cancel while the rows are written
# =====================================================================
@pytest.mark.parametrize("which", [3, 4])
def test_cancel_while_writing_is_not_a_finished_layer(which, folder4):
    """Cancel used to be answered with `return dest`: the run ended as
    any run does, naming a layer that held the rows written so far -
    in a script, the next step went on with it. Now it stops and says
    how far it got.

    BROKEN WITH: `return dest` on Cancel (tool 3 as it was) and
    `break` (tool 4 as it was)."""
    n = len(_whole(which, folder4))
    alg, p = _tool(which, folder4, OUTPUT="/data/out/cells.gpkg")
    with pytest.raises(QgsProcessingException) as e:
        alg.processAlgorithm(p, {}, _Pressing(p, after=7))
    assert str(e.value) == (
        f"Cancelled at row 8 of {n:,}. /data/out/cells.gpkg holds the "
        "first 7 rows only: delete it, and run again.")
    assert len(p["_sinks"]["OUTPUT"].features) == 7


def test_cancel_before_the_first_row_says_the_file_holds_none(folder4):
    """BROKEN WITH: 'holds the first 0 rows only'."""
    alg, p = _tool(4, folder4, OUTPUT="/data/out/cells.gpkg")
    with pytest.raises(QgsProcessingException) as e:
        alg.processAlgorithm(p, {}, _Pressing(p, after=0))
    assert "/data/out/cells.gpkg holds no rows: delete it" in str(e.value)


@pytest.mark.parametrize("which", [3, 4])
def test_a_run_that_nothing_stops_writes_what_it_wrote_before(
        which, folder4, monkeypatch):
    """The two tools share one writer now; tool 4's used to take the
    whole table as one list per column (tool 3's does batches since
    551). Every row, once, in the same order, whatever the batch.

    BROKEN WITH: the last, shorter batch left out; every batch given
    the first batch's rows."""
    whole = _whole(which, folder4)
    monkeypatch.setattr(Q3, "_WRITE_BATCH", 7)
    monkeypatch.setattr(B, "WRITE_BATCH", 7)
    parts = _whole(which, folder4)
    assert len(whole) % 7, "the last batch must be a short one"
    pd.testing.assert_frame_equal(parts, whole)
    assert list(parts["CellId"]) == list(range(len(parts)))


# =====================================================================
# the last flush: every writer of the QGIS door
# =====================================================================
def _counts(tmp_path):
    import test_selfrule_doors as T1
    from equipop_qgis.alg_counts import CountsAndShares
    alg = CountsAndShares()
    alg.initAlgorithm()
    return alg, {"layer": T1._towns(), "unit": 100.0,
                 "outfc": str(tmp_path / "counts.gpkg"), "k": "40",
                 "pop": ["Population"], "refmode": [1],
                 "treatmode": [1], "treat": ["Grp"]}


def _areas(tmp_path):
    import test_areas_doors as TA
    return TA._qgis(out_points="memory:p")


def _hexes(tmp_path):
    import test_areas_doors as TA
    return TA._qgis_hex(TA.D.HEX_LABELS[1])


def _assign(tmp_path):
    import test_assign_doors as T7
    from equipop_qgis.alg_assign import Assignment
    o, d = T7._town()
    alg = Assignment()
    alg.initAlgorithm()
    return alg, {"origins": qgis_stub.source_from(o), "peoplefield": "pop",
                 "dests": qgis_stub.source_from(d), "capfield": "places",
                 "choose": 0, "runs": "4", "decayhalf": "800",
                 "out_origins": "memory:o", "out_dests": "memory:d",
                 "out_trips": "memory:t"}


def _day(tmp_path):
    import test_day_doors as T7b
    from equipop_qgis.alg_day import Day
    people, work, _shop = T7b._town()
    alg = Day()
    alg.initAlgorithm()
    return alg, {"start": qgis_stub.source_from(people),
                 "dests": qgis_stub.source_from(work), "capfield": "jobs",
                 "out_people": "memory:p", "out_dests": "memory:d",
                 "out_daytrips": "memory:t", "out_chain": "memory:c",
                 "peoplefield": "pop", "whofield": "kind",
                 **T7b._qgis_boxes(T7b.WORK)}


def _merged(tmp_path):
    import test_point_merge as T3d
    alg, p, _ = T3d._qgis()
    return alg, p


def _inventory(tmp_path):
    import test_inventory_doors as T6
    for name, west in (("pop_2020.tif", 300000), ("pop_2021.tif", 300500)):
        T6._tif(str(tmp_path / name), west, 6500000, 100)
    alg = T6.FolderInventory()
    alg.initAlgorithm()
    return alg, {"folder": str(tmp_path), "deep": True, "write": False,
                 "OUTPUT": "memory:out"}


def _catalogue(tmp_path, monkeypatch):
    import fakeweb
    from equipop.doors import catalogue as cat
    from equipop_qgis import alg_catalogue as A
    w = fakeweb.captured(bodies=True)
    monkeypatch.setattr(cat.Net, "_urlopen", lambda self, req: w(req))
    monkeypatch.setattr(cat, "DEFAULT_PAUSE", 0)
    monkeypatch.setattr(cat, "DEFAULT_WAITS", (0,))
    alg = A.WorldPopCatalogue()
    alg.initAlgorithm()
    return alg, {"CATALOGUE": "TEMPORARY_OUTPUT", "wp_theme": 0,
                 "wp_places": "Burundi", "wp_years": "2020",
                 "wp_resolution": 0}


#: (what the test is called, how the tool is set up, the output box)
FLUSHES = [
    ("tool 1, its results", _counts, "outfc"),
    ("tool 1b, the areas", _areas, "out_areas"),
    ("tool 1b, the points", _areas, "out_points"),
    ("tool 1b, the hexagons", _hexes, "out_areas"),
    ("tool 3", lambda t: _tool(3, None), "OUTPUT"),
    ("tool 3d, the merged layer", _merged, "out_merged"),
    ("tool 5a, the catalogue", _catalogue, "CATALOGUE"),
    ("tool 6, the inventory", _inventory, "OUTPUT"),
    ("tool 7, the origins", _assign, "out_origins"),
    ("tool 7, the destinations", _assign, "out_dests"),
    ("tool 7, the trips", _assign, "out_trips"),
    ("tool 7b, the people", _day, "out_people"),
    ("tool 7b, the destinations", _day, "out_dests"),
    ("tool 7b, the chain", _day, "out_chain"),
    ("tool 7b, the trips", _day, "out_daytrips"),
]


@pytest.mark.parametrize("what, setup, box", FLUSHES,
                         ids=[f[0] for f in FLUSHES])
def test_the_last_flush_is_asked_of_every_output(what, setup, box,
                                                 tmp_path, monkeypatch):
    """Every row was taken, and the last flush of ONE output says no:
    that run stops. Asked of each output of each tool that writes a
    layer, one at a time - a tool with four outputs has four flushes.

    BROKEN WITH: the last_flush() of that writer taken out - for each
    of the nine writers in turn, its own rows here fail and no others
    (tools 1 and 7's origins and destinations share base.py's)."""
    alg, p = (setup(tmp_path, monkeypatch) if setup is _catalogue
              else setup(tmp_path))
    qgis_stub._Sink.refuse_flush = ("some other output",)
    alg.processAlgorithm(dict(p), {}, QgsProcessingFeedback())  # it runs
    qgis_stub._Sink.refuse_flush = (box,)
    with pytest.raises(QgsProcessingException,
                       match="The last rows did not reach") as e:
        alg.processAlgorithm(p, {}, QgsProcessingFeedback())
    assert "the stand-in was told to refuse the flush" in str(e.value)
    assert "NOTHING HAS BEEN REPORTED AS SUCCESSFUL" in str(e.value)
    # it was THIS output's flush that stopped it
    assert box in p["_sinks"]


def test_tool_4_s_last_flush(folder4):
    """Tool 4 needs its folder of rasters, so it is not in the list
    above. BROKEN WITH: Writing.done() not called by write_table."""
    alg, p = _tool(4, folder4, OUTPUT="/data/out/cells.gpkg")
    qgis_stub._Sink.refuse_flush = ("OUTPUT",)
    with pytest.raises(QgsProcessingException) as e:
        alg.processAlgorithm(p, {}, T3._Feedback())
    assert str(e.value) == (
        "The last rows did not reach /data/out/cells.gpkg: the stand-in "
        "was told to refuse the flush. /data/out/cells.gpkg is not "
        "complete: delete it, and run again. NOTHING HAS BEEN REPORTED "
        "AS SUCCESSFUL.")


def test_every_sink_of_the_door_ends_with_the_checked_flush():
    """The list above was written by hand. This counts: every
    parameterAsSink in the QGIS door has its last_flush (or its
    Writing, which ends with one), so a tool added later cannot leave
    its flush unasked without this saying which file.

    BROKEN WITH: a tenth sink with no flush."""
    import re
    short = {}
    for path in sorted((ROOT / "qgis" / "equipop_qgis").glob("*.py")):
        src = path.read_text(encoding="utf-8")
        sinks = len(re.findall(r"self\.parameterAsSink\(", src))
        ends = (len(re.findall(r"^\s+last_flush\(sink, ", src, re.M))
                + len(re.findall(r"^\s+writing\.done\(\)", src, re.M)))
        if sinks != ends:
            short[path.name] = (sinks, ends)
    assert short == {}, short
    total = sum(len(re.findall(
        r"self\.parameterAsSink\(", p.read_text(encoding="utf-8")))
        for p in (ROOT / "qgis" / "equipop_qgis").glob("*.py"))
    assert total == 9


def test_a_run_whose_flush_failed_has_no_record_of_a_finished_run(
        tmp_path):
    """Tool 1 keeps a run record beside its output. When the layer is
    not whole, the record does not say the run completed.

    BROKEN WITH: the flush asked after the record is closed."""
    alg, p = _counts(tmp_path)
    qgis_stub._Sink.refuse_flush = ("outfc",)
    with pytest.raises(QgsProcessingException):
        alg.processAlgorithm(p, {}, QgsProcessingFeedback())
    records = list(tmp_path.glob("*.meta.json"))
    for r in records:
        doc = json.loads(r.read_text(encoding="utf-8"))
        assert doc["run"]["status"] != "completed", doc["run"]
    # and the same run, with nothing refused, closes its record
    qgis_stub._Sink.refuse_flush = False
    alg, p = _counts(tmp_path)
    alg.processAlgorithm(p, {}, QgsProcessingFeedback())
    (r,) = tmp_path.glob("*.meta.json")
    assert json.loads(r.read_text(encoding="utf-8"))["run"]["status"] \
        == "completed"


# =====================================================================
# the words
# =====================================================================
class _Said:
    """A sink that answers as it is told, and says what QGIS would."""

    def __init__(self, answers, said="", flush=True):
        self.answers, self.said, self.flush = list(answers), said, flush
        self.taken = 0

    def addFeature(self, f):
        ok = self.answers.pop(0)
        self.taken += ok is not False
        return ok

    def flushBuffer(self):
        return self.flush

    def lastError(self):
        return self.said


def test_qgis_s_own_words_are_passed_on_once():
    """BROKEN WITH: the sink's lastError() not read; its full stop kept
    (two in a row)."""
    w = B.Writing(_Said([True, False], "Disk quota exceeded."), 3,
                  QgsProcessingFeedback(), "C:/out/cells.gpkg")
    w.add(object())
    with pytest.raises(QgsProcessingException) as e:
        w.add(object())
    assert str(e.value) == (
        "The writing stopped at row 2 of 3: Disk quota exceeded. "
        "C:/out/cells.gpkg holds the first 1 row only: delete it, and "
        "run again.")


def test_with_no_reason_from_qgis_the_usual_ones_are_named():
    """A sink that says nothing about its refusal: the message says
    so, and names what it usually is. Where QGIS gave its reason (the
    test above), no guess is added to it.
    BROKEN WITH: the guess always printed; never printed."""
    w = B.Writing(_Said([False]), 3, QgsProcessingFeedback(),
                  "C:/out/cells.gpkg")
    with pytest.raises(QgsProcessingException) as e:
        w.add(object())
    assert str(e.value) == (
        "The writing stopped at row 1 of 3. C:/out/cells.gpkg holds no "
        "rows: delete it, and run again. QGIS gave no reason. It is "
        "usually a full disk or a shapefile's limits (2 GB, 255 "
        "fields): free some space, or choose a GeoPackage.")


def test_a_sink_that_answers_nothing_is_not_a_refusal():
    """A sink that returns None predates the checked contract; only
    False is a refusal (291). And one with no flushBuffer, or one whose
    flush answers None, holds nothing back.
    BROKEN WITH: `if not ok`."""
    class Old:
        def addFeature(self, f):
            return None

    w = B.Writing(Old(), 2, QgsProcessingFeedback())
    w.add(object())
    w.add(object())
    assert w.done() == 2
    B.last_flush(_Said([], flush=None))
    B.last_flush(object())


def test_a_database_destination_is_named_without_what_opens_it():
    """A destination in a database is a connection text, password and
    all, and it would be printed in a message that people paste into
    e-mails (568's rule, for a message).
    BROKEN WITH: the asked-for text used as it is."""
    uri = ("postgres://dbname='gis' host=h port=5432 user='anna' "
           "password='s3cret-pw' table=\"public\".\"cells\" (geom)")
    words = B.EquipopAlgorithm.output_words({"OUTPUT": uri}, "OUTPUT")
    assert "s3cret-pw" not in words
    assert "host=h" in words and "cells" in words
    for temporary in ("TEMPORARY_OUTPUT", "memory:", "memory:out", ""):
        assert B.EquipopAlgorithm.output_words(
            {"OUTPUT": temporary}, "OUTPUT") == ""
    assert B.EquipopAlgorithm.output_words({}, "OUTPUT") == ""


def test_the_stand_in_s_sink_is_asked_of_qgis_method_for_method():
    """flushBuffer and lastError are new on the stand-in's sink. The
    audit (tools/stub_audit.py) asks three versions of a real QGIS for
    every method its list names, so the list is held to the stand-in
    here - as 591 did for the source - apart from the one helper the
    tests read a sink back with.

    BROKEN WITH: a method on _Sink that the list does not name (a
    finalize(), say, which QGIS 3.38 may not have)."""
    import ast
    tree = ast.parse((ROOT / "tools" / "stub_audit.py").read_text(
        encoding="utf-8"))
    surface = next(ast.literal_eval(n.value) for n in tree.body
                   if isinstance(n, ast.Assign)
                   and getattr(n.targets[0], "id", "") == "SURFACE")
    listed = {stub: (real, set(methods))
              for stub, real, methods, _ in surface}
    own_helpers = {"to_frame"}
    has = {n for n in vars(qgis_stub._Sink)
           if not n.startswith("_")
           and callable(getattr(qgis_stub._Sink, n))} - own_helpers
    assert listed["_Sink"][0] == "QgsFeatureSink"
    assert has == listed["_Sink"][1], has


def test_tools_3_and_4_have_no_writer_of_their_own():
    """Two copies of one writer is how tool 4 missed 551's batches and
    both missed 291's check. BROKEN WITH: a loop of addFeature in
    either file."""
    for door in ("alg_continental.py", "alg_demography.py"):
        src = (ROOT / "qgis" / "equipop_qgis" / door).read_text(
            encoding="utf-8")
        assert "self.write_table(" in src, door
        assert "addFeature" not in src and "parameterAsSink" not in src, door
