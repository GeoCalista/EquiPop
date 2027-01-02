"""What leaves the computer through the MCP server, tested on WHOLE
ANSWERS (BACKLOG 568; the review of 1.71.0.dev8, its C1; ruling R-63
as amended there).

The fault. R-63 keeps rows, and the statistics of fewer than ten
values, out of what the server returns. The summaries kept that rule.
The MESSAGES did not: the server returned every line the engine
printed and the text of every error, and the engine names single
values on purpose, for somebody sitting at the computer. One row with
a population of 10 and a group of 597 had its summary withheld and
"59.70" and "587" in the messages.

The rule now. A message or a stop that leaves is the server's own
(equipop/mcp/words.py): a code, the field, what to do - never a value.
What the engine said is in a text file next to the result.

HOW IT IS TESTED, as the review asked: whole answers, of runs that
work and runs that stop, at 1, 9 and 10 rows and with fewer than ten
numbers in a larger table. The test that carries the weight is
test_two_files_that_differ_only_in_their_values: two files with the
same columns, the same blanks and DIFFERENT VALUES must get the same
answer - to the letter below ten, and apart from the statistics R-63
allows from ten on. Any value, or anything worked out from one, that
found a way out would differ between the two. No list of leaks has to
be kept up to date for that to hold.

Every test here fails without the change; each says what broke it.
"""
import asyncio
import json
import os
import re

import numpy as np
import pandas as pd
import pytest

mcp = pytest.importorskip("mcp")
from mcp import Client                                   # noqa: E402

from equipop.mcp import files as F                       # noqa: E402
from equipop.mcp import words as W                       # noqa: E402
from equipop.mcp.server import INSTRUCTIONS, build_server  # noqa: E402

#: the only numbers R-63 lets out of a column, and only from ten on
ALLOWED = ("distinct", "mean", "median", "p10", "p90")


@pytest.fixture(autouse=True)
def _folders(tmp_path_factory):
    import tempfile
    F.set_allowed([str(tmp_path_factory.getbasetemp()),
                   tempfile.gettempdir()])
    yield
    F.set_allowed(None)


def call(name, args=None, server=None):
    """One tool call -> (stopped, the answer: a dict, or a stop's text)."""
    server = server or build_server()

    async def go():
        async with Client(server) as c:
            r = await c.call_tool(name, args or {})
            if r.is_error:
                return True, r.content[0].text
            return False, r.structured_content
    return asyncio.run(go())


def whole(answer, folder) -> str:
    """An answer as everything that leaves, with the folder's own name
    taken out so two folders can be compared."""
    text = answer if isinstance(answer, str) else \
        json.dumps(answer, sort_keys=True)
    # a Windows path is written with doubled backslashes inside JSON
    return text.replace(json.dumps(str(folder))[1:-1], "DIR") \
               .replace(str(folder), "DIR")


def without_allowed(answer):
    """The answer with the statistics R-63 allows taken out of every
    column summary - what is left must not depend on a value."""
    if isinstance(answer, dict):
        column = "name" in answer and "type" in answer
        return {k: without_allowed(v) for k, v in answer.items()
                if not (column and k in ALLOWED)}
    if isinstance(answer, list):
        return [without_allowed(v) for v in answer]
    return answer


def summaries(answer):
    """Every column summary in an answer."""
    if isinstance(answer, dict):
        if "name" in answer and "type" in answer:
            yield answer
        for v in answer.values():
            yield from summaries(v)
    elif isinstance(answer, list):
        for v in answer:
            yield from summaries(v)


# ------------------------------------------------------------ the data
def people(n, seed, few=False, same_people=False, plant=None):
    """n points on a 100 m lattice - the SAME places whatever the seed -
    with a population, a group and an income drawn from the seed: every
    value has five decimals, so none is reached by accident.

    few         : the group and the income have a number in four rows
                  only (the same four whatever the seed)
    same_people : the population does not depend on the seed either
    plant       : (column, value) put into row 0 - a value that stops
                  the run, different for each seed
    """
    rng = np.random.default_rng(seed)
    side = int(np.ceil(np.sqrt(n)))
    i = np.arange(n)
    pop = np.round(np.random.default_rng(0 if same_people else seed + 500)
                   .uniform(20, 90, n), 5)
    d = pd.DataFrame({
        "x": 500050.0 + 100.0 * (i % side),
        "y": 6500050.0 + 100.0 * (i // side),
        "pop": pop,
        "grp": np.round(pop * rng.uniform(0.1, 0.6, n), 5),
        "inc": np.round(rng.uniform(1000, 9000, n), 5)})
    if few:
        blank = np.ones(n, dtype=bool)
        blank[[1, n // 3, n // 2, n - 2]] = False
        d.loc[blank, ["grp", "inc"]] = np.nan
    if plant:
        d.loc[0, plant[0]] = plant[1]
    return d


def values_of(d, columns=("pop", "grp", "inc")):
    """Every number of these columns as it is written in the file."""
    out = set()
    for c in columns:
        for v in d[c].dropna():
            out.add(f"{abs(float(v)):.5f}".rstrip("0").rstrip("."))
    return out


SIZES = {"1 row": dict(n=1), "9 rows": dict(n=9), "10 rows": dict(n=10),
         "60 rows": dict(n=60),
         "60 rows, 4 numbers": dict(n=60, few=True, same_people=True)}


def _wards(folder):
    """Two areas over the lattice, the same for every file."""
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import Polygon
    x0, y0 = 499000.0, 6499000.0
    boxes = [Polygon([(x0, y0), (x0 + 1300, y0), (x0 + 1300, y0 + 3000),
                      (x0, y0 + 3000)]),
             Polygon([(x0 + 1300, y0), (x0 + 3000, y0),
                      (x0 + 3000, y0 + 3000), (x0 + 1300, y0 + 3000)])]
    gpd.GeoDataFrame({"ward": ["W", "E"]}, geometry=boxes,
                     crs="EPSG:3006").to_file(
        folder / "wards.gpkg", layer="wards", driver="GPKG")
    return str(folder / "wards.gpkg")


def _counts(p, folder):
    return "equipop_counts_and_shares", {
        "points": p, "k": "30 200", "people": "pop", "count_fields": "grp"}


def _radius(p, folder):
    return "equipop_counts_and_shares", {
        "points": p, "radius": "150", "people": "pop",
        "count_fields": "grp", "decay": "negexp", "half_life": 300}


def _stats(p, folder):
    return "equipop_value_statistics", {
        "points": p, "k": "30 200", "people": "pop", "value_fields": "inc",
        "statistics": "mean median sd min max p25 sum"}


def _areas(p, folder):
    return "equipop_summaries_by_area", {
        "points": p, "areas": _wards(folder), "area_name_field": "ward",
        "people": "pop", "count_fields": "grp", "value_fields": "inc",
        "statistics": "mean median max", "with_points": True}


def _hexagons(p, folder):
    return "equipop_summaries_by_area", {
        "points": p, "hexagons": "107.5", "people": "pop",
        "count_fields": "grp", "value_fields": "inc", "with_points": True}


def _look(p, folder):
    return "equipop_look", {"path": p}


WORKS = {"tool 1, k": _counts, "tool 1, radius and decay": _radius,
         "tool 2": _stats, "tool 1b, areas": _areas,
         "tool 1b, hexagons": _hexagons, "look": _look}

#: runs the engine stops, and the value that stops each
STOPS = {
    "a negative population": (_counts, "pop", -1),
    "a negative group": (_counts, "grp", -1),
    "the Gini of a negative value": (
        lambda p, f: ("equipop_value_statistics", {
            "points": p, "k": "30", "value_fields": "inc",
            "statistics": "gini"}), "inc", -1),
    "Theil of a negative value": (
        lambda p, f: ("equipop_value_statistics", {
            "points": p, "k": "30", "people": "pop",
            "value_fields": "inc", "statistics": "mean theil"}),
        "inc", -1),
}


def _answer(folder, make_call, d):
    folder.mkdir()
    p = folder / "people.csv"
    d.to_csv(p, index=False)
    stopped, got = call(*make_call(str(p), folder))
    return stopped, got, whole(got, folder)


# ============================================ the test that carries it
@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("what", WORKS)
def test_two_files_that_differ_only_in_their_values(tmp_path, what, size):
    """THE RULE AS A PROPERTY. Two files, the same places, the same
    columns, the same blanks, different values. Below ten rows - and
    where a field has four numbers in sixty rows - the two answers are
    the same to the letter. From ten on they may differ in the
    statistics R-63 allows, and in nothing else. And no value of either
    file is anywhere in what is left.

    BROKEN WITH: the engine's lines returned as messages ("global N =
    ...", "by up to ..."); a summary for a column with four numbers
    behind it; the distinct count said below ten."""
    kw = SIZES[size]
    a, b = people(seed=1, **kw), people(seed=2, **kw)
    stop_a, got_a, text_a = _answer(tmp_path / "a", WORKS[what], a)
    stop_b, got_b, text_b = _answer(tmp_path / "b", WORKS[what], b)
    assert not stop_a and not stop_b, (text_a, text_b)
    to_the_letter = kw["n"] < 10 or kw.get("few")
    if to_the_letter:
        assert text_a == text_b
    left_a = whole(without_allowed(got_a), tmp_path / "a")
    left_b = whole(without_allowed(got_b), tmp_path / "b")
    assert left_a == left_b
    # and no value of the file is in what is left (for the file with
    # four numbers: none of the income's or the group's, anywhere)
    hunted = values_of(a) if not kw.get("few") else \
        values_of(a, ("grp", "inc"))
    found = [v for v in hunted
             if v in (text_a if to_the_letter else left_a)]
    assert not found, found[:5]


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("what", STOPS)
def test_two_stops_that_differ_only_in_the_value_that_stopped(tmp_path,
                                                              what, size):
    """The same for a run the engine stops: a negative population, a
    negative group, an index that has no value there. The value that
    stopped the run is different in the two files; the stop is the
    same, to the letter - and the engine's own sentence, WITH the
    value, is in a file on this computer.

    BROKEN WITH: the error's text returned ("goes down to -839")."""
    make_call, column, sign = STOPS[what]
    kw = SIZES[size]
    texts, stoppers = [], []
    for name, seed in (("a", 1), ("b", 2)):
        stopper = round(sign * (100 + 731.23456 * seed), 5)
        d = people(seed=seed, plant=(column, stopper), **kw)
        stopped, got, text = _answer(tmp_path / name, make_call, d)
        assert stopped, text
        assert not [v for v in values_of(d) if v in text]
        texts.append(text)
        stoppers.append(f"{abs(stopper):.5f}".rstrip("0"))
        kept = [f for f in os.listdir(tmp_path / name)
                if f.endswith("_stopped.txt")]
        assert len(kept) == 1
        here = (tmp_path / name / kept[0]).read_text(encoding="utf-8")
        assert "THE RUN STOPPED" in here and "NOT sent" in here
        assert str(tmp_path / name / kept[0]) in got    # the path is said
    assert texts[0] == texts[1]
    assert not any(s in texts[0] for s in stoppers)


# ================================================== the review's case
def test_the_review_s_one_row(tmp_path):
    """C1 as it was reported: one row, a population of 10, a group of
    597, k = 9. The summary was withheld and the messages carried the
    ratio 59.70 and the excess 587.

    BROKEN WITH: the engine's lines returned as messages."""
    p = tmp_path / "one.csv"
    pd.DataFrame({"x": [100.0], "y": [100.0], "pop": [10],
                  "grp": [597]}).to_csv(p, index=False)
    stopped, got = call("equipop_counts_and_shares", {
        "points": str(p), "k": "9", "people": "pop", "count_fields": "grp"})
    assert not stopped, got
    text = whole(got, tmp_path)
    for value in ("59.7", "587", "597", "528"):
        assert value not in text, value
    # every message is the server's: a code, perhaps a field, a sentence
    for m in got["messages"]:
        assert set(m) <= {"code", "field", "message"}
        assert re.fullmatch(r"[a-z][a-z0-9_]+", m["code"])
    # below ten rows not even "a note was written": that is a yes about
    # this one row's values
    assert [m["code"] for m in got["messages"]] == ["engine_messages"]
    # ... and what the engine said is on this computer, whole
    kept = open(got["messages_file"], encoding="utf-8").read()
    assert "59.70" in kept and "587" in kept and "NOT sent" in kept
    assert os.path.dirname(got["messages_file"]) == str(tmp_path)


def test_a_stop_names_no_value_and_the_file_does(tmp_path):
    """The other half of C1: "a group of -839 came back twice in the
    error text"."""
    p = tmp_path / "one.csv"
    pd.DataFrame({"x": [100.0], "y": [100.0], "pop": [10],
                  "grp": [-839]}).to_csv(p, index=False)
    stopped, text = call("equipop_counts_and_shares", {
        "points": str(p), "k": "9", "people": "pop", "count_fields": "grp"})
    assert stopped and "839" not in text
    assert "[run_stopped]" in text and "R-63" in text
    kept = tmp_path / "one_counts_stopped.txt"
    assert str(kept) in text
    assert "goes down to -839" in kept.read_text(encoding="utf-8")


# ================================ what the server says of its own
def _twelve(tmp_path, **change):
    d = people(12, seed=5)
    for column, value in change.items():
        d.loc[3, column] = value
    p = tmp_path / "twelve.csv"
    d.to_csv(p, index=False)
    return str(p)


@pytest.mark.parametrize("change, tool, args, code, field", [
    ({"pop": -7.5}, "equipop_counts_and_shares",
     {"k": "30", "people": "pop"}, "negative_people", "pop"),
    ({"grp": -7.5}, "equipop_counts_and_shares",
     {"k": "30", "people": "pop", "count_fields": "grp"},
     "negative_count", "grp"),
    ({"inc": -7.5}, "equipop_value_statistics",
     {"k": "30", "value_fields": "inc", "statistics": "gini"},
     "statistic_not_defined", "inc"),
    ({"inc": 0.0}, "equipop_value_statistics",
     {"k": "30", "value_fields": "inc", "statistics": "mean mld"},
     "statistic_not_defined", "inc"),
], ids=["people", "count", "gini", "mld"])
def test_with_ten_numbers_the_stop_says_what_the_server_found(
        tmp_path, change, tool, args, code, field):
    """A code, the field, what to do - found by the server's own look,
    a yes and never the value.

    BROKEN WITH: diagnose() taken out (every stop is then the general
    one, and the assistant cannot help)."""
    p = _twelve(tmp_path, **change)
    stopped, text = call(tool, dict(args, points=p))
    assert stopped and f"[{code}]" in text and f"'{field}'" in text
    assert "7.5" not in text
    assert "at least one value" in text and "_stopped.txt" in text


def test_below_ten_numbers_the_server_says_nothing_of_its_own(tmp_path):
    """A yes about one of nine rows is that row. The stop is the
    general one; the engine's sentence is in the file.

    BROKEN WITH: the floor taken out of diagnose()."""
    d = people(9, seed=5)
    d.loc[3, "pop"] = -7.5
    p = tmp_path / "nine.csv"
    d.to_csv(p, index=False)
    stopped, text = call("equipop_counts_and_shares", {
        "points": str(p), "k": "30", "people": "pop"})
    assert stopped and "[run_stopped]" in text
    assert "negative" not in text and "below zero" not in text
    # ... and the same for a field with four numbers in sixty rows
    d = people(60, seed=5, few=True)
    d.loc[1, "inc"] = -7.5
    p = tmp_path / "few.csv"
    d.to_csv(p, index=False)
    stopped, text = call("equipop_value_statistics", {
        "points": str(p), "k": "30", "value_fields": "inc",
        "statistics": "gini"})
    assert stopped and "[run_stopped]" in text


def test_a_note_of_the_engine_s_is_named_from_ten_rows_on(tmp_path):
    """"EquiPop wrote a NOTE" is said for twelve rows and not for nine:
    whether a note was written can be a yes about a few rows' values.

    BROKEN WITH: the floor taken off that message."""
    for n, said in ((9, False), (12, True)):
        d = people(n, seed=4)
        d.loc[0, "grp"] = d.loc[0, "pop"] * 3
        p = tmp_path / f"n{n}.csv"
        d.to_csv(p, index=False)
        stopped, got = call("equipop_counts_and_shares", {
            "points": str(p), "k": "1", "people": "pop",
            "count_fields": "grp"})
        assert not stopped, got
        codes = [m["code"] for m in got["messages"]]
        assert ("engine_notes" in codes) is said, (n, codes)
        assert ("ratio_above_one" in codes) is said, (n, codes)
        assert "NOTE" in open(got["messages_file"], encoding="utf-8").read()


def test_the_engine_decides_whether_a_run_stops(tmp_path):
    """The server's look explains a stop; it never makes one. A
    negative income is a value like any other to the mean."""
    p = _twelve(tmp_path, inc=-7.5)
    stopped, got = call("equipop_value_statistics", {
        "points": p, "k": "30", "value_fields": "inc",
        "statistics": "mean sd"})
    assert not stopped, got


def test_what_the_server_notes_about_a_run_that_worked(tmp_path):
    """Four yes-or-no notes of its own, each with its field, and the
    engine's own notes named as being in the file."""
    d = people(40, seed=7)
    d.loc[0, "grp"] = d.loc[0, "pop"] * 3        # more of grp than people
    d.loc[5, "inc"] = np.nan
    d.loc[6, "pop"] = np.nan
    d.loc[7, "x"] = np.nan
    p = tmp_path / "forty.csv"
    d.to_csv(p, index=False)
    stopped, got = call("equipop_counts_and_shares", {
        "points": str(p), "k": "1", "people": "pop", "count_fields": "grp"})
    assert not stopped, got
    by_code = {m["code"]: m for m in got["messages"]}
    assert by_code["ratio_above_one"]["field"] == "grp"
    assert by_code["rows_without_people"]["field"] == "pop"
    assert "rows_without_coordinates" in by_code
    assert "engine_notes" in by_code and "engine_messages" in by_code
    assert not [v for v in values_of(d) if v in json.dumps(
        without_allowed(got))]
    stopped, got = call("equipop_value_statistics", {
        "points": str(p), "k": "30", "value_fields": "inc"})
    assert not stopped, got
    assert {m["code"]: m.get("field") for m in got["messages"]}[
        "rows_without_value"] == "inc"


# ================================= the floor, behind a result column
def test_sixty_means_of_one_income_are_not_summarised(tmp_path):
    """Sixty rows, ONE income, k large: every row's Mean_ is that
    income. The column has sixty values, so it was summarised - mean,
    median, p10 and p90 all that one person's income.

    BROKEN WITH: result_summary counting the column's own values only."""
    d = people(60, seed=9)
    secret = 4321.98765
    d["inc"] = np.nan
    d.loc[17, "inc"] = secret
    p = tmp_path / "one_income.csv"
    d.to_csv(p, index=False)
    stopped, got = call("equipop_value_statistics", {
        "points": str(p), "k": "100000", "value_fields": "inc",
        "statistics": "mean max"})
    assert not stopped, got
    assert "4321" not in json.dumps(got)
    cols = {c["name"]: c for c in got["new_columns"]}
    for name in ("Mean_inc_100000", "Max_inc_100000", "Nv_inc_100000"):
        assert not set(ALLOWED) & set(cols[name])
        assert "values of inc are behind" in cols[name]["note"]
    # the columns that are not made from the income keep theirs
    assert "median" in cols["Dist_100000"]
    # and the file on this computer has the number
    out = pd.read_csv(got["written"])
    assert out["Mean_inc_100000"].iloc[0] == pytest.approx(secret)


def test_a_result_file_is_the_person_s_own_table(tmp_path):
    """BACKLOG 590, DECIDED BY JOHN on 2 January 2027: NO CHANGE. The
    floor of ten guards ONE answer; it does not follow the numbers
    from file to file. A result file is the person's own table, so a
    look at it summarises its columns like any other's - also the
    column the run's own answer gave no statistics - and a column of
    minima, maxima or sums is a column like any other: "min, max, sum,
    etc., are allowed regardless - this due to the nature of shared
    data ... curators will always restrict data that is too fine."

    This test HOLDS THE DECISION. It fails if the server starts to
    withhold any of these - so that a later, well-meant floor is a
    choice somebody makes with John, and not something that slips in."""
    d = people(40, seed=11)
    p = tmp_path / "people.csv"
    d.to_csv(p, index=False)
    stopped, got = call("equipop_value_statistics", {
        "points": str(p), "k": "100000", "value_fields": "inc",
        "statistics": "min max sum"})
    assert not stopped, got
    cols = {c["name"]: c for c in got["new_columns"]}
    # with a k as large as the file, every neighbourhood is everybody
    assert cols["Max_inc_100000"]["median"] == pytest.approx(d.inc.max())
    assert cols["Min_inc_100000"]["median"] == pytest.approx(d.inc.min())
    assert cols["Sum_inc_100000"]["mean"] == pytest.approx(d.inc.sum())
    stopped, seen = call("equipop_look", {"path": got["written"]})
    assert not stopped, seen
    seen = {c["name"]: c for c in seen["columns"]}
    assert seen["Max_inc_100000"]["mean"] == pytest.approx(d.inc.max())
    # and the column that one answer withheld, the next look gives
    d["inc"] = np.nan
    d.loc[17, "inc"] = 4321.98765
    p = tmp_path / "one_income.csv"
    d.to_csv(p, index=False)
    stopped, got = call("equipop_value_statistics", {
        "points": str(p), "k": "100000", "value_fields": "inc",
        "statistics": "mean"})
    assert not stopped, got
    assert "mean" not in {c["name"]: c for c in got["new_columns"]}[
        "Mean_inc_100000"]
    stopped, seen = call("equipop_look", {"path": got["written"]})
    seen = {c["name"]: c for c in seen["columns"]}
    assert seen["Mean_inc_100000"]["mean"] == pytest.approx(4321.98765)


def test_the_distinct_count_has_the_floor_too(tmp_path):
    """Two rows, "distinct: 1": the two have the same income."""
    p = tmp_path / "two.csv"
    pd.DataFrame({"x": [1.0, 2.0], "y": [1.0, 2.0], "inc": [250.5, 250.5],
                  "name": ["A", "A"]}).to_csv(p, index=False)
    stopped, got = call("equipop_look", {"path": str(p)})
    assert not stopped
    for c in got["columns"]:
        assert "distinct" not in c and c["missing"] == 0
    # from ten on it is said, for numbers and for text
    d = people(12, seed=3)
    d["name"] = list("ABABABABABAB")
    p = tmp_path / "twelve.csv"
    d.to_csv(p, index=False)
    stopped, got = call("equipop_look", {"path": str(p)})
    cols = {c["name"]: c for c in got["columns"]}
    assert cols["name"]["distinct"] == 2 and cols["inc"]["distinct"] == 12


def test_a_folder_look_keeps_the_floor_for_a_layer_s_extent(tmp_path):
    """Found while testing whole answers: a layer of three points was
    refused its extent when looked at by name, and given it - as
    "bounds", the corners of the three points - when its FOLDER was
    looked at.

    BROKEN WITH: the inventory's bounds passed on as they come."""
    gpd = pytest.importorskip("geopandas")
    for name, n in (("three", 3), ("twelve", 12)):
        d = people(n, seed=1)
        gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.x, d.y),
                         crs="EPSG:3006").to_file(
            tmp_path / f"{name}.gpkg", layer=name, driver="GPKG")
    stopped, got = call("equipop_look", {"path": str(tmp_path)})
    assert not stopped, got
    files = {f["file"]: f for f in got["inventory"]["files"]}
    assert files["three.gpkg"]["bounds"] is None
    assert "R-63" in files["three.gpkg"]["bounds_note"]
    assert files["twelve.gpkg"]["bounds"] is not None
    assert "6500" not in json.dumps(files["three.gpkg"])


# ======================================= readers, libraries, the rest
def test_a_reader_s_words_do_not_leave(tmp_path):
    """"could not be read: ..." passed the reader's own sentence on,
    and a reader quotes the file.

    BROKEN WITH: the exception's text put into the refusal."""
    p = tmp_path / "bad.csv"
    p.write_text('x,y,pop\n1,2,3\n"Anna Svensson 19791231,5,6\n7,8\n',
                 encoding="utf-8")
    before = sorted(os.listdir(tmp_path))
    stopped, text = call("equipop_look", {"path": str(p)})
    assert stopped and "[cannot_read]" in text
    assert "row 2" not in text and "Anna" not in text and "EOF" not in text
    # a look changes nothing: its reader's words are not kept either
    assert sorted(os.listdir(tmp_path)) == before
    stopped, text = call("equipop_counts_and_shares", {
        "points": str(p), "k": "5"})
    assert stopped and "[cannot_read]" in text and "EOF" not in text
    kept = tmp_path / "bad_counts_stopped.txt"
    assert str(kept) in text
    assert "EOF inside string" in kept.read_text(encoding="utf-8")


def test_a_look_says_nothing_the_reader_printed_and_writes_nothing(tmp_path):
    p = tmp_path / "people.csv"
    people(9, seed=1).to_csv(p, index=False)
    before = sorted(os.listdir(tmp_path))
    stopped, got = call("equipop_look", {"path": str(p)})
    assert not stopped and "messages" not in got
    assert sorted(os.listdir(tmp_path)) == before


def test_what_nobody_foresaw_leaves_as_its_kind_alone(tmp_path, monkeypatch):
    """Whatever is raised that is not the server's own sentence: in a
    run, its text goes to the file; outside one, nowhere.

    BROKEN WITH: guarded() passing str(exc) on."""
    p = tmp_path / "people.csv"
    people(12, seed=1).to_csv(p, index=False)
    import equipop.stata_bridge as SB

    def boom(*a, **k):
        raise KeyError("the income of row 7 is 31337.5")
    monkeypatch.setattr(SB, "dispatch", boom)
    stopped, text = call("equipop_counts_and_shares", {
        "points": str(p), "k": "5"})
    assert stopped and "[run_stopped]" in text and "KeyError" in text
    assert "31337" not in text
    assert "31337.5" in (tmp_path / "people_counts_stopped.txt").read_text(
        encoding="utf-8")

    def boom2(*a, **k):
        raise RuntimeError("row 7 holds 31337.5")
    monkeypatch.setattr(F, "look", boom2)
    before = sorted(os.listdir(tmp_path))
    stopped, text = call("equipop_look", {"path": str(p)})
    assert stopped and "[stopped]" in text and "RuntimeError" in text
    assert "31337" not in text
    assert sorted(os.listdir(tmp_path)) == before


def test_what_the_assistant_typed_comes_back_as_it_was_typed(tmp_path):
    """A sentence about the CALL - a k that is not a number, a column
    that is not there - is made from what the assistant typed and the
    file's column names. It leaves whole, with a code."""
    p = tmp_path / "people.csv"
    people(12, seed=1).to_csv(p, index=False)
    stopped, text = call("equipop_counts_and_shares", {
        "points": str(p), "k": "abc"})
    assert stopped and "[check_the_call]" in text and "'abc'" in text
    stopped, text = call("equipop_counts_and_shares", {
        "points": str(p), "k": "5", "count_fields": "old"})
    assert stopped and "[not_a_column]" in text and "pop, grp, inc" in text
    stopped, text = call("equipop_counts_and_shares", {
        "points": str(tmp_path / "nothing.csv"), "k": "5"})
    assert stopped and "[no_such_file]" in text
    # none of these ran, so none wrote a file
    assert sorted(os.listdir(tmp_path)) == ["people.csv"]


def test_tool_3b_speaks_the_same_way(tmp_path):
    """The raster tool has no field to vary, so it is in no test of
    two files; its words go the same two ways. What the assistant
    TYPED wrongly comes back whole - the door checks the typed text
    before a pixel is read (pixelsdoor.check_boxes) - and what the run
    says after that stays on the computer.

    BROKEN WITH: the typed text checked only inside the run (a
    mistyped number then leaves as [run_stopped], and the assistant
    cannot mend its own call)."""
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin
    d = people(12, seed=1)
    p = tmp_path / "people.csv"
    d[["x", "y"]].to_csv(p, index=False)
    park = np.zeros((40, 40), np.uint8)
    park[5:20, 5:20] = 10
    with rasterio.open(tmp_path / "cover.tif", "w", driver="GTiff",
                       height=40, width=40, count=1, dtype="uint8",
                       crs="EPSG:3006", transform=from_origin(
                           499000, 6502000, 100, 100)) as dst:
        dst.write(park, 1)
    args = {"points": str(p), "raster": str(tmp_path / "cover.tif"),
            "crs": "EPSG:3006", "base": "10"}
    stopped, got = call("equipop_green_reach", dict(args, hectares="5"))
    assert not stopped, got
    assert [m["code"] for m in got["messages"]] == ["engine_messages"]
    kept = open(got["messages_file"], encoding="utf-8").read()
    assert "[pixels] base:" in kept and "ha" in kept
    assert "[pixels]" not in json.dumps(got)
    before = sorted(os.listdir(tmp_path))
    stopped, text = call("equipop_green_reach", dict(args, hectares="abc"))
    assert stopped and "[check_the_call]" in text and "'abc'" in text
    stopped, text = call("equipop_green_reach", args)
    assert stopped and "[check_the_call]" in text and "hectares" in text
    assert sorted(os.listdir(tmp_path)) == before       # neither ran
    stopped, text = call("equipop_green_reach",
                         dict(args, base="77", hectares="5"))
    assert stopped and "[run_stopped]" in text
    assert (tmp_path / "people_green_stopped.txt").exists()


def test_nothing_is_written_over(tmp_path):
    """The words on this computer follow R-63's rule for files: a new
    name every time."""
    d = people(12, seed=1)
    p = tmp_path / "people.csv"
    d.to_csv(p, index=False)
    args = {"points": str(p), "k": "5", "people": "pop"}
    first = call("equipop_counts_and_shares", args)[1]["messages_file"]
    second = call("equipop_counts_and_shares", args)[1]["messages_file"]
    assert first.endswith("people_counts_messages.txt")
    assert second.endswith("people_counts_2_messages.txt")
    d.loc[0, "pop"] = -3.0
    d.to_csv(p, index=False)
    call("equipop_counts_and_shares", args)
    call("equipop_counts_and_shares", args)
    assert {"people_counts_stopped.txt", "people_counts_stopped_2.txt"} <= \
        set(os.listdir(tmp_path))


def test_the_words_are_kept_only_where_the_server_may_write(tmp_path):
    inside = tmp_path / "in"
    outside = tmp_path / "out"
    inside.mkdir()
    outside.mkdir()
    F.set_allowed([str(inside)])
    assert F.keep_words(inside / "people.csv", "x", ["a line"]) is not None
    assert F.keep_words(outside / "people.csv", "x", ["a line"]) is None
    assert os.listdir(outside) == []
    # and where it cannot be kept the stop says so, in the server's words
    assert "could not be written" in W.where_kept(None)


def test_the_assistant_is_told_where_the_words_are():
    assert "messages_file" in INSTRUCTIONS
    assert "never a value" in INSTRUCTIONS


# ============================================================ words.py
def test_a_yes_needs_ten_numbers():
    d = people(9, seed=1)
    d.loc[0, ["pop", "grp", "inc"]] = -1.0
    assert W.diagnose(d, people="pop", counts=["grp"], values=["inc"],
                      stats=["gini"]) == []
    d = people(10, seed=1)
    d.loc[0, ["pop", "grp", "inc"]] = -1.0
    found = W.diagnose(d, people="pop", counts=["grp"], values=["inc"],
                       stats=["gini", "mld"])
    assert [c for c, _, _ in found] == ["negative_people", "negative_count",
                                        "statistic_not_defined"]
    assert not any(ch.isdigit() for _, _, t in found
                   for ch in t.replace("-9999", "").replace("-9", ""))


def test_few_values_counts_what_is_behind_a_column():
    d = people(60, seed=1, few=True)
    assert W.few_values(d, ["grp", "inc", "pop"]) == {"grp", "inc"}
    d = people(60, seed=1)
    assert W.few_values(d, ["inc"], people="pop") == set()
    d.loc[5:, "pop"] = 0.0                       # five rows hold somebody
    assert W.few_values(d, ["inc"], people="pop") == {"inc"}
    assert W.few_people(d, "pop")
    assert F._made_from("Mean_inc_100", "inc")
    assert F._made_from("R_old", "old")
    assert not F._made_from("Dist_100", "inc")
    assert not F._made_from("Mean_income_100", "inc")
