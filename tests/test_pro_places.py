# -*- coding: utf-8 -*-
"""test_pro_places.py - in Pro, every place of a run is resolved together.

BACKLOG 571, the external review of 1.71.0.dev8 (its G4). A tool of
the Pro door that writes several feature classes took each output box
as it came. Tool 7b with the chain and the people both given memory/p
wrote the people, replaced them with the chain, and said "replaced":
the staged writer (541) protects ONE output from a failed run, and
cannot know that the place it is told to replace was written a moment
ago by the same run.

Run on the code as it was, three more of the same kind were found:

  * tool 7 copies the people to their output BEFORE it reads the
    destinations - so an output for the people that is the
    destinations layer puts the people in the destinations' place;
  * tools 1 and 2 write their results table with no question asked -
    given the input table's own file, a table of coordinates was
    replaced by two coordinates and the results: its other columns
    gone;
  * a second run into the same four places that stops on its LAST
    write leaves this run's people, destinations and trips beside the
    first run's chain, and said only that the chain was "left as it
    was".

So (arcgis/EquiPop.pyt): _keep_apart resolves every input and output
of a run together before anything is read, copied or written;
_say_place_clash says the same on the box while the dialog is open;
and _one_run says, when a run stops while writing, which outputs are
its own.

These run against the Pro stand-in (tests/test_arcgis_stub.py). What
is tested is the door's own reasoning about places, which is text; no
real ArcGIS Pro has run it.

Each test's docstring names what it was BROKEN WITH, and each was.
"""
from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import test_areas_doors as T1b                           # noqa: E402
import test_assign_doors as T7                           # noqa: E402
import test_day_doors as T7b                             # noqa: E402
from test_arcgis_stub import (_install_fake_arcpy,       # noqa: E402
                              _load_pyt, _Messages)


def _pyt(**catalog_paths):
    """The toolbox over a stand-in arcpy; `catalog_paths` says where
    the layers of the map are kept: people="C:/Data/town.gdb/people"."""
    state = _install_fake_arcpy(pd.DataFrame(
        {"OBJECTID": [1], "SHAPE@X": [0.0], "SHAPE@Y": [0.0]}))
    state["catalog_paths"] = dict(catalog_paths)
    return _load_pyt(), state


def _made(state):
    """Every dataset the stand-in was made to create or copy."""
    return sorted(list(state.get("created", {}))
                  + list(state.get("copies", {}))
                  + list(state.get("written", {})))


# =====================================================================
# one place, however it is spelled
# =====================================================================
GDB = "C:/Data/town.gdb/p"


@pytest.mark.parametrize("other", [
    r"C:\Data\town.gdb\p",          # the other slash
    "c:/data/TOWN.GDB/P",           # capital letters
    "C:/Data//town.gdb/p",          # a doubled slash
    "C:/Data/./town.gdb/p",         # a dot on the way
    "C:/Data/old/../town.gdb/p",    # up and down again
    "C:/Data/town.gdb/p/",          # a slash at the end
    "  C:/Data/town.gdb/p ",        # blanks around it
])
def test_one_place_has_one_key_however_it_is_spelled(other):
    """BROKEN WITH: the key as it was (capital letters and slashes
    only) - the doubled slash, the dot and the way up and down are
    three places; and with the blanks kept."""
    pyt, _ = _pyt()
    assert pyt._dataset_key(other) == pyt._dataset_key(GDB)


@pytest.mark.parametrize("a, b", [
    ("C:/d/roads.shp", "C:/d/roads"),               # 556, kept
    ("C:/d/roads.shp", "C:/D/ROADS.SHP"),
    ("C:/d/g.gpkg/main.people", "C:/d/g.gpkg/people"),
    ("memory/p", "MEMORY\\P"),
    ("memory/p", "memory//p"),
])
def test_the_spellings_556_knew_are_still_one_place(a, b):
    pyt, _ = _pyt()
    assert pyt._dataset_key(a) == pyt._dataset_key(b)


@pytest.mark.parametrize("a, b", [
    ("memory/p", "in_memory/p"),         # two workspaces in Pro
    ("C:/a.gdb/p", "C:/b.gdb/p"),
    ("C:/a.gdb/p", "C:/a.gdb/p2"),
    ("C:/a.gdb/p", "C:/a.gdb/sub/p"),
    ("C:/d/roads.shp", "C:/d/roads.csv"),
    ("C:/d/x/../a.gdb/p", "C:/d/x/a.gdb/p"),
])
def test_two_places_stay_two(a, b):
    """BROKEN WITH: the key made from the name alone."""
    pyt, _ = _pyt()
    assert pyt._dataset_key(a) != pyt._dataset_key(b)


def test_a_link_and_what_it_leads_to_are_one_place(tmp_path):
    """A workspace that is on this disk is named as the disk names it:
    a link, a junction or a mapped drive and what it leads to are one
    place. BROKEN WITH: the text compared and the disk not asked."""
    pyt, _ = _pyt()
    real = tmp_path / "town.gdb"
    real.mkdir()
    link = tmp_path / "link.gdb"
    try:
        os.symlink(real, link, target_is_directory=True)
    except (OSError, NotImplementedError):            # pragma: no cover
        pytest.skip("no links here")
    assert pyt._dataset_key(f"{link}/p") == pyt._dataset_key(f"{real}/p")
    assert pyt._dataset_key(f"{link}/p") != pyt._dataset_key(f"{real}/q")


# =====================================================================
# the places of a run, together
# =====================================================================
def test_two_outputs_in_one_place_are_named_both():
    """BROKEN WITH: the outputs not compared with each other."""
    pyt, _ = _pyt()
    hit = pyt._place_clash(
        [("the start layer", "people")],
        [("the output for the people", "memory/p"),
         ("the output for the trips", "memory/t"),
         ("the output for the chain", "memory/p")])
    assert hit == (2, (
        "The output for the people and the output for the chain are "
        "both to be written to memory/p. The second would replace the "
        "first. Give each output a place of its own."))


def test_another_spelling_of_the_place_is_said_as_typed():
    """The person typed two texts and is shown both.
    BROKEN WITH: only one of them printed."""
    pyt, _ = _pyt()
    i, said = pyt._place_clash(
        [], [("the output for the people", "C:/Data/town.gdb/p"),
             ("the output for the chain", r"c:\data\TOWN.gdb\P")])
    assert i == 1
    assert r"written to c:\data\TOWN.gdb\P (also given as " \
           "C:/Data/town.gdb/p: it is one place)" in said


def test_an_output_that_is_an_input_is_found_through_the_layer():
    """A layer of the map is given by its NAME. Pro's Describe says
    where it is kept, and that is what the output is held against.
    BROKEN WITH: the input's text compared and Describe not asked."""
    pyt, _ = _pyt(people="C:/Data/town.gdb/people")
    i, said = pyt._place_clash(
        [("the start layer", "people"),
         ("the destinations layer", "places")],
        [("the output for the chain", "memory/c"),
         ("the output for the people", r"c:\data\town.gdb\People")])
    assert i == 1
    assert said == (
        r"The output for the people, c:\data\town.gdb\People, is the "
        "start layer (people): the run would write over what it reads. "
        "Give the output a new name.")


def test_an_input_given_as_a_path_is_a_place_as_it_stands():
    """The chain an earlier run wrote is given by its path.
    BROKEN WITH: only Describe's answer used (none for a path the
    stand-in does not know - as for a dataset Pro cannot describe)."""
    pyt, state = _pyt()
    arcpy = sys.modules["arcpy"]
    real = arcpy.Describe

    def blind(value):
        if "town.gdb" in str(value):
            raise RuntimeError("cannot describe that")
        return real(value)
    arcpy.Describe = blind
    i, said = pyt._place_clash(
        [("the start layer", "C:/Data/town.gdb/chain")],
        [("the output for the chain", "C:/Data/town.gdb/CHAIN")])
    assert i == 0 and "is the start layer" in said


def test_places_that_are_apart_and_boxes_left_empty_pass():
    """BROKEN WITH: an empty output taken for a place (two empty boxes
    are then 'one place')."""
    pyt, _ = _pyt(people="C:/Data/town.gdb/people")
    assert pyt._place_clash(
        [("the start layer", "people"), ("the areas layer", "")],
        [("the output for the areas", "C:/Data/town.gdb/a"),
         ("the output for the points", ""),
         ("the results table", None),
         ("the output for the trips", "C:/Data/town.gdb/people2")]) is None
    pyt._keep_apart([("the start layer", "people")],
                    [("the output", "memory/o"), ("another", "memory/q")])


def test_two_outputs_are_said_before_an_output_that_is_an_input():
    """One message at a time, the plainer one first."""
    pyt, _ = _pyt()
    i, said = pyt._place_clash(
        [("the start layer", "memory/x")],
        [("the first", "memory/x"), ("the second", "memory/x")])
    assert i == 1 and "both to be written" in said


# =====================================================================
# the tools: refused before anything is read, copied or written
# =====================================================================
def _day(**outs):
    people, work, _shop = T7b._town()
    pyt, state, msg = T7b._pro(people, work, "jobs")
    tool = pyt.Day()
    vals = dict(T7b.WORK, extra={"peoplefield": "pop", "whofield": "kind",
                                 **outs})
    return tool, state, msg, lambda: T7b._pro_run(tool, msg, "people",
                                                  "jobs", vals)


def test_the_review_s_case_tool_7b_chain_and_people_in_one_place():
    """THE REVIEW'S CASE. out_chain and out_people both memory/p: the
    people were written (40 rows), replaced by the chain (513 rows),
    and the log said "memory/p existed and was replaced." Now the run
    stops before it reads anything.

    BROKEN WITH: the tool as it was (no _keep_apart) - the run ends
    normally and memory/p holds the chain."""
    tool, state, msg, run = _day(out_chain="memory/p")
    arcpy = sys.modules["arcpy"]
    with pytest.raises(arcpy.ExecuteError) as e:
        run()
    assert str(e.value) == (
        "The output for the people and the output for the chain are "
        "both to be written to memory/p. The second would replace the "
        "first. Give each output a place of its own. Nothing was "
        "written.")
    assert _made(state) == []
    assert not any("replaced" in m or "Wrote" in m for m in msg.log)


@pytest.mark.parametrize("box, value, says", [
    ("out_chain", "MEMORY\\P", "it is one place"),
    ("out_daytrips", "memory//d", "it is one place"),
    ("out_people", "memory/people", "is the start layer (people)"),
    ("out_dests", "memory/places",
     "is the destinations layer (places)"),
    ("out_people", "people", "is the start layer"),
])
def test_tool_7b_other_spellings_and_its_own_inputs(box, value, says):
    """Another spelling of one place; an output that is the layer the
    run starts from, or the destinations it copies.
    BROKEN WITH: the tool as it was - each of these runs to the end."""
    tool, state, msg, run = _day(**{box: value})
    arcpy = sys.modules["arcpy"]
    with pytest.raises(arcpy.ExecuteError, match="Nothing was written") \
            as e:
        run()
    assert says in str(e.value)
    assert _made(state) == []


def _assign(**outs):
    o, d = T7._town()
    pyt, state, msg = T7._pro(o, d)
    tool = pyt.Assignment()
    vals = {"origins": "people", "peoplefield": "pop", "dests": "schools",
            "capfield": "places", "choose": T7.METHOD_LABELS[0],
            "decayhalf": "800", "runs": "4", "out_origins": "memory/o",
            "out_dests": "memory/d", "out_trips": "memory/t", **outs}

    def run():
        ps = tool.getParameterInfo()
        for p in ps:
            if p.name in vals:
                p.value = vals[p.name]
        tool.execute(ps, msg)
    return tool, state, msg, run


@pytest.mark.parametrize("outs, says", [
    ({"out_origins": "memory/schools"},
     "The output for the people, memory/schools, is the destinations "
     "layer (schools)"),
    ({"out_trips": "memory/o"},
     "The output for the people and the output for the trips are both"),
    ({"out_dests": "Memory\\O"}, "it is one place"),
    ({"out_dests": "memory/people"}, "is the people layer (people)"),
])
def test_tool_7_resolves_its_places_before_the_first_copy(outs, says):
    """Tool 7 copies the people to their output BEFORE it reads the
    destinations. With the output for the people given the
    destinations layer's own place, the people would stand in the
    destinations' place when those are read - and be sent to
    themselves. Refused before the copy.

    BROKEN WITH: the tool as it was - the stand-in copies, and the run
    ends normally."""
    tool, state, msg, run = _assign(**outs)
    arcpy = sys.modules["arcpy"]
    with pytest.raises(arcpy.ExecuteError, match="Nothing was written") \
            as e:
        run()
    assert says in str(e.value)
    assert _made(state) == []


@pytest.mark.parametrize("hexagons", [False, True])
@pytest.mark.parametrize("outs, says", [
    ({"out_points": "memory/a"},
     "The output for the areas and the output for the points are both"),
    ({"out_areas": "memory/people"}, "is the points layer (people)"),
    ({"out_points": "MEMORY/PEOPLE"}, "is the points layer (people)"),
])
def test_tool_1b_resolves_its_places_with_areas_and_with_hexagons(
        hexagons, outs, says):
    """BROKEN WITH: the tool as it was."""
    pyt, state, msg = T1b._pro()
    arcpy = sys.modules["arcpy"]
    extra = dict(outs)
    if hexagons:
        extra.update(areas="", areaname="", arealevel="",
                     areahex=T1b.D.HEX_LABELS[1])
    with pytest.raises(arcpy.ExecuteError, match="Nothing was written") \
            as e:
        T1b._pro_run(pyt.AreaSummaries(), msg, **extra)
    assert says in str(e.value)
    assert _made(state) == []


def test_tool_1b_s_areas_output_is_not_the_areas_layer():
    pyt, state, msg = T1b._pro()
    arcpy = sys.modules["arcpy"]
    with pytest.raises(arcpy.ExecuteError,
                       match=r"is the areas layer \(wards\)"):
        T1b._pro_run(pyt.AreaSummaries(), msg, out_areas="memory/wards")
    assert _made(state) == []


def test_tools_1_and_2_a_new_feature_class_is_not_the_input():
    """BROKEN WITH: the tools as they were - the stand-in copies the
    layer onto itself."""
    pyt, state = _pyt(poi="C:/Data/town.gdb/poi")
    arcpy = sys.modules["arcpy"]
    for engine in ("counts", "stats"):
        with pytest.raises(arcpy.ExecuteError) as e:
            pyt._run_tool(engine, "poi", _Messages(), k_text="20",
                          out_mode="New feature class",
                          out_fc=r"c:\data\TOWN.gdb\poi")
        assert str(e.value) == (
            r"The new feature class, c:\data\TOWN.gdb\poi, is the input "
            "(poi): the run would write over what it reads. Give the "
            "output a new name. Nothing was written.")
    assert _made(state) == []
    # "Append to input" writes into the input, and is meant to: the
    # same text in the box that is not used then is not looked at
    assert pyt._place_clash(
        [("the input", "poi")],
        [("the new feature class", None),
         ("the results table", None)]) is None


def test_the_results_table_is_not_written_over_the_input_table(tmp_path):
    """FOUND WHILE BUILDING, NOT IN THE REVIEW, AND RUN ON THE CODE AS
    IT WAS: a table of coordinates - coordA, coordB, Persons, income -
    with the results table given the table's own file. The run ended
    normally and the file then held x, y, N_15, Dist_15. The people
    and the incomes were gone.

    BROKEN WITH: the tools as they were (the file is replaced)."""
    rng = np.random.default_rng(16)
    csv = tmp_path / "points.csv"
    pd.DataFrame({"coordA": rng.uniform(0, 1500, 120),
                  "coordB": rng.uniform(0, 1500, 120),
                  "Persons": rng.integers(1, 9, 120).astype(float),
                  "income": rng.uniform(1e4, 9e4, 120).round(2)}
                 ).to_csv(csv, index=False)
    was = hashlib.sha256(csv.read_bytes()).hexdigest()
    pyt, state = _pyt()
    arcpy = sys.modules["arcpy"]
    other_spelling = str(tmp_path / "sub" / ".." / "points.csv")
    for out in (str(csv), other_spelling):
        with pytest.raises(arcpy.ExecuteError) as e:
            pyt._run_tool("counts", str(csv), _Messages(), k_text="15",
                          x_field="coordA", y_field="coordB",
                          weight_field="Persons", out_table=out)
        assert "The results table, " in str(e.value)
        assert "is the input" in str(e.value)
        assert hashlib.sha256(csv.read_bytes()).hexdigest() == was
    assert sorted(os.listdir(tmp_path)) == ["points.csv"]
    # and a results table of its own is written as before
    res = tmp_path / "res.csv"
    pyt._run_tool("counts", str(csv), _Messages(), k_text="15",
                  x_field="coordA", y_field="coordB",
                  weight_field="Persons", out_table=str(res))
    assert "N_15" in pd.read_csv(res)
    assert hashlib.sha256(csv.read_bytes()).hexdigest() == was


def test_tool_3b_s_output_is_not_the_people_layer():
    """BROKEN WITH: the tool as it was."""
    import test_pixels_gis_doors as T3b
    pyt, state, msg = T3b._pro()
    arcpy = sys.modules["arcpy"]
    tool = pyt.PixelReach()
    with pytest.raises(arcpy.ExecuteError,
                       match=r"is the people layer \(people\)"):
        tool.execute(T3b._pro_params(tool, outfc="Memory/People"), msg)
    assert _made(state) == []


@pytest.mark.parametrize("tool, box, layer, says", [
    ("ContinentalRasters", "joinlayer", "shops",
     "is the layer to put on the grid (shops)"),
    ("SpatialDemography", "points", "cells",
     "is the point layer machine 3 made (cells)"),
])
def test_tools_3_and_4_do_not_write_over_the_layer_they_read(
        tool, box, layer, says):
    """Their one output is written beside an old one and swapped in -
    over the layer the run has just read, if that is the place given.
    BROKEN WITH: the tools as they were."""
    pyt, state = _pyt()
    arcpy = sys.modules["arcpy"]
    t = getattr(pyt, tool)()
    ps = t.getParameterInfo()
    by = {p.name: p for p in ps}
    by[box].value = layer
    by["out"].value = f"MEMORY/{layer.upper()}"
    with pytest.raises(arcpy.ExecuteError, match="Nothing was written") \
            as e:
        t.execute(ps, _Messages())
    assert says in str(e.value)
    assert _made(state) == []


# =====================================================================
# on the box, while the dialog is open
# =====================================================================
class _Box:
    """A parameter as updateMessages sees one."""

    def __init__(self, name, value=None):
        self.name, self.value, self.error = name, value, None

    @property
    def valueAsText(self):
        return None if self.value in (None, "") else str(self.value)

    def setErrorMessage(self, text):
        self.error = text


def _dialog(tool, **vals):
    ps = [_Box(p.name, getattr(p, "value", None))
          for p in tool.getParameterInfo()]
    for p in ps:
        if p.name in vals:
            p.value = vals[p.name]
    tool.updateMessages(ps)
    return {p.name: p.error for p in ps if p.error}


@pytest.mark.parametrize("tool, vals, box, says", [
    ("Day", dict(start="people", dests="places", out_people="memory/p",
                 out_dests="memory/d", out_daytrips="memory/t",
                 out_chain="memory/p"),
     "out_chain", "both to be written to memory/p"),
    ("Day", dict(start="people", dests="places",
                 out_people="memory/people"),
     "out_people", "is the start layer (people)"),
    ("Assignment", dict(origins="people", dests="schools",
                        out_origins="memory/schools"),
     "out_origins", "is the destinations layer (schools)"),
    ("AreaSummaries", dict(areapoints="people", areas="wards",
                           out_areas="memory/a", out_points="Memory\\A"),
     "out_points", "it is one place"),
])
def test_the_dialog_says_it_on_the_output_box(tool, vals, box, says):
    """Before Run is pressed, on the box that has to change - and
    without "Nothing was written", which a dialog has no business
    saying. BROKEN WITH: updateMessages as it was (no message)."""
    pyt, _ = _pyt()
    got = _dialog(getattr(pyt, tool)(), **vals)
    assert list(got) == [box], got
    assert says in got[box]
    assert "Nothing was written" not in got[box]


@pytest.mark.parametrize("tool, vals", [
    ("Day", dict(start="people", dests="places", out_people="memory/p",
                 out_dests="memory/d", out_daytrips="memory/t",
                 out_chain="memory/c")),
    ("Day", {}),                            # a dialog just opened
    ("Assignment", dict(origins="people", dests="schools",
                        out_origins="memory/o", out_dests="memory/d",
                        out_trips="memory/t")),
    ("AreaSummaries", dict(areapoints="people", areas="wards",
                           out_areas="memory/a")),
])
def test_the_dialog_says_nothing_about_places_that_are_apart(tool, vals):
    """BROKEN WITH: two empty output boxes taken for one place."""
    pyt, _ = _pyt()
    got = _dialog(getattr(pyt, tool)(), **vals)
    assert not [t for t in got.values()
                if "place" in t or "write over" in t], got


# =====================================================================
# a run that stops while writing says which outputs are its own
# =====================================================================
GDB_ = "C:/Data/town.gdb/"


def _day_twice(fail_at=None, second=True):
    """Tool 7b into four places of a geodatabase; then, if asked, a
    second run into the same places that is made to stop. Returns the
    state, what the second run said, and its error."""
    people, work, _shop = T7b._town()
    pyt, state, msg = T7b._pro(people, work, "jobs")
    vals = dict(T7b.WORK, extra={"peoplefield": "pop", "whofield": "kind"})
    if second:
        T7b._pro_run(pyt.Day(), msg, "people", "jobs", vals, out=GDB_)
        state["active_copy"] = None        # "people" is the layer again
    def held():
        return {k: id(state.get("created", {}).get(
            GDB_ + k, state.get("copies", {}).get(GDB_ + k)))
            for k in "pdtc"}
    first = held()
    n0 = len(msg.log)
    if fail_at:
        state["fail_insert_at"] = fail_at
    err = None
    try:
        T7b._pro_run(pyt.Day(), msg, "people", "jobs",
                     dict(vals, seed="99"), out=GDB_)
    except Exception as e:                      # the stand-in's own error
        err = e
    now = held()
    return state, msg.log[n0:], err, {k: now[k] != first[k] for k in "pdtc"}


def test_a_failure_on_the_last_write_says_which_results_are_this_run_s():
    """THE REVIEW'S SECOND POINT. A second run into the same four
    places stops while it writes the chain, its last output. Then the
    people, the destinations and the trips are the second run's and
    the chain is the first run's - and all the run said about it was
    "C:/Data/town.gdb/c is left as it was."

    BROKEN WITH: the tool as it was (no account is given)."""
    state, said, err, replaced = _day_twice(fail_at=300)
    assert err is not None
    assert replaced == {"p": True, "d": True, "t": True, "c": False}
    (account,) = [m for m in said if "BELONG TOGETHER" in m]
    assert account == (
        "THE RUN STOPPED WHILE IT WAS WRITING, SO ITS OUTPUTS DO NOT "
        "BELONG TOGETHER. Complete, and this run's: the destinations "
        "(C:/Data/town.gdb/d); the people (C:/Data/town.gdb/p); the "
        "trips (C:/Data/town.gdb/t). NOT complete, or not this run's: "
        "the chain (C:/Data/town.gdb/c) - what is there is an earlier "
        "run's. Do not use them together: run again, into the same "
        "places or new ones.")
    # said AFTER the writer's own line about the chain
    assert said.index(account) > [i for i, m in enumerate(said)
                                  if "is left as it was" in m][0]


def test_a_first_run_that_stops_says_what_it_left_half_written():
    """No earlier run. The chain is then written straight under its
    name (there is no old one to write beside), so a run that stops
    leaves its own half there - and the account says that it is this
    run's, that it is not whole, and to delete it.

    BROKEN WITH: "an earlier run's" said of it; "nothing is there"."""
    state, said, err, _ = _day_twice(fail_at=300, second=False)
    assert err is not None
    (account,) = [m for m in said if "BELONG TOGETHER" in m]
    assert account.endswith(
        "NOT complete, or not this run's: the chain "
        "(C:/Data/town.gdb/c) - begun by this run and NOT whole: delete "
        "it. Do not use them together: run again, into the same places "
        "or new ones.")
    assert len(state["created"]["C:/Data/town.gdb/c"]) == 299


def test_a_run_that_stops_at_its_first_write_says_what_it_left():
    """Tool 7b's first output is a COPY of the destinations, which
    replaces an earlier output at once and is then given its results.
    Stopped there, the copy is this run's and is not whole; nothing
    else was touched.

    BROKEN WITH: the copy reported as "an earlier run's"; and with the
    copy not known to exist (the stand-in said a copied feature class
    did not exist, which Pro does not say)."""
    people, work, _shop = T7b._town()
    pyt, state, msg = T7b._pro(people, work, "jobs")
    arcpy = sys.modules["arcpy"]
    vals = dict(T7b.WORK, extra={"peoplefield": "pop", "whofield": "kind"})
    T7b._pro_run(pyt.Day(), msg, "people", "jobs", vals, out=GDB_)
    state["active_copy"] = None
    n0 = len(msg.log)

    def refuses(out, *a, **kw):
        raise arcpy.ExecuteError("Cannot add the field Sim_Load")
    pyt._extend_copy = refuses
    with pytest.raises(arcpy.ExecuteError, match="Cannot add"):
        T7b._pro_run(pyt.Day(), msg, "people", "jobs",
                     dict(vals, seed="99"), out=GDB_)
    (account,) = [m for m in msg.log[n0:] if "BELONG TOGETHER" in m]
    assert account == (
        "THE RUN STOPPED WHILE IT WAS WRITING, SO ITS OUTPUTS DO NOT "
        "BELONG TOGETHER. NOT complete, or not this run's: the "
        "destinations (C:/Data/town.gdb/d) - a copy that did not get "
        "all its results; the people (C:/Data/town.gdb/p) - what is "
        "there is an earlier run's; the trips (C:/Data/town.gdb/t) - "
        "what is there is an earlier run's; the chain "
        "(C:/Data/town.gdb/c) - what is there is an earlier run's. Do "
        "not use them together: run again, into the same places or new "
        "ones.")


def test_a_run_that_writes_everything_gives_no_account():
    """BROKEN WITH: the account given at the end of every run."""
    state, said, err, replaced = _day_twice()
    assert err is None
    assert replaced == {"p": True, "d": True, "t": True, "c": True}
    assert not [m for m in said if "BELONG" in m or "stopped" in m]


def test_the_account_of_a_run_that_completed_nothing():
    """A tool whose first output is written beside the old one: stopped
    there, every place is as it was, and the four still belong
    together. Said plainly, without the alarm.
    BROKEN WITH: the alarm raised when nothing was replaced."""
    pyt, state = _pyt()
    state.setdefault("created", {})["memory/old"] = pd.DataFrame()
    msg = _Messages()
    with pytest.raises(RuntimeError):
        with pyt._one_run(msg, [("the hexagons", "memory/old", True),
                                ("the points", "memory/new", False),
                                ("nothing asked for", "", False)]):
            raise RuntimeError("the disk is full")
    assert msg.log == [
        "The run stopped before any of its outputs was complete: the "
        "hexagons (memory/old) - what is there is an earlier run's; the "
        "points (memory/new) - nothing is there."]
    # and the same when the first output had been begun: written
    # beside the old one, it left the old one as it was
    msg = _Messages()
    with pytest.raises(RuntimeError):
        with pyt._one_run(msg, [("the hexagons", "memory/old", True),
                                ("the points", "memory/new", False)]) \
                as own:
            own.start("memory/old")
            raise RuntimeError("the disk is full")
    assert msg.log[0].startswith("The run stopped before any of its "
                                 "outputs was complete: ")


def test_tool_7_s_account_when_the_trips_stop():
    """Tool 7: the people and the destinations are copies, the trips a
    new feature class, written last.
    BROKEN WITH: tool 7 as it was."""
    tool, state, msg, run = _assign()
    state["fail_insert_at"] = 3
    with pytest.raises(Exception):
        run()
    (account,) = [m for m in msg.log if "BELONG TOGETHER" in m]
    assert account == (
        "THE RUN STOPPED WHILE IT WAS WRITING, SO ITS OUTPUTS DO NOT "
        "BELONG TOGETHER. Complete, and this run's: the people "
        "(memory/o); the destinations (memory/d). NOT complete, or not "
        "this run's: the trips (memory/t) - begun by this run and NOT "
        "whole: delete it. Do not use them together: run again, into "
        "the same places or new ones.")


def test_tool_1b_s_account_when_the_points_stop():
    """Tool 1b: the areas are written, then the copy of the points
    cannot take its columns. BROKEN WITH: tool 1b as it was."""
    pyt, state, msg = T1b._pro()
    arcpy = sys.modules["arcpy"]
    real = pyt._extend_copy
    calls = []

    def second_fails(out, *a, **kw):
        calls.append(out)
        if len(calls) == 2:
            raise arcpy.ExecuteError("Cannot add the field Area_2")
        return real(out, *a, **kw)
    pyt._extend_copy = second_fails
    with pytest.raises(arcpy.ExecuteError, match="Cannot add"):
        T1b._pro_run(pyt.AreaSummaries(), msg, out_points="memory/p")
    (account,) = [m for m in msg.log if "BELONG TOGETHER" in m]
    assert ("Complete, and this run's: the areas (memory/a). NOT "
            "complete, or not this run's: the points (memory/p) - a copy "
            "that did not get all its results.") in account
