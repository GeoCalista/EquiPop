# -*- coding: utf-8 -*-
"""BACKLOG 535: Pro's new feature classes, and the running note.

John, 3 December 2026, the 1.69.0 try build in ArcGIS Pro: tool 1b on
hexagons ran; run again to the same output - open in the map - with two
count fields, Pro itself stopped ("Application has stopped working"),
and "this should be made into a message not a crash".

What was found, with no Pro here to reproduce it: the count and value
fields change nothing in what Python does but the number of fields
Pro writes - the same calculation these tests run - so the stop was
inside Pro's writing. The three writers new in 1.69.0 (1b's hexagons,
tool 7's trips, tool 7b's layers) wrote differently from every older
tool in two ways, and both are now the older tools' way:

  * an output of the name was not deleted first: CreateFeatureclass
    was called over it, where the older tools delete it and say so;
  * every AddField carried an alias, on any target, before the rows -
    where BACKLOG 410's rule is: after the rows, on a geodatabase
    only, and never failing the run.

And because a crash cannot be caught, every run keeps a note while it
runs; one Pro stopped is reported by the next run.
"""
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from test_arcgis_stub import _install_fake_arcpy, _load_pyt, _Messages
from test_areas_doors import _pro_hex, _pro_run

from equipop.doors import areasdoor as D

HERE = os.path.dirname(os.path.abspath(__file__))
GDB = r"C:\Data\town.gdb\hex"
KEY = "C:/Data/town.gdb/hex"


def _first_run(out=GDB):
    """1b on own hexagons with no count or value field - John's first
    run, which worked."""
    tool, state, msg, vals = _pro_hex(D.HEX_LABELS[1], out_areas=out,
                                      areapeople=None, areacounts=None,
                                      areavalues=None)
    _pro_run(tool, msg, **vals)
    return tool, state, msg, vals


# ------------------------------------------- an output of the same name
def test_a_second_run_to_the_same_name_replaces_the_first_and_says_so():
    """The second run - two count fields now - writes over the first
    one's output, as the older tools do: deleted first, and said.

    BROKEN WITH: _new_feature_class without its Delete. The simulator,
    stricter than Pro, refuses a feature class made over another."""
    tool, state, msg, vals = _first_run()
    first = state["created"][KEY]
    assert "T_old" not in first.columns
    again = _Messages()
    vals.update(areacounts="old;inc", areavalues="inc")
    _pro_run(tool, again, **vals)
    got = state["created"][KEY]
    assert {"T_old", "R_old", "T_inc", "Mean_inc"} <= set(got.columns)
    assert len(got) == len(first)
    assert any(f"{GDB} existed and was replaced" in m for m in again.log)


def test_an_output_that_cannot_be_replaced_stops_with_a_message():
    """Open in a map, or held by another program: Delete is refused,
    and the run stops with a message that says what to do - not
    inside Pro.

    BROKEN WITH: the try around Delete removed (the refusal then
    arrives as arcpy's own error, with no advice)."""
    tool, state, msg, vals = _first_run()
    first = state["created"][KEY].copy()
    state["delete_refused"] = {KEY}
    vals.update(areacounts="old;inc")
    with pytest.raises(Exception, match="could not be replaced") as e:
        _pro_run(tool, _Messages(), **vals)
    assert "remove it from the map" in str(e.value)
    assert "new name" in str(e.value)
    # BACKLOG 541: written beside the old one first, so the old one is
    # as it was and the new results are complete under their own name
    pd.testing.assert_frame_equal(state["created"][KEY], first)
    staged = KEY + "_eqp_new"
    assert staged in str(e.value)
    assert "T_old" in state["created"][staged].columns
    assert len(state["created"][staged]) == len(first)


# -------------------- a failed rerun keeps the old output (BACKLOG 541)
def test_a_failed_rerun_leaves_the_old_output_as_it_was():
    """BACKLOG 541, the external reviews of 1.69.0.dev7 and dev9 (F01):
    the old output was deleted FIRST, so a rerun that failed while
    writing - a field refused, say - left an empty feature class where
    the last good one had been, and had already said "existed and was
    replaced". Now the new output is written beside the old one, under
    a name of its own in the same place, and takes the old one's name
    only when it is complete; a run that fails leaves the old one as it
    was and removes its own half. BROKEN WITH: 1.69.0.dev9 (the old
    output deleted, an empty one left, "replaced" said)."""
    tool, state, msg, vals = _first_run()
    first = state["created"][KEY].copy()
    assert len(first) > 0
    state["fail_add_field"] = True
    again = _Messages()
    vals.update(areacounts="old;inc", areavalues="inc")
    with pytest.raises(Exception, match="Something unexpected"):
        _pro_run(tool, again, **vals)
    pd.testing.assert_frame_equal(state["created"][KEY], first)
    assert not any("was replaced" in m for m in again.log)
    assert not any("_eqp_new" in k for k in state["created"])
    assert any("left as it was" in m for m in again.log)


def test_a_second_run_replaces_only_once_its_output_is_complete():
    """BACKLOG 541: the swap is the last step - since 557 the old
    output is moved aside, the new one takes its name, the old one is
    deleted, and only then is "replaced" said; no copy is left beside
    it. BROKEN WITH: the swap before the rows (the old one gone while
    the new one is still empty)."""
    tool, state, msg, vals = _first_run()
    again = _Messages()
    vals.update(areacounts="old;inc")
    _pro_run(tool, again, **vals)
    assert state["renamed"] == [(KEY, KEY + "_eqp_old"),
                                (KEY + "_eqp_new", KEY)]
    assert "T_old" in state["created"][KEY].columns
    assert not any("_eqp_new" in k or "_eqp_old" in k
                   for k in state["created"])
    i = next(i for i, m in enumerate(again.log) if "was replaced" in m)
    j = next(i for i, m in enumerate(again.log) if m.startswith("Wrote "))
    assert i < j


# ------- the new output cannot take the name (BACKLOG 557, review of dev20)
def test_a_failed_rename_puts_the_old_output_back():
    """BACKLOG 557, the external review of 1.69.0.dev20 (F01 again): the
    old output was deleted and then the new one renamed; a rename that
    failed left the old name empty, the new results only under
    _eqp_new. Now the old one is moved aside first and put back if the
    new one cannot take the name. BROKEN WITH: 1.70.0's first swap
    (Delete, then Rename)."""
    tool, state, msg, vals = _first_run()
    first = state["created"][KEY].copy()
    staged = KEY + "_eqp_new"
    state["rename_refused"] = {staged}
    vals.update(areacounts="old;inc")
    with pytest.raises(Exception, match="could not take the name") as e:
        _pro_run(tool, _Messages(), **vals)
    pd.testing.assert_frame_equal(state["created"][KEY], first)
    assert "back under its name" in str(e.value)
    assert staged in str(e.value)
    assert "T_old" in state["created"][staged].columns
    assert not any("_eqp_old" in k for k in state["created"])


def test_when_the_old_cannot_go_back_its_place_is_named():
    """Both renames refused: the old output stays complete beside, and
    the message names it - never a name left empty without a word."""
    tool, state, msg, vals = _first_run()
    first = state["created"][KEY].copy()
    staged, aside = KEY + "_eqp_new", KEY + "_eqp_old"
    state["rename_refused"] = {staged, aside}
    vals.update(areacounts="old;inc")
    with pytest.raises(Exception, match="could not take the name") as e:
        _pro_run(tool, _Messages(), **vals)
    assert f"kept, complete, as {aside}" in str(e.value)
    pd.testing.assert_frame_equal(state["created"][aside], first)
    assert "T_old" in state["created"][staged].columns


def test_an_old_output_that_cannot_be_deleted_is_kept_and_named():
    """The new output has the name; the old one, moved aside, cannot be
    deleted: the run is done, and a warning says where the old one is."""
    tool, state, msg, vals = _first_run()
    aside = KEY + "_eqp_old"
    state["delete_refused"] = {aside}
    again = _Messages()
    vals.update(areacounts="old;inc")
    _pro_run(tool, again, **vals)
    assert "T_old" in state["created"][KEY].columns
    assert aside in state["created"]
    assert any(f"kept as {aside}" in m for m in again.log)
    assert any("existed and was replaced" in m for m in again.log)


# ------------------------------------------------------------- aliases
def test_1b_s_aliases_come_after_the_rows_and_only_on_a_geodatabase():
    """BACKLOG 410's rule for the new writers: AddField gets no alias;
    after the rows, a geodatabase gets each field's description; any
    other target is told once that it cannot keep them.

    BROKEN WITH: field_alias given to AddField again (alias_at_add)."""
    tool, state, msg, vals = _first_run()
    assert not state.get("alias_at_add")
    al = state["aliases_of"][KEY]
    words = D.describe((), (), D.DEFAULT_STATS)
    assert al["Hexagon"] == words["Hexagon"] and al["N"] == words["N"]
    assert any("carry a description as their alias" in m for m in msg.log)

    tool, state, msg, vals = _first_run(out="memory/h")
    assert not state.get("alias_at_add")
    assert not state.get("aliases_of")
    assert any("need a geodatabase target" in m for m in msg.log)


def test_a_refused_alias_costs_the_description_never_the_run():
    """BROKEN WITH: the try around AlterField removed."""
    tool, state, msg, vals = _pro_hex(D.HEX_LABELS[1], out_areas=GDB,
                                      areapeople=None)
    state["alias_refused"] = True
    _pro_run(tool, msg, **vals)
    assert len(state["created"][KEY]) > 0
    assert any("aliases could not be set" in m.lower() for m in msg.log)


def _writers(pyt):
    """Tool 7's trips and tool 7b's layers, written directly."""
    sr = pyt.arcpy.SpatialReference(3006)
    trips = pd.DataFrame({"Origin": [1], "Dest": [1], "People": [2.0],
                          "Metres": [100.0], "Minutes": [1.2]})
    o, d = {"x": [0.0], "y": [0.0]}, {"x": [100.0], "y": [0.0]}
    day = pd.DataFrame({"x": [0.0], "y": [0.0], "Home": [1],
                        "Who": ["workers"], "People": [2.0]})
    return {
        "trips": lambda out, msg: pyt._write_trips(
            out, sr, trips, o, d, {"Origin": "the people point",
                                   "Minutes": "minutes there"}, msg),
        "day": lambda out, msg: pyt._write_day_layer(
            out, sr, day, "POINT", {"Home": "the people point",
                                    "Who": "the group"}, msg,
            "people points")}


@pytest.mark.parametrize("which", ["trips", "day"])
def test_tool_7_and_7b_write_their_layers_the_same_way(which):
    """The same two rules for the other new writers: an old output of
    the name deleted first and said, a refused delete a message, and
    the aliases after the rows on a geodatabase only.

    BROKEN WITH: either writer calling CreateFeatureclass itself, or
    giving AddField an alias."""
    state = _install_fake_arcpy(pd.DataFrame({"OBJECTID": [1],
                                              "SHAPE@X": [0.0],
                                              "SHAPE@Y": [0.0]}))
    pyt = _load_pyt()
    write = _writers(pyt)[which]
    msg = _Messages()
    write(GDB, msg)
    write(GDB, msg)
    assert any(f"{GDB} existed and was replaced" in m for m in msg.log)
    assert not state.get("alias_at_add")
    assert state["aliases_of"][KEY]
    assert len(state["created"][KEY]) == 1
    state["delete_refused"] = {KEY}
    with pytest.raises(Exception, match="could not be replaced"):
        write(GDB, _Messages())
    write("C:/Data/town.gpkg/main.out", msg)
    assert "C:/Data/town.gpkg/main.out" not in state["aliases_of"]


# --------------------------------- names a geodatabase does not take
def test_a_reserved_word_is_written_as_the_workspace_takes_it():
    """BACKLOG 536: John, 4 December 2026, tool 7b into the project's
    geodatabase: "RuntimeError: Cannot find field 'Group'". A file
    geodatabase reserves SQL words - GROUP, FROM, ORDER... - and Pro
    adds such a field as Group_, so the cursor naming Group found
    nothing. The new writers ask each name of ValidateFieldName first,
    write what it answers and say so; a shapefile or a GeoPackage
    takes the names as they are. BROKEN WITH: AddField and the cursor
    given the names as they came."""
    state = _install_fake_arcpy(pd.DataFrame({"OBJECTID": [1],
                                              "SHAPE@X": [0.0],
                                              "SHAPE@Y": [0.0]}))
    pyt = _load_pyt()
    sr = pyt.arcpy.SpatialReference(3006)
    day = pd.DataFrame({"x": [0.0], "y": [0.0], "Home": [1],
                        "Group": [2], "Order": [3.0]})
    msg = _Messages()
    pyt._write_day_layer(GDB, sr, day, "POINT", {"Group": "the group"},
                         msg, "people points")
    got = state["created"][KEY]
    assert {"Home", "Group_", "Order_"} <= set(got.columns)
    assert got["Group_"].tolist() == [2]
    assert any("reserved words" in m and "Group -> Group_" in m
               for m in msg.log)
    assert state["aliases_of"][KEY].get("Group_") == "the group"
    # 1b's hexagons, whose columns come from the person's own fields
    import types
    hx = types.SimpleNamespace(ids=["0|0"], rings=[[(0.0, 0.0), (1.0, 0.0),
                                                    (1.0, 1.0),
                                                    (0.0, 0.0)]])
    table = pd.DataFrame({"N": [3.0], "Where": [1.0]})
    pyt._write_hexagons(GDB, sr, hx, table, {}, msg)
    assert {"Hexagon", "N", "Where_"} <= set(state["created"][KEY].columns)
    # elsewhere the names stay as they are
    shp = "C:/Data/out/day.shp"
    pyt._write_day_layer(shp, sr, day, "POINT", {}, _Messages(),
                         "people points")
    assert {"Group", "Order"} <= set(state["created"][shp].columns)


# ------------------------------------------------------ the running note
def _note(tmp_path, monkeypatch):
    """This Pro's note, in a folder of the test's own."""
    folder = tmp_path / "EquiPop"
    monkeypatch.setenv("EQUIPOP_PRO_NOTES", str(folder))
    return folder / f"pro_run_note_{os.getpid()}.txt"


def test_every_tool_runs_inside_the_note():
    """BROKEN WITH: the loop at the end of the toolbox removed."""
    _install_fake_arcpy(pd.DataFrame({"OBJECTID": [1]}))
    pyt = _load_pyt()
    every = pyt.Toolbox().all_tools
    assert len(every) >= 13
    assert all(getattr(t.execute, "_noted", False) for t in every)


def test_a_run_leaves_a_finished_note_with_its_steps(tmp_path,
                                                     monkeypatch):
    """What ran, each step it reached, and "finished" at the end - and
    faulthandler as it was before the run.

    BROKEN WITH: the finished line not written."""
    import faulthandler
    before = faulthandler.is_enabled()
    path = _note(tmp_path, monkeypatch)
    _first_run()
    lines = path.read_text(encoding="utf-8").splitlines()
    assert "1b. Summaries by area" in lines[0]
    assert any("step: writing output" in ln for ln in lines)
    assert any(f"step: writing" in ln and "hexagons" in ln for ln in lines)
    assert lines[-1].startswith("finished")
    assert faulthandler.is_enabled() == before


def test_a_run_that_stops_with_a_message_still_finishes_its_note(
        tmp_path, monkeypatch):
    """An error message is a message, not a crash."""
    path = _note(tmp_path, monkeypatch)
    tool, state, msg, vals = _pro_hex(D.HEX_LABELS[0])
    with pytest.raises(Exception, match="Choose the areas layer"):
        _pro_run(tool, msg, **vals)
    assert path.read_text(encoding="utf-8").splitlines()[-1] \
        .startswith("finished")


_CRASH = r"""
import faulthandler, sys
sys.path.insert(0, sys.argv[1])
import pandas as pd
from test_arcgis_stub import _install_fake_arcpy, _load_pyt, _Messages
_install_fake_arcpy(pd.DataFrame({"OBJECTID": [1]}))
pyt = _load_pyt()

def _write_hexagons_stand_in():
    pyt._note_step("writing 3 hexagons to C:/Data/town.gdb/hex")
    faulthandler._sigsegv()

with pyt._run_note("1b. Summaries by area", _Messages()):
    _write_hexagons_stand_in()
"""


@pytest.mark.skipif(sys.platform == "win32", reason=(
    "crashing a process on a Windows runner can wait on an error "
    "dialog; the note's Windows half is CPython's own faulthandler"))
def test_a_run_pro_stopped_is_reported_by_the_next_run(tmp_path,
                                                       monkeypatch):
    """A process that dies inside a run - as Pro did - leaves a note
    with no "finished": the step it reached and, from faulthandler,
    the Python line. The next run says so in its messages, keeps the
    note as pro_stopped_run.txt, and runs.

    BROKEN WITH: faulthandler not pointed at the note (no line), or
    _say_stopped_run not called (no message)."""
    path = _note(tmp_path, monkeypatch)
    r = subprocess.run([sys.executable, "-c", _CRASH, HERE],
                       env=dict(os.environ,
                                EQUIPOP_PRO_NOTES=str(path.parent)),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode != 0
    [child] = [p for p in path.parent.glob("pro_run_note_*.txt")
               if p != path]                        # the child's own
    left = child.read_text(encoding="utf-8")
    assert "finished" not in left and "_write_hexagons_stand_in" in left

    tool, state, msg, vals = _first_run()
    said = [m for m in msg.log if "did not finish" in m]
    assert len(said) == 1
    s = said[0]
    assert "1b. Summaries by area" in s
    assert "writing 3 hexagons to C:/Data/town.gdb/hex" in s
    assert "Segmentation fault" in s and "_write_hexagons_stand_in" in s
    kept = path.parent / "pro_stopped_run.txt"
    assert kept.exists() and str(kept) in s and not child.exists()
    assert path.read_text(encoding="utf-8").splitlines()[-1] \
        .startswith("finished")
    # said once: the run after that one has nothing to report
    tool, state, msg, vals = _first_run()
    assert not [m for m in msg.log if "did not finish" in m]


def test_a_note_that_cannot_be_written_never_stops_a_run(tmp_path,
                                                         monkeypatch):
    """BROKEN WITH: the try around opening the note removed."""
    blocker = tmp_path / "not_a_folder"
    blocker.write_text("x")
    monkeypatch.setenv("EQUIPOP_PRO_NOTES", str(blocker))
    tool, state, msg, vals = _first_run()
    assert len(state["created"][KEY]) > 0


# ------------------------------------------- one field in two boxes
def test_a_field_chosen_as_a_count_and_as_a_value_is_read_once():
    """inc as a count field AND a value field: its sum and its mean.
    Read twice, the fast reader refused the repeated name and the
    row-by-row reader returned the column at twice its length - a
    Python error in the run, about lengths, that said nothing useful.

    BROKEN WITH: the read list not de-duplicated in _read_input."""
    tool, state, msg, vals = _pro_hex(D.HEX_LABELS[1], out_areas=GDB,
                                      areacounts="inc", areavalues="inc")
    _pro_run(tool, msg, **vals)
    got = state["created"][KEY]
    assert {"T_inc", "R_inc", "Mean_inc", "Med_inc"} <= set(got.columns)
    assert not any("fast reader refused" in m for m in msg.log)


def test_a_note_another_pro_still_holds_is_left_alone(tmp_path,
                                                      monkeypatch):
    """Two Pros open at once: the other's run is going on, its note has
    no "finished" yet, and Windows will not let it be moved. It is not
    reported as stopped, and it stays where it is.

    BROKEN WITH: a refused move reported anyway."""
    path = _note(tmp_path, monkeypatch)
    path.parent.mkdir(parents=True)
    other = path.parent / "pro_run_note_999999.txt"
    other.write_text("EquiPop toolbox 1.69.0 in ArcGIS Pro: 7b. A day, "
                     "started 2026-12-03 22:40:00\n22:40:01 step: "
                     "calculating\n", encoding="utf-8")
    real = os.replace

    def held(src, dst):
        if str(src) == str(other):
            raise PermissionError(32, "being used by another process")
        return real(src, dst)
    monkeypatch.setattr(os, "replace", held)
    tool, state, msg, vals = _first_run()
    assert not [m for m in msg.log if "did not finish" in m]
    assert other.exists()
    assert not (path.parent / "pro_stopped_run.txt").exists()
