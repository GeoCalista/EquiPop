"""
rasterfolder.py - load a FOLDER of rasters into one point table.

BACKLOG 206. Written to John's rule, and the rule is about geometry
rather than filenames:

    rasters of DIFFERENT GROUND do not overlap  -> they become ROWS
    rasters of the SAME GROUND do overlap       -> they become COLUMNS

That is measurable, so the merge never depends on a naming convention
and will survive WorldPop renaming everything. Filenames are used ONLY
to LABEL the columns, because a wrong label is cosmetic and visible
while a wrong merge is silent and corrupts the data.

AND THE TEST IS DATA OVERLAP, NOT EXTENT OVERLAP. Burundi and Rwanda
share a bounding box over 1.4 million cells and do not share ONE pixel
carrying data in both. An extent-based merge would call them the same
ground and add two countries into a single column.

ZEROS ARE KEPT (John, explicitly). A pixel holding no women aged 15-19
may hold three men, so the point set is the UNION over every raster and
a layer with nothing there contributes a real 0.0, not an absence. The
old rasters_to_points() decided the point set from whichever variable
came first, which silently deleted exactly those pixels.

Usage:
    from equipop.rasterfolder import load_folder
    pts, man = load_folder("Africa/")            # every raster in it
    pts, man = load_folder(["Africa/", "Europe/"])
    pts, man = load_folder("Africa/", sum_cohorts=True)   # one column
"""

from __future__ import annotations

import os
import re
import glob as _glob

import numpy as np
import pandas as pd



# --------------------------------------------------------------- names
# A REGISTRY, not a hard-coded rule. When the convention moves on, this
# gains an entry and nothing about the spatial behaviour changes.
CONVENTIONS: dict[str, str] = {
    # bdi_f_15_2020_CN_100m_R2025A_v1
    # bdi_f_00_2026_CN_1km_R2025A_UA_v1     <- John's real download
    #
    # ONLY THE FOUR LABEL FIELDS ARE PINNED. Everything after the year
    # is provenance - constrained/unconstrained, resolution, release,
    # UN-adjustment, version - and WorldPop varies it freely.
    # The first version of this spelled the whole tail out, built from
    # the four sample files Claude happened to have, and then failed on
    # ALL 120 of John's real ones: it demanded `\d+m` where the files
    # said `1km`, and had no slot at all for the `UA` token. A REGISTRY
    # BUILT FROM ONE SAMPLE IS NOT A REGISTRY.
    # Two files differing only in that tail - CN against UA, say - now
    # take the SAME label, overlap on the same ground and are REFUSED
    # by the safety net further down. That is correct: constrained and
    # UN-adjusted must not be mixed in one run.
    "worldpop_r2025a": (
        r"^(?P<iso3>[a-z]{3})_(?P<sex>[fmt])_(?P<age>\d+)"
        r"_(?P<year>\d{4})(?:_(?P<provenance>.+))?$"),
    # bdi_f_15_2020
    "worldpop_legacy": (
        r"^(?P<iso3>[a-z]{3})_(?P<sex>[fmt])_(?P<age>\d+)_(?P<year>\d{4})$"),
}

# The cohort fields, in the order they are joined into a column label.
# iso3 is deliberately ABSENT: different countries are different GROUND
# and become rows, so they must not change the column name.
LABEL_FIELDS = ("sex", "age", "year")


def age_band(start: int) -> tuple[int, int | None]:
    """WorldPop age bands are NOT all five years wide (John).

    0 is under-one on its own, 1 covers 1-4, then five-year bands, and
    the last one is open-ended - 90 means 90 and over. Returns
    (first_year, last_year), with None for an open band.
    """
    start = int(start)
    if start == 0:
        return (0, 0)
    if start == 1:
        return (1, 4)
    if start >= 90:
        return (90, None)
    return (start, start + 4)


def band_width(start: int) -> int | None:
    """Years covered, or None where the band is open-ended.

    Cohorts can always be SUMMED - people are people. They must NOT be
    averaged or differenced across bands without this, because a band
    holding one year and a band holding five are not comparable rates.
    None means: refuse, do not guess.
    """
    lo, hi = age_band(start)
    return None if hi is None else hi - lo + 1


# --- WHICH COLUMNS HOLD A MEASURED QUANTITY, decided ONCE ------------
# BACKLOG 354. The comment this replaces said "decided ONCE" and sat
# above THREE copies of the same list comprehension; by 1.52 there were
# FOUR, in two functions, and the fourth - in folder_to_cells, the one
# place that infers the weight - was the copy nobody updated when
# keep_index added gx and gy. So `keep_index=True` made a perfectly
# good single-cohort folder un-runnable, reporting "this folder holds 3
# population columns" where two of the three were grid indices.
#
# The lesson 272 and 232 already taught, now actually applied: AN
# EXCLUSION LIST IS A PROMISE ABOUT EVERY COLUMN THAT WILL EVER EXIST,
# and it is broken by the next column added. It cannot be kept by
# copying it; it can only be kept by having one of it.
NOT_MEASUREMENTS = ("gx", "gy", "iso3", "lon", "lat")

#: what each of those names is, for the sentence that refuses it
_OWN_NAMES = {"gx": "the grid's column number",
              "gy": "the grid's row number",
              "lon": "the coordinate",
              "lat": "the coordinate",
              "iso3": "the country"}


def refuse_loader_names(name, source: str) -> None:
    """Stop when a measure would take one of the loader's own names.

    BACKLOG 567 (review of 1.71.0.dev8, its D1, the second half). The
    loader keeps its own columns - gx, gy, lon, lat, iso3 - in the
    same table as the measures, and a measure of that name took the
    column's place. Run here on the project's fixtures:

      a raster called gx.tif beside the real one: every one of 87,604
          points at the same longitude, 29.8587 - the points were
          placed by the raster's VALUES;
      a raster called lon.tif: loaded, and gone - the coordinates
          were written over it, and the manifest still listed it;
      compose={"gx": [...]}: the same as the first;
      compose={"lon": [...]} on a point table: the coordinates
          themselves replaced by a sum of people.

    None of them said a word. The names are few and known, so the
    measure is refused by name, with the name to use instead. (The
    other way - the geometry kept out of the table of measures - is
    what folder_to_cells now does for ITS columns; the loader's table
    is what the doors write out, and gx and gy belong in it.)
    """
    text = str(name)
    if text not in NOT_MEASUREMENTS:
        return
    raise ValueError(
        f"{source} would make a column called '{text}', and the "
        f"loader keeps that name for a column of its own "
        f"({_OWN_NAMES[text]}). With it the points would have been "
        "put in the wrong place, or the measure left out, and nothing "
        f"said. Give it another name - '{text}_' would do - and run "
        f"again. The names the loader keeps are "
        f"{', '.join(NOT_MEASUREMENTS)}.")


def normalise_year(year):
    """A year as the TEXT a cohort label carries, or None.

    BACKLOG 355. A label's year is a string - "f_15_2020" - and the
    comparisons against it were written as `== str(year)`. For an int
    or a string that is right; for a FLOAT it is not, because
    str(2020.0) is "2020.0", which no label ever equals. The two
    machines then failed differently on the same input: machine 3
    SILENTLY SUMMED EVERY YEAR in the folder (29,685 people became
    59,369 - exactly double, no message), and machine 4 refused with
    a message blaming the user's filenames. Floats arrive easily:
    numerics from a spin box, a pandas value, anything read with
    read_csv.

    One normaliser, used by both, so there is nothing left for them to
    disagree about. A year with a real fraction is refused rather than
    truncated, because 2020.5 is not a typo it is safe to guess at.
    """
    if year is None:
        return None
    if isinstance(year, str):
        y = year.strip()
        if y.endswith(".0") and y[:-2].isdigit():
            return y[:-2]
        return y
    try:
        f = float(year)
    except (TypeError, ValueError):
        return str(year)
    if f != int(f):
        raise ValueError(
            f"year={year!r} is not a whole year. Cohort labels carry a "
            "year like 2020, so there is nothing for a fraction to "
            "match.")
    return str(int(f))


def measurement_columns(frame, derived=()) -> list:
    """The columns of `frame` that hold a measured quantity.

    `derived` names columns that are SUMS OF OTHER COLUMNS - what
    `compose=` builds. They are measurements to a reader and must
    appear in the output, but they must never enter a TOTAL, because
    their parts are already in it. BACKLOG 354: `compose={"under5":
    [...]}` with `sum_cohorts=True` counted everybody under five
    exactly twice - measured at 2.0000x on the test fixture - and the
    same composed column was prefix-matched into `weight='sexes'`,
    doubling the reference population there too. Both totals now ask
    for the columns without the derived ones.
    """
    skip = set(NOT_MEASUREMENTS) | {str(d) for d in (derived or ())}
    return [c for c in frame.columns if c not in skip]


def totals_overlap_parts(labels) -> list:
    """Which 't' labels duplicate an 'f'/'m' pair already present.

    WorldPop ships TOTALS ALONGSIDE THEIR PARTS. In John's Burundi
    download, f_00 holds 224,972 and m_00 holds 229,148, and t_00 holds
    exactly 454,120 - the sum. Adding every column together therefore
    counts everybody TWICE, and nothing about the numbers looks wrong
    afterwards: the map is simply twice as populous.

    Returns the offending 't' labels, so the caller can refuse by name.
    """
    have = set(labels)
    clash = []
    for lab in labels:
        parts = str(lab).split("_")
        if len(parts) >= 2 and parts[0] == "t":
            rest = "_".join(parts[1:])
            if f"f_{rest}" in have and f"m_{rest}" in have:
                clash.append(lab)
    return sorted(clash)


# --- EVERYBODY, WHEN THE FOLDER SETTLES WHO THAT IS -------------------
# v1.59.2. John, after his first Pro run: should a blank population box
# simply mean everybody? Not always - k counts SOME population, and he
# ruled long ago that the tool must not guess which. But for a folder
# holding every age band of an age-and-sex set there is nothing to
# guess: everybody is the only population the folder describes in
# full. So a blank box takes it THEN, and only then, and says so; any
# folder that leaves room for doubt is refused as before. (Rule from
# the external review of 1.59.1, with one change: when both the f_/m_
# and the t_ sets are complete, they are the same people counted two
# ways, not two competing populations, so f_ plus m_ is taken.)

#: WorldPop's open-ended top band: 90 and over in R2025A, 80 and over
#: in the 2000-2020 series.
TOP_BANDS = (80, 90)


def _cohort(label):
    """('f', 15, '2020') for the label f_15_2020; None for anything else."""
    parts = str(label).split("_")
    if (len(parts) == 3 and parts[0] in ("f", "m", "t")
            and parts[1].isdigit() and parts[2].isdigit()
            and len(parts[2]) == 4):
        return parts[0], int(parts[1]), parts[2]
    return None


def _bands_to(top):
    return [0, 1] + list(range(5, top + 1, 5))


def _missing_bands(ages, top):
    return [a for a in _bands_to(top) if a not in ages]


def infer_everybody(value_cols, year=None, stems=()):
    """Is there ONE unambiguous 'everybody' in these columns?

    Returns ('sexes' | 'total', why) or (None, why not). 'sexes' when
    the year has every age band for women and for men, the same bands
    for both; else 'total' when it has every band of the t_ files.
    Refused: a column that is not an age-and-sex layer, more than one
    year with none chosen, a gap in the bands, or women and men with
    different bands. "Every band" means from under-one to the open top
    band - 90+ for an R2025A folder, which its file names say.
    """
    parsed = {c: _cohort(c) for c in value_cols}
    other = [c for c, v in parsed.items() if v is None]
    if other:
        return None, (f"'{other[0]}' is not an age-and-sex layer, so "
                      "'everybody' could mean more than one thing here")
    years = sorted({v[2] for v in parsed.values()})
    if year is None and len(years) > 1:
        return None, (f"the folder holds {len(years)} years "
                      f"({', '.join(years)}), and everybody summed over "
                      "them would count each person once per year")
    y = year if year is not None else years[0]
    ages = {s: {v[1] for v in parsed.values() if v[0] == s and v[2] == y}
            for s in ("f", "m", "t")}
    r2025a = any("r2025a" in str(st).lower() for st in stems)
    tops = (90,) if r2025a else TOP_BANDS

    def full(a):
        return bool(a) and max(a) in tops and \
            sorted(a) == _bands_to(max(a))

    if full(ages["f"]) and ages["f"] == ages["m"]:
        top = max(ages["f"])
        return "sexes", (
            f"the folder holds every age band for women and for men in "
            f"{y} (0 to {top}+), so everybody is the f_ and m_ files "
            "summed" + (" - the t_ files hold the same people counted "
                        "the other way, and are not added as well"
                        if ages["t"] else ""))
    if full(ages["t"]):
        return "total", (
            f"the folder holds every age band of the t_ files (women and "
            f"men together) in {y} (0 to {max(ages['t'])}+), so everybody "
            "is those summed")
    # why not, in the folder's own terms
    top = max(tops) if r2025a else (
        90 if any(max(a or {0}) > 80 for a in ages.values()) else 80)
    bits = []
    for s, word in (("f", "women (f_)"), ("m", "men (m_)"),
                    ("t", "both sexes (t_)")):
        if ages[s]:
            gone = _missing_bands(ages[s], top)
            if gone:
                bits.append(f"{word} lack the band"
                            f"{'s' if len(gone) > 1 else ''} "
                            f"{', '.join(map(str, gone[:6]))}"
                            f"{' ...' if len(gone) > 6 else ''}")
    if ages["f"] and ages["m"] and ages["f"] != ages["m"] and not bits:
        bits.append("women and men do not have the same bands")
    if not ages["f"] or not ages["m"]:
        if not ages["t"]:
            bits.append("there are not both women's and men's files")
    return None, ("not every age band is here for " + y + ": "
                  + "; ".join(bits or ["the bands are incomplete"]))


def parse_name(stem: str, convention: str | None = None,
               pattern: str | None = None) -> dict:
    """Filename stem -> fields. Never raises; degrades to the stem.

    BACKLOG 357. `pattern=` used to be installed into the module-global
    CONVENTIONS dict as "_user" and NEVER REMOVED, so it outlived the
    call that asked for it. In QGIS, ArcGIS Pro or Stata's embedded
    Python the interpreter outlives the run: a second load_folder on a
    DIFFERENT folder then got its labels from the first call's regex,
    and the answer depended on call history. Verified - after one
    patterned load, `parse_name('zzz_whatever')` with no arguments at
    all returned {'sex': 'zzz', '_convention': '_user'}.
    It also leaked between tests in one session.
    The pattern is now an ARGUMENT, so it lives exactly as long as the
    call, and `convention=` is validated rather than raising KeyError
    on a name that is not in the registry - the docstring says this
    function never raises.
    """
    tries = []
    if pattern:
        # AND IT IS TRIED BEFORE THE REGISTRY, which is what the
        # load_folder docstring has always promised. The old code made
        # `convention` exclusive instead, so giving a pattern for ONE
        # oddly-named file silently turned off WorldPop parsing for
        # the other 119 - every iso3 gone, every label changed.
        tries.append(("_pattern", pattern))
    if convention:
        if convention not in CONVENTIONS:
            return {"_convention": None, "_unknown_convention": convention}
        tries.append((convention, CONVENTIONS[convention]))
    else:
        tries += list(CONVENTIONS.items())
    for nm, rx in tries:
        m = re.match(rx, stem)
        if m:
            d = m.groupdict()
            d["_convention"] = nm
            return d
    return {"_convention": None}


def _label(stem: str, fields: dict) -> str:
    """The column name. Falls back to the stem, which is always safe."""
    parts = [fields[f] for f in LABEL_FIELDS if fields.get(f)]
    return "_".join(parts) if parts else stem


# ---------------------------------------------------------------- load
def _tif_paths(folders) -> list[str]:
    if isinstance(folders, (str, os.PathLike)):
        folders = [folders]
    out: list[str] = []
    for f in folders:
        f = str(f)
        if os.path.isdir(f):
            for ext in ("*.tif", "*.tiff", "*.TIF"):
                out += _glob.glob(os.path.join(f, "**", ext), recursive=True)
        else:
            out += _glob.glob(f)
    return sorted(set(out))


def _row_sum(frame, cols):
    """The sum of `cols` along each row: the columns added ONE AFTER THE
    OTHER, in the order given, a missing value counting as nothing.

    BACKLOG 551. This was `frame[cols].sum(axis=1)`, three times - a
    composed column, "add all cohorts", the people of a weight - and
    what that gives in the last digit is NOT one thing: pandas 2 adds
    the columns in their order; pandas 3 does that or adds each row in
    pairs, depending on how the table happens to lie in memory - for
    the tables the long list made, in order for "add all cohorts" under
    3.0 and in pairs for everything else. Measured on thirty cohort
    columns: 2 parts in 10 to the 16th between them. The order is now
    written here, the one pandas 2 has, so the same folder gives the
    same sum under every pandas - and no copy of the columns is made to
    add them.

    Whole numbers have no such order and are left to pandas, which
    keeps them whole.
    """
    cols = list(cols)
    if not cols or any(frame[c].dtype != np.float64 for c in cols):
        return frame[cols].sum(axis=1).to_numpy()
    out = None
    for c in cols:
        v = frame[c].to_numpy()
        v = np.where(np.isnan(v), 0.0, v)
        out = v if out is None else out + v
    return out


def apply_compose(pts, compose, tag="folder"):
    """COMPOSE: named columns built from existing ones, once, as loaded.

    A list of columns is their plain SUM - "everyone under five" =
    f_00 + f_01 + m_00 + m_01. Machine 4 needs these and so will anyone
    building an index by hand.

    A dict {"cols": [...], "by": "iso3", "coef": {code: [c1, c2, ...]}}
    is a sum WEIGHTED PER ROW by the row's own code (v1.61.0): each
    point carries its own country's coefficients, which is how machine
    4 reads every person against their own nation. A code with no
    coefficients contributes nothing.
    """
    for name, spec in (compose or {}).items():
        refuse_loader_names(name, f"the composed measure {name!r}")  # 567
        cols = list(spec["cols"] if isinstance(spec, dict) else spec)
        missing = [c for c in cols if c not in pts.columns]
        if missing:
            raise ValueError(
                f"Cannot build {name!r}: no such column(s) "
                f"{', '.join(missing)}.")
        if not isinstance(spec, dict):
            pts[name] = _row_sum(pts, cols)
            print(f"[{tag}] {name} = {len(cols)} columns, "
                  f"{pts[name].sum():,.1f} people")
            continue
        by = spec.get("by", "iso3")
        if by not in pts.columns:
            raise ValueError(
                f"Cannot build {name!r}: it is weighted by {by!r}, which "
                "these points do not carry.")
        codes = pd.Categorical(pts[by].astype(str))
        coef = np.zeros((len(codes.categories), len(cols)))
        for i, code in enumerate(codes.categories):
            got = spec["coef"].get(code)
            if got is not None:
                coef[i] = np.asarray(got, float)
        idx = np.asarray(codes.codes)
        acc = np.zeros(len(pts))
        for j, c in enumerate(cols):
            acc += pts[c].to_numpy(float) * coef[idx, j]
        pts[name] = acc
    return pts


# ------------------------------------------- the table, column by column
# BACKLOG 551. A pixel's place on the shared lattice as ONE whole number:
# its row of the lattice times _SPAN, plus its column, each moved by
# _HALF so that neither is negative. A raster's data pixels come out of
# numpy row by row, so their numbers are already in rising order, and
# two rasters' pixels are the same pixel exactly when the numbers are
# equal.
_SPAN = 1 << 31
_HALF = 1 << 30


def _data_pixels(arr, nod, keep_zero):
    """Which pixels of one raster are data: the array with everything
    else set to 0.0 (IN PLACE - hand over an array of your own), the
    mask of what was observed, and the rows and columns of the pixels
    that become rows of the table. Both readings of a raster go
    through here, so they cannot pick differently."""
    observed = np.isfinite(arr)
    if nod is not None:
        observed &= (arr != nod)
    # in the array itself, which is this reading's own: a second array
    # of the raster's size, to hold the same numbers, was the largest
    # thing in memory while a big raster with few people was read
    arr[~observed] = 0.0
    # keep_zero decides ONLY whether an observed zero earns a row.
    # The default keeps every non-zero pixel, which for a
    # population raster with no negatives is exactly the old
    # `arr > 0` - asserted as a bit-identity in the tests, because
    # every published result came through the old line.
    pick = observed if keep_zero else (observed & (arr != 0.0))
    rows, cols = np.nonzero(pick)
    return arr, observed, rows, cols


def _pixel_keys(rows, cols, ox, oy, shape, stem):
    """The lattice numbers of one raster's data pixels, rising."""
    if not (-_HALF <= ox and ox + shape[1] < _HALF
            and -_HALF <= oy and oy + shape[0] < _HALF):
        raise ValueError(
            f"{stem} lies {max(abs(ox), abs(oy)):,} pixels from the first "
            "raster read. That is further apart than one table of "
            "points can span; load them as separate runs.")
    return ((rows.astype(np.int64, copy=False) + oy + _HALF) * _SPAN
            + (cols.astype(np.int64, copy=False) + ox + _HALF))


def _merge_keys(union, country, keys, code):
    """One more raster's pixels into the list of every pixel met so far.

    `union` holds each pixel once, rising; `country` says for each which
    country's file first held it (-1: none has yet). A pixel met before
    keeps its country - the first file that names one wins, as the first
    ROW did when the rows were one long list.
    """
    if not keys.size:
        return union, country
    if not union.size:
        return keys, np.full(keys.size, code, dtype=np.int32)
    if keys.size == union.size and np.array_equal(keys, union):
        if code >= 0:                    # the usual folder: one footprint
            country[country < 0] = code
        return union, country
    at = np.searchsorted(union, keys)
    known = np.zeros(keys.size, dtype=bool)
    inside = at < union.size
    known[inside] = union[at[inside]] == keys[inside]
    if code >= 0:
        hit = at[known]
        country[hit[country[hit] < 0]] = code
    if not known.all():
        new = ~known
        union = np.insert(union, at[new], keys[new])
        country = np.insert(country, at[new], np.int32(code))
    return union, country


def _fingerprint(keys, vals) -> str:
    """BACKLOG 558: what a raster gave the first reading - which pixels
    and what values - in 32 hex characters. The second reading must
    give the same, or the file changed between them."""
    import hashlib
    h = hashlib.blake2b(digest_size=16)
    h.update(np.ascontiguousarray(keys, dtype=np.int64).tobytes())
    h.update(np.ascontiguousarray(vals, dtype=np.float64).tobytes())
    return h.hexdigest()


def _changed(e, now):
    """BACKLOG 551, 558: the words for a raster that is not what it was
    at the first reading."""
    return ValueError(
        f"{e['stem']} changed while the folder was being read: {now}. "
        "Run again when nothing else is writing to the folder.")


def _columns_in_order(frame, cols):
    """`frame[cols]` on a fresh 0..n-1 index. When no row was dropped
    the columns are handed over as they are: `frame[cols]` and
    `reset_index` each made another copy of the whole table."""
    ix = frame.index
    if not (isinstance(ix, pd.RangeIndex) and ix.start == 0
            and ix.step == 1):
        return frame[cols].reset_index(drop=True)
    return pd.DataFrame({c: frame[c] for c in cols}, copy=False)


def load_folder(folders, compose: dict | None = None,
                keep_index: bool = False,
                convention: str | None = None,
                labels: dict[str, str] | None = None,
                pattern: str | None = None,
                sum_cohorts: bool = False,
                keep_zero: bool = False,
                year=None) -> tuple[pd.DataFrame, dict]:
    """Every raster under `folders` as ONE point table.

    labels    : explicit {filename_stem: column_name}, the manual
                override for when the names are hopeless.
    pattern   : your own regex with named groups, tried before the
                registry. This is the escape hatch when the convention
                moves on and nobody has added it to CONVENTIONS yet.
    sum_cohorts : one 'pop' column instead of one per cohort. Kept as
                separate columns by DEFAULT, because summing afterwards
                is one line and un-summing is impossible.
    keep_zero : also keep pixels that are zero in EVERY layer. Off by
                default - a pixel empty everywhere carries no
                information - but zeros in SOME layer are always kept.

    Returns (points, manifest). points has lon, lat and one column per
    label; a layer with no data at a pixel contributes 0.0 there.
    """
    # RASTERIO IS IMPORTED HERE, NOT AT THE TOP OF THE FILE.
    # BACKLOG 234. It was a module-level import, so merely IMPORTING
    # equipop.rasterfolder failed without it - and the verify line in
    # INSTALL.md does exactly that, so John's Stata install reported a
    # traceback when the install was perfectly correct. raster.py,
    # slope.py and latticejoin.py all defer it into the function that
    # reads a file; this module alone did not.
    try:
        import rasterio
    except ImportError as e:
        import sys
        if isinstance(e, ModuleNotFoundError) and e.name == "rasterio":
            raise ImportError(
                "Reading a folder of rasters needs rasterio, and this "
                f"Python cannot find it ({sys.executable}). Install it "
                "into this Python with pip install rasterio (INSTALL.md "
                "says how for QGIS, Pro and Stata).") from e
        raise ImportError(
            "Reading a folder of rasters needs rasterio. It is "
            "installed but could not be loaded in this Python "
            f"({sys.executable}): {e}") from e

    paths = _tif_paths(folders)
    if not paths:
        raise FileNotFoundError(f"No rasters found under {folders}")

    ref = None
    seen = {}
    man: dict = {"files": {}, "labels": {}, "unparsed": []}
    # BACKLOG 551. WHAT IS KEPT WHILE THE RASTERS ARE READ. Until
    # 1.70.0 every data pixel of every raster went into one long list -
    # its two lattice numbers, its label, its value, its country - and
    # the list was then turned round into one row per pixel. Measured:
    # about 160 bytes at the peak for every value, so John's folder over
    # the United Kingdom (8 December 2026: 631,008,726 values) needed
    # about 100 GB and stopped inside the turning round. The finished
    # table needs 8 bytes a value. So the rasters are now read TWICE:
    # here, to learn which pixels there are (each kept once) and to
    # check and report every file as before; and below, once the rows
    # are known, to put each raster's values straight into its column.
    union = np.empty(0, dtype=np.int64)
    country = np.empty(0, dtype=np.int32)
    countries: list = []
    plan: list = []

    for p in paths:
        stem = os.path.splitext(os.path.basename(p))[0]
        fields = parse_name(stem, convention, pattern=pattern)
        lab = (labels or {}).get(stem) or _label(stem, fields)
        # BACKLOG 567: before the raster is read, not after
        refuse_loader_names(lab, f"the raster {os.path.basename(p)!r}")
        if fields["_convention"] is None:
            man["unparsed"].append(stem)

        with rasterio.open(p) as r:
            t, nod = r.transform, r.nodata
            if ref is None:
                # THE INPUT CONTRACT, checked on the FIRST raster.
                # External review of 1.44.10, finding 4: three
                # geographic faults passed the loader. A raster with
                # NO CRS was accepted and recorded as "None"; a
                # ROTATED raster was accepted and its rotation
                # DISCARDED, giving cell centres that were simply
                # wrong - 30.000417 where the truth is 30.000500.
                # BACKLOG 277.
                if r.crs is None:
                    raise ValueError(
                        f"{stem} has NO coordinate system. EquiPop "
                        "cannot place its cells on the earth, and "
                        "guessing one would put the result somewhere "
                        "plausible and wrong. Assign a CRS - in QGIS, "
                        "Raster > Projections > Assign Projection - "
                        "and try again.")
                if abs(t.b) > 1e-12 or abs(t.d) > 1e-12:
                    raise ValueError(
                        f"{stem} is ROTATED (its transform carries "
                        f"b={t.b:g}, d={t.d:g}). EquiPop builds cell "
                        "centres from a north-up grid, so a rotated "
                        "raster would be read with its rotation "
                        "silently dropped and every coordinate would "
                        "be wrong. Warp it to north-up first - in "
                        "QGIS, Raster > Projections > Warp.")
                ref = {"a": t.a, "e": t.e, "c": t.c, "f": t.f,
                       "crs": str(r.crs), "first": stem}
            elif str(r.crs) != ref["crs"]:
                # BACKLOG 239, external review of 1.43, and a RELEASE
                # BLOCKER for worldwide work. The lattice check below
                # compares pixel size and origin - both PURE NUMBERS -
                # and says nothing about which world those numbers
                # describe. Two rasters whose transforms agree
                # numerically were merged as if they occupied the same
                # ground, and the manifest then reported ONE crs, so
                # the run's own provenance record hid it.
                # 30.0 in EPSG:4326 is a longitude in Burundi; 30.0 in
                # EPSG:3857 is thirty METRES from Greenwich. Roughly
                # 3,300 km apart, stacked into one cell, silently.
                raise ValueError(
                    f"{stem} is in {r.crs}, but the first raster read "
                    f"({ref['first']}) is in {ref['crs']}. Their pixel "
                    "coordinates are numbers in DIFFERENT WORLDS and "
                    "cannot be combined - a longitude and a Mercator "
                    "metre are not the same 30.0. Reproject them to a "
                    "common CRS first, or load them as separate runs.")
            elif abs(t.a - ref["a"]) > 1e-12 or abs(t.e - ref["e"]) > 1e-12:
                raise ValueError(
                    f"{stem}: pixel size {t.a} does not match the first "
                    f"raster's {ref['a']}. Rasters must share a lattice; "
                    "resampling here would destroy the very detail the "
                    "method exists to keep.")
            arr = r.read(1).astype("float64")

        # global lattice indices, RELATIVE to the first raster - exact
        # whenever the rasters share a lattice, which is checked below.
        ox = (t.c - ref["c"]) / ref["a"]
        oy = (t.f - ref["f"]) / ref["e"]
        if abs(ox - round(ox)) > 0.01 or abs(oy - round(oy)) > 0.01:
            raise ValueError(
                f"{stem}: its origin is {ox:.3f} pixels from the first "
                "raster's, not a whole number. These rasters do not "
                "share a lattice.")

        # ---------------------------------------------------------------
        # WHICH PIXELS ARE DATA. BACKLOG 353.
        #
        # This used to be two lines:
        #     arr = np.where(np.isfinite(arr) & (arr != nod), arr, 0.0)
        #     rows, cols = np.nonzero(arr > 0)
        # and between them they threw away two different things that
        # this module's own docstring says are different.
        #
        # ONE: "NOBODY LIVES HERE" BECAME "THIS IS THE SEA". The first
        # line turns NoData into 0.0, after which nothing can tell an
        # observed empty pixel from one outside the raster's footprint.
        # The distinction is IN THE FILE - WorldPop ships
        # nodata=-99999.0 - and dnk_f_15_2020 in the test fixture holds
        # 1,201 pixels that are observed and zero. Every one was being
        # dropped. John's case for them, which is the reason this is a
        # defect and not a preference: "if we have an instance where we
        # used to have populations some years ago, and we want to
        # compare how these places are doing now - we should have zeros
        # in the deck. Then they add nothing to reference or treatment
        # but they hold a place for results." That is HIS OWN RULE from
        # 1.22.2, which the Stata path honours through
        # _add_empty_origin_cells and which `keep_zero` claimed to
        # offer here while doing nothing at all: a pixel that is zero
        # everywhere was never created, so keep_zero=True could not
        # bring it back, and every row that did exist had a positive
        # value, so keep_zero=False dropped nothing. Both branches were
        # dead and the option was documented as working.
        #
        # TWO: `arr > 0` DISCARDS NEGATIVES WITHOUT A TRACE. Harmless
        # for a headcount, fatal for anything else - and machine 3 is
        # the documented route for climate and exposure surfaces, which
        # are routinely signed. Measured on a temperature-anomaly field
        # whose true mean is -0.005 degC: half the pixels (every
        # cooling one) vanished and the field came back reading +1.19
        # degC, warming everywhere, with no warning. A zero-floored
        # PM2.5 surface came back biased 9.9% high because its clean
        # pixels were read as absent. It also made the negative-weight
        # refusal in cells.py unreachable from this path - the guard
        # written for exactly this case, forty lines away in the same
        # package, could never fire because the negatives were gone
        # before build_cells saw them.
        #
        # So: OBSERVED is the mask, and what counts as a row is then a
        # question about zeros alone. `nod is None` is handled
        # explicitly rather than relying on `arr != None` broadcasting.
        arr, observed, rows, cols = _data_pixels(arr, nod, keep_zero)
        # SAY WHEN A RASTER IS SIGNED. Silence here is what let the
        # temperature field above come back with the wrong sign. A
        # count cannot be negative, so this is either an exposure
        # surface - fine, and now carried faithfully - or an undeclared
        # sentinel, which build_cells will refuse by name further down
        # the line. Either way the user should hear it from the loader.
        n_neg = int(np.count_nonzero(observed & (arr < 0.0)))
        if n_neg:
            print(f"[folder] NOTE: {stem} holds {n_neg:,} negative "
                  f"values (min {float(arr[observed].min()):,.4g}). "
                  "They are carried as given. A COUNT cannot be "
                  "negative, so if this is population the file is "
                  "using an undeclared no-data sentinel - declare it "
                  "with missing(), or the run will be refused when "
                  "these become a population. If it is a CHANGE or an "
                  "exposure surface, that is what this is for.")
        # BACKLOG 215, John: "the iso/country identifier should be
        # ROW and not column". Countries already stacked as rows -
        # that was right - but the country did not survive to the
        # point table at all, so it could not be selected on in
        # QGIS or Pro. It is well defined per point because
        # countries share no data pixel; kept as a small whole number
        # per pixel so that eleven million rows cost almost nothing.
        iso = fields.get("iso3") or ""
        code = -1
        if iso and rows.size:
            if iso not in countries:
                countries.append(iso)
            code = countries.index(iso)
        keys = _pixel_keys(rows, cols, int(round(ox)), int(round(oy)),
                           arr.shape, stem)
        vals = arr[rows, cols]
        union, country = _merge_keys(union, country, keys, code)
        plan.append({"path": p, "stem": stem, "label": lab,
                     "ox": int(round(ox)), "oy": int(round(oy)),
                     "at": len(plan), "pixels": int(rows.size),
                     # BACKLOG 558: the pixels and values, to be found
                     # again at the second reading
                     "print": _fingerprint(keys, vals)})
        man["files"][stem] = {"label": lab, "pixels": int(rows.size),
                              "total": float(vals.sum()),
                              "convention": fields["_convention"],
                              "iso3": fields.get("iso3")}
        seen.setdefault(lab, []).append(stem)
        print(f"[folder] {stem}: {rows.size:,} pixels, "
              f"{vals.sum():,.1f} -> column '{lab}'")
        del arr, observed, rows, cols, keys, vals

    # ONE ROW PER PIXEL, in the order the long list's turning round
    # gave them: by gx, and within one gx by gy.
    n = int(union.size)
    gy = union // _SPAN - _HALF
    gx = union % _SPAN - _HALF
    order = np.lexsort((gy, gx))
    gx, gy = gx[order], gy[order]
    row_of = np.empty(n, dtype=np.int64)
    row_of[order] = np.arange(n, dtype=np.int64)
    country = country[order]
    del order

    # A COLUMN FOR EVERY LABEL THAT HOLDS A PIXEL, in the labels' order,
    # with a real 0.0 wherever its rasters had nothing (John: KEEP THE
    # ZEROS). A label whose rasters are empty gets none, as before.
    wanted = sorted({e["label"] for e in plan if e["pixels"]})
    if len(plan) > 1:
        print(f"[folder] {n:,} points. Filling {len(wanted)} column(s): "
              "each raster is read once more.")
    data = {"gx": gx, "gy": gy}
    twice, twice_in = 0, []
    for lab in wanted:
        files = [e for e in plan if e["label"] == lab and e["pixels"]]
        col = np.zeros(n)
        # THE SAFETY NET. Two files sharing a LABEL claim to be the same
        # cohort on different ground, so they must never both hold data
        # at one pixel - if they do, a straight merge double-counts.
        # Counted for the label's own rasters only, one label at a time.
        shared = len(files) > 1
        if shared:
            times = np.zeros(n, dtype=np.int32)
            first = np.full(n, -1, dtype=np.int32)
            earliest = None
        for e in files:
            with rasterio.open(e["path"]) as r:
                arr, _, rows, cols = _data_pixels(
                    r.read(1).astype("float64"), r.nodata, keep_zero)
            if int(rows.size) != e["pixels"]:
                raise _changed(e, f"{e['pixels']:,} data pixels at "
                               f"first, {int(rows.size):,} now")
            keys = _pixel_keys(rows, cols, e["ox"], e["oy"], arr.shape,
                               e["stem"])
            vals = arr[rows, cols]
            # BACKLOG 558, the external review of 1.69.0.dev20: a count
            # is not the file. The same number of pixels in other
            # places, or other values, put a value in the wrong row -
            # silently, the manifest still saying the first total. Now
            # the pixels and values must be those of the first reading.
            if _fingerprint(keys, vals) != e["print"]:
                raise _changed(e, "its pixels or values are not those "
                               "of the first reading")
            if keys.size == n and np.array_equal(keys, union):
                at = row_of
            else:
                # and a place found by searching must be the pixel
                # itself, not where it would be put (558)
                pos = np.searchsorted(union, keys)
                inside = pos < n
                inside[inside] = union[pos[inside]] == keys[inside]
                if not inside.all():
                    raise _changed(e, f"{int((~inside).sum()):,} of its "
                                   "pixels were not there at first")
                at = row_of[pos]
                del pos, inside
            if shared:
                again = times[at] > 0
                if again.any():
                    was = int(first[at[again]].min())
                    earliest = was if earliest is None else min(earliest,
                                                                was)
                first[at[~again]] = e["at"]
                times[at] += 1
                del again
            col[at] = vals
            del arr, rows, cols, keys, at, vals
        if shared and earliest is not None:
            twice += int(times[times > 1].sum())
            twice_in.append((earliest, lab))
        data[lab] = col
    if twice:
        bad = [lab for _, lab in sorted(twice_in)][:3]
        raise ValueError(
            f"{twice:,} pixels carry data in TWO rasters sharing "
            f"a label ({', '.join(map(str, bad))}). They overlap on the "
            "same ground, so they are not different geographies and "
            "cannot simply be concatenated - give them distinct labels, "
            "or clip them first.")
    del union, row_of

    pts = pd.DataFrame(data, copy=False)
    del data
    if (country >= 0).any():
        # the country per point: categorical, because a continental
        # run is tens of millions of rows and a plain string column
        # would be hundreds of megabytes - the test that measures it
        # keeps us honest. Only the countries that hold a point are
        # categories, in their alphabetical order, as before.
        used = sorted({countries[i]
                       for i in np.unique(country[country >= 0])})
        to = np.full(len(countries) + 1, -1, dtype=np.int32)
        for i, name in enumerate(countries):
            if name in used:
                to[i] = used.index(name)
        pts["iso3"] = pd.Categorical.from_codes(to[country],
                                                categories=used)
    del country

    # COMPOSE: named sums of existing columns, e.g. "everyone under
    # five" = f_00 + f_01 + m_00 + m_01. Machine 4 needs these and so
    # will anyone building an index by hand. Done here so the sum is
    # made once, from the columns as loaded.
    apply_compose(pts, compose, "folder")

    measure_cols = measurement_columns(pts)

    # BACKLOG 353. THIS LINE WOULD HAVE UNDONE THE FIX ABOVE. It
    # dropped rows whose measures SUM to zero or less, which for a
    # headcount is the same as "zero everywhere" and for a signed
    # surface is not: a pixel holding a single -1.2 degC anomaly sums
    # negative and was deleted eight lines after being rescued. The
    # docstring has always said "pixels that are zero in EVERY layer",
    # so that is what it now asks - and a row can only be zero
    # everywhere when keep_zero let it in, which makes this a correct
    # no-op rather than one that eats data.
    if not keep_zero and measure_cols:
        some = np.zeros(len(pts), dtype=bool)
        for c in measure_cols:           # column by column: no copy of
            some |= (pts[c].to_numpy() != 0.0)        # the whole table
        if not some.all():
            pts = pts.loc[some].copy()
        del some

    pts["lon"] = ref["c"] + (pts["gx"] + 0.5) * ref["a"]
    pts["lat"] = ref["f"] + (pts["gy"] + 0.5) * ref["e"]
    front = ["lon", "lat"] + (["iso3"] if "iso3" in pts.columns else [])
    # keep_index: carry the INTEGER LATTICE INDICES out with the
    # points, so a layer snapped to the same grid joins EXACTLY rather
    # than by distance (BACKLOG 220). Off by default, because they are
    # machinery and most callers only want coordinates.
    if keep_index:
        front += ["gx", "gy"]
    cols = front + measurement_columns(pts)
    pts = _columns_in_order(pts, cols)

    if sum_cohorts:
        # NAME THE MEASUREMENTS, do not exclude the rest. This said
        # "everything except lon, lat and iso3" - and when keep_index
        # added gx and gy, THE GRID INDICES WERE ADDED TO THE
        # POPULATION. A 2x2 grid holding 10 people per cell returned
        # [10, 11, 11, 12] - 44 people instead of 40 - and on a
        # continental grid an index dwarfs the population it corrupts.
        # John reported this as BACKLOG 232 and Claude twice failed to
        # reproduce it, because he never combined sum_cohorts with
        # keep_index. Found by the external review of 1.44.10.
        # An exclusion list is a promise about every column that will
        # ever exist. `labels` is what the loader itself identified as
        # measurements, so it cannot drift.
        lab_cols = measurement_columns(pts, derived=(compose or {}))
        both = totals_overlap_parts(lab_cols)
        if both:
            raise ValueError(
                f"This folder holds TOTALS as well as their parts - "
                f"{len(both)} of them, such as {both[0]!r}, which is "
                f"exactly {both[0].replace('t_', 'f_', 1)} plus "
                f"{both[0].replace('t_', 'm_', 1)}. Adding every column "
                "together would count everybody twice. Choose one set: "
                "either keep only the t_ files, or keep only the f_ and "
                "m_ files, and point this at that folder.")
        pts["pop"] = _row_sum(pts, lab_cols)
        # KEEP WHATEVER IDENTIFIES A POINT, including the lattice
        # indices when the caller asked for them. Dropping gx and gy
        # here meant the sum option and the exact lattice join could
        # not be used together - the second half of BACKLOG 272.
        keep = [c for c in ("lon", "lat", "iso3", "gx", "gy")
                if c in pts.columns]
        pts = pts[keep + ["pop"]]

    man["labels"] = seen
    man["crs"] = ref["crs"]
    man["points"] = int(len(pts))
    print(f"[folder] {len(paths)} raster(s) -> {len(pts):,} points, "
          f"{len(man['labels'])} column(s), CRS {ref['crs']}")
    if man["unparsed"]:
        print(f"[folder] {len(man['unparsed'])} filename(s) did not match "
              "any known convention - column named from the filename. "
              "Pass labels={...} or pattern=r'...' to name them yourself.")
    return pts, man


# ------------------------------------------- or the points, already made
#: A cohort column as machine 3 writes it: sex_age_year.
_COHORT = re.compile(r"^[fmt]_\d+_\d{4}$")
_XY = (("lon", "lat"), ("EastWest", "NorthSouth"), ("x", "y"), ("X", "Y"))


def load_points(table, crs=None, compose: dict | None = None,
                **_folder_only) -> tuple[pd.DataFrame, dict]:
    """The point table machine 3 wrote, as load_folder would return it.

    v1.60.1, John: "machine 4 only takes rasters - we should make it
    possible to use the curated raster-to-point files as well". The
    folder and the points are the same people; this lets machine 4
    start from either. Machine 3 writes one point per pixel with
    EastWest/NorthSouth, iso3 and one column per cohort (f_00_2020 ...)
    - its WIDE shape. The LONG shape (cohort + population columns) is
    turned back into the wide one here.

    table : a DataFrame (or anything DataFrame() takes) with the
            coordinates as lon/lat, EastWest/NorthSouth or x/y
    crs   : the coordinates' CRS, e.g. 'EPSG:4326' - machine 3 writes
            the rasters' own. None is taken as EPSG:4326 when the
            numbers look like degrees, and refused otherwise.
    Columns that are not coordinates, iso3 or cohorts (an OBJECTID, a
    joined field) are left out, and the run says which.
    """
    # a door that read only the fields it needs names the rest here
    dropped = [str(c) for c in
               (getattr(table, "attrs", None) or {}).get("fields_not_used",
                                                          [])]
    df = pd.DataFrame(table)
    if not len(df):
        raise ValueError("The point table is empty - no points to read.")
    if {"cohort", "population"} <= set(df.columns):
        # machine 3's LONG shape: one row per point per cohort. A point
        # is its coordinates (and its country) and nothing else: a
        # field that differs row by row - an OBJECTID, a FID - would
        # otherwise keep every row a point of its own.
        keys = [c for pair in _XY for c in pair if c in df.columns]
        if "iso3" in df.columns:
            df = df.assign(iso3=df["iso3"].astype(str))
            keys.append("iso3")
        # named BEFORE the pivot drops them (review of 1.60.1, P3)
        dropped += [str(c) for c in df.columns
                    if c not in keys + ["cohort", "population"]]
        _check_counts(df, ["population"], by="cohort")
        df = df.assign(population=_as_numbers(df["population"]))
        # min_count=1 keeps a blank a blank, so it is counted below
        # with the cohorts no row was given for at all
        df = (df.groupby(keys + ["cohort"], sort=False, dropna=False,
                         observed=True)["population"].sum(min_count=1)
              .unstack("cohort").reset_index())
        df.columns.name = None
        print(f"[points] the LONG shape - turned back into one column "
              f"per cohort, {len(df):,} points")
    for xs, ys in _XY:
        if xs in df.columns and ys in df.columns:
            break
    else:
        raise ValueError(
            "The point table has no coordinates EquiPop recognises - "
            "it looks for EastWest and NorthSouth (what machine 3 "
            "writes), lon and lat, or x and y. Fields here: "
            + ", ".join(map(str, list(df.columns)[:12])))
    cohorts = [c for c in df.columns if _COHORT.match(str(c))]
    if not cohorts:
        raise ValueError(
            "The point table has no cohort fields - machine 4 needs "
            "columns named like f_15_2020 (sex_age_year), which is what "
            "machine 3 writes from an age-and-sex folder. A table made "
            "with 'Add all cohorts into one population' holds only "
            "'pop', and an index cannot be read from that.")
    x = pd.to_numeric(df[xs], errors="coerce").to_numpy(float)
    y = pd.to_numeric(df[ys], errors="coerce").to_numpy(float)
    if crs is None:
        # ONLY NAMES THAT PROMISE DEGREES ARE READ AS DEGREES (review
        # of 1.60.1, P2): lon/lat say so, and EastWest/NorthSouth are
        # what machine 3 writes from WorldPop, whose rasters are
        # degrees. Plain x/y promise nothing - a local grid near its
        # origin fits inside +-180/+-90 too - so they need a CRS.
        if (xs, ys) not in (("lon", "lat"), ("EastWest", "NorthSouth")):
            raise ValueError(
                f"The point table's coordinates are '{xs}' and '{ys}', "
                "and no coordinate system came with them - those names "
                "do not say whether they are degrees or metres. Give "
                "the coordinate system, or use the feature class or "
                "layer machine 3 wrote, which carries one.")
        if (np.nanmax(np.abs(x)) <= 180) and (np.nanmax(np.abs(y)) <= 90):
            crs = "EPSG:4326"
            print("[points] no coordinate system given; the coordinates "
                  "are within +-180/+-90, so they are read as degrees "
                  "(EPSG:4326)")
        else:
            raise ValueError(
                "The point table's coordinates are not degrees and no "
                "coordinate system came with them. Use the feature "
                "class or layer machine 3 wrote, which carries one.")
    keep = np.isfinite(x) & np.isfinite(y)
    if not keep.all():
        print(f"[points] {int((~keep).sum()):,} point(s) without "
              "coordinates left out")
        df = df.loc[keep].reset_index(drop=True)
        x, y = x[keep], y[keep]
    pts = pd.DataFrame({"lon": x, "lat": y})
    if "iso3" in df.columns:
        pts["iso3"] = (df["iso3"].astype(str).str.lower()
                       .replace({"nan": "", "none": ""})
                       .astype("category").to_numpy())
    # A COUNT OF PEOPLE IS A NUMBER, NOT BELOW NOTHING (review of
    # 1.60.1, P1). This coerced every cohort and filled the failures
    # with 0, so text, a negative and a blank all became nobody
    # without a word. Text, negatives and infinities are refused, by
    # field. A BLANK IS NOBODY - John, 18 October: "zero is our way -
    # also because what is missing in some column (year or cohort)
    # will be needed when compared later" - but it is counted, said
    # per field, and kept in the record.
    _check_counts(df, cohorts)
    blanks = {}
    for c in cohorts:
        v = _as_numbers(df[c])
        n = int(v.isna().sum())
        if n:
            blanks[str(c)] = n
        pts[c] = v.fillna(0.0).to_numpy(float)
    if blanks:
        top = sorted(blanks.items(), key=lambda kv: -kv[1])
        print(f"[points] BLANKS COUNTED AS NOBODY (0) in "
              f"{len(blanks)} cohort field(s): "
              + ", ".join(f"{c} {n:,}" for c, n in top[:8])
              + (" ..." if len(top) > 8 else "")
              + f" (of {len(pts):,} points). A blank is read as no "
              "people of that cohort there.")
    other = dropped + [str(c) for c in df.columns
                       if c not in (xs, ys, "iso3") and c not in cohorts]
    apply_compose(pts, compose, "points")
    man = {"files": {}, "labels": list(cohorts), "crs": crs,
           "points": int(len(pts)), "unparsed": [], "source": "points",
           "blanks_as_zero": blanks, "fields_not_used": other}
    print(f"[points] {len(pts):,} points, {len(cohorts)} cohort "
          f"column(s), CRS {crs}"
          + (f"; other fields not used: {', '.join(other[:8])}"
             + (" ..." if len(other) > 8 else "") if other else ""))
    return pts, man


def _read_counts(col):
    """(numbers, blank, text): a column as floats with blanks (None,
    NaN, '' or spaces) as NaN, and which rows were blank and which were
    text. A numeric column - every field machine 3 writes - takes the
    fast road: no row of it can be text."""
    if pd.api.types.is_numeric_dtype(col.dtype) \
            and not pd.api.types.is_bool_dtype(col.dtype):
        v = col.astype(float)
        blank = v.isna()
        return v, blank, pd.Series(False, index=col.index)
    blank = col.isna() | col.astype(str).str.strip().eq("")
    v = pd.to_numeric(col.where(~blank, None), errors="coerce") \
        .astype(float)
    return v, blank, v.isna() & ~blank


def _as_numbers(col):
    return _read_counts(col)[0]


def _check_counts(df, cols, by=None):
    """Refuse values that cannot be counts of people, naming each field
    (or, in the long shape, each cohort) and how many."""
    faults = []
    for c in cols:
        v, _blank, text = _read_counts(df[c])
        neg = v < 0
        inf = np.isinf(v.to_numpy(float))
        for mask, what in ((text, "not a number"), (neg, "negative"),
                           (pd.Series(inf, index=v.index), "infinite")):
            if not mask.any():
                continue
            groups = (df.loc[mask, by].astype(str).value_counts()
                      if by else pd.Series({str(c): int(mask.sum())}))
            for name, n in groups.items():
                eg = df.loc[mask & ((df[by].astype(str) == name) if by
                                    else True), c].iloc[0]
                faults.append(f"{name}: {int(n):,} {what} (e.g. {eg!r})")
    if faults:
        raise ValueError(
            "The point table has values that cannot be counts of people "
            "- " + "; ".join(faults[:10])
            + (f"; and {len(faults) - 10} more" if len(faults) > 10
               else "")
            + ". A blank is read as nobody; these are not. Correct them "
            "in the layer and run again.")


def load_source(folders=None, points=None, points_crs=None,
                compose=None, **kw):
    """A folder of rasters, or the points machine 3 made from one."""
    if points is not None:
        return load_points(points, points_crs, compose=compose)
    return load_folder(folders, compose=compose, **kw)


# ------------------------------------------------------- to the engine
def _warn_aliasing(pts, unit_size, say=print):
    """Say so when the analysis grid beats against the source lattice."""
    import math

    if len(pts) < 2 or unit_size is None or unit_size <= 0:
        return
    lon = pts["lon"].to_numpy(dtype=float)
    lat = pts["lat"].to_numpy(dtype=float)
    step = np.unique(np.round(np.diff(np.unique(np.round(lon, 9))), 9))
    step = step[step > 0]
    if not step.size:
        return
    deg = float(step.min())
    if deg > 5.0:                       # already metres, not degrees
        src = deg
    else:
        mid = float(np.nanmedian(lat))
        src = deg * math.pi / 180 * 6378137.0 * math.cos(math.radians(mid))
    if src <= 0:
        return

    ratio = unit_size / src
    if ratio < 0.999:
        return                          # finer than the source: no merging
    frac = ratio - math.floor(ratio)
    if frac < 0.02 or frac > 0.98:
        return                          # a whole number of sources per cell
    swing = 1.0 / math.floor(ratio)
    if swing < 0.25:
        return                          # 10 or 11 per cell: not visible
    beat = src / min(frac, 1 - frac)
    say(f"[folder] WARNING: the source pixels are about {src:.0f} m "
        f"here and the analysis grid is {unit_size:g} m, so most cells "
        f"take {math.floor(ratio):.0f} source pixel(s) and some take "
        f"{math.floor(ratio)+1:.0f}. Those cells hold about "
        f"{swing*100:.0f}% more people, which shows as REGULAR BANDS "
        f"in Dist_k roughly every {beat/1000:.1f} km. It is an artefact "
        "of the re-binning, not of the data. Set the cell size to the "
        f"source spacing or finer - {src:.0f} m or less - and it goes "
        "away.")


def to_long(pts, value_name="population", key_name="cohort"):
    """A wide point table as one row per point per cohort.

    John: "I would assume we should have one column for the population,
    and possibly indicators of iso-code and treatment belonging - and
    not a wide dataset ... it would be good to have the option of
    making the dataset wide or long."

    Long is the tidier shape and the right one to look at. It is the
    WRONG one at continental scale: a wide table of 11.5 million
    points and 60 cohorts becomes 690 MILLION ROWS, which is why wide
    is what the analysis runs on. Offered as a choice, not a default.
    """
    keep = [c for c in ("lon", "lat", "iso3", "gx", "gy")
            if c in pts.columns]
    value_cols = [c for c in pts.columns if c not in keep]
    if not value_cols:
        return pts.copy()
    out = pts.melt(id_vars=keep, value_vars=value_cols,
                   var_name=key_name, value_name=value_name)
    return out.sort_values(keep[:2] + [key_name]).reset_index(drop=True)


def folder_to_cells(folders, weight: str | None = None,
                    compose: dict | None = None,
                    points=None, points_crs=None,
                    unit_size: float = 100.0,
                    epsg: int | None = None,
                    groups: list[str] | None = None,
                    **kw):
    """A folder of rasters straight to a CellData, ready for bigrun.

    BACKLOG 38. `bigrun` has been built and regression-tested since
    v1.16.8 and has never been reachable from the raster path - it
    could only be driven by hand-assembling a CellData. This is the
    wire.

    weight : the column holding PEOPLE. Defaults to the only value
             column when there is one, and refuses to guess otherwise.
    groups : cohort columns to carry as TREATMENT groups, so the run
             returns their share of each neighbourhood. They are
             weighted counts of people, which is what treat() means.
    epsg   : force a projection. Otherwise suggest_projection() picks
             one and its warnings are printed rather than swallowed.

    Returns (CellData, manifest). The manifest gains 'projection'.
    """
    from .cells import build_cells
    from .projection import suggest_projection

    # points= : the table machine 3 wrote, instead of the folder
    # (v1.60.1) - the same people, so everything below is unchanged.
    pts, man = load_source(folders, points, points_crs, compose=compose,
                           **kw)
    # `year` names WHICH YEAR IS BEING ANALYSED. It does not filter
    # the columns loaded - every year stays available - it confines
    # the REFERENCE POPULATION below, so a run of 2020 gives the same
    # answer whether or not 2030 is also on disk (BACKLOG 273).
    # BACKLOG 354. THE STALE FOURTH COPY LIVED HERE, and this is the
    # one function that INFERS THE WEIGHT - so the copy nobody updated
    # was the copy that decides whether a run happens at all. With
    # keep_index=True it counted gx and gy as population columns and
    # refused a single-cohort folder: "this folder holds 3 population
    # columns", two of them grid indices, presented to the user as
    # people. One rule now, in measurement_columns().
    derived = tuple(compose or {})
    value_cols = measurement_columns(pts, derived=derived)

    asked = weight
    automatic = cannot = None
    if weight is None and len(value_cols) > 1:
        word, why = infer_everybody(
            value_cols, year=normalise_year(kw.get("year")),
            stems=list((man.get("files") or {})))
        if word:
            automatic, weight = why, word
            print(f"[folder] No population was named, so EVERYBODY - "
                  f"weight='{word}': {why}. To count another population, "
                  "name it in 'Which people define the neighbourhood'.")
        else:
            cannot = why
    picked_for_record = None
    people = None          # the summed population, when it is a sum

    # WEIGHT MAY BE A WORD (John, on his real download): "it asks for
    # the population, but all are populations". With sixty cohorts
    # there is no single column holding the people - the population is
    # their SUM, and which sum depends on which slices you have.
    #   'total'  sum the t_ columns   - ages are disjoint, so this is
    #                                   everybody, counted once
    #   'sexes'  sum the f_ and m_    - the same people by the other
    #                                   route
    # Mixing the two would double-count and is refused below.
    if isinstance(weight, str) and weight.lower() in ("total", "sexes"):
        want = "t_" if weight.lower() == "total" else ("f_", "m_")
        picked = [c for c in value_cols if c.startswith(want)]
        # A SELECTED YEAR MUST CONFINE THE REFERENCE POPULATION.
        # This summed the f_ and m_ columns of EVERY YEAR in the
        # folder, so analysing 2020 gave a different answer once 2030
        # had also been downloaded - the neighbourhood was drawn
        # through twice as many people. Measured by the external
        # review of 1.44.10: the reference population doubled and
        # radii moved by up to 55 m, with the selected year's data
        # unchanged. A result that depends on which OTHER files are
        # present is not reproducible (BACKLOG 273).
        # BACKLOG 355, two faults in four lines. The comparison was
        # against `str(year)`, so a FLOAT year matched nothing; and
        # `if same_year:` then fell back to KEEPING EVERY YEAR, with no
        # message - which is the exact non-reproducible behaviour the
        # paragraph above says 273 fixed, reachable by passing 2020.0
        # instead of 2020. Measured: 29,685 people became 59,369.
        # A year that matches nothing is now an ERROR naming the years
        # that do exist, because asking for a year the folder does not
        # carry is a question with no right answer, not a reason to
        # answer a different question.
        year = normalise_year(kw.get("year"))
        if year is not None:
            same_year = [c for c in picked
                         if c.rsplit("_", 1)[-1] == year]
            if not same_year:
                have = sorted({c.rsplit("_", 1)[-1] for c in picked})
                raise ValueError(
                    f"No {weight} column carries the year {year}. This "
                    f"folder has {', '.join(have)}. Asking for a year "
                    "that is not here would otherwise be answered by "
                    "summing EVERY year, which is a different "
                    "question.")
            dropped = len(picked) - len(same_year)
            picked = same_year
            if dropped:
                print(f"[folder] weight confined to {year}: "
                      f"{dropped} column(s) from other years left "
                      "out of the reference population")
        if not picked:
            raise ValueError(
                f"No {weight} columns here. Found: {value_cols[:6]}"
                f"{' ...' if len(value_cols) > 6 else ''}")
        # BACKLOG 567: kept BESIDE the table of measures, not written
        # into it as a column called _people - a raster of that name
        # would have been written over. "_people" stays the name in
        # the record of the run.
        people = _row_sum(pts, picked)
        print(f"[folder] weight '{weight}' = the sum of {len(picked)} "
              f"columns, {people.sum():,.0f} people")
        picked_for_record = (weight.lower(), list(picked))
        weight = "_people"
    elif weight is None:
        if len(value_cols) != 1:
            # THE CHOICES THIS FOLDER CAN TAKE, not the choices some
            # folder could. v1.59.1, John in Pro: a folder fetched by
            # 5a holds f_ and m_ only - the t_ layers are sums, left
            # out by default - and this message offered 'total', which
            # would then have been refused for want of t_ files.
            has_t = any(c.startswith("t_") for c in value_cols)
            has_fm = (any(c.startswith("f_") for c in value_cols)
                      and any(c.startswith("m_") for c in value_cols))
            opts = []
            if has_t:
                opts.append("  weight='total'  - everybody, summed from "
                            "the t_ columns (ages do not overlap, so "
                            "nobody is counted twice)")
            if has_fm:
                opts.append("  weight='sexes'  - everybody, summed from "
                            "the f_ and m_ columns"
                            + (" instead" if has_t else
                               " (this folder has no t_ files, so this "
                               "is the way to say everybody)"))
            opts.append(f"  weight='{value_cols[0]}'  - or name one "
                        "column, to make that cohort the population")
            raise ValueError(
                "Which people should define the neighbourhood? This "
                f"folder holds {len(value_cols)} population columns and "
                "k is a number of PEOPLE, so something has to say which "
                "ones"
                + (f" - and it cannot be taken as everybody, because "
                   f"{cannot}" if cannot else "")
                + ". In QGIS or ArcGIS Pro, type the word into the box "
                "'Which people define the neighbourhood' (under "
                "Advanced); from Python, pass weight=.\n"
                + "\n".join(opts) + "\n"
                f"Columns found: {', '.join(value_cols[:8])}"
                f"{' ...' if len(value_cols) > 8 else ''}")
        weight = value_cols[0]

    # ALIASING BETWEEN THE SOURCE LATTICE AND THE ANALYSIS GRID.
    # John's stripes. WorldPop "1 km" is 30 arc-seconds, which at 2 S
    # is 927 m - NOT 1000. Binning a 927 m lattice onto a 1000 m grid
    # gives most cells ONE source pixel and every thirteenth TWO, so
    # those cells hold twice the population of their neighbours. Dist_k
    # is driven by local density, so the doubles appear as regular
    # bands of shorter distances - a moire visible right across a
    # continent, and neither a data fault nor an arithmetic one.
    # WORST WHEN unit IS JUST ABOVE THE SOURCE SPACING, because the
    # count then alternates between 1 and 2 - a 100% density swing. At
    # unit = 10x the source it is 10 or 11, a 10% swing, invisible.
    _warn_aliasing(pts, unit_size, say=print)

    # IS THE FOLDER ALREADY PROJECTED? suggest_projection reads lon
    # and lat as DEGREES and refuses anything beyond +/-90 - right
    # for WorldPop, wrong for a folder already in metres, such as
    # GHSL's Mollweide or any UTM set. Those need no advice and no
    # transform (BACKLOG 277, review finding 4).
    from pyproj import CRS as _CRS
    _src = man.get("crs") or "EPSG:4326"
    try:
        _projected = _CRS.from_user_input(_src).is_projected
    except Exception:                               # pragma: no cover
        _projected = False

    if _projected:
        _here = _CRS.from_user_input(_src).to_epsg()
        adv = None
        if not epsg and _here is None:
            # A PROJECTION WITH NO EPSG CODE (v1.60.2, external review
            # of 1.60.1, P1): a custom transverse Mercator, a QGIS
            # USER: system, a projection only Esri's WKT describes.
            # This took to_epsg()'s None as the target and failed
            # with "Invalid projection: EPSG:None" - for a point layer
            # and for a folder alike. The outputs and every door speak
            # EPSG codes, so such data is reprojected into the
            # suggested projection, exactly as data in degrees is.
            from pyproj import Transformer as _T
            _g = _T.from_crs(_src, "EPSG:4326", always_xy=True)
            _lon, _lat = _g.transform(pts["lon"].to_numpy(float),
                                      pts["lat"].to_numpy(float))
            adv = suggest_projection(pd.DataFrame({"lon": _lon,
                                                   "lat": _lat}))
            print(f"[folder] the coordinates are in a projection with "
                  f"no EPSG code ({_CRS.from_user_input(_src).name}); "
                  "they are reprojected into the suggested one below. "
                  "Choose another in the projection box if you prefer.")
        else:
            epsg = int(epsg) if epsg else _here
            _what = _src if _here else _CRS.from_user_input(_src).name
            print(f"[folder] already projected ({_what}); "
                  + (f"reprojecting to EPSG:{epsg}" if epsg != _here
                     else "no reprojection needed"))
    else:
        adv = suggest_projection(pts)
    if adv is not None:
        if epsg is None:
            epsg = adv.epsg
        print(f"[folder] projection: EPSG:{epsg} - {adv.name}")
        print(f"[folder]   {adv.rationale}")
        for w in adv.warnings:
            print(f"[folder]   WARNING: {w}")
    if adv is not None and adv.tiled_run_recommended:
        print("[folder]   this extent wants a TILED run: see "
              "equipop.bigrun.run_knn_counts_tiled")

    from pyproj import Transformer
    # REPROJECT FROM THE FOLDER'S OWN CRS, not from an assumption.
    # This said EPSG:4326 always, so a folder of PROJECTED rasters -
    # GHSL's Mollweide, or any UTM set - had its metres read as
    # degrees and every coordinate landed in the wrong place. The
    # loader knows the CRS; it was simply not asked (BACKLOG 277,
    # external review finding 4).
    src = man.get("crs") or "EPSG:4326"
    tr = Transformer.from_crs(src, f"EPSG:{epsg}", always_xy=True)
    x, y = tr.transform(pts["lon"].to_numpy(), pts["lat"].to_numpy())

    # A GROUP COLUMN IS MULTIPLIED BY THE WEIGHT inside build_cells
    # (cells.py: bsums = sum(g[v] * w)), because a group is normally a
    # 0/1 marker and the weight turns it into people. A COMPOSED GROUP
    # IS ALREADY A HEADCOUNT, so handing it over as it stands would
    # multiply children by the total population. Convert to the share
    # of the weight, which the multiplication then turns back into the
    # count it started as.
    # BACKLOG 356. `gname != weight` SKIPPED THE CONVERSION, and the
    # right answer in that case is a share of 1.0 - the group IS the
    # population - not the raw headcount. Left raw, build_cells
    # computes sum(v * w) = THE SUM OF SQUARES of the population, and
    # the reported share came out between 0.0002 and 3.27 where the
    # truth is 1.0 everywhere. A share of 327% is not a number anybody
    # reads as a loader bug. The natural way in is a single-cohort
    # folder where the user names that cohort as the treatment, or
    # weight='total' with groups=['t_15_2026'].
    #
    # BACKLOG 567 (review of 1.71.0.dev8, its D1). THE POPULATION AND
    # THE GROUPS SHARED ONE TABLE, AND THE LOOP WROTE INTO IT. When a
    # group WAS the weight, its column was set to 1.0 - and that same
    # column was then handed to build_cells as the population. People
    # became pixels. Run here on the project's own WorldPop fixtures,
    # unit 1,000 m, EPSG:32735:
    #     no group asked for:      91,254.7361 people in 3,162 cells,
    #                              median Dist_100 945.04 m;
    #     groups=["f_15_2020"]:    267,632 "people" in the same cells,
    #                              median Dist_100 586.14 m.
    # And on two points of population (10, 20) with a second cohort
    # (1, 2): the total went from 30 to 2; the second cohort came out
    # as (1, 2) or as (0.1, 0.1) by the ORDER of the two names, since
    # the later one was divided by a population that had become 1;
    # and a name given twice was divided twice - (0.1, 0.1) again.
    # The test that pinned 356 looked at the ratio, which is 1 either
    # way.
    #
    # So: THE POPULATION IS READ ONCE, here, before any share is made,
    # and nothing below writes to it. The shares go into a table of
    # their own, which holds the function's three columns under the
    # engine's names - _x, _y, _w - and the groups under theirs. The
    # folder's table of measures is not written to at all: a measure
    # called _x or _y is no longer written over by the coordinates
    # (565 left that here), and one called _people no longer by the
    # sum.
    import numpy as _np
    from .cells import refuse_engine_names

    if isinstance(groups, str):
        groups = [groups]            # one name is one group, not letters
    asked_groups = [str(g) for g in (groups or [])]
    groups = list(dict.fromkeys(asked_groups))
    for gname in groups:
        if gname not in pts.columns:
            raise ValueError(
                f"groups names {gname!r}, which this folder does not "
                f"have. It holds: {measurement_columns(pts)[:8]}"
                f"{' ...' if len(measurement_columns(pts)) > 8 else ''}")
    # the names of the table below - a group cannot have one of them
    refuse_engine_names(groups, "a group")
    for gname in groups:
        times = asked_groups.count(gname)
        if times > 1:
            # counted once, and said - John, 1 January 2027
            print(f"[folder] group '{gname}' was named {times} times; "
                  "it is counted once")

    # the population: the sum made above, or the one column named
    # (a copy: it is this function's from here on)
    w = _np.array(people if people is not None else pts[weight],
                  dtype=float)
    table = pd.DataFrame({"_x": _np.asarray(x, dtype=float),
                          "_y": _np.asarray(y, dtype=float),
                          "_w": w})
    for gname in groups:
        if people is None and gname == weight:
            table[gname] = 1.0
            print(f"[folder] group '{gname}' IS the reference "
                  "population, so its share is 1.0 everywhere")
            continue
        table[gname] = _np.where(
            w > 0, pts[gname].to_numpy(dtype=float) / w, 0.0)

    cd = build_cells(table, "_x", "_y", unit_size=unit_size,
                     binary_vars=groups or None, weights="_w")
    man["projection"] = {
        "epsg": int(epsg) if epsg else None,
        "name": adv.name if adv is not None else str(_src),
        "warnings": list(adv.warnings) if adv is not None else []}
    man["weight_column"] = weight
    # WHO k COUNTED, in the record of the run as well as in its log
    # (v1.59.2): above all when nobody named them.
    word, cols = picked_for_record or (weight, [weight])
    man["reference_population"] = {
        "weight": word, "columns": cols,
        "chosen": ("automatically" if automatic else
                   "as asked" if asked is not None else
                   "the only population column"),
        "why": automatic}
    print(f"[folder] {len(pts):,} points -> {len(cd):,} cells of "
          f"{unit_size:g} m, holding {cd.n.sum():,.1f} people")
    return cd, man
