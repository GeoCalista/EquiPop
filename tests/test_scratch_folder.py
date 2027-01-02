# -*- coding: utf-8 -*-
"""test_scratch_folder.py - a file that looks temporary may be the user's.

BACKLOG 569, the external review of 1.71.0.dev8 (its C2, "two read
here, not run"). EquiPop writes a file beside its destination and
swaps it in when it is finished. Until this entry "beside" meant under
a NAME MADE FROM THE DESTINATION'S - roads.gpkg as roads.partial.gpkg,
a download as its name with .part after it - and such a name can be
somebody's file:

  * tool 5c REMOVED roads.partial.gpkg before writing there. With a
    first layer fetched under that very name, fetching roads.gpkg
    deleted it: the recipe held both and the folder one;
  * a download OPENED name.part for writing, whatever was in it, and
    then moved it away.

Now the unfinished file waits in a scratch folder of the run's own
(equipop.atomic.staging), and nothing outside that folder is removed
or written over.

The second half is the helper for shared data,
examples/make_synthetic_jobs_people.py, which named its output by
replacing ".sav" in the path: for People.SAV the output WAS the input.

Each test's docstring names what it was BROKEN WITH, and each was.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import fakeweb                                       # noqa: E402
from equipop import atomic                           # noqa: E402
from equipop.atomic import SCRATCH, is_scratch, staging, swap_in  # noqa: E402
from equipop.doors import catalogue as cat          # noqa: E402
from equipop.doors import fetching as F             # noqa: E402
from equipop.doors import fetchrows as fr           # noqa: E402
from equipop.doors.fetching import (FetchError, MANIFEST,  # noqa: E402
                                    run_fetch, verify_folder)


def mute(*_a):
    return None


def _all(folder):
    """Every file under a folder, by its path from it, with its bytes."""
    out = {}
    for root, _d, names in os.walk(folder):
        for n in names:
            p = os.path.join(root, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, folder).replace("\\", "/")] = f.read()
    return out


def _scratch(folder):
    return [n for n in os.listdir(folder) if n.startswith(SCRATCH)]


# =====================================================================
# the scratch folder itself
# =====================================================================
def test_the_unfinished_file_waits_in_a_new_folder_next_to_its_place(
        tmp_path):
    """BROKEN WITH: staging yielding dest + '.part' (the old way)."""
    dest = tmp_path / "pop.tif"
    before = set(os.listdir(tmp_path))
    with staging(str(dest)) as tmp:
        where = Path(tmp)
        assert where.parent.parent == tmp_path          # next to it
        assert where.parent.name.startswith(SCRATCH)
        assert where.parent.name not in before          # and new
        assert where.name == "pop.tif.part"
        where.write_bytes(b"new")
        swap_in(tmp, str(dest))
    assert os.listdir(tmp_path) == ["pop.tif"]
    assert dest.read_bytes() == b"new"


def test_a_writer_that_goes_by_the_extension_keeps_the_name(tmp_path):
    """A GeoPackage writer takes .gpkg to mean a GeoPackage.
    BROKEN WITH: as_named ignored."""
    with staging(str(tmp_path / "roads.gpkg"), as_named=True) as tmp:
        assert os.path.basename(tmp) == "roads.gpkg"
        assert is_scratch(os.path.dirname(tmp))


def test_two_runs_writing_the_same_file_do_not_share_a_folder(tmp_path):
    """The old staging name was fixed, so two runs writing one file
    wrote into each other's. BROKEN WITH: a fixed folder name."""
    dest = str(tmp_path / "x.json")
    with staging(dest) as a, staging(dest) as b:
        assert os.path.dirname(a) != os.path.dirname(b)
        Path(a).write_text("a")
        Path(b).write_text("b")
        assert Path(a).read_text() == "a"
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("stop", [RuntimeError, KeyboardInterrupt])
def test_a_failure_leaves_the_folder_as_it_was(tmp_path, stop):
    """The old version is still there, the unfinished one is gone, and
    so is the scratch folder - also when the person presses Ctrl+C.
    BROKEN WITH: the folder removed only after success."""
    dest = tmp_path / "x.json"
    dest.write_text("old")
    (tmp_path / "mine.txt").write_text("mine")
    before = _all(tmp_path)
    with pytest.raises(stop):
        with staging(str(dest)) as tmp:
            Path(tmp).write_text("half")
            raise stop()
    assert _all(tmp_path) == before


def test_only_the_run_s_own_scratch_folder_is_removed(tmp_path):
    """A folder that LOOKS like a scratch folder, and files that look
    like leftovers, are somebody's: only the folder this run made is
    removed. BROKEN WITH: every folder beginning with the prefix
    removed on leaving."""
    theirs = tmp_path / (SCRATCH + "mine")
    theirs.mkdir()
    (theirs / "keep.gpkg").write_bytes(b"mine")
    for n in ("x.json.part", "x.partial.json", "x.json.tmp"):
        (tmp_path / n).write_bytes(b"mine")
    before = _all(tmp_path)
    with staging(str(tmp_path / "x.json")) as tmp:
        Path(tmp).write_text("new")
        swap_in(tmp, str(tmp_path / "x.json"))
    after = _all(tmp_path)
    assert after.pop("x.json") == b"new"
    assert after == before


def test_a_name_with_no_folder_is_written_where_the_run_is(tmp_path,
                                                            monkeypatch):
    """A bare file name means the folder the run is in, and the path
    handed out is a whole one - so the writer and the swap still find
    the file if the run changes folder meanwhile.
    BROKEN WITH: the os.path.abspath(dest) taken out of staging."""
    monkeypatch.chdir(tmp_path)
    with staging("cat.csv") as tmp:
        assert os.path.isabs(tmp)
        assert Path(tmp).parent.parent == tmp_path
        Path(tmp).write_text("a,b\n")
        swap_in(tmp, "cat.csv")
    assert os.listdir(tmp_path) == ["cat.csv"]


@pytest.mark.skipif(os.name == "nt", reason="modes are the other systems' "
                    "way of saying this; Windows has the test below")
def test_the_scratch_folder_is_made_as_any_folder_there_is(tmp_path):
    """NOT with tempfile.mkdtemp, which makes a folder only its maker
    may open (mode 700). What is written in the scratch folder is
    moved into the person's folder, and on Windows a moved file keeps
    the access it was made with - so a folder closed to others would
    hand a team a layer only one of them can read.
    BROKEN WITH: tempfile.mkdtemp(prefix=SCRATCH, dir=...)."""
    import stat
    plain = tmp_path / "a_folder_of_the_person_s_own"
    plain.mkdir()
    want = stat.S_IMODE(plain.stat().st_mode)
    assert want != 0o700, "this system makes every folder private"
    with staging(str(tmp_path / "roads.gpkg")) as tmp:
        got = stat.S_IMODE(os.stat(os.path.dirname(tmp)).st_mode)
    assert got == want


@pytest.mark.skipif(os.name != "nt", reason="Windows' access lists")
def test_on_windows_the_finished_file_is_as_open_as_its_neighbours(
        tmp_path):
    """The same, asked of Windows itself: a file that went through a
    scratch folder has the access list of a file written straight
    into the folder.

    NOT SEEN RED ON THE MACHINE THAT WROTE IT, which is not Windows;
    the test above is its stand-in there, and was. It runs in the
    Windows checks."""
    import subprocess
    direct = tmp_path / "direct.bin"
    direct.write_bytes(b"x")
    staged = tmp_path / "staged.bin"
    with staging(str(staged)) as tmp:
        Path(tmp).write_bytes(b"x")
        swap_in(tmp, str(staged))

    def access(p):
        out = subprocess.run(["icacls", str(p)], capture_output=True,
                             text=True, check=True).stdout
        return sorted(line.replace(str(p), "").strip()
                      for line in out.splitlines() if ":(" in line)

    assert access(direct), "icacls said nothing that could be read"
    assert access(staged) == access(direct)


def test_a_scratch_folder_that_is_held_is_tried_again_then_left(
        tmp_path, monkeypatch):
    """On Windows a scanner can hold a folder for a moment. It is tried
    again, and a folder that will not go is left: a run that did its
    work does not fail over its own litter.
    BROKEN WITH: one try; and with the failure raised."""
    real, tries = atomic.shutil.rmtree, []

    def held_twice(path, ignore_errors=False):
        tries.append(path)
        if len(tries) > 2:
            real(path, ignore_errors=ignore_errors)
    monkeypatch.setattr(atomic.shutil, "rmtree", held_twice)
    waits = []
    d = tmp_path / (SCRATCH + "a")
    d.mkdir()
    atomic._clear(str(d), sleep=waits.append)
    assert len(tries) == 3 and not d.exists()
    assert waits == list(atomic.WAITS[:2])

    monkeypatch.setattr(atomic.shutil, "rmtree",
                        lambda path, ignore_errors=False: None)
    e = tmp_path / (SCRATCH + "b")
    e.mkdir()
    atomic._clear(str(e), sleep=lambda s: None)          # does not raise
    assert e.exists()


def test_what_a_scratch_folder_is_called():
    assert is_scratch(SCRATCH + "k3j2")
    assert is_scratch(os.path.join("a", "b", SCRATCH + "k3j2") + os.sep)
    assert not is_scratch("roads.partial.gpkg")
    assert not is_scratch("writing")


# =====================================================================
# tool 5c: a layer out of a .pbf
# =====================================================================
@pytest.fixture
def web():
    return fakeweb.captured(bodies=True)


@pytest.fixture
def net(web):
    return cat.Net(opener=web, pause=0)


class _Writer:
    """A converter that writes what it was asked for and remembers
    where it was told to write - no GDAL needed."""
    name = "the writer"

    def __init__(self):
        self.outs = []

    def convert(self, src, osm_layer, where, out, layer):
        self.outs.append(out)
        with open(out, "w", encoding="utf-8") as f:
            f.write(f"{layer}|{osm_layer}|{where}|{os.path.basename(out)}")
        return 1


def _roads(net):
    """Bayern's roads of 2020 - one row, a layer out of a .pbf - and
    the same row saved under the name the old staging file had."""
    row = cat.browse_geofabrik("Bayern", "roads", years="2020",
                               latest=False, net=net, say=mute)[0]
    assert row["file"] == "bayern_20200101_roads.gpkg"
    return row, dict(row, file="bayern_20200101_roads.partial.gpkg")


def _names(folder):
    with open(os.path.join(folder, MANIFEST), encoding="utf-8") as f:
        return {x["name"] for x in json.load(f)["files"]}


@pytest.mark.parametrize("order", ["partial first", "partial second",
                                   "in one fetch"])
def test_a_layer_named_like_the_old_staging_file_is_kept(net, tmp_path,
                                                         order):
    """THE REVIEW'S CASE. Fetch roads.partial.gpkg first and roads.gpkg
    second: the manifest and the recipe held both, and only the second
    file was left - the first was removed as a leftover. Both orders,
    and both rows in one fetch.

    BROKEN WITH: _write_layer as it was (tmp = name.partial.gpkg,
    removed before writing) - 'partial first' and 'in one fetch' fail."""
    plain, partial = _roads(net)
    out = str(tmp_path / "f")
    conv = _Writer()
    runs = {"partial first": [[partial], [plain]],
            "partial second": [[plain], [partial]],
            "in one fetch": [[partial, plain]]}[order]
    for rows in runs:
        res = fr.fetch_rows(rows, out, net=net, say=mute, converter=conv)
    for r in (plain, partial):
        with open(os.path.join(out, r["file"]), encoding="utf-8") as f:
            assert f.read().endswith("|" + r["file"])
    assert {plain["file"], partial["file"]} <= _names(out)
    recipe = {r["file"] for r in cat.read_csv(res["recipe"])}
    assert {plain["file"], partial["file"]} <= recipe
    assert _scratch(out) == []
    # and the folder check agrees that nothing is missing
    got = verify_folder(out, say=mute)
    assert got["missing"] == [] and got["changed"] == []


def test_somebody_s_file_with_a_staging_name_is_not_removed(net,
                                                            tmp_path):
    """A file of the person's own that happens to be called
    roads.partial.gpkg is not a leftover of EquiPop's.
    BROKEN WITH: _write_layer as it was (the file is removed)."""
    plain, partial = _roads(net)
    out = tmp_path / "f"
    out.mkdir()
    (out / partial["file"]).write_bytes(b"mine")
    fr.fetch_rows([plain], str(out), net=net, say=mute, converter=_Writer())
    assert (out / partial["file"]).read_bytes() == b"mine"
    assert (out / plain["file"]).exists()


def test_the_layer_is_written_in_a_folder_of_the_run_s_own(net, tmp_path):
    """Under its own name, so the writer knows the format - in a new
    folder inside the destination folder, gone afterwards.
    BROKEN WITH: as_named left out (the writer is handed
    roads.gpkg.part, and GDAL goes by the extension)."""
    plain, _ = _roads(net)
    out = str(tmp_path / "f")
    conv = _Writer()
    fr.fetch_rows([plain], out, net=net, say=mute, converter=conv)
    (where,) = conv.outs
    assert os.path.basename(where) == plain["file"]
    assert is_scratch(os.path.dirname(where))
    assert os.path.dirname(os.path.dirname(where)) == os.path.abspath(out)
    assert not os.path.exists(os.path.dirname(where))


@pytest.mark.parametrize("stop", [RuntimeError, KeyboardInterrupt])
def test_an_interrupted_conversion_leaves_nothing_and_removes_nothing(
        net, tmp_path, stop):
    """The converter fails half-way - or the person presses Ctrl+C.
    No half layer, no scratch folder, and the person's own files are
    as they were; the fetch run again finishes the job.

    BROKEN WITH: _write_layer as it was - the person's
    roads.partial.gpkg is removed before the conversion starts, so it
    is gone whether or not the conversion fails."""
    plain, partial = _roads(net)
    out = tmp_path / "f"
    out.mkdir()
    (out / partial["file"]).write_bytes(b"mine")
    (out / "notes.txt").write_bytes(b"mine too")

    class Half(_Writer):
        def convert(self, src, osm_layer, where, out, layer):
            with open(out, "w", encoding="utf-8") as f:
                f.write("half a lay")
            raise stop("cut off")

    with pytest.raises(stop):
        fr.fetch_rows([plain], str(out), net=net, say=mute,
                      converter=Half())
    assert not (out / plain["file"]).exists()
    assert _scratch(out) == []
    assert (out / partial["file"]).read_bytes() == b"mine"
    assert (out / "notes.txt").read_bytes() == b"mine too"
    assert "half a lay" not in "".join(
        v.decode("latin-1") for v in _all(out).values())
    # run again: done, and the person's files are still theirs
    fr.fetch_rows([plain], str(out), net=net, say=mute, converter=_Writer())
    assert (out / plain["file"]).exists()
    assert (out / partial["file"]).read_bytes() == b"mine"


def _features(path):
    """How many features a GeoPackage holds, asked of whichever reader
    is here: pyogrio, or GDAL's own bindings as QGIS has them."""
    try:
        import pyogrio
    except ImportError:
        from osgeo import ogr
        ds = ogr.Open(path)
        assert ds is not None, f"{path} does not open as a GeoPackage"
        n = ds.GetLayer(0).GetFeatureCount()
        ds = None
        return n
    return pyogrio.read_info(path)["features"]


def test_real_geopackages_under_both_names(net, tmp_path):
    """The same with GDAL's own writer and a genuine .pbf: both layers
    are GeoPackages that open, and the writer's journal files do not
    outlive the scratch folder.
    BROKEN WITH: _write_layer as it was (one file left)."""
    if fr.find_converter() is None:
        pytest.skip("no GDAL OSM driver here")
    plain, partial = _roads(net)
    out = str(tmp_path / "f")
    fr.fetch_rows([partial], out, net=net, say=mute)
    fr.fetch_rows([plain], out, net=net, say=mute)
    for r in (plain, partial):
        assert _features(os.path.join(out, r["file"])) > 0
    left = sorted(n for n in os.listdir(out) if n not in (MANIFEST,
                                                          fr.RECIPE))
    assert left == sorted([plain["file"], partial["file"],
                           "bayern-200101.osm.pbf"])


# =====================================================================
# downloads, the manifest, the catalogue: nothing named .part is opened
# =====================================================================
def _worldpop(net):
    rows = cat.browse_worldpop("age_sex", "Burundi", "2020", net=net,
                               say=mute)
    return [r for r in rows if r["sex"] == "f" and r["age_from"] == 15]


def test_a_fetch_writes_over_no_file_named_part(net, web, tmp_path):
    """Files of the person's own named as the old staging files were -
    beside a WorldPop raster, a shapefile part out of a zip, a .pbf,
    the manifest and the recipe - are all still theirs after the
    fetch. Each was OPENED FOR WRITING and then moved away.

    BROKEN WITH: download(), extract_member() and _save() as they were
    (dest + '.part') - every one of these files is lost."""
    sweden = cat.browse_geofabrik("Sweden", "roads", net=net, say=mute)
    plain, _ = _roads(net)
    rows = _worldpop(net) + sweden + [plain]
    out = tmp_path / "f"
    out.mkdir()
    # what the fetch will write, learnt from a fetch into another folder
    other = str(tmp_path / "other")
    fr.fetch_rows(rows, other, net=net, say=mute, converter=_Writer())
    made = sorted(os.listdir(other))
    assert any(n.endswith(".tif") for n in made)
    assert any(n.endswith(".shp") for n in made)
    assert any(n.endswith(".osm.pbf") for n in made)
    assert MANIFEST in made and fr.RECIPE in made
    for n in made:
        (out / (n + ".part")).write_bytes(b"mine: " + n.encode())
    fr.fetch_rows(rows, str(out), net=net, say=mute, converter=_Writer())
    assert sorted(n for n in os.listdir(out) if not n.endswith(".part")) \
        == made
    for n in made:
        assert (out / (n + ".part")).read_bytes() == b"mine: " + n.encode()
    assert _scratch(str(out)) == []


def test_the_older_fetch_writes_over_no_file_named_part(tmp_path,
                                                        monkeypatch):
    """The same for the older path's own transport and its manifest.
    BROKEN WITH: _get_file and run_fetch's commit as they were."""
    body = b"II*\x00" + b"x" * 4000

    class Served:
        headers = {"Content-Length": str(len(body))}

        def __init__(self):
            self.left = [body]

        def read(self, n):
            return self.left.pop() if self.left else b""

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(F, "_open", lambda url, timeout: Served())
    for n in ("a.tif", MANIFEST):
        (tmp_path / (n + ".part")).write_bytes(b"mine")
    plan = {"provider": "x", "entries": [
        {"url": "https://s/a.tif", "name": "a.tif"}]}
    run_fetch(plan, str(tmp_path), get_file=F._get_file, say=mute)
    assert (tmp_path / "a.tif").read_bytes() == body
    assert sorted(os.listdir(tmp_path)) == sorted(
        ["a.tif", "a.tif.part", MANIFEST, MANIFEST + ".part"])
    for n in ("a.tif", MANIFEST):
        assert (tmp_path / (n + ".part")).read_bytes() == b"mine"


def test_the_catalogue_table_writes_over_no_file_named_part(net, tmp_path):
    """BROKEN WITH: write_csv as it was (path + '.part')."""
    rows = _worldpop(net)
    path = tmp_path / "catalogue.csv"
    (tmp_path / "catalogue.csv.part").write_bytes(b"mine")
    cat.write_csv(rows, str(path))
    assert [r["file"] for r in cat.read_csv(str(path))] == \
        [r["file"] for r in rows]
    assert sorted(os.listdir(tmp_path)) == ["catalogue.csv",
                                            "catalogue.csv.part"]
    assert (tmp_path / "catalogue.csv.part").read_bytes() == b"mine"


def test_half_a_download_is_never_called_a_tif(net, web, tmp_path):
    """The raster reader takes every *.tif under a folder, subfolders
    too. While a raster is coming, and after a run that was cut off,
    the unfinished file must not be one of them: it waits as
    name.tif.part in its scratch folder.

    BROKEN WITH: staging keeping the name for every file (as_named by
    default) - the reader finds half a raster."""
    from equipop.rasterfolder import _tif_paths
    (row,) = _worldpop(net)
    web.files[row["url"]]["body"] = fakeweb.tif_bytes(row["url"], n=3 << 20)
    web.files[row["url"]]["size"] = len(web.files[row["url"]]["body"])
    out = str(tmp_path / "f")
    seen = []

    def look():
        if fakeweb.unfinished(out, row["file"]) >= 1 << 20:
            seen.append((_tif_paths(out), sorted(
                n for _r, _d, names in os.walk(out) for n in names)))
        return False

    fr.fetch_rows([row], out, net=net, say=mute, cancelled=look)
    assert seen, "the download was never looked at part-way"
    for tifs, names in seen:
        assert tifs == []
        assert row["file"] + ".part" in names
        assert row["file"] not in names
    assert [os.path.basename(p) for p in _tif_paths(out)] == [row["file"]]


# =====================================================================
# the readers that walk a folder
# =====================================================================
def _cut_off_run(folder):
    """What a run leaves when the power goes: its scratch folder, with
    half a raster and half a layer in it."""
    d = os.path.join(folder, SCRATCH + "k3j2x9")
    os.makedirs(d)
    with open(os.path.join(d, "half.tif.part"), "wb") as f:
        f.write(b"half")
    with open(os.path.join(d, "roads.gpkg"), "wb") as f:
        f.write(b"half")
    return d


def test_the_folder_check_lists_a_file_named_part_and_not_the_scratch(
        net, tmp_path):
    """verify passed over every *.part, because EquiPop's own
    unfinished downloads were called that - and somebody's file of
    that name with them. EquiPop makes no such file now, so one that
    is there is listed like any other file nobody fetched; and what a
    cut-off run left in its scratch folder is EquiPop's own, not a
    file nobody fetched.

    BROKEN WITH: the old skip (notes.part is not listed); and with the
    scratch folder walked (its two files are listed)."""
    out = str(tmp_path / "f")
    fr.fetch_rows(_worldpop(net), out, net=net, say=mute)
    with open(os.path.join(out, "notes.part"), "wb") as f:
        f.write(b"mine")
    _cut_off_run(out)
    got = verify_folder(out, say=mute)
    assert got["untracked"] == ["notes.part"]


def test_the_inventory_does_not_list_what_is_unfinished(net, tmp_path):
    """Machine 6 lists what is in a folder; a layer half written in a
    scratch folder is not a layer.
    BROKEN WITH: the scratch folder walked."""
    from equipop.doors.inventory import inventory
    out = str(tmp_path / "f")
    fr.fetch_rows(_worldpop(net), out, net=net, say=mute)
    _cut_off_run(out)
    got = inventory(out, say=mute, deep=False, write=False)
    files = sorted(f["file"] for f in got["files"])
    assert len(files) == 1 and files[0].endswith(".tif")
    assert not any(SCRATCH in f for f in files)


# =====================================================================
# the helper for shared data
# =====================================================================
def _helper():
    path = ROOT / "examples" / "make_synthetic_jobs_people.py"
    spec = importlib.util.spec_from_file_location("make_synthetic", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("given, want", [
    ("People.sav", "People_synthetic.sav"),
    ("People.SAV", "People_synthetic.SAV"),          # the review's case
    ("People.Sav", "People_synthetic.Sav"),
    ("People", "People_synthetic"),
    ("my.sav.data.sav", "my.sav.data_synthetic.sav"),
    ("People.zsav", "People_synthetic.zsav"),
])
def test_the_output_is_named_from_the_file_s_own_name(given, want):
    """It was path.replace('.sav', '_synthetic.sav'): People.SAV came
    back unchanged - the output WAS the input - and every '.sav' in
    the path was replaced, a folder's too.
    BROKEN WITH: the replace (every row fails on the folder's name,
    and all but the first on the file's own)."""
    H = _helper()
    folder = Path("data.sav") / "municipality"
    got = H.synthetic_name(folder / given)
    assert got == folder / want                       # the folder is kept
    assert got != folder / given


def test_an_output_that_is_an_input_is_refused(tmp_path):
    """Whatever the naming rule does, an output is never an input - by
    the file itself, so a link or another spelling of it counts.
    BROKEN WITH: check_outputs comparing the paths as typed."""
    H = _helper()
    a = tmp_path / "People.sav"
    b = tmp_path / "Jobs.sav"
    a.write_bytes(b"real people")
    b.write_bytes(b"real jobs")
    link = tmp_path / "link_to_people.sav"
    try:
        os.symlink(a, link)
    except (OSError, NotImplementedError):            # pragma: no cover
        pytest.skip("no links here")
    with pytest.raises(SystemExit, match="IS AN INPUT"):
        H.check_outputs([a, b], [tmp_path / "out.sav", link])
    with pytest.raises(SystemExit, match="IS AN INPUT"):
        H.check_outputs([a, b], [tmp_path / "sub" / ".." / "Jobs.sav",
                                 tmp_path / "out.sav"])


def test_two_inputs_of_one_name_are_refused(tmp_path):
    """BROKEN WITH: the outputs not compared with each other - the
    second would be written over the first."""
    H = _helper()
    a = tmp_path / "People.sav"
    a.write_bytes(b"real")
    out = H.synthetic_name(a)
    with pytest.raises(SystemExit, match="both outputs"):
        H.check_outputs([a, a], [out, out])


def test_an_output_that_exists_is_refused_and_left(tmp_path):
    """BROKEN WITH: no check of what exists - an earlier result, or a
    file of that name that is something else, is written over."""
    H = _helper()
    a, b = tmp_path / "People.sav", tmp_path / "Jobs.sav"
    a.write_bytes(b"real people")
    b.write_bytes(b"real jobs")
    (tmp_path / "Jobs_synthetic.sav").write_bytes(b"mine")
    before = _all(tmp_path)
    with pytest.raises(SystemExit, match="already exists"):
        H.main([str(a), str(b)])
    assert _all(tmp_path) == before


def test_people_in_capitals_is_not_written_over(tmp_path):
    """THE REVIEW'S CASE, run: People.SAV and LowEduJobs.sav. The real
    coordinates are still in the inputs, byte for byte; the moved ones
    are in two new files; and every distance between the two files is
    what it was.

    BROKEN WITH: the helper as it was - People.SAV is written over
    with the moved coordinates."""
    pyreadstat = pytest.importorskip("pyreadstat")
    import numpy as np
    import pandas as pd
    H = _helper()
    rng = np.random.default_rng(569)
    people = pd.DataFrame({"x": rng.uniform(6e5, 7e5, 60).round(1),
                           "y": rng.uniform(6.5e6, 6.6e6, 60).round(1),
                           "age": rng.integers(18, 90, 60).astype(float)})
    jobs = pd.DataFrame({"x": rng.uniform(6e5, 7e5, 25).round(1),
                         "y": rng.uniform(6.5e6, 6.6e6, 25).round(1),
                         "jobs": rng.integers(1, 40, 25).astype(float)})
    f_people, f_jobs = tmp_path / "People.SAV", tmp_path / "LowEduJobs.sav"
    pyreadstat.write_sav(people, str(f_people))
    pyreadstat.write_sav(jobs, str(f_jobs))
    sums = {p: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (f_people, f_jobs)}

    o_people, o_jobs = H.main([str(f_people), str(f_jobs)])

    for p, was in sums.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == was
    assert sorted(os.listdir(tmp_path)) == sorted(
        ["People.SAV", "People_synthetic.SAV", "LowEduJobs.sav",
         "LowEduJobs_synthetic.sav"])
    ps, _ = pyreadstat.read_sav(str(o_people))
    js, _ = pyreadstat.read_sav(str(o_jobs))
    assert list(ps["age"]) == list(people["age"])
    assert list(js["jobs"]) == list(jobs["jobs"])
    assert not np.allclose(ps[["x", "y"]], people[["x", "y"]])

    def between(a, b):
        return np.hypot(a["x"].to_numpy()[:, None] - b["x"].to_numpy(),
                        a["y"].to_numpy()[:, None] - b["y"].to_numpy())
    assert np.abs(between(ps, js) - between(people, jobs)).max() < 0.5
    # a second run finds its own earlier result and writes over nothing
    with pytest.raises(SystemExit, match="already exists"):
        H.main([str(f_people), str(f_jobs)])
