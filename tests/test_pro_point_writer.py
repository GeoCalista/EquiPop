"""BACKLOG 551 - how Pro writes the points of tools 3 and 4.

John, 8 December 2026, the second run that evening: the reading of his
rasters over the United Kingdom went through, and the writing stopped
with "SystemError: <built-in function NumPyArrayToFeatureClass>
returned NULL without setting an exception". The door had made a second
copy of the whole table as one array and handed it to arcpy in a single
call, and Pro gave no reason for stopping.

The points are now written as tools 1b, 7 and 7b write theirs: a new
feature class, its fields added one by one, the rows through an
InsertCursor in batches. Pro itself did not run here - the stand-in in
test_arcgis_stub.py keeps what a geodatabase would refuse - so these
pin what the door asks of arcpy, and what it says.
"""
from __future__ import annotations

import contextlib
import io

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("rasterio")
import test_arcgis_continental as AC  # noqa: E402
from test_arcgis_continental import folder  # noqa: E402,F401
from test_arcgis_stub import points_written, table_key  # noqa: E402
from equipop.rasterfolder import load_folder  # noqa: E402


def _points(folder, out, state=None, batch=None, **vals):
    """Tool 3 with the k box empty: the point table, written to `out`."""
    pyt, tool, new = AC._tool("ContinentalRasters")
    if state:
        new.update(state)
    if batch:
        pyt._WRITE_BATCH = batch
    msg = AC._Messages()
    try:
        tool.execute(AC._params(tool, folder=folder, k="", unit=1000.0,
                                out=out, **vals), msg)
    except pyt.arcpy.ExecuteError as stop:
        return pyt, new, msg, str(stop)
    return pyt, new, msg, None


def _frame(**cols):
    n = len(next(iter(cols.values())))
    return pd.DataFrame({"EastWest": 30.0 + np.arange(n) / 100.0,
                         "NorthSouth": -2.0 - np.arange(n) / 100.0,
                         **cols})


MAN = {"crs": "EPSG:4326", "projection": {"epsg": 4326}}


def _write(table, out, state=None, batch=None):
    """_write_points on a table of one's own."""
    pyt, _, new = AC._tool("ContinentalRasters")
    if state:
        new.update(state)
    if batch:
        pyt._WRITE_BATCH = batch
    msg = AC._Messages()
    try:
        pyt._write_points(table, MAN, out, msg)
    except pyt.arcpy.ExecuteError as stop:
        return pyt, new, msg, str(stop)
    return pyt, new, msg, None


# ------------------------------------------------- what is written
def test_the_points_are_the_loaders_own_table(folder):
    """Every cohort a DOUBLE field, the country a TEXT of its own
    length, the points where the loader put them, in the rasters' own
    coordinate system - and nothing through the one-call writer."""
    out = "C:/work/uk.gdb/points"
    pyt, state, msg, stop = _points(folder, out)
    assert stop is None, stop
    assert out not in state.get("written", {})
    with contextlib.redirect_stdout(io.StringIO()):
        want, _ = load_folder(folder, keep_index=True)
    w = points_written(state, out)
    got = w["table"]
    assert len(got) == len(want) == 3200
    assert w["sr"].factoryCode == 4326
    assert np.array_equal(got["SHAPE@X"].to_numpy(), want["lon"].to_numpy())
    assert np.array_equal(got["SHAPE@Y"].to_numpy(), want["lat"].to_numpy())
    kinds = state["field_types"][table_key(out)]
    assert kinds["iso3"] == ("TEXT", 3)
    for c in want.columns[2:]:
        if c == "iso3":
            assert got[c].tolist() == want[c].astype(str).tolist()
            continue
        assert kinds[c] == ("DOUBLE", None), c
        assert np.array_equal(got[c].to_numpy(float), want[c].to_numpy(float))
    # the points are the geometry, not two more fields
    assert "EastWest" not in kinds and "NorthSouth" not in kinds
    assert msg.log[-1] == f"3,200 rows written to {out}."


def test_batches_give_the_same_layer_and_say_how_far(folder):
    """3,200 rows 300 at a time: every row, once, in order - and a
    long write reports about ten times, not at every batch."""
    out = "C:/work/uk.gdb/points"
    _, whole, quiet, _ = _points(folder, out)
    _, state, msg, stop = _points(folder, out, batch=300)
    assert stop is None, stop
    a = points_written(whole, out)["table"]
    b = points_written(state, out)["table"]
    pd.testing.assert_frame_equal(a, b)
    said = [m for m in msg.log if "rows written." in m]
    assert said[0] == "600 of 3,200 rows written."
    assert said == [f"{n:,} of 3,200 rows written."
                    for n in range(600, 3200, 600)]
    # one batch holds a small table: nothing to report on the way
    assert not [m for m in quiet.log if "rows written." in m]


def test_a_number_that_is_not_one_is_written_as_no_value():
    """NULL, as tools 1b, 7 and 7b write it; a text as it stands."""
    t = _frame(TFR_3000=[1.5, np.nan, np.inf, -np.inf, 0.0],
               whole=[1, 2, 3, 4, 5],
               iso3=["bdi", "rwa", float("nan"), "bdi", "swee"])
    out = "C:/work/r.gdb/rates"
    _, state, _, stop = _write(t, out, batch=2)
    assert stop is None, stop
    got = points_written(state, out)["table"]
    assert got["TFR_3000"].isna().tolist() == [False, True, True, True,
                                               False]
    assert got["TFR_3000"].iloc[[0, 4]].tolist() == [1.5, 0.0]
    assert got["whole"].tolist() == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert got["iso3"].tolist() == ["bdi", "rwa", "nan", "bdi", "swee"]
    assert state["field_types"][table_key(out)]["iso3"] == ("TEXT", 4)


def test_a_country_column_is_as_wide_as_its_longest_code_in_use():
    """Read from the categories that hold a row, not row by row: ten
    million rows have a handful."""
    iso = pd.Categorical(["bdi", None, "bdi"],
                         categories=["bdi", "a_long_unused_one"])
    out = "C:/work/r.gdb/pts"
    _, state, _, stop = _write(_frame(iso3=iso, pop=[1.0, 2.0, 3.0]), out)
    assert stop is None, stop
    assert state["field_types"][table_key(out)]["iso3"] == ("TEXT", 3)
    assert points_written(state, out)["table"]["iso3"].tolist() == [
        "bdi", "nan", "bdi"]


# ------------------------------------------------------- a shapefile
def test_a_shapefile_gets_ten_character_names_and_is_told():
    t = _frame(MaxDistance=[1.0, 2.0], MaxDistanceB=[3.0, 4.0],
               N_500=[5.0, 6.0], MaxDistanc=[7.0, 8.0])
    out = "C:/work/out.shp"
    _, state, msg, stop = _write(t, out)
    assert stop is None, stop
    got = points_written(state, out)["table"]
    assert [c for c in got.columns if c[:1] in "MN"] == [
        "MaxDistanc", "MaxDistan1", "N_500", "MaxDistan2"]
    assert got["MaxDistan1"].tolist() == [3.0, 4.0]
    assert got["MaxDistan2"].tolist() == [7.0, 8.0]
    assert ("A shapefile's field names hold 10 characters, so these are "
            "cut: MaxDistance -> MaxDistanc, MaxDistanceB -> MaxDistan1, "
            "MaxDistanc -> MaxDistan2.") in msg.log
    # a geodatabase keeps them as they are, and says nothing
    _, state, msg, _ = _write(t, "C:/work/o.gdb/out")
    got = points_written(state, "C:/work/o.gdb/out")["table"]
    assert {"MaxDistance", "MaxDistanceB"} <= set(got.columns)
    assert not [m for m in msg.log if "10 characters" in m]


def test_a_shapefile_that_cannot_hold_the_points_is_refused_first():
    """28 bytes a point in the .shp, and the format stops at 2 GB. The
    table (.dbf) is an estimate - 19 characters a number - so it is a
    warning, not a refusal."""
    pyt, _, _ = AC._tool("ContinentalRasters")
    msg = AC._Messages()
    with pytest.raises(pyt.arcpy.ExecuteError,
                       match=r"cannot hold 80,000,000 points: its .shp "
                             r"part would be 2\.1 GB"):
        pyt._shapefile_room("C:/w/uk.shp", 80_000_000, [19], msg)
    pyt._shapefile_room("C:/w/uk.shp", 76_000_000, [3], msg)
    assert msg.log == []
    pyt._shapefile_room("C:/w/uk.shp", 30_000_000, [3, 19, 19, 19, 19],
                        msg)
    assert len(msg.log) == 1 and msg.log[0].startswith(
        "The shapefile's table (.dbf) will be about 2.2 GB for "
        "30,000,000 rows and 5 fields")
    # a geodatabase has no such limit
    pyt._shapefile_room("C:/w/uk.gdb/points", 900_000_000, [19] * 60, msg)
    assert len(msg.log) == 1


# --------------------------------------------------- a write that stops
def test_a_write_that_stops_says_at_which_row_and_what_pro_said():
    t = _frame(pop=np.arange(10.0))
    out = "C:/work/r.gdb/pts"
    _, state, _, stop = _write(t, out, state={"fail_insert_at": 8},
                               batch=3)
    assert stop == (
        "The writing stopped at row 8 of 10: ERROR 999999: Something "
        "unexpected caused the tool to fail.. C:/work/r.gdb/pts holds "
        "the first 7 rows only: delete it, and run again.")
    assert len(points_written(state, out)["table"]) == 7


def test_an_earlier_output_is_kept_until_the_new_one_is_complete():
    """This writer deleted an output of the name before it wrote
    (BACKLOG 541 for the others). A rerun that stops leaves the old one
    as it was; a rerun that finishes replaces it."""
    out = "C:/work/r.gdb/pts"
    pyt, _, state = AC._tool("ContinentalRasters")
    msg = AC._Messages()
    old = _frame(pop=[1.0, 2.0, 3.0])
    pyt._write_points(old, MAN, out, msg)
    state["fail_insert_at"] = 2
    with pytest.raises(pyt.arcpy.ExecuteError) as stop:
        pyt._write_points(_frame(pop=np.arange(10.0)), MAN, out, msg)
    assert str(stop.value) == (
        "The writing stopped at row 2 of 10: ERROR 999999: Something "
        "unexpected caused the tool to fail.. The new output was not "
        "finished and is removed.")
    assert points_written(state, out)["table"]["pop"].tolist() == [1., 2., 3.]
    assert not [k for k in state["created"] if "_eqp_new" in k]
    state["fail_insert_at"] = None
    pyt._write_points(_frame(pop=np.arange(10.0)), MAN, out, msg)
    assert len(points_written(state, out)["table"]) == 10
    assert f"{out} existed and was replaced." in msg.log


def test_the_door_writes_the_loaders_own_table_not_a_copy(folder):
    """`rename` gave the door a copy of the whole table to write from.
    BROKEN WITH: the two coordinate columns renamed with `rename`."""
    pyt, tool, state = AC._tool("ContinentalRasters")
    real, seen = pyt._write_points, {}

    def looking(table, man, target, messages):
        seen["own"] = table is man["points_table"]
        seen["columns"] = list(table.columns[:2])
        return real(table, man, target, messages)
    pyt._write_points = looking
    tool.execute(AC._params(tool, folder=folder, k="", unit=1000.0,
                            out="C:/work/uk.gdb/points"), AC._Messages())
    assert seen == {"own": True, "columns": ["EastWest", "NorthSouth"]}
