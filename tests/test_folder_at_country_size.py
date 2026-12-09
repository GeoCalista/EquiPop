"""BACKLOG 551 - the folder loader at the size of a country.

John, 8 December 2026, in Pro: a folder of rasters over the United
Kingdom, the k box empty. The run stopped inside pandas: "Unable to
allocate 4.70 GiB for an array with shape (631008726,)". Every data
pixel of every raster went into one long list, and the list was then
turned round into one row per pixel; measured, that held about 160
bytes for every value at its peak, so his folder needed about 100 GB.

The loader now reads the rasters twice - once to learn which pixels
there are, once to put each raster's values straight into its column -
and holds little more than the finished table. THE TABLE MUST BE THE
SAME ONE, to the last digit and the last refusal, because every
published result came through the long list. `_the_long_list` below IS
that loader, kept here as the thing to compare with.

ONE THING IS NOT COPIED FROM IT: how columns are added along a row.
The long list left that to pandas (`frame[cols].sum(axis=1)`), and
pandas 2 and pandas 3 do not add in the same order - the checks of this
change found it, under pandas 3.1. The loader now adds the columns in
their own order under every pandas, which is what pandas 2 gives, and
`_in_order` below says so independently.
"""
from __future__ import annotations

import contextlib
import io
import os
import tracemalloc
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

rasterio = pytest.importorskip("rasterio")
from rasterio.transform import from_origin  # noqa: E402

from equipop import rasterfolder as RF  # noqa: E402
from equipop.rasterfolder import load_folder  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "worldpop"
PX = 1.0 / 1200


# ------------------------------------------------- the loader as it was
def _the_long_list(folder, labels=None, keep_zero=False, keep_index=False,
                   sum_cohorts=False, compose=None):
    """The point table as the loader made it until 1.70.0: one long
    list of (gx, gy, label, value, country), turned round with pivot.
    Checked against that loader itself on 1,011 folders before it was
    taken out (the pull request of BACKLOG 551 says how)."""
    ref, frames = None, []
    for p in RF._tif_paths(folder):
        stem = os.path.splitext(os.path.basename(p))[0]
        fields = RF.parse_name(stem, None, pattern=None)
        lab = (labels or {}).get(stem) or RF._label(stem, fields)
        with rasterio.open(p) as r:
            t, nod = r.transform, r.nodata
            arr = r.read(1).astype("float64")
        if ref is None:
            ref = t
        ox = (t.c - ref.c) / ref.a
        oy = (t.f - ref.f) / ref.e
        observed = np.isfinite(arr)
        if nod is not None:
            observed &= (arr != nod)
        arr = np.where(observed, arr, 0.0)
        pick = observed if keep_zero else (observed & (arr != 0.0))
        rows, cols = np.nonzero(pick)
        frames.append(pd.DataFrame({
            "gx": cols + int(round(ox)), "gy": rows + int(round(oy)),
            "_lab": lab, "_val": arr[rows, cols],
            "_iso": pd.Categorical([fields.get("iso3") or ""]
                                   * int(rows.size))}))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        long = pd.concat(frames, ignore_index=True)
    dup = long.duplicated(subset=["gx", "gy", "_lab"], keep=False)
    if dup.any():
        bad = long.loc[dup, "_lab"].unique()[:3]
        raise ValueError(
            f"{int(dup.sum()):,} pixels carry data in TWO rasters sharing "
            f"a label ({', '.join(map(str, bad))}). They overlap on the "
            "same ground, so they are not different geographies and "
            "cannot simply be concatenated - give them distinct labels, "
            "or clip them first.")
    iso = (long.loc[long["_iso"].astype(str) != "", ["gx", "gy", "_iso"]]
           .drop_duplicates(subset=["gx", "gy"]))
    pts = (long.pivot(index=["gx", "gy"], columns="_lab", values="_val")
           .fillna(0.0).reset_index())
    pts.columns.name = None
    if len(iso):
        pts = pts.merge(iso, on=["gx", "gy"], how="left")
        pts["iso3"] = pts.pop("_iso").astype("category")
    with contextlib.redirect_stdout(io.StringIO()):
        RF.apply_compose(pts, compose, "folder")
    measure = RF.measurement_columns(pts)
    if not keep_zero and measure:
        vals = pts[measure].to_numpy()
        pts = pts.loc[(vals != 0.0).any(axis=1)].copy()
    pts["lon"] = ref.c + (pts["gx"] + 0.5) * ref.a
    pts["lat"] = ref.f + (pts["gy"] + 0.5) * ref.e
    front = ["lon", "lat"] + (["iso3"] if "iso3" in pts.columns else [])
    if keep_index:
        front += ["gx", "gy"]
    pts = pts[front + RF.measurement_columns(pts)].reset_index(drop=True)
    if sum_cohorts:
        lab_cols = RF.measurement_columns(pts, derived=(compose or {}))
        # pandas 2's sum, written out (see the top of this file)
        pts["pop"] = (_in_order(pts, lab_cols) if lab_cols
                      else np.zeros(len(pts)))
        keep = [c for c in ("lon", "lat", "iso3", "gx", "gy")
                if c in pts.columns]
        pts = pts[keep + ["pop"]]
    return pts


def _in_order(frame, cols):
    """The columns added one after the other, as written."""
    out = frame[cols[0]].to_numpy().copy()
    for c in cols[1:]:
        out = out + frame[c].to_numpy()
    return out


def _quiet(fn, *a, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **kw)


def _both(folder, **kw):
    """(the long list's answer, the loader's answer): a table, or the
    words of a refusal."""
    out = []
    for fn in (_the_long_list, lambda f, **k: load_folder(f, **k)[0]):
        try:
            out.append(_quiet(fn, folder, **kw))
        except ValueError as stop:
            out.append(str(stop))
    return out


def _same(folder, **kw):
    was, now = _both(folder, **kw)
    if isinstance(was, str) or isinstance(now, str):
        assert was == now, f"{kw}\n  was: {was}\n  now: {now}"
        return was
    assert list(now.columns) == list(was.columns), kw
    pd.testing.assert_frame_equal(now, was, check_exact=True,
                                  check_categorical=True)
    return now


def _tif(path, west, north, values, nodata=-99999.0, crs="EPSG:4326",
         px=PX, x0=30.0, y0=-2.0):
    """A small raster `west` pixels east and `north` pixels south of
    the corner (x0, y0), on one lattice."""
    a = np.asarray(values, dtype="float32")
    kw = dict(driver="GTiff", height=a.shape[0], width=a.shape[1],
              count=1, dtype="float32", crs=crs,
              transform=from_origin(x0 + west * px, y0 - north * px,
                                    px, px))
    if nodata is not None:
        kw["nodata"] = nodata
    with rasterio.open(path, "w", **kw) as d:
        d.write(a, 1)
    return path


# ----------------------------------------------------- the same table
@pytest.mark.parametrize("kw", [
    {}, {"keep_zero": True}, {"keep_index": True}, {"sum_cohorts": True},
    {"sum_cohorts": True, "keep_index": True},
    {"keep_zero": True, "keep_index": True},
    {"compose": {"both": ["f_15_2020"]}},
    {"compose": {"both": ["f_15_2020"]}, "sum_cohorts": True}])
def test_the_real_fixture_gives_the_table_the_long_list_gave(kw):
    got = _same(FIX, **kw)
    assert len(got) > 10_000


def test_relabelled_the_fixture_still_gives_the_same_table():
    names = [p.stem for p in sorted(FIX.glob("*.tif"))]
    _same(FIX, labels={n: "same" for n in names})
    _same(FIX, labels=dict(zip(names, ["a", "b", "a"])))
    _same(FIX, labels=dict(zip(names, ["z", "y", "x"])), keep_index=True)


COHORTS = [f"{s}_{a:02d}" for s in "fmt" for a in (0, 1, 5, 10, 15)]


def _a_random_folder(d, rng, shared_only=False):
    """Up to nine small rasters at random places on one lattice: zeros,
    NoData, negatives, NaN, nothing observed at all; countries, files
    with no country in their name, labels given by hand."""
    labels = {}
    for i in range(int(rng.integers(2 if shared_only else 1, 10))):
        h, w = int(rng.integers(1, 7)), int(rng.integers(1, 7))
        a = rng.random((h, w)) * 100 + 0.5
        kind = 0 if shared_only else int(rng.integers(0, 6))
        if kind == 0:
            a[rng.random((h, w)) < 0.4] = 0.0
        elif kind == 1:
            a[rng.random((h, w)) < 0.5] = -99999.0
        elif kind == 2:
            a -= 50.0
        elif kind == 3:
            a[:] = -99999.0
        elif kind == 4:
            a[rng.random((h, w)) < 0.3] = np.nan
        iso = ["bdi", "rwa", "dnk", "gbr", "swe"][int(rng.integers(0, 5))]
        style = 2 if shared_only else int(rng.integers(0, 4))
        if style == 0:
            stem = f"{iso}_{COHORTS[int(rng.integers(0, 15))]}_2026_CN_100m"
        elif style == 1:
            stem = f"{iso}_{COHORTS[int(rng.integers(0, 4))]}_2026_CN_100m"
        elif style == 2:
            stem = f"{'abcdefgh'[int(rng.integers(0, 8))]}layer_{i}"
        else:
            stem = f"{iso}_ppp_2020_UNadj"
        if (d / f"{stem}.tif").exists():
            stem += f"_{i}"
        if shared_only or rng.random() < 0.25:
            labels[stem] = ["same", "other", "third",
                            "fourth"][int(rng.integers(0, 4))]
        nodata = -99999.0
        if not shared_only and rng.random() < 0.4:
            nodata = [-99999.0, None, 0.0][int(rng.integers(0, 3))]
        _tif(d / f"{stem}.tif", int(rng.integers(-5, 6)),
             int(rng.integers(-5, 6)), a, nodata=nodata)
    return labels


def test_a_hundred_and_fifty_random_folders_give_the_same_table(tmp_path):
    """Different footprints, negative lattice numbers, several
    countries on one pixel, points with no country, columns that are
    all zero somewhere, rasters with nothing in them."""
    rng = np.random.default_rng(2026)
    seen = {"tables": 0, "no country": 0, "countries": 0, "west": 0,
            "wide": 0}
    for i in range(150):
        d = tmp_path / f"f{i}"
        d.mkdir()
        labels = _a_random_folder(d, rng)
        kw = {}
        if rng.random() < 0.4:
            kw["keep_zero"] = True
        if rng.random() < 0.6:
            kw["keep_index"] = True
        if rng.random() < 0.3:
            kw["sum_cohorts"] = True
        if labels and rng.random() < 0.8:
            kw["labels"] = labels
        got = _same(d, **kw)
        if isinstance(got, str):
            continue
        seen["tables"] += 1
        if "iso3" in got.columns:
            seen["no country"] += bool(got["iso3"].isna().any())
            seen["countries"] += len(got["iso3"].cat.categories) > 1
        if "gx" in got.columns:
            seen["west"] += bool((got["gx"] < 0).any())
        seen["wide"] += got.shape[1] > 6
    # the cases this test exists for did all come up
    assert seen["tables"] > 120 and min(seen.values()) >= 20, seen


def test_a_folder_with_nothing_in_it_is_the_same_empty_table(tmp_path):
    _tif(tmp_path / "bdi_f_15_2026_CN_100m.tif", 0, 0,
         [[-99999.0, -99999.0]])
    _tif(tmp_path / "a_layer.tif", 3, 1, [[0.0]])
    for kw in ({}, {"keep_index": True}, {"sum_cohorts": True}):
        assert len(_same(tmp_path, **kw)) == 0


def test_the_refusal_of_an_overlap_says_what_the_long_list_said(tmp_path):
    """The count is of ROWS - a pixel in two rasters counts twice - and
    the labels are named in the order the long list met them. Both are
    in the message a user reads, so both are compared."""
    rng = np.random.default_rng(7)
    stopped, several = 0, 0
    for i in range(120):
        d = tmp_path / f"d{i}"
        d.mkdir()
        labels = _a_random_folder(d, rng, shared_only=True)
        got = _same(d, labels=labels, keep_zero=bool(rng.random() < 0.3))
        if isinstance(got, str):
            assert "carry data in TWO rasters sharing a label" in got
            stopped += 1
            several += "," in got.split("(")[1].split(")")[0]
    assert stopped >= 20 and several >= 5, (stopped, several)


def test_three_rasters_on_one_pixel_count_three_rows(tmp_path):
    for n, name in enumerate(["a", "b", "c"]):
        _tif(tmp_path / f"{name}.tif", 0, 0, [[1.0 + n, 2.0]])
    with pytest.raises(ValueError) as stop:
        _quiet(load_folder, tmp_path,
               labels={"a": "same", "b": "same", "c": "same"})
    assert str(stop.value).startswith("6 pixels carry data in TWO")


def test_the_first_country_on_a_pixel_keeps_it(tmp_path):
    """Two countries' files on the same ground, as two columns: the
    point belongs to the file read first, as the first ROW decided when
    the rows were one list. With one footprint for both, and with
    footprints that only share a part."""
    _tif(tmp_path / "bdi_f_15_2026_CN_100m.tif", 0, 0, [[1., 2.], [3., 4.]])
    _tif(tmp_path / "rwa_m_15_2026_CN_100m.tif", 0, 0, [[5., 6.], [7., 8.]])
    pts = _same(tmp_path)
    assert pts["iso3"].tolist() == ["bdi"] * 4
    assert list(pts["iso3"].cat.categories) == ["bdi"]   # rwa holds none
    _tif(tmp_path / "swe_m_20_2026_CN_100m.tif", 1, 0, [[9., 9.], [9., 9.]])
    pts = _same(tmp_path, keep_index=True)
    assert set(pts.loc[pts["gx"] == 2, "iso3"]) == {"swe"}
    assert set(pts.loc[pts["gx"] < 2, "iso3"]) == {"bdi"}


def test_a_file_with_no_country_does_not_take_the_pixel(tmp_path):
    """A name that carries no country leaves the pixel to the first
    file that has one, even when that file comes later."""
    _tif(tmp_path / "a_layer.tif", 0, 0, [[1., 2., 3.]])
    _tif(tmp_path / "rwa_f_15_2026_CN_100m.tif", 1, 0, [[5., 6., 7.]])
    pts = _same(tmp_path, keep_index=True)
    assert pts.loc[pts["gx"] >= 1, "iso3"].tolist() == ["rwa"] * 3
    assert pts.loc[pts["gx"] == 0, "iso3"].isna().all()


def test_a_raster_with_nothing_in_it_gets_no_column(tmp_path):
    """As before: its label never reached the long list."""
    _tif(tmp_path / "bdi_f_15_2026_CN_100m.tif", 0, 0, [[1., 2.]])
    _tif(tmp_path / "bdi_m_15_2026_CN_100m.tif", 0, 0,
         [[-99999.0, -99999.0]])
    pts = _same(tmp_path)
    assert "f_15_2026" in pts.columns and "m_15_2026" not in pts.columns


def _thirty_cohorts(d, rng):
    for s in "fm":
        for age in range(0, 75, 5):
            a = rng.random((6, 7)) * 10.0 ** rng.integers(-6, 7, (6, 7))
            _tif(d / f"bdi_{s}_{age:02d}_2026_CN_100m.tif", 0, 0, a)


def test_columns_are_added_in_their_own_order_under_every_pandas(
        tmp_path, monkeypatch):
    """Thirty cohort columns of very different sizes, added three ways:
    "add all cohorts", a composed column, the people of a weight. Each
    is the columns added one after the other - not what the installed
    pandas would make of them, which differs in the last digit between
    pandas 2, 3.0 and 3.1. BROKEN WITH: any of the three handed back to
    `frame[cols].sum(axis=1)` (red under pandas 3.1, as the checks of
    this change were), or the columns added from the last one."""
    _thirty_cohorts(tmp_path, np.random.default_rng(3))
    wide = _same(tmp_path)
    cols = list(wide.columns[3:])
    assert len(cols) == 30 and cols == sorted(cols)
    want = _in_order(wide, cols)
    assert not np.array_equal(want, _in_order(wide, cols[::-1])), (
        "the order would not show on these numbers")
    pop = _same(tmp_path, sum_cohorts=True)["pop"].to_numpy()
    assert np.array_equal(pop, want)
    made = _same(tmp_path, compose={"everyone": cols})["everyone"]
    assert np.array_equal(made.to_numpy(), want)
    # the people of a weight are added by the same function
    real, asked = RF._row_sum, []

    def looking(frame, cols):
        asked.append(list(cols))
        return real(frame, cols)
    monkeypatch.setattr(RF, "_row_sum", looking)
    _quiet(RF.folder_to_cells, tmp_path, weight="sexes", unit_size=1000.0,
           epsg=32735)
    assert asked == [cols]


def test_adding_along_a_row_treats_gaps_and_whole_numbers_as_pandas_does():
    """A missing value counts as nothing; whole numbers stay whole; one
    column comes back as a copy, not as the column itself."""
    t = pd.DataFrame({"a": [1.5, np.nan, np.nan], "b": [2.0, 3.0, np.nan],
                      "i": [1, 2, 3], "j": [10, 20, 30]})
    assert RF._row_sum(t, ["a", "b"]).tolist() == [3.5, 3.0, 0.0]
    whole = RF._row_sum(t, ["i", "j"])
    assert whole.tolist() == [11, 22, 33] and whole.dtype.kind == "i"
    assert RF._row_sum(t, []).tolist() == [0.0, 0.0, 0.0]
    one = RF._row_sum(t, ["b"])
    one[0] = 99.0
    assert t["b"].tolist()[0] == 2.0


# ------------------------------------------------------- and its size
def test_the_loader_holds_little_more_than_the_table(tmp_path):
    """Thirty rasters on one footprint, 432,000 values. The long list
    held 134 bytes a value under this measure; the table itself is 8.
    BROKEN WITH: the long list and its pivot put back."""
    rng = np.random.default_rng(1)
    for i in range(30):
        _tif(tmp_path / f"layer_{i:02d}.tif", 0, 0,
             rng.random((120, 120)) + 0.01)
    _quiet(load_folder, tmp_path / "layer_00.tif")     # imports, caches
    tracemalloc.start()
    try:
        pts, man = _quiet(load_folder, tmp_path)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    values = sum(f["pixels"] for f in man["files"].values())
    assert values == 30 * 120 * 120 and pts.shape == (14_400, 32)
    assert peak / values < 30, f"{peak / values:.0f} bytes a value"


def test_the_run_says_that_the_rasters_are_read_twice(tmp_path):
    """Half of a long run is now the second reading; it is said once."""
    _tif(tmp_path / "bdi_f_15_2026_CN_100m.tif", 0, 0, [[1., 2.]])
    _tif(tmp_path / "bdi_m_15_2026_CN_100m.tif", 0, 0, [[3., 4.]])
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        load_folder(tmp_path)
    lines = [ln for ln in said.getvalue().splitlines() if "once more" in ln]
    assert lines == ["[folder] 2 points. Filling 2 column(s): each "
                     "raster is read once more."]


# ----------------------------------------------- two new ways to stop
def test_a_raster_that_changes_between_the_readings_stops_the_run(
        tmp_path, monkeypatch):
    """Read twice, a file can be different the second time. The table
    would then hold values from two states of it."""
    _tif(tmp_path / "bdi_f_15_2026_CN_100m.tif", 0, 0, [[1., 2., 3.]])
    real, calls = RF._data_pixels, []

    def changing(arr, nod, keep_zero):
        calls.append(1)
        if len(calls) == 2:
            arr = arr.copy()
            arr[0, 0] = nod
        return real(arr, nod, keep_zero)
    monkeypatch.setattr(RF, "_data_pixels", changing)
    with pytest.raises(ValueError, match="changed while the folder was "
                       "being read: 3 data pixels at first, 2 now"):
        _quiet(load_folder, tmp_path)


def _rewritten_at_its_second_reading(monkeypatch, path, values,
                                     keep_time=False):
    """Write `values` into `path` just before tool 3 opens it the second
    time - another program writing into the folder mid-run."""
    real, seen = rasterio.open, []

    def opening(fp, *a, **kw):
        if str(fp) == str(path) and not a and not kw:
            seen.append(1)
            if len(seen) == 2:
                st = os.stat(path)
                monkeypatch.setattr(rasterio, "open", real)
                _tif(path, 0, 0, values)
                if keep_time:
                    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
                monkeypatch.setattr(rasterio, "open", opening)
        return real(fp, *a, **kw)
    monkeypatch.setattr(rasterio, "open", opening)


@pytest.mark.parametrize("now,keep_time", [
    ([[0., 99., 0.]], False),  # the review's case: same count, moved
    ([[0., 0., 10.]], True),   # moved onto the other file's pixel, the
                               # file's time put back, the total the same
    ([[11., 0., 0.]], False),  # the same pixel, another value
])
def test_a_raster_changed_in_place_or_value_stops_the_run(
        tmp_path, monkeypatch, now, keep_time):
    """BACKLOG 558, the external review of 1.69.0.dev20: the second
    reading checked only the NUMBER of pixels. `a` = [10, 0, 0] and
    `b` = [0, 0, 20]; `a` rewritten as [0, 99, 0] before its second
    reading put 99 at the wrong pixel, silently, while the manifest
    still said a = 10. Now its pixels and values must be those of the
    first reading. BROKEN WITH: 1.70.0's first check (the count)."""
    a = _tif(tmp_path / "a.tif", 0, 0, [[10., 0., 0.]])
    _tif(tmp_path / "b.tif", 0, 0, [[0., 0., 20.]])
    _rewritten_at_its_second_reading(monkeypatch, a, now, keep_time)
    with pytest.raises(ValueError, match="a changed while the folder was "
                       "being read: its pixels or values are not those "
                       "of the first reading"):
        _quiet(load_folder, tmp_path)


def test_a_pixel_the_first_reading_did_not_have_is_never_placed(
        tmp_path, monkeypatch):
    """BACKLOG 558: where a pixel goes is SEARCHED for; the place found
    must be the pixel itself, not where it would be put. Pinned on its
    own, with the fingerprint made blind."""
    a = _tif(tmp_path / "a.tif", 0, 0, [[10., 0., 0.]])
    _tif(tmp_path / "b.tif", 0, 0, [[0., 0., 20.]])
    monkeypatch.setattr(RF, "_fingerprint", lambda keys, vals: "same")
    _rewritten_at_its_second_reading(monkeypatch, a, [[0., 99., 0.]])
    with pytest.raises(ValueError, match="a changed while the folder was "
                       "being read: 1 of its pixels were not there at "
                       "first"):
        _quiet(load_folder, tmp_path)


def test_an_unchanged_folder_reads_as_before(tmp_path):
    _tif(tmp_path / "a.tif", 0, 0, [[10., 0., 0.]])
    _tif(tmp_path / "b.tif", 0, 0, [[0., 0., 20.]])
    got = _same(tmp_path)
    assert sorted(got["a"].tolist()) == [0.0, 10.0]
    assert sorted(got["b"].tolist()) == [0.0, 20.0]


def test_rasters_a_thousand_million_pixels_apart_are_refused(tmp_path):
    """One table numbers its pixels from the first raster read, and the
    numbers must fit. Centimetre pixels 15,000 km apart do not."""
    kw = dict(crs="EPSG:3857", px=0.01, y0=0.0)
    _tif(tmp_path / "a_west.tif", 0, 0, [[1.0]], x0=-7_500_000.0, **kw)
    _tif(tmp_path / "b_east.tif", 0, 0, [[1.0]], x0=7_500_000.0, **kw)
    with pytest.raises(ValueError, match="b_east lies 1,500,000,000 "
                       "pixels from the first raster read"):
        _quiet(load_folder, tmp_path)
    # nearer, the same pixels are one table
    _tif(tmp_path / "b_east.tif", 0, 0, [[1.0]], x0=-7_499_000.0, **kw)
    assert len(_same(tmp_path)) == 2
