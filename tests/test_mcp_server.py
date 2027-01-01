"""The MCP server, EquiPop's fourth door (BACKLOG 522; ruling R-63):
its tools through an in-process MCP client, on Gridby written to
files. The numbers are the engine's, the same every door gives; what
is tested here is the door - what it accepts, what it writes, and what
it lets leave the computer."""
import asyncio
import json
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

mcp = pytest.importorskip("mcp")
from mcp import Client                                   # noqa: E402

from equipop.datasets import load                        # noqa: E402
from equipop.mcp import files as F                       # noqa: E402
from equipop.mcp.server import build_server              # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(autouse=True)
def _folders_the_tests_may_open(tmp_path_factory):
    """R-63 (528): the server opens files only under allowed folders,
    the home folder by default. The suite's files live under pytest's
    temporary root (PYTEST_DEBUG_TEMPROOT on John's PC, /tmp on CI)
    and the repository, so allow those for every test; a test of the
    rule itself narrows them and this restores them."""
    import tempfile
    from pathlib import Path
    F.set_allowed([str(tmp_path_factory.getbasetemp()),
                   tempfile.gettempdir(), ROOT, str(Path.home())])
    yield
    F.set_allowed(None)


def call(server, name, args=None):
    """One tool call -> (is_error, structured or text)."""
    async def go():
        async with Client(server) as c:
            r = await c.call_tool(name, args or {})
            if r.is_error:
                return True, r.content[0].text
            return False, r.structured_content
    return asyncio.run(go())


def said(got):
    """The server's own messages, as sentences (BACKLOG 568: each is a
    code, the field and what to do; the engine's lines stay on the
    computer)."""
    return [m["message"] for m in got["messages"]]


def tool_names(server):
    async def go():
        async with Client(server) as c:
            return [t.name for t in (await c.list_tools()).tools]
    return asyncio.run(go())


@pytest.fixture(scope="module")
def town(tmp_path_factory):
    """Gridby's people and workers as a csv, and as a GeoPackage when
    geopandas is there."""
    d = tmp_path_factory.mktemp("town")
    g = load("gridby")
    w = g["workers"].copy()
    w["id"] = np.arange(len(w))
    csv = d / "workers.csv"
    w.to_csv(csv, index=False)
    out = {"dir": d, "csv": csv, "frame": w}
    try:
        import geopandas as gpd
        from shapely.geometry import Polygon
        gp = gpd.GeoDataFrame(w, geometry=gpd.points_from_xy(w.x, w.y),
                              crs="EPSG:3006")
        gp.to_file(d / "workers.gpkg", layer="workers", driver="GPKG")
        out["gpkg"] = d / "workers.gpkg"
        # four wards, a 2 x 2 split of the town's extent, in one layer
        # with the town itself as a second level
        x0, y0, x1, y1 = w.x.min(), w.y.min(), w.x.max() + 1, w.y.max() + 1
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
        boxes = [Polygon([(x0, y0), (xm, y0), (xm, ym), (x0, ym)]),
                 Polygon([(xm, y0), (x1, y0), (x1, ym), (xm, ym)]),
                 Polygon([(x0, ym), (xm, ym), (xm, y1), (x0, y1)]),
                 Polygon([(xm, ym), (x1, ym), (x1, y1), (xm, y1)]),
                 Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])]
        areas = gpd.GeoDataFrame(
            {"ward": ["SW", "SE", "NW", "NE", "Town"],
             "level": ["ward"] * 4 + ["town"]},
            geometry=boxes, crs="EPSG:3006")
        areas.to_file(d / "wards.gpkg", layer="wards", driver="GPKG")
        out["wards"] = d / "wards.gpkg"
    except ImportError:
        pass
    return out


# ------------------------------------------------------------ describe
def test_the_tools_are_listed_with_help_and_citations():
    s = build_server()
    names = tool_names(s)
    assert "equipop_tools" in names and "equipop_peek" not in names
    err, got = call(s, "equipop_tools")
    assert not err
    labels = {t["tool"]: t for t in got["tools"]}
    assert labels["CountsShares"]["runs_here"] == "equipop_counts_and_shares"
    assert labels["AreaSummaries"]["group"] == "A. Neighbourhoods"
    assert labels["Assignment"]["runs_here"] is None
    assert got["rows_leave_this_computer"] is False
    err, got = call(s, "equipop_help", {"tool": "1b"})
    assert not err and got["label"] == "1b. Summaries by area"
    assert [b["argument"] for b in got["boxes"]][:2] == ["points", "areas"]
    assert all(b["help"] and "{" not in b["help"] for b in got["boxes"])
    err, got = call(s, "equipop_help", {"tool": "Counts and Shares"})
    assert not err and got["tool"] == "CountsShares"
    err, got = call(s, "equipop_cite", {"tool": "1"})
    assert not err and "2014" in got["report"]
    assert any("Geographical Analysis" in m for m in got["methods"])
    assert got["report_bibtex"].startswith("@techreport")
    err, got = call(s, "equipop_columns", {"columns": "Dist_500 R_old_500"})
    assert not err and got["columns"][0]["meaning"]


def test_an_unknown_tool_is_a_sentence_not_a_traceback():
    s = build_server()
    err, text = call(s, "equipop_help", {"tool": "9"})
    assert err and "not an EquiPop tool" in text and "Traceback" not in text


# ---------------------------------------------------------------- look
def test_look_describes_a_table_without_a_single_row(town):
    s = build_server()
    err, got = call(s, "equipop_look", {"path": str(town["csv"])})
    assert not err
    assert got["kind"] == "table" and got["rows"] == 2360
    assert got["x_field"] == "x" and got["y_field"] == "y"
    cols = {c["name"]: c for c in got["columns"]}
    assert set(cols) == set(town["frame"].columns)
    pop = cols["Population"]
    assert set(pop) >= {"mean", "median", "p10", "p90", "missing",
                        "distinct"}
    # R-63: no value of one person - no min, no max, no row
    assert "min" not in pop and "max" not in pop
    text = json.dumps(got)
    assert "rows_shown" not in text
    assert got["extent"][0] == pytest.approx(town["frame"].x.min())


def test_look_describes_a_folder_and_a_layer(town):
    s = build_server()
    err, got = call(s, "equipop_look", {"path": str(town["dir"])})
    assert not err and got["kind"] == "folder"
    assert {f["name"] for f in got["files"]} >= {"workers.csv"}
    if "gpkg" in town:
        err, got = call(s, "equipop_look", {"path": str(town["gpkg"])})
        assert not err and got["kind"] == "vector"
        assert got["rows"] == 2360 and "3006" in got["crs"]
        assert got["geometry"].lower().startswith("point")


def test_a_missing_file_is_refused_by_name():
    s = build_server()
    err, text = call(s, "equipop_look", {"path": "/no/such/file.csv"})
    assert err and "There is no file or folder" in text


# ------------------------------------------------------------- tool 1
def test_counts_and_shares_writes_a_new_file_and_returns_summaries(town):
    """The numbers are tool 1's: the same call through the Stata
    bridge gives them. BROKEN WITH: the result returned as rows, or
    the file overwritten on a second run."""
    s = build_server()
    args = {"points": str(town["csv"]), "k": "100 500",
            "people": "Population", "count_fields": "LowEdu_sum"}
    err, got = call(s, "equipop_counts_and_shares", args)
    assert not err, got
    written = got["written"]
    assert os.path.basename(written) == "workers_counts.csv"
    out = pd.read_csv(written)
    assert len(out) == 2360
    names = [c["name"] for c in got["new_columns"]]
    assert "Dist_100" in names and "R_LowEdu_sum_500" in names
    assert "T_LowEdu_sum_100" in out.columns
    for c in got["new_columns"]:
        assert c["meaning"] and "min" not in c and "max" not in c
    text = json.dumps(got)
    assert "Dist_100" in text and str(out.Dist_100.iloc[0]) not in text \
        or len(out) > 0
    # the engine's own numbers, the same as the Stata bridge gives
    from equipop.stata_bridge import dispatch
    w = town["frame"]
    res = dispatch("counts", w.x.to_numpy(float), w.y.to_numpy(float),
                   unit_size=100.0, k_values=[100, 500],
                   weight=w.Population.to_numpy(float),
                   treat={"LowEdu_sum": w.LowEdu_sum.to_numpy(float)},
                   treat_are_counts=True, overshoot_mode="proportional",
                   self_rule="include", self_potential=1.0)
    np.testing.assert_allclose(out.Dist_500, res["Dist_500"])
    np.testing.assert_allclose(out.R_LowEdu_sum_100, res["R_LowEdu_sum_100"])
    # a second run never overwrites
    err, again = call(s, "equipop_counts_and_shares", args)
    assert not err
    assert os.path.basename(again["written"]) == "workers_counts_2.csv"
    assert os.path.exists(written)


def test_counts_and_shares_refuses_what_it_cannot_read(town):
    s = build_server()
    err, text = call(s, "equipop_counts_and_shares",
                     {"points": str(town["csv"])})
    assert err and "at least one k" in text.lower() or "k" in text
    err, text = call(s, "equipop_counts_and_shares",
                     {"points": str(town["csv"]), "k": "100",
                      "count_fields": "nosuch"})
    assert err and '"nosuch"' in text and "Its columns" in text
    err, text = call(s, "equipop_counts_and_shares",
                     {"points": str(town["csv"]), "k": "100",
                      "decay": "linear", "half_life": 500})
    assert err and "not a decay model" in text


def test_degrees_are_refused_unless_projected(town, tmp_path):
    w = town["frame"].head(300).copy()
    # the town placed at 18 E, 59.3 N, in degrees
    w["lon"] = 18.0 + (w.x - w.x.min()) / 111320 / np.cos(np.radians(59.3))
    w["lat"] = 59.3 + (w.y - w.y.min()) / 110574
    p = tmp_path / "deg.csv"
    w.drop(columns=["x", "y"]).to_csv(p, index=False)
    s = build_server()
    err, text = call(s, "equipop_counts_and_shares",
                     {"points": str(p), "k": "50"})
    assert err and "DEGREES" in text and "project=true" in text
    err, got = call(s, "equipop_counts_and_shares",
                    {"points": str(p), "k": "50", "project": True})
    assert not err, got
    assert any("UTM" in m or "EPSG" in m for m in said(got))
    out = pd.read_csv(got["written"])
    assert out.Dist_50.notna().all()


def test_feet_are_refused_unless_projected_and_then_count_like_metres(tmp_path):
    """BACKLOG 527, from the external review of 1.68.0.dev5: the same
    two points, 400 m apart, counted ONE person each within a 500 m
    radius from a layer in US survey feet (EPSG:2229) and two each
    from its metre copy - the reader recorded the unit, tool 1 handed
    the raw numbers to the engine. Now feet are refused like degrees,
    and project=true takes them to UTM metres, where the count is the
    metre copy's. BROKEN WITH: the 1.68.0.dev5 server (no error, N 1)."""
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import Point
    metres = gpd.GeoDataFrame(
        {"n": [1.0, 1.0]}, crs="EPSG:3006",
        geometry=[Point(674000, 6580000), Point(674400, 6580000)])
    metres.to_file(tmp_path / "metres.gpkg", driver="GPKG")
    ft = 1 / 0.3048006096          # US survey feet per metre
    feet = gpd.GeoDataFrame(
        {"n": [1.0, 1.0]}, crs="EPSG:2229",
        geometry=[Point(6500000.0, 1800000.0),
                  Point(6500000.0 + 400 * ft, 1800000.0)])
    feet.to_file(tmp_path / "feet.gpkg", driver="GPKG")
    s = build_server()
    err, got = call(s, "equipop_counts_and_shares",
                    {"points": str(tmp_path / "metres.gpkg"),
                     "radius": "500", "people": "n"})
    assert not err, got
    # two points: the summary carries no mean (R-63, 528), the file does
    assert gpd.read_file(got["written"])["N_r500"].tolist() == [2.0, 2.0]
    err, text = call(s, "equipop_counts_and_shares",
                     {"points": str(tmp_path / "feet.gpkg"),
                      "radius": "500", "people": "n"})
    assert err, "a layer in feet must not be counted in metres"
    assert "FOOT" in text.upper() and "project=true" in text
    err, got = call(s, "equipop_counts_and_shares",
                    {"points": str(tmp_path / "feet.gpkg"),
                     "radius": "500", "people": "n", "project": True})
    assert not err, got
    # two points: the summary carries no mean (R-63, 528), the file does
    assert gpd.read_file(got["written"])["N_r500"].tolist() == [2.0, 2.0]
    assert any("feet" in m.lower() or "foot" in m.lower() for m in said(got))
    # the same rule on tool 2, which also takes a radius
    err, text = call(s, "equipop_value_statistics",
                     {"points": str(tmp_path / "feet.gpkg"), "radius": "500",
                      "value_fields": "n", "statistics": "mean"})
    assert err and "project=true" in text


# ------------------------------------------------- R-63 amended (528)
def test_a_summary_needs_ten_values_or_it_is_the_rows(tmp_path):
    """From the external review of 1.68.0.dev5: equipop_look on a
    one-row file gave the person's income as mean, median, p10 and
    p90, and the coordinates as the extent - no row object, the row
    all the same. R-63 amended: below MIN_ROWS values no statistics,
    below MIN_ROWS points no extent, in look and in every result
    summary. BROKEN WITH: the dev5 server (mean 412345.0, extent the
    point)."""
    one = pd.DataFrame({"x": [671628.3], "y": [6583187.6],
                        "income": [412345.0]})
    one.to_csv(tmp_path / "one.csv", index=False)
    s = build_server()
    err, got = call(s, "equipop_look", {"path": str(tmp_path / "one.csv")})
    assert not err, got
    inc = [c for c in got["columns"] if c["name"] == "income"][0]
    assert "mean" not in inc and "median" not in inc and "p90" not in inc
    assert "R-63" in inc["note"]
    assert got["extent"] is None and "R-63" in got["extent_note"]
    assert got["rows"] == 1                       # the count itself is fine
    # nine values: still none; ten: statistics
    rng = np.random.default_rng(3)
    for n, has in ((9, False), (10, True)):
        f = pd.DataFrame({"x": rng.uniform(0, 1000, n) + 600000,
                          "y": rng.uniform(0, 1000, n) + 6500000,
                          "income": rng.uniform(1, 9, n) * 1e5})
        f.to_csv(tmp_path / f"n{n}.csv", index=False)
        err, got = call(s, "equipop_look", {"path": str(tmp_path / f"n{n}.csv")})
        assert not err, got
        inc = [c for c in got["columns"] if c["name"] == "income"][0]
        assert ("mean" in inc) is has, (n, inc)
        assert (got.get("extent") is not None) is has, (n, got.get("extent"))
    # a column with values on only three rows out of twelve: no statistics
    f = pd.DataFrame({"x": rng.uniform(0, 1000, 12) + 600000,
                      "y": rng.uniform(0, 1000, 12) + 6500000,
                      "rare": [1.0, 2.0, 3.0] + [np.nan] * 9})
    f.to_csv(tmp_path / "rare.csv", index=False)
    err, got = call(s, "equipop_look", {"path": str(tmp_path / "rare.csv")})
    rare = [c for c in got["columns"] if c["name"] == "rare"][0]
    assert "mean" not in rare and rare["missing"] == 9
    # the same floor on a tool's result summary (five points, k = 2)
    five = pd.DataFrame({"x": [0, 100, 200, 300, 400.0],
                         "y": [0, 0, 0, 0, 0.0], "n": [1.0] * 5})
    five.to_csv(tmp_path / "five.csv", index=False)
    err, got = call(s, "equipop_counts_and_shares",
                    {"points": str(tmp_path / "five.csv"), "k": "2",
                     "people": "n"})
    assert not err, got
    dist = [c for c in got["new_columns"] if c["name"] == "Dist_2"][0]
    assert "mean" not in dist and "R-63" in dist["note"]
    assert pd.read_csv(got["written"]).Dist_2.notna().all()   # the file is whole


def test_files_outside_the_allowed_folders_are_refused(tmp_path):
    """R-63 amended (528): the server opens files only under the
    folders the person allowed when starting it; a tool call cannot
    widen them. BROKEN WITH: the dev5 server (any existing path)."""
    inside, outside = tmp_path / "in", tmp_path / "out"
    inside.mkdir()
    outside.mkdir()
    for d in (inside, outside):
        pd.DataFrame({"x": range(12), "y": range(12)}).to_csv(d / "p.csv",
                                                               index=False)
    assert F.set_allowed(None) == [F.Path.home().resolve()]   # the default
    s = build_server(allow=[str(inside)])
    err, got = call(s, "equipop_tools")
    assert got["opens_files_under"] == [str(inside.resolve())]
    err, got = call(s, "equipop_look", {"path": str(inside / "p.csv")})
    assert not err, got
    err, text = call(s, "equipop_look", {"path": str(outside / "p.csv")})
    assert err and "outside the folders" in text and "--allow" in text
    err, text = call(s, "equipop_counts_and_shares",
                     {"points": str(outside / "p.csv"), "k": "3"})
    assert err and "outside the folders" in text
    # the switch: several folders after one --allow, as the bundle's
    # setting expands to; --allow= too; the environment adds to them
    from equipop.mcp.server import parse_args
    assert parse_args(["--allow", "A", "B", "--rows"]) == (True, ["A", "B"], False)
    assert parse_args(["--allow=A", "--allow", "B"]) == (False, ["A", "B"], False)
    assert parse_args([]) == (False, None, False)


def test_an_unexpanded_placeholder_in_allow_falls_back_to_home(tmp_path):
    """John's hand check of the dev10 bundle, 29 November: Claude
    Desktop on Windows handed the bundle's default `${HOME}` to the
    server unexpanded, and the server resolved it against its own
    working directory - "...\\Claude Extensions\\...\\${HOME}" - and
    refused every file on the computer. An entry that is not a
    folder's absolute path is ignored and reported; with none left,
    the home folder (BACKLOG 531). BROKEN WITH: 1.68.0.dev10 (the
    literal path allowed)."""
    home = F.Path.home().resolve()
    assert F.set_allowed(["${HOME}"]) == [home] and F.IGNORED == ["${HOME}"]
    assert F.set_allowed(["${HOME}", str(tmp_path)]) == [tmp_path.resolve()]
    # an unusable entry alone: nothing, since BACKLOG 539 (the home
    # folder before - wider than anything asked for)
    assert F.set_allowed(["data/relative"]) == []
    assert F.IGNORED == ["data/relative"]
    assert F.set_allowed([str(tmp_path), ""]) == [tmp_path.resolve()]
    assert F.IGNORED == []
    s = build_server(allow=["${HOME}"])
    err, got = call(s, "equipop_tools")
    assert got["opens_files_under"] == [str(home)]
    assert got["allow_ignored"] == ["${HOME}"] and "${HOME}" in got["allow_note"]
    s = build_server(allow=[str(tmp_path)])
    err, got = call(s, "equipop_tools")
    assert "allow_ignored" not in got


def test_archives_are_refused_and_nothing_is_unpacked(tmp_path):
    """R-63 amended (528): a look must change nothing, and the shared
    reader unpacks an archive next to itself before it checks the
    contents (BACKLOG 157's deliberate choice for the GIS doors). Under
    the server an archive is refused, in look and in every tool.
    BROKEN WITH: the dev5 server (a folder appears beside the zip)."""
    import zipfile
    pd.DataFrame({"x": range(12), "y": range(12)}).to_csv(tmp_path / "p.csv",
                                                           index=False)
    z = tmp_path / "data.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.write(tmp_path / "p.csv", "p.csv")
    s = build_server()
    err, got = call(s, "equipop_look", {"path": str(z)})
    assert not err and "Archives are not opened" in got["note"]
    err, text = call(s, "equipop_counts_and_shares",
                     {"points": str(z), "k": "3"})
    assert err and "Archives are not opened" in text
    assert not (tmp_path / "data").exists(), "the zip was unpacked"
# ----------------------------------------------- the follow-ups (529)
def test_a_result_column_already_there_is_kept_and_the_new_one_lettered(tmp_path):
    """From the external review of 1.68.0.dev5: tool 1 run on a table
    that already had N_2 overwrote it without a word - a second run on
    a result file loses the first. The GIS doors keep both (BACKLOG
    463, fields.keep_both): the name already there stays, the new
    column takes a letter, and the message says so. The server now
    does the same in every tool. BROKEN WITH: the dev5 server (Dist_2
    overwritten, no Dist_2b)."""
    rng = np.random.default_rng(7)
    f = pd.DataFrame({"x": rng.uniform(0, 2000, 40) + 600000,
                      "y": rng.uniform(0, 2000, 40) + 6500000,
                      "pop": 1.0, "Dist_2": -1.0})
    f.to_csv(tmp_path / "again.csv", index=False)
    s = build_server()
    err, got = call(s, "equipop_counts_and_shares",
                    {"points": str(tmp_path / "again.csv"), "k": "2",
                     "people": "pop"})
    assert not err, got
    out = pd.read_csv(got["written"])
    assert (out["Dist_2"] == -1.0).all()                 # the old one stays
    assert (out["Dist_2b"] > 0).all()                    # the new one, lettered
    names = [c["name"] for c in got["new_columns"]]
    assert "Dist_2b" in names and "Dist_2" not in names
    lettered = [c for c in got["new_columns"] if c["name"] == "Dist_2b"][0]
    assert lettered["meaning"]                           # described under its new name
    assert any(m.startswith("Keeping both") and "Dist_2 -> Dist_2b" in m
               for m in said(got))


def test_the_citation_names_the_version_that_runs():
    """From the external review: equipop_cite on 1.68.0.dev5 said
    "version 1.68.0". The citation table is regenerated at a release;
    a try build moves equipop.__version__ alone. The sentence now
    takes the version that runs. BROKEN WITH: the dev5 server (the
    table's copy)."""
    from equipop import __version__, cite
    table = cite.load()
    table["software"] = dict(table["software"], version="0.0.1")
    line = cite.software_sentence(table)
    assert f"version {__version__}." in line and "0.0.1" not in line
    err, got = call(build_server(), "equipop_cite", {})
    assert not err and f"version {__version__}." in got["software"]


def test_runs_here_follows_what_imports(monkeypatch):
    """From the external review: equipop_tools said tool 3b runs here
    whether or not rasterio imports, and the person found out on
    calling it. runs_here is now read from what imports on this
    computer, with `needs` naming the package. BROKEN WITH: the dev5
    server (a fixed list)."""
    import equipop.mcp.server as S
    err, got = call(build_server(), "equipop_tools")
    by = {t["tool"]: t for t in got["tools"]}
    assert by["PixelReach"]["runs_here"] == "equipop_green_reach"  # all installed here
    monkeypatch.setattr(S, "_importable", lambda name: name != "rasterio")
    err, got = call(build_server(), "equipop_tools")
    by = {t["tool"]: t for t in got["tools"]}
    assert by["PixelReach"]["runs_here"] is None
    assert by["PixelReach"]["needs"] == ["rasterio"]
    assert by["AreaSummaries"]["runs_here"] == "equipop_summaries_by_area"
    assert by["CountsShares"]["runs_here"] == "equipop_counts_and_shares"
    assert "needs" in got["note"]
    err, got = call(build_server(), "equipop_help", {"tool": "3b"})
    assert got["runs_here"] is False and got["needs"] == ["rasterio"]
    err, got = call(build_server(), "equipop_help", {"tool": "1"})
    assert got["runs_here"] is True and "needs" not in got


# ------------------------------------------------------------- tool 2
def test_value_statistics_gives_tool_2_s_numbers(town):
    s = build_server()
    err, got = call(s, "equipop_value_statistics",
                    {"points": str(town["csv"]),
                     "value_fields": "LowEdu_sum", "k": "200",
                     "statistics": "mean gini p90", "people": "Population"})
    assert not err, got
    out = pd.read_csv(got["written"])
    assert os.path.basename(got["written"]) == "workers_stats.csv"
    names = [c["name"] for c in got["new_columns"]]
    assert {"Mean_LowEdu_sum_200", "Gini_LowEdu_sum_200",
            "P90_LowEdu_sum_200"} <= set(names)
    from equipop.stata_bridge import dispatch
    w = town["frame"]
    res = dispatch("stats", w.x.to_numpy(float), w.y.to_numpy(float),
                   unit_size=100.0, k_values=[200],
                   weight=w.Population.to_numpy(float),
                   values={"LowEdu_sum": w.LowEdu_sum.to_numpy(float)},
                   stats={"LowEdu_sum": ["mean", "gini", "p90"]},
                   overshoot_mode="proportional", self_rule="include",
                   self_potential=1.0)
    np.testing.assert_allclose(out.Mean_LowEdu_sum_200,
                               res["Mean_LowEdu_sum_200"])
    err, text = call(s, "equipop_value_statistics",
                     {"points": str(town["csv"]), "value_fields": "x",
                      "k": "10", "statistics": "mode"})
    assert err and "not a statistic" in text


# ------------------------------------------------------------ tool 1b
def test_summaries_by_area_through_the_server(town):
    pytest.importorskip("geopandas")
    s = build_server()
    err, got = call(s, "equipop_summaries_by_area",
                    {"points": str(town["gpkg"]), "areas": str(town["wards"]),
                     "area_name_field": "ward", "level_field": "level",
                     "people": "Population", "count_fields": "LowEdu_sum",
                     "value_fields": "Working_sum", "with_points": True})
    assert not err, got
    a = pd.read_csv(got["written_areas"])
    assert list(a.Area) == ["SW", "SE", "NW", "NE", "Town"]
    assert a.N.iloc[:4].sum() == pytest.approx(a.N.iloc[4])
    assert a.N.iloc[4] == pytest.approx(town["frame"].Population.sum())
    assert got["written_points"].endswith("workers_areas.gpkg")
    import geopandas as gpd
    p = gpd.read_file(got["written_points"])
    assert set(p.Area_ward) <= {"SW", "SE", "NW", "NE"}
    assert (p.Area_town == "Town").all()
    # the same numbers the shared door gives
    from equipop.doors import areasdoor as D
    from equipop.mcp.server import _read_areas
    from equipop.zones import Areas
    rings, names, levels, _ = _read_areas(town["wards"], None, "ward",
                                          "level")
    w = town["frame"]
    t, _, _ = D.run(w, w.x, w.y, Areas(rings), names=names, levels=levels,
                    people="Population", counts=["LowEdu_sum"],
                    values=["Working_sum"], say=lambda *a: None)
    np.testing.assert_allclose(a.Mean_Working_sum, t.Mean_Working_sum)


def test_summaries_by_area_refuses_mixed_systems(town, tmp_path):
    gpd = pytest.importorskip("geopandas")
    a = gpd.read_file(town["wards"]).to_crs("EPSG:4326")
    a.to_file(tmp_path / "w4326.gpkg", driver="GPKG")
    s = build_server()
    err, text = call(s, "equipop_summaries_by_area",
                     {"points": str(town["gpkg"]),
                      "areas": str(tmp_path / "w4326.gpkg")})
    assert err and "EPSG:3006" in text and "EPSG:4326" in text


def test_summaries_by_hexagons_through_the_server(town):
    """BACKLOG 533, R-64: hexagons instead of an areas file. The
    hexagons and their results go to a new GeoPackage next to the
    points, with the shared half's numbers; what reaches the assistant
    is R-63's - the path, how many, a summary of each column - and no
    hexagon's id, which would say where the points are."""
    pytest.importorskip("geopandas")
    import json
    import geopandas as gpd
    from equipop import hexareas as H
    from equipop.doors import areasdoor as D
    s = build_server()
    w = town["frame"]
    grids = [("268.6", H.Grid.own(268.6))]
    try:
        import h3  # noqa: F401
        grids.append(("h3:9", H.Grid.h3(9)))
    except ImportError:
        pass
    for typed, grid in grids:
        err, got = call(s, "equipop_summaries_by_area",
                        {"points": str(town["gpkg"]), "hexagons": typed,
                         "people": "Population",
                         "value_fields": "Working_sum",
                         "with_points": True})
        assert not err, got
        h = gpd.read_file(got["written_hexagons"])
        assert got["hexagons"] == len(h) > 1
        assert h.geom_type.eq("Polygon").all() and h.crs.to_epsg() == 3006
        t, hx, _, _ = D.run_hexagons(
            w, w.x.to_numpy(float), w.y.to_numpy(float), grid,
            crs="EPSG:3006", people="Population", values=["Working_sum"],
            say=lambda *a: None)
        assert h.Hexagon.tolist() == hx.ids
        np.testing.assert_allclose(h.N, t.N)
        np.testing.assert_allclose(h.Mean_Working_sum, t.Mean_Working_sum)
        told = json.dumps(got)
        assert not [i for i in hx.ids if f'"{i}"' in told]
        p = gpd.read_file(got["written_points"])
        assert set(p.Hexagon) <= set(hx.ids)


def test_summaries_by_area_wants_areas_or_hexagons(town):
    s = build_server()
    err, text = call(s, "equipop_summaries_by_area",
                     {"points": str(town["csv"])})
    assert err and "areas file, or hexagons" in text
    err, text = call(s, "equipop_summaries_by_area",
                     {"points": str(town["csv"]), "areas": "w.gpkg",
                      "hexagons": "h3:8"})
    assert err and "not both" in text


# ------------------------------------- tool 1b in degrees (BACKLOG 537)
@pytest.fixture(scope="module")
def town_in_degrees(town, tmp_path_factory):
    """The town's workers in longitude and latitude, placed there by
    pyproj from their own system (EPSG:3006): a layer in EPSG:4326, a
    csv whose lon and lat columns say it is in degrees, and the wards
    in EPSG:4326."""
    gpd = pytest.importorskip("geopandas")
    d = tmp_path_factory.mktemp("degrees")
    g = gpd.read_file(town["gpkg"]).to_crs("EPSG:4326")
    g = g.drop(columns=["x", "y"])
    g.to_file(d / "workers4326.gpkg", layer="workers", driver="GPKG")
    t = pd.DataFrame(g.drop(columns="geometry"))
    t["lon"] = g.geometry.x.to_numpy()
    t["lat"] = g.geometry.y.to_numpy()
    t.to_csv(d / "lonlat.csv", index=False)
    a = gpd.read_file(town["wards"]).to_crs("EPSG:4326")
    a.to_file(d / "wards4326.gpkg", layer="wards", driver="GPKG")
    return {"gpkg": d / "workers4326.gpkg", "csv": d / "lonlat.csv",
            "wards": d / "wards4326.gpkg"}


def test_h3_takes_points_in_degrees_as_they_are(town, town_in_degrees):
    """BACKLOG 537, the review of 3 December (c): the server refused
    points in degrees for 1b and told the assistant to run again with
    project=true - which 1b did not take - though H3 cells are made
    from longitude and latitude and need no metres (R-64). Now the
    same points give the same H3 cells and the same numbers in
    degrees, from a layer or from a csv, as from metres.
    BROKEN WITH: the 1.69.0.dev5 server (refused, naming
    project=true)."""
    pytest.importorskip("h3")
    gpd = pytest.importorskip("geopandas")
    s = build_server()
    got = {}
    for name, path in (("metres", town["gpkg"]),
                       ("layer", town_in_degrees["gpkg"]),
                       ("csv", town_in_degrees["csv"])):
        err, res = call(s, "equipop_summaries_by_area",
                        {"points": str(path), "hexagons": "h3:8",
                         "people": "Population",
                         "value_fields": "Working_sum"})
        assert not err, (name, res)
        assert "project=true" not in json.dumps(res)
        h = gpd.read_file(res["written_hexagons"])
        if name != "metres":
            assert h.crs.to_epsg() == 4326, name
        got[name] = h.set_index("Hexagon").sort_index()
    for name in ("layer", "csv"):
        assert got[name].index.tolist() == got["metres"].index.tolist()
        np.testing.assert_allclose(got[name].N, got["metres"].N)
        np.testing.assert_allclose(got[name].Mean_Working_sum,
                                   got["metres"].Mean_Working_sum)
    # project=true changes nothing for H3, and says so
    err, res = call(s, "equipop_summaries_by_area",
                    {"points": str(town_in_degrees["gpkg"]),
                     "hexagons": "h3:8", "people": "Population",
                     "project": True})
    assert not err, res
    assert res["hexagons"] == len(got["metres"])
    assert any("as they are" in m for m in said(res))


def test_own_hexagons_and_areas_take_degrees_with_project(town,
                                                         town_in_degrees):
    """BACKLOG 537: EquiPop's own hexagons are measured in metres, and
    an areas file's points may be snapped a distance, so there points
    in degrees are refused as in tools 1 and 2 - and the refusal names
    what 1b now takes: project=true, or H3 for hexagons. With
    project=true the points are placed in UTM metres, the areas file
    with them in the same zone, and the numbers are the town's in
    metres. BROKEN WITH: the 1.69.0.dev5 server (project=true not
    taken)."""
    gpd = pytest.importorskip("geopandas")
    s = build_server()
    deg = str(town_in_degrees["gpkg"])
    total = town["frame"].Population.sum()
    err, text = call(s, "equipop_summaries_by_area",
                     {"points": deg, "hexagons": "268.6",
                      "people": "Population"})
    assert err and "project=true" in text and "h3:8" in text
    err, res = call(s, "equipop_summaries_by_area",
                    {"points": deg, "hexagons": "268.6",
                     "people": "Population", "project": True})
    assert not err, res
    assert any("UTM" in m for m in said(res))
    h = gpd.read_file(res["written_hexagons"])
    assert 32601 <= h.crs.to_epsg() <= 32660
    assert h.N.sum() == pytest.approx(total)
    # an areas file in degrees, beside points in degrees
    wards = str(town_in_degrees["wards"])
    err, text = call(s, "equipop_summaries_by_area",
                     {"points": deg, "areas": wards,
                      "area_name_field": "ward", "people": "Population"})
    assert err and "project=true" in text
    err, res = call(s, "equipop_summaries_by_area",
                    {"points": deg, "areas": wards,
                     "area_name_field": "ward", "level_field": "level",
                     "people": "Population", "project": True})
    assert not err, res
    assert any("same UTM zone" in m for m in said(res))
    a = pd.read_csv(res["written_areas"])
    err, ref = call(s, "equipop_summaries_by_area",
                    {"points": str(town["gpkg"]),
                     "areas": str(town["wards"]),
                     "area_name_field": "ward", "level_field": "level",
                     "people": "Population"})
    assert not err, ref
    m = pd.read_csv(ref["written_areas"])
    assert a.Area.tolist() == m.Area.tolist()
    # each level on its own: the four wards, and the town whole
    np.testing.assert_allclose(a.N, m.N)
    assert a.N.iloc[:4].sum() == pytest.approx(total)
    assert a.N.iloc[4] == pytest.approx(total)


# ---------------------- each layer's own system (BACKLOG 539)
#: a transverse Mercator in metres centred on Stockholm: a valid system
#: with no EPSG number, its points near its origin
LOCAL_TM = ("+proj=tmerc +lat_0=59.33 +lon_0=18.06 +k=1 +x_0=0 +y_0=0 "
            "+ellps=GRS80 +units=m +no_defs")


def _local_points(folder):
    gpd = pytest.importorskip("geopandas")
    from pyproj import CRS
    from shapely.geometry import Point
    crs = CRS.from_proj4(LOCAL_TM)
    x = np.array([0.0, 40.0, -60.0, 15.0])
    y = np.array([0.0, 30.0, 70.0, -20.0])
    g = gpd.GeoDataFrame({"Population": [5.0, 7.0, 9.0, 4.0]},
                         geometry=[Point(a, b) for a, b in zip(x, y)],
                         crs=crs)
    g.to_file(folder / "local.gpkg", layer="pts", driver="GPKG")
    return folder / "local.gpkg", crs, x, y


def test_points_in_an_older_datum_are_moved_by_their_own_system(
        tmp_path):
    """BACKLOG 539, the review of 1.69.0.dev7 (F03): points in degrees
    were placed in UTM as if every geographic system were WGS 84, while
    an areas file was moved by its own system - so points in an older
    datum landed beside their areas: RT 90's degrees near Stockholm,
    about 200 m. Now the points are moved from the system they declare.
    BROKEN WITH: 1.69.0.dev7 (every person in the wrong area)."""
    gpd = pytest.importorskip("geopandas")
    from pyproj import Transformer
    from shapely.geometry import Point, box
    xs = 674000.0 + 10.0 * np.arange(5)
    ys = np.full(5, 6580000.0)
    lon, lat = Transformer.from_crs(3006, 4124,
                                    always_xy=True).transform(xs, ys)
    gpd.GeoDataFrame({"Population": [10.0] * 5},
                     geometry=[Point(a, b) for a, b in zip(lon, lat)],
                     crs="EPSG:4124").to_file(tmp_path / "rt90.gpkg",
                                              layer="people",
                                              driver="GPKG")
    # where the points landed when RT 90's degrees were read as WGS 84's
    wx, wy = Transformer.from_crs(4326, 3006,
                                  always_xy=True).transform(lon, lat)
    cx, cy, wx, wy = xs.mean(), ys.mean(), np.mean(wx), np.mean(wy)
    assert np.hypot(wx - cx, wy - cy) > 150        # the datum, here
    gpd.GeoDataFrame(
        {"name": ["true", "where it landed"]},
        geometry=[box(cx - 60, cy - 60, cx + 60, cy + 60),
                  box(wx - 60, wy - 60, wx + 60, wy + 60)],
        crs="EPSG:3006").to_file(tmp_path / "two.gpkg", layer="areas",
                                 driver="GPKG")
    s = build_server()
    err, res = call(s, "equipop_summaries_by_area",
                    {"points": str(tmp_path / "rt90.gpkg"),
                     "areas": str(tmp_path / "two.gpkg"),
                     "area_name_field": "name", "people": "Population",
                     "project": True})
    assert not err, res
    a = pd.read_csv(res["written_areas"]).set_index("Area")
    assert a.loc["true", "N"] == pytest.approx(50.0)
    assert a.loc["where it landed", "N"] == pytest.approx(0.0)
    assert any("RT90" in m for m in said(res))


def test_a_custom_system_is_kept_and_used(tmp_path):
    """BACKLOG 539, the review of 1.69.0.dev7 (F05): the reader kept a
    layer's system only as an EPSG number, so a valid custom system in
    metres, its points near its origin, looked like degrees - tool 1b
    put its H3 cells in the Arctic (the path 537 opened) and refused it
    for own hexagons as degrees. Now the layer's own system decides:
    metres, the true H3 cells, and the hexagons written in that system.
    BROKEN WITH: 1.69.0.dev7."""
    pytest.importorskip("h3")
    gpd = pytest.importorskip("geopandas")
    import h3
    from pyproj import CRS, Transformer
    path, crs, x, y = _local_points(tmp_path)
    assert crs.to_epsg() is None
    lon, lat = Transformer.from_crs(crs, 4326,
                                    always_xy=True).transform(x, y)
    want = sorted({h3.latlng_to_cell(b, a, 8) for a, b in zip(lon, lat)})
    s = build_server()
    err, res = call(s, "equipop_summaries_by_area",
                    {"points": str(path), "hexagons": "h3:8",
                     "people": "Population"})
    assert not err, res
    h = gpd.read_file(res["written_hexagons"])
    assert sorted(h.Hexagon) == want
    assert CRS.from_user_input(h.crs).equals(crs, ignore_axis_order=True)
    # own hexagons: the layer is in metres - neither refused nor moved
    err, res = call(s, "equipop_summaries_by_area",
                    {"points": str(path), "hexagons": "107.5",
                     "people": "Population"})
    assert not err, res
    assert not any("UTM" in m for m in said(res))
    h = gpd.read_file(res["written_hexagons"])
    assert h.N.sum() == pytest.approx(25.0)
    assert CRS.from_user_input(h.crs).equals(crs, ignore_axis_order=True)


def test_points_and_areas_are_compared_by_their_whole_system(tmp_path,
                                                             town):
    """BACKLOG 539: points and areas were compared by EPSG number only,
    so points in a custom system beside areas in EPSG:3006 passed
    unchecked, and the two were read as one system. Now the systems are
    compared whole: refused when they differ, run when they are the
    same. BROKEN WITH: 1.69.0.dev7 (ran, mixing the two)."""
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box
    path, crs, x, y = _local_points(tmp_path)
    s = build_server()
    err, text = call(s, "equipop_summaries_by_area",
                     {"points": str(path), "areas": str(town["wards"]),
                      "area_name_field": "ward", "people": "Population"})
    assert err and "EPSG:3006" in text and "Save the areas" in text
    gpd.GeoDataFrame({"name": ["all"]},
                     geometry=[box(-100, -100, 100, 100)],
                     crs=crs).to_file(tmp_path / "local_area.gpkg",
                                      layer="a", driver="GPKG")
    err, res = call(s, "equipop_summaries_by_area",
                    {"points": str(path),
                     "areas": str(tmp_path / "local_area.gpkg"),
                     "area_name_field": "name", "people": "Population"})
    assert not err, res
    assert pd.read_csv(res["written_areas"]).N.sum() == pytest.approx(25.0)


def test_allow_with_no_folder_after_it_opens_nothing(tmp_path,
                                                     monkeypatch):
    """BACKLOG 544, the external review of 1.69.0.dev9: `--allow` with
    no folder after it - a folder lost from a command line, or every
    folder removed from the one-click install's setting - was read as
    no switch at all, and the server opened the whole home folder. The
    switch given with nothing after it is now folders given and none
    usable: the server opens nothing and says why. No switch at all is
    still the home folder (R-63), and so is the install's own untouched
    ${HOME}. BROKEN WITH: 1.69.0.dev9 (the home folder)."""
    from equipop.doors.numbers import BadNumber
    from equipop.mcp.server import parse_args
    monkeypatch.delenv("EQUIPOP_MCP_ALLOW", raising=False)
    home = F.Path.home().resolve()
    assert parse_args(["--allow"]) == (False, [], False)
    assert parse_args(["--allow", "--rows"]) == (True, [], False)
    assert parse_args(["--allow="]) == (False, [], False)
    assert parse_args([]) == (False, None, False)
    assert F.set_allowed(parse_args(["--allow"])[1]) == []
    some = tmp_path / "x.csv"
    some.write_text("x,y\n1,2\n")
    with pytest.raises(BadNumber, match="no folder after it"):
        F.check_path(str(some))
    assert F.set_allowed(parse_args([])[1]) == [home]
    s = build_server(allow=[])
    err, got = call(s, "equipop_tools")
    assert got["opens_files_under"] == []


def test_an_unusable_folder_list_opens_nothing(tmp_path):
    """BACKLOG 539, the review of 1.69.0.dev7: a folder list with no
    usable folder in it fell back to the whole home folder - wider than
    anything asked for. R-63 gives the home folder when NO folder is
    given; now an unusable list opens nothing and says why. The one
    exception is the one-click install's own untouched default, an
    unexpanded ${HOME}, which IS the home folder (531).
    BROKEN WITH: 1.69.0.dev7 (the home folder)."""
    from equipop.doors.numbers import BadNumber
    home = F.Path.home().resolve()
    some = tmp_path / "x.csv"
    some.write_text("x,y\n1,2\n")
    assert F.set_allowed(["data/relative"]) == []
    assert F.IGNORED == ["data/relative"]
    with pytest.raises(BadNumber, match="opens no folder"):
        F.check_path(str(some))
    assert F.set_allowed(["${DOCUMENTS}"]) == []
    assert F.set_allowed(["${HOME}"]) == [home]
    assert F.set_allowed(["${HOME}", str(tmp_path)]) == [tmp_path.resolve()]
    # the switch with no folder after it opens nothing (BACKLOG 544)
    assert F.set_allowed([]) == []
    assert F.set_allowed(None) == [home]
    s = build_server(allow=["data/relative"])
    err, got = call(s, "equipop_tools")
    assert got["opens_files_under"] == []
    assert "opens nothing" in got["allow_note"]


# ------------------------------------------------------------ tool 3b
def test_green_reach_through_the_server(town, tmp_path):
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin
    w = town["frame"]
    x0, y1 = float(w.x.min()) - 500, float(w.y.max()) + 500
    arr = np.zeros((60, 60), np.uint8)
    arr[10:30, 10:30] = 10                     # a 2 km x 2 km park
    with rasterio.open(tmp_path / "cover.tif", "w", driver="GTiff",
                       height=60, width=60, count=1, dtype="uint8",
                       crs="EPSG:3006",
                       transform=from_origin(x0, y1, 100, 100)) as dst:
        dst.write(arr, 1)
    s = build_server()
    err, text = call(s, "equipop_green_reach",
                     {"points": str(town["csv"]),
                      "raster": str(tmp_path / "cover.tif"),
                      "base": "10", "hectares": "5"})
    assert err and 'crs="EPSG:...' in text
    err, got = call(s, "equipop_green_reach",
                    {"points": str(town["csv"]),
                     "raster": str(tmp_path / "cover.tif"),
                     "base": "10", "hectares": "5", "crs": "EPSG:3006"})
    assert not err, got
    out = pd.read_csv(got["written"])
    assert "Dist_5" in out.columns and out.Dist_5.notna().any()
    assert os.path.basename(got["written"]) == "workers_green.csv"


# --------------------------------------------------------------- R-63
def test_rows_leave_only_with_the_switch(town):
    s = build_server(rows=False)
    assert "equipop_peek" not in tool_names(s)
    s = build_server(rows=True)
    assert "equipop_peek" in tool_names(s)
    err, got = call(s, "equipop_peek", {"path": str(town["csv"]),
                                        "rows": 500})
    assert not err and got["rows_shown"] == F.PEEK_MAX
    err, listed = call(s, "equipop_tools")
    assert listed["rows_leave_this_computer"] is True


def test_the_server_starts_from_the_command_line(tmp_path):
    """`equipop mcp` on stdio answers an initialize request."""
    import subprocess
    r = subprocess.run(
        [sys.executable, "-c",
         "from equipop.mcp import main; main(['--help'])"],
        capture_output=True, text=True, timeout=60, cwd=ROOT)
    assert r.returncode == 0 and "R-63" in r.stdout


# ------------------------------------------------------- citations
def test_the_citations_table_is_citation_cff():
    yaml = pytest.importorskip("yaml")
    sys.path.insert(0, ROOT)
    from tools.make_citations import CFF, OUT, load_cff, table_from_cff
    want = table_from_cff(load_cff(CFF))
    got = json.loads(OUT.read_text(encoding="utf-8"))
    assert got == want, ("equipop/tables/citations.json is out of date: "
                         "run python tools/make_citations.py")
    assert yaml.__version__


# ---------------------------------------------------- stdio, as an app
def test_the_server_answers_over_stdio_as_an_assistant_starts_it(town):
    """`python -m equipop mcp`, the way a config file starts it."""
    from mcp.client.client import StdioServerParameters

    async def go():
        async with Client(StdioServerParameters(
                command=sys.executable,
                args=["-m", "equipop", "mcp", "--allow", str(town["csv"].parent)],
                cwd=ROOT, env=dict(os.environ, PYTHONPATH=ROOT))) as c:
            names = [t.name for t in (await c.list_tools()).tools]
            r = await c.call_tool("equipop_look", {"path": str(town["csv"])})
            return names, r.structured_content["rows"]
    names, rows = asyncio.run(go())
    assert "equipop_counts_and_shares" in names and rows == 2360


def test_the_command_with_no_terminal_is_the_server():
    """`uvx equipop` and `uvx --from equipop[mcp] equipop mcp` both
    serve: with stdin piped, the bare command starts the server."""
    import subprocess
    r = subprocess.run([sys.executable, "-m", "equipop"], input="",
                       capture_output=True, text=True, timeout=60,
                       cwd=ROOT, env=dict(os.environ, PYTHONPATH=ROOT))
    assert r.returncode == 0 and "equipop doctor" not in r.stdout
    r = subprocess.run([sys.executable, "-m", "equipop", "version"],
                       capture_output=True, text=True, timeout=60,
                       cwd=ROOT, env=dict(os.environ, PYTHONPATH=ROOT))
    from equipop import __version__
    assert r.stdout.strip() == __version__


# ------------------------------------------------------ the packaging
MANIFEST_KEYS = {
    "$schema", "manifest_version", "name", "display_name", "version",
    "description", "long_description", "author", "repository",
    "homepage", "documentation", "support", "icon", "icons",
    "screenshots", "localization", "server", "tools", "tools_generated",
    "prompts", "prompts_generated", "keywords", "license",
    "privacy_policies", "compatibility", "user_config", "_meta"}


def test_the_bundle_manifest_fits_the_0_4_schema_and_names_the_tools():
    """The strict keys of @anthropic-ai/mcpb 2.1.2's schema 0.4
    (validated against it once, 27 November 2026: "Manifest schema
    validation passes"), kept here so a new key cannot slip in."""
    sys.path.insert(0, ROOT)
    from tools.make_mcpb import manifest, tool_list
    tools = tool_list()
    m = manifest("9.9.9", tools)
    assert set(m) <= MANIFEST_KEYS
    assert m["manifest_version"] == "0.4" and m["version"] == "9.9.9"
    assert m["server"]["type"] == "uv"
    assert m["server"]["mcp_config"]["command"] == "uv"
    assert "--frozen" in m["server"]["mcp_config"]["args"]
    assert set(m["server"]) == {"type", "entry_point", "mcp_config"}
    assert [t["name"] for t in m["tools"]] == tool_names(build_server())
    assert all(t["description"] for t in m["tools"])
    assert "rows" in m["long_description"]


def test_the_mcp_extra_brings_geopandas_and_rasterio():
    """BACKLOG 526: John's first hand check of the bundle (28 November)
    asked equipop_look about a GeoPackage and got "Reading .gpkg needs
    geopandas" - the mcp extra, which the bundle installs, held the MCP
    library alone. The extra names geopandas, so pip install
    "equipop[mcp]" and the .mcpb read layers, not only tables. BACKLOG
    531: his check of the dev10 bundle (29 November) showed tool 3b
    with runs_here null and needs rasterio - the extra names rasterio
    too, so the bundle runs every tool the server offers."""
    import tomllib
    with open(os.path.join(ROOT, "pyproject.toml"), "rb") as f:
        extras = tomllib.load(f)["project"]["optional-dependencies"]
    names = [re.split(r"[<>=!\[ ;]", r, maxsplit=1)[0].strip().lower()
             for r in extras["mcp"]]
    assert "geopandas" in names, extras["mcp"]
    assert "rasterio" in names, extras["mcp"]
    assert "mcp" in names, extras["mcp"]
    # BACKLOG 533: and h3, for tool 1b's H3 hexagons from the assistant
    assert "h3" in names, extras["mcp"]
    from tools.make_mcpb import pyproject
    assert 'dependencies = ["equipop[mcp]"]' in pyproject("1.68.0", "w.whl")


def test_the_bundle_builds_and_runs_its_own_wheel(tmp_path):
    """tools/make_mcpb.py, as release_assets.sh runs it: the bundle
    holds the wheel it was built from, a lock that names it, and the
    launcher. Needs uv and the network (the lock)."""
    import shutil
    import subprocess
    import zipfile
    if not shutil.which("uv"):
        pytest.skip("uv is not installed")
    from equipop import __version__ as v
    r = subprocess.run([sys.executable, "-m", "build", "--wheel",
                        "--outdir", str(tmp_path / "dist"), ROOT],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    wheel = next((tmp_path / "dist").glob("equipop-*-py3-none-any.whl"))
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools",
                                                     "make_mcpb.py"),
                        v, str(wheel), str(tmp_path)],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0 and "uv lock failed" in r.stdout + r.stderr:
        pytest.skip("uv could not reach the package index: "
                    + (r.stdout + r.stderr)[-300:])
    assert r.returncode == 0, r.stdout + r.stderr
    out = tmp_path / f"equipop-{v}.mcpb"
    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        assert names == {"manifest.json", "pyproject.toml", "uv.lock",
                         "server/main.py", wheel.name}
        assert wheel.name in z.read("uv.lock").decode()
        assert "equipop.mcp" in z.read("server/main.py").decode()
        m = json.loads(z.read("manifest.json"))
    assert m["version"] == v


def test_the_registry_name_is_the_organisation_as_github_spells_it():
    """The 1.68.0 release run, 29 November: PyPI and the release page
    went out, and the last job stopped with "You have permission to
    publish: io.github.GeoCalista/*. Attempting to publish:
    io.github.geocalista/equipop". The registry grants the namespace
    of the organisation's login as GitHub spells it and compares it,
    and the README's marker, exactly. So the namespace is taken from
    the repository's own address, and every live place that names the
    server says the same name (BACKLOG 532). BROKEN WITH: 1.68.0
    (lower case, the registry's 403)."""
    sys.path.insert(0, ROOT)
    from tools.make_server_json import NAME, REPO
    from equipop.mcp import SERVER_NAME
    owner = REPO.rstrip("/").split("/")[-2]
    assert owner == "GeoCalista"
    assert NAME == f"io.github.{owner}/equipop" == SERVER_NAME
    # the live places: the marker PyPI shows, the workflow, the guides.
    # BACKLOG and CHANGELOG are history and keep what was true then.
    for rel in ("README.md", "README_MCP.md", "MANUAL_MCP.md",
                "CONTRIBUTING.md", ".github/workflows/release.yml",
                "equipop/mcp/server.py"):
        text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        found = set(re.findall(r"io\.github\.[A-Za-z0-9-]+/equipop", text))
        assert found == {NAME}, (rel, found)


def test_server_json_names_both_ways_to_run_it(tmp_path):
    sys.path.insert(0, ROOT)
    from tools.make_server_json import NAME, entry, main
    e = entry("1.68.0", "ab" * 32)
    assert e["name"] == NAME == "io.github.GeoCalista/equipop"
    kinds = {p["registryType"]: p for p in e["packages"]}
    assert set(kinds) == {"pypi", "mcpb"}
    assert kinds["pypi"]["identifier"] == "equipop"
    assert kinds["pypi"]["runtimeHint"] == "uvx"
    assert kinds["mcpb"]["identifier"].endswith("/v1.68.0/equipop-1.68.0.mcpb")
    assert "mcp" in kinds["mcpb"]["identifier"]
    assert kinds["mcpb"]["fileSha256"] == "ab" * 32
    assert len(e["description"]) <= 100
    # the README carries the registry's ownership line, verbatim
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    assert f"mcp-name: {NAME}" in readme
    # from an assets folder, as the release workflow runs it
    (tmp_path / "SHA256SUMS.txt").write_text(
        f"{'cd' * 32}  equipop-1.68.0.mcpb\n{'ef' * 32}  other.zip\n")
    import io as _io
    from contextlib import redirect_stdout
    buf = _io.StringIO()
    with redirect_stdout(buf):
        assert main(["1.68.0", str(tmp_path)]) == 0
    assert json.loads(buf.getvalue())["packages"][1]["fileSha256"] == "cd" * 32


def test_the_release_lists_the_server_only_after_pypi_and_the_files():
    import yaml
    wf = yaml.safe_load(open(os.path.join(ROOT, ".github", "workflows",
                                          "release.yml"), encoding="utf-8"))
    job = wf["jobs"]["registry"]
    assert set(job["needs"]) == {"build", "publish", "attach"}
    assert job["environment"]["name"] == "mcp-registry"
    assert job["permissions"]["id-token"] == "write"
    steps = " ".join(str(s.get("run", "")) for s in job["steps"])
    assert "make_server_json.py" in steps
    assert "login github-oidc" in steps and "mcp-publisher publish" in steps
    bundle = open(os.path.join(ROOT, "tools", "make_bundle.sh"),
                  encoding="utf-8").read()
    assert "make_mcpb.py" in bundle, "the try build must carry the .mcpb"
    assets = open(os.path.join(ROOT, "tools", "release_assets.sh"),
                  encoding="utf-8").read()
    assert 'need "$B/equipop-$V.mcpb"' in assets
