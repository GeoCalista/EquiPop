"""A run record names its input and its output WITHOUT WHAT OPENS
THEM - and names the input's data, not its label (BACKLOG 568, the
QGIS half; BACKLOG 591, found in a real QGIS while building it).

568, the review of 1.71.0.dev8: "a stand-in QGIS source that carried
a password in source() and not in publicSource() saw it written into
the run record and its text companion. Use the public form for inputs
and outputs alike."

591. Asked of a real QGIS 3.44, that was the smaller half. What
parameterAsSource() hands a tool has NO source() and NO
publicSource(): the stand-in had invented both (BACKLOG 348), every
test passed on them, and in QGIS the record named the layer's LABEL -
"my points" - and measured nothing. The layer is reached through the
parameter; tests_real_qgis runs that in QGIS itself.

The rule is kept in two places on purpose:
  the QGIS door asks the layer for publicSource();
  equipop.meta.public_form is applied where EVERY door's record is
    written, because QGIS's public form removes `password=` only
    (a web address keeps user:password@ and ?token=), and because a
    destination is a text with no layer to ask.

Every test here fails without the change; each says what broke it.
"""
import contextlib
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "qgis"))

import qgis_stub                                           # noqa: E402

qgis_stub.install()

from qgis.core import QgsProcessingFeedback                # noqa: E402
from equipop import meta                                   # noqa: E402
from equipop.meta import NOT_RECORDED, public_form, record  # noqa: E402
from equipop_qgis.alg_counts import CountsAndShares        # noqa: E402
from equipop_qgis.alg_stats import ValueStatistics         # noqa: E402
from equipop_qgis.base import EquipopAlgorithm             # noqa: E402

SECRET = "s3cret-pw"
DATABASE = ("dbname='gis' host=db.example.org port=5432 user='anna' "
            f"password='{SECRET}' sslmode=disable key='id' "
            'table="public"."people" (geom)')
#: the same as QGIS's publicSource() gives it (read off QGIS 3.44)
DATABASE_PUBLIC = DATABASE.replace(f" password='{SECRET}'", "")
#: a web service as QGIS's publicSource() leaves it: the `password=`
#: pair is gone, the web address keeps its own
SERVICE_PUBLIC = ("pagingEnabled='true' url='https://anna:" + SECRET
                  + "@example.org/wfs?token=" + SECRET + "' "
                  "typename='x' username='anna'")


# ========================================================== the rule
@pytest.mark.parametrize("text, kept", [
    (DATABASE, ["host=db.example.org", "user='anna'", "key='id'",
                'table="public"."people"']),
    (f"PG:dbname=gis host=db.example.org user=anna password={SECRET}",
     ["PG:dbname=gis", "user=anna"]),
    (f'dbname="gis" user="anna" password="{SECRET}" host=h',
     ['user="anna"', "host=h"]),
    (f"dbname='gis' password='it''s {SECRET} \\' x' host=h", ["host=h"]),
    (f"dbname='gis' host=h password='{SECRET} and no closing quote",
     ["dbname='gis'", "host=h"]),
    (f"MYSQL:db,user=u,password={SECRET},host=h", ["user=u", "host=h"]),
    (f"OCI:scott/{SECRET}@orcl", ["OCI:scott/", "@orcl"]),
    (f"https://anna:{SECRET}@example.org/wfs?typename=x",
     ["https://anna:", "@example.org/wfs?typename=x"]),
    (f"https://example.org/x/FeatureServer/0?f=json&token={SECRET}&w=1",
     ["FeatureServer/0?f=json", "&w=1"]),
    (f"https://example.org/x?api_key={SECRET}", ["https://example.org/x"]),
    (f"https://example.org/x?sv=1&sig={SECRET}", ["sv=1"]),
    (SERVICE_PUBLIC, ["typename='x'", "username='anna'",
                      "@example.org/wfs?token="]),
    (f"postgres://dbname='gis' host=h user='u' password='{SECRET}' "
     'table="public"."out" (geom)',
     ["postgres://dbname='gis'", 'table="public"."out"']),
], ids=["a database", "OGR", "double quotes", "a quote in it",
        "a quote never closed",
        "commas", "user/password@", "a web address", "a token",
        "an API key", "a signature", "as QGIS leaves a service",
        "a destination"])
def test_what_opens_a_source_is_not_written_down(text, kept):
    """BROKEN WITH: public_form returning the text as it came."""
    got = public_form(text)
    assert SECRET not in got, got
    assert NOT_RECORDED in got          # a reader sees there was one
    for part in kept:
        assert part in got, (part, got)


@pytest.mark.parametrize("text", [
    "C:/data/in.gpkg|layername=town", "/data/in.gpkg|layername=town",
    r"C:\data\my points.shp", "/data/bypass=1/compass=2/in.csv",
    "dbname='gis' host=h key='id' table=\"p\".\"t\" (geom)",
    "file:///C:/data/in.csv?delimiter=,&xField=x&yField=y",
    "my points", "memory:out", "authcfg=a1b2c3d host=h",
], ids=["a layer in a file", "the same, POSIX", "a shapefile",
        "words that end like a key", "a key column",
        "a delimited text layer", "a label", "a memory output",
        "an authentication id"])
def test_what_only_identifies_a_source_stays(text):
    """`key=` names a table's key column and `authcfg=` an entry in
    QGIS's own locked store: neither opens anything by itself.

    BROKEN WITH: "key" put among the keys that are taken out."""
    assert public_form(text) == text


def test_nothing_comes_back_for_nothing():
    assert public_form(None) == "" and public_form("") == ""
    # an empty password is a password: the key stays, marked
    assert public_form("user='u' password='' host=h") == \
        f"user='u' password={NOT_RECORDED} host=h"


def test_a_file_that_is_there_keeps_its_name_to_the_letter(tmp_path):
    """A folder somebody called "old password=1" is a folder. What is
    on this computer is named as it is; the rule is for what is not a
    path here.

    BROKEN WITH: public_form applied to every text."""
    folder = tmp_path / "old password=1"
    folder.mkdir()
    file = folder / "in.gpkg"
    file.write_bytes(b"not really a geopackage")
    log = meta.RunLog({}, path=None)
    log.add_input(f"{file}|layername=town", rows=3)
    assert log.doc["inputs"][0]["path"] == f"{file}|layername=town"
    log.set_output(destination=str(folder / "out.gpkg"))
    assert log.doc["run"]["output"]["destination"] == \
        str(folder / "out.gpkg")
    assert meta._as_written(str(folder / "out.gpkg")) == \
        str(folder / "out.gpkg")


# =================================================== the record itself
def test_the_file_is_measured_and_the_layer_is_named(tmp_path):
    """A GIS names a layer INSIDE a file. With "|layername=town" after
    it the text is no file, so md5 and bytes came out empty for every
    GeoPackage layer.

    BROKEN WITH: `p = Path(path)` asked whether it exists."""
    file = tmp_path / "in.gpkg"
    file.write_bytes(b"twenty-three bytes here")
    log = meta.RunLog({}, path=None)
    log.add_input(f"{file}|layername=town", rows=9, crs_in="EPSG:3006")
    got = log.doc["inputs"][0]
    assert got["path"] == f"{file}|layername=town"
    assert got["md5"] == hashlib.md5(b"twenty-three bytes here").hexdigest()
    assert got["bytes"] == 23 and got["rows"] == 9
    # a plain file is measured as it always was
    log.add_input(str(file))
    assert log.doc["inputs"][1]["md5"] == got["md5"]
    assert log.doc["inputs"][1]["path"] == str(file)


def test_a_record_holds_no_password_from_any_door(tmp_path):
    """The three places a record keeps a source or a destination, with
    the text and the JSON both read back. This is the rule where every
    door's record is written - Pro, Stata, R and the assistant's
    server use the same class.

    BROKEN WITH: str(source), str(destination) and str(path) stored."""
    log = record("counts", 9, {}, path=str(tmp_path / "out.meta.json"),
                 source=DATABASE)
    log.add_input(DATABASE, rows=9)
    log.add_input(SERVICE_PUBLIC)
    log.set_output(destination="postgres://" + DATABASE, layer="out")
    written = log.finalize({"N_20": [1.0] * 9}, str(tmp_path / "out.gpkg"))
    for name in (written, str(tmp_path / "out.meta.txt")):
        text = Path(name).read_text(encoding="utf-8")
        assert SECRET not in text, name
        assert "db.example.org" in text and "anna" in text
    doc = json.loads(Path(written).read_text(encoding="utf-8"))
    assert doc["run"]["source"].count(NOT_RECORDED) == 1
    assert doc["run"]["output"]["destination"].startswith("postgres://")
    assert doc["inputs"][0]["md5"] is None       # nothing to measure
    # "//" is not folded into "/" on the way: the text is no path
    assert "https://anna:" in doc["inputs"][1]["path"]


# ================================================= the QGIS door, stub
def _table():
    return pd.DataFrame([(i * 100 + 50.0, j * 100 + 50.0, 10.0, 7.5 + i)
                         for i in range(3) for j in range(3)],
                        columns=["x", "y", "Population", "income"])


def _run(alg_cls, src, dest, **more):
    alg = alg_cls()
    alg.initAlgorithm()
    p = {"layer": src, "unit": 100.0, "outfc": dest, "k": "20",
         "pop": ["Population"], "refmode": [1]}
    p.update(more)
    fb = QgsProcessingFeedback()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        alg.processAlgorithm(p, None, fb)
    return " ".join(fb.info) + buf.getvalue()


TOOLS = {"tool 1": (CountsAndShares, {}),
         "tool 2": (ValueStatistics, {"values": ["income"],
                                      "measures": [0]})}


@pytest.mark.parametrize("tool", TOOLS)
def test_a_layer_s_password_is_not_in_the_run_record(tmp_path, tool):
    """568 as the review reported it: a source with a password in
    source() and none in publicSource().

    BROKEN WITH: source() asked before publicSource()."""
    alg_cls, more = TOOLS[tool]
    src = qgis_stub._Source(
        _table(), "EPSG:32633", source=DATABASE, public=DATABASE_PUBLIC,
        name="people in the database", provider="postgres")
    said = _run(alg_cls, src, str(tmp_path / "out.gpkg"), **more)
    json_text = (tmp_path / "out.meta.json").read_text(encoding="utf-8")
    txt = (tmp_path / "out.meta.txt").read_text(encoding="utf-8")
    for where in (json_text, txt, said):
        assert SECRET not in where
    doc = json.loads(json_text)
    # the data is still named: which database, which table, whose login
    assert doc["run"]["source"] == DATABASE_PUBLIC
    assert doc["inputs"][0]["path"] == DATABASE_PUBLIC
    assert doc["inputs"][0]["rows"] == 9


def test_what_qgis_s_public_form_leaves_in_is_taken_out_too(tmp_path):
    """Read off QGIS 3.44: publicSource() of a web service removes the
    `password=` pair and leaves the web address's user:password@ and
    ?token= as they were. The door's answer goes through the record's
    own rule as well.

    BROKEN WITH: source_uri() returning publicSource() as it comes,
    together with the record storing what it is given."""
    src = qgis_stub._Source(_table(), "EPSG:32633",
                            source=SERVICE_PUBLIC + f" password='{SECRET}'",
                            public=SERVICE_PUBLIC, name="a service",
                            provider="WFS")
    assert SECRET not in EquipopAlgorithm.source_uri(src, src._layer)
    _run(CountsAndShares, src, str(tmp_path / "out.gpkg"))
    for name in ("out.meta.json", "out.meta.txt"):
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert SECRET not in text and "example.org/wfs" in text


def test_an_output_in_a_database_is_printed_without_its_password(tmp_path):
    """"Outputs alike". A database has no folder for a sidecar, so the
    record is printed to the log - with the destination as QGIS was
    given it, password and all.

    BROKEN WITH: set_output storing str(destination)."""
    src = qgis_stub._Source(_table(), "EPSG:32633",
                            source=str(tmp_path / "in.gpkg|layername=pts"),
                            name="pts")
    dest = "postgres://" + DATABASE.replace("people", "out")
    said = _run(CountsAndShares, src, dest)
    assert "destination = postgres://dbname='gis'" in said
    assert f"password={NOT_RECORDED}" in said
    assert SECRET not in said
    assert os.listdir(tmp_path) == []


def test_the_record_names_the_layer_s_data_not_its_label(tmp_path):
    """591. The source a tool is handed has a label and nothing else;
    the data is named by the LAYER, reached through the parameter.

    BROKEN WITH: source_uri(source) asked of the source alone - on a
    stand-in as strict as QGIS that is the label, "my points"."""
    file = tmp_path / "in.gpkg"
    file.write_bytes(b"a geopackage, for the purpose")
    src = qgis_stub._Source(_table(), "EPSG:32633",
                            source=f"{file}|layername=pts", name="my points")
    _run(CountsAndShares, src, str(tmp_path / "out.gpkg"))
    doc = json.loads((tmp_path / "out.meta.json").read_text(
        encoding="utf-8"))
    assert doc["run"]["source"] == f"{file}|layername=pts"
    got = doc["inputs"][0]
    assert got["path"] == f"{file}|layername=pts"
    assert got["md5"] == hashlib.md5(
        b"a geopackage, for the purpose").hexdigest()
    assert "my points" not in json.dumps(doc["inputs"])


def test_a_layer_held_in_memory_goes_by_its_label(tmp_path):
    """A memory layer has no data source to name: its "source" is a
    description of its fields and an id of the session. The label is
    what a reader can use, as before."""
    src = qgis_stub._Source(
        _table(), "EPSG:32633", name="scratch points",
        source="Point?crs=EPSG:32633&field=Population:double&uid={1f0c}",
        provider="memory")
    assert EquipopAlgorithm.source_uri(src, src._layer) == "scratch points"
    # and a source with neither a layer nor a label names nothing
    bare = qgis_stub._Source(_table(), "EPSG:32633")
    assert EquipopAlgorithm.source_uri(bare, None) == ""
    said = _run(CountsAndShares, bare, str(tmp_path / "out.gpkg"))
    assert "reports no data source" in said


# ================================================ the stand-in, held
def test_the_stand_in_s_source_is_as_bare_as_qgis_s():
    """A QgsProcessingFeatureSource has sourceName() and no source(),
    no publicSource(). The stand-in had a source() "because the real
    class has both" (BACKLOG 348) - it has not, and the door read it.

    BROKEN WITH: `def source(self)` on _Source."""
    for invented in ("source", "publicSource"):
        assert not hasattr(qgis_stub._Source, invented), invented
    assert hasattr(qgis_stub._Source, "sourceName")


def test_every_method_of_the_stand_in_s_source_is_asked_of_qgis():
    """The audit (tools/stub_audit.py) asks a real QGIS for the methods
    its list names - and the list did not name source(), so no QGIS
    was ever asked. The list and the two classes are held together
    here; tests_real_qgis runs the audit on three versions of QGIS.

    BROKEN WITH: a method added to _Source and not to the list."""
    import ast
    tree = ast.parse((ROOT / "tools" / "stub_audit.py").read_text(
        encoding="utf-8"))
    surface = next(ast.literal_eval(n.value) for n in tree.body
                   if isinstance(n, ast.Assign)
                   and getattr(n.targets[0], "id", "") == "SURFACE")
    listed = {stub: (real, set(methods))
              for stub, real, methods, _ in surface}
    for cls, real in ((qgis_stub._Source, "QgsProcessingFeatureSource"),
                      (qgis_stub._SourceLayer, "QgsVectorLayer")):
        has = {n for n in vars(cls)
               if not n.startswith("_") and callable(getattr(cls, n))}
        assert listed[cls.__name__][0] == real
        assert has == listed[cls.__name__][1], (cls.__name__, has)
