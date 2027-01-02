# -*- coding: utf-8 -*-
"""
EquiPop.pyt - EquiPop for ArcGIS Pro. Python 3 / Pro only.

THE DISCIPLINE (same as the Stata bridge): this file is GLUE ONLY.
Every computation lives in the pip-installed `equipop` package, where
the automatic test suite guards it; the toolbox merely moves arrays
between ArcGIS and the package. The glue itself is validated against
a simulated arcpy before every release.

Install (once): ArcGIS Pro -> Package Manager -> clone the default
environment, activate the clone, then in its Python Command Prompt:
    pip install equipop
Add this .pyt to any project via Catalog -> Toolboxes -> Add Toolbox.
Full walk-through in ARCGIS_GUIDE.md next to this file.

Tools:
  1 Counts & Shares  - k / radius neighbourhoods, group shares,
                       decay; barriers (point/line/polygon/raster/
                       table) and DEM as DISTANCE INGREDIENTS
  2 Value Statistics - selectable statistics of numeric fields
                       among the k nearest PERSONS (full-population
                       aware)

v1.18 SHARED CORE: the parts every door needs - the help text, the
forwarding of the package's printed voice into the pane, the result
column names, and the coordinate rules - moved into the package
(equipop.doors) so the QGIS, R and SPSS doors inherit them instead
of rebuilding them. This file kept its behaviour exactly; it now
calls the shared versions. It declares _CONTRACT below: if the
installed package outgrows it, the door says so and names the fix.
The package is still imported LAZILY, inside functions, so the
toolbox opens in Pro even when equipop is not installed.

v1.16 GIS INPUT REWORK: both machines share one loader. Spatial
inputs are read FROM GEOMETRY (no X/Y attribute columns needed,
ever); plain tables get guessed-but-overridable X and Y fields;
degree CRS refused loudly; line/polygon/raster barriers map to every
grid cell they genuinely touch. Results append to point layers as
row-aligned double fields (Null where coordinates are missing);
table inputs write a NEW output table.
"""

import contextlib
import os
import re
import time

import numpy as np

import arcpy

# The shared core this toolbox was built against (equipop.doors).
# If the package is upgraded past it, the door says so and names the
# fix instead of failing somewhere obscure.
_CONTRACT = 1
_MISSING = (
    "The EquiPop Python package is not installed in this ArcGIS Pro "
    "environment. Clone the default environment (Package Manager), "
    "activate the clone, and in its Python Command Prompt run:  "
    "pip install equipop")


def _too_old(found):
    return (
        f"This toolbox needs EquiPop 1.18.0 or later, but the package "
        f"installed in this ArcGIS Pro environment is {found}, which "
        "has no equipop.doors module. The toolbox files were replaced "
        "and the package was not. In the Python Command Prompt of "
        "this environment run:  pip install --upgrade equipop  "
        "then close and reopen ArcGIS Pro.")


def _doors(strict=True):
    """The shared core, or a loud refusal. Imported lazily on
    purpose: the toolbox must still OPEN in Pro when the package is
    absent, so that the dialogs can explain themselves rather than
    the toolbox simply failing to appear.

    The two ways this goes wrong are told apart, because they have
    different fixes and the wrong message sends people hunting: the
    package may be missing entirely, or it may be present but older
    than this toolbox - the likely case, since the package is
    upgraded by pip while the toolbox files are replaced by hand."""
    try:
        import equipop.doors as D
    except Exception:
        try:
            import equipop
            found = getattr(equipop, "__version__", "of unknown version")
        except Exception:
            found = None
        if strict:
            raise arcpy.ExecuteError(
                _MISSING if found is None else _too_old(found))
        return None
    if not getattr(_doors, "_checked", False):
        try:
            D.require(_CONTRACT,
                      door="this EquiPop toolbox (EquiPop.pyt)",
                      files="EquiPop.pyt and its two .pyt.xml files")
        except D.DoorError as e:
            if strict:
                raise arcpy.ExecuteError(str(e))
            return None
        _doors._checked = True
    return D


def _channel(messages):
    from equipop.doors.report import Channel
    return Channel.from_arcpy(messages)


def _speaking(messages):
    """Everything the package prints inside this block reaches Pro's
    message pane, line by line (v1.16.4: a 94-minute run was
    completely silent)."""
    from equipop.doors.report import speaking
    _doors()
    return speaking(_channel(messages))


def _hms(sec):
    from equipop.doors.report import hms
    return hms(sec)


def _stage(messages, label, store=None):
    """Time one stage and report it, so a long run says WHERE the
    time went instead of only how long it took in total. The stage is
    also the running note's next step (BACKLOG 535)."""
    from equipop.doors.report import stage
    _note_step(label)
    return stage(_channel(messages), label, store)


# ------------------------------------------------ the running note
# BACKLOG 535. John, 3 December 2026: a second run of tool 1b, on
# hexagons with two count fields, ended in Pro's own "Application has
# stopped working" - "this should be made into a message not a crash".
# Python cannot catch Pro dying: the run's own messages die with it,
# and nothing said where. So every run keeps a small note while it
# runs - what it is, each step it reaches, and (faulthandler) the
# Python line Pro was on if Pro stops - and closes it with "finished".
# A note without "finished" is a run Pro stopped, and the NEXT run
# says so in its messages: the crash becomes a message one run late.
# One note per Pro (its process number in the name), so two Pros open
# at once never read each other's run as stopped.

#: The last line of a note whose run ended - well, or with an error
#: message, which is a message and not a crash.
_FINISHED = "finished"

#: The note of the run going on now: its open file, or None.
_NOTE = {"file": None}


def _note_dir():
    """Where the notes are: EQUIPOP_PRO_NOTES if set, else beside
    EquiPop's own settings - %APPDATA%\\EquiPop, where tool 0 keeps
    settings.json - else in the temporary folder."""
    d = os.environ.get("EQUIPOP_PRO_NOTES")
    if d:
        return d
    base = os.environ.get("APPDATA")
    if not base:
        import tempfile
        base = tempfile.gettempdir()
    return os.path.join(base, "EquiPop")


def _note_path():
    """This Pro's note."""
    return os.path.join(_note_dir(), f"pro_run_note_{os.getpid()}.txt")


def _note_step(text):
    """One line in the running note; the last one is where the run was
    when Pro stopped. Never raises."""
    f = _NOTE.get("file")
    if f is None:
        return
    try:
        f.write(f"{time.strftime('%H:%M:%S')} step: {text}\n")
        f.flush()
    except Exception:                                # pragma: no cover
        pass


def _say_stopped_runs(folder, messages):
    """Each note a run left without "finished": Pro stopped during that
    run. Say what it was doing, keep the note as pro_stopped_run.txt,
    and go on - it is history, not this run. A finished note of an
    earlier Pro is removed. A note still held open is a run going on in
    another Pro, which Windows will not let anyone move: left alone."""
    import glob
    for path in sorted(glob.glob(os.path.join(folder,
                                              "pro_run_note_*.txt"))):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:                              # pragma: no cover
            continue
        if any(ln.startswith(_FINISHED) for ln in lines):
            try:
                os.remove(path)
            except OSError:                          # pragma: no cover
                pass
            continue
        kept = os.path.join(folder, "pro_stopped_run.txt")
        try:
            os.replace(path, kept)
        except OSError:
            continue
        if lines:
            messages.addWarningMessage(_stopped_text(lines, kept))


def _stopped_text(lines, kept):
    """What a stopped run's note says, as one warning."""
    what = lines[0].split("ArcGIS Pro: ", 1)[-1]
    steps = [ln.split(" step: ", 1)[1] for ln in lines if " step: " in ln]
    text = (f"The last EquiPop run in ArcGIS Pro did not finish: Pro "
            f"itself stopped while it ran ({what}). Its last step: "
            f"{steps[-1] if steps else 'none was reached'}.")
    # faulthandler's own lines: "Fatal Python error: ..." or "Windows
    # fatal exception: ...", then each thread, the one that failed
    # headed "Current thread", its innermost call first
    fatal = [i for i, ln in enumerate(lines) if i > 0
             and " step: " not in ln and "fatal" in ln.lower()]
    if fatal:
        rest = lines[fatal[0]:]
        cur = [i for i, ln in enumerate(rest)
               if ln.startswith("Current thread")]
        frames = []
        for ln in rest[cur[0] + 1 if cur else 1:]:
            if not ln.strip() or ln.startswith(("Thread ", "Extension")):
                if frames:
                    break
                continue
            if ln.strip().startswith('File "'):
                frames.append(ln.strip())
        ours = [ln for ln in frames
                if "EquiPop.pyt" in ln or "equipop" in ln.lower()]
        where = frames[:1] + [ln for ln in ours[:1] if ln not in frames[:1]]
        text += (f" {lines[fatal[0]].strip()}"
                 + (" at " + "; called from ".join(where) if where else "")
                 + ".")
    return (text + f" The note is kept as {kept} - send it with a "
            "report. This run is not affected.")


class _run_note:
    """BACKLOG 535: the running note around one tool's run. Never stops
    a run: a note that cannot be written is simply not kept."""

    def __init__(self, label, messages):
        self.label, self.messages = label, messages
        self.file, self.armed, self.was = None, False, False

    def __enter__(self):
        if _NOTE.get("file") is not None:     # a tool run inside a run
            return self
        path = _note_path()
        try:
            _say_stopped_runs(os.path.dirname(path), self.messages)
        except Exception:                            # pragma: no cover
            pass
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            f = open(path, "w", encoding="utf-8")
            f.write(f"EquiPop toolbox {TOOLBOX_VERSION} in ArcGIS Pro: "
                    f"{self.label}, started "
                    f"{time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.flush()
        except Exception:
            return self
        self.file = _NOTE["file"] = f
        try:
            import faulthandler
            self.was = faulthandler.is_enabled()
            faulthandler.enable(file=f, all_threads=True)
            self.armed = True
        except Exception:                            # pragma: no cover
            pass
        return self

    def __exit__(self, *exc):
        if self.file is None:
            return False
        if self.armed:
            try:
                import faulthandler
                import sys
                faulthandler.disable()
                if self.was and sys.__stderr__ is not None:
                    faulthandler.enable(file=sys.__stderr__,
                                        all_threads=True)
            except Exception:                        # pragma: no cover
                pass
        try:
            self.file.write(f"{_FINISHED} {time.strftime('%H:%M:%S')}\n")
            self.file.close()
        except Exception:                            # pragma: no cover
            pass
        _NOTE["file"] = None
        return False


def _noted(cls):
    """Every tool's run inside its running note (BACKLOG 535). Wrapped
    once, however often Pro builds the toolbox."""
    run = cls.execute
    if getattr(run, "_noted", False):
        return cls

    def execute(self, parameters, messages):
        with _run_note(getattr(self, "label", cls.__name__), messages):
            return run(self, parameters, messages)
    execute._noted = True
    execute.__doc__ = run.__doc__
    cls.execute = execute
    return cls


_COORD_AUTO = "Auto (geometry if present)"
_COORD_GEOM = "Feature geometry"
_COORD_ATTR = "Attribute fields"
_COORD_CHOICES = [_COORD_AUTO, _COORD_GEOM, _COORD_ATTR]
# BACKLOG 105: duplicated from equipop/doors/rungs.py and pinned by
# test_rungs.py; Pro learned the same lesson as BACKLOG 78 back in
# 1.16 and likewise defers every equipop import. "additive (costs add
# up)" replaces the old "(sum)": these are EFFORT costs. Pro adds
# "percentiles" as a toggle for its own percentile box.
_AGG_CHOICES = ["additive (costs add up)", "max", "min", "mean"]
#: R-57 (BACKLOG 516): what a barrier source does - the same words, in
#: the same order, as QGIS's ROLE_MODES (tests hold them equal).
_ROLE_CHOICES = ["as the overlap rule says",
                 "ground - what you move on (forest, marsh, field)",
                 "obstacle - what you cross; adds to the ground",
                 "way - what carries you; the best way wins"]
_MEASURES = ["mean", "median", "gini", "sd", "variance", "se", "min",
             "max", "count", "sum", "range",
             "mld", "theil",                          # BACKLOG 405
             "percentiles"]
_MEASURE_KEY = {"variance": "var"}


# ----------------------------------------------------------- shared glue
def _field(name):
    """ArcGIS-safe field name."""
    from equipop.doors.fields import safe_field_name
    return safe_field_name(name)


def _agg_key(text):
    t = (text or "").strip().lower()
    return "sum" if (not t or t.startswith("additive")) else t


def _kind(desc):
    """point / line / polygon / raster / table - what did Pro hand
    us? (multipoint counts as point-like for barriers only)."""
    shp = str(getattr(desc, "shapeType", "") or "")
    if shp:
        return {"Point": "point", "Multipoint": "multipoint",
                "Polyline": "line", "Polygon": "polygon"}.get(
                    shp, shp.lower())
    if "raster" in str(getattr(desc, "dataType", "")).lower():
        return "raster"
    return "table"


def _utm_advice(desc):
    """Suggest the metric CRS that FITS the data: computed UTM zone
    from the layer's own extent (degrees), SWEREF only over Sweden
    (field-test finding: Anatolian data got Swedish advice)."""
    try:
        e = desc.extent
        lon = (float(e.XMin) + float(e.XMax)) / 2.0
        lat = (float(e.YMin) + float(e.YMax)) / 2.0
        if 10.0 <= lon <= 25.0 and 55.0 <= lat <= 70.0:
            return "SWEREF 99 TM (EPSG:3006)"
        z = min(max(int((lon + 180.0) // 6) + 1, 1), 60)
        if lat >= 0:
            return f"WGS 84 / UTM zone {z}N (EPSG:{32600 + z})"
        return f"WGS 84 / UTM zone {z}S (EPSG:{32700 + z})"
    except Exception:
        return "the local UTM zone"


def _geographic_text(desc, what):
    sr = getattr(desc, "spatialReference", None)
    if sr is not None and str(getattr(sr, "type", "")) == "Geographic":
        return (f"{what} is in a GEOGRAPHIC coordinate system "
                f"({getattr(sr, 'name', 'degrees')}) - EquiPop needs "
                f"metres. Project it first - for this data "
                f"{_utm_advice(desc)} fits (Geoprocessing > Project) "
                "- and run again.")
    return None


def _epsg_from_advice(desc):
    """The EPSG code behind _utm_advice(), for auto-projection."""
    a = _utm_advice(desc)
    for tok in a.replace("(", " ").replace(")", " ").split():
        if tok.startswith("EPSG:"):
            try:
                return int(tok.split(":")[1])
            except ValueError:
                return None
    return None


def _crs_unit_name(linear_unit):
    """The working CRS's linear unit, readably (BACKLOG 160).

    Duplicated from equipop/doors/rungs.py and pinned by test_rungs.py
    - BACKLOG 78 forbids a module-level equipop import here.
    """
    u = str(linear_unit or "").strip().lower()
    if not u:
        return "map units"
    if u.startswith("met") or u in {"m", "metre", "meter"}:
        return "metres"
    if "foot" in u or "feet" in u or u in {"ft", "ftus", "us_ft"}:
        return "US survey feet" if ("us" in u or "survey" in u) else "feet"
    return str(linear_unit)


def _check_metric(desc, what, auto_project=False):
    """Degrees are refused LOUDLY - EquiPop distances are metres -
    unless the user ticked auto-projection, in which case a LAYER is
    read in the fitting metric CRS instead (v1.16.3). Tables always
    refuse: their numbers carry no CRS to project from."""
    txt = _geographic_text(desc, what)
    if txt:
        if auto_project and getattr(desc, "shapeType", None):
            return arcpy.SpatialReference(_epsg_from_advice(desc))
        raise arcpy.ExecuteError(txt)
    return getattr(desc, "spatialReference", None)


def _table_fields(value):
    return [f.name for f in arcpy.ListFields(value)]


def _fields_after_writing(layer, where):
    """The field list, with Pro's schema cache dropped first.

    BACKLOG 309. arcpy.ListFields() reads a CACHED schema, and on a
    GeoPackage or SQLite workspace Pro caches hard enough that fields
    written moments earlier are invisible. John hit it on the course
    data: the run reported "7 result fields are NOT in the target",
    and removing the file and re-importing showed all seven present.
    THE WRITE HAD SUCCEEDED AND THE VERIFICATION WAS WRONG - which is
    worse than no verification, because it tells a user their results
    are missing when they are not.

    ClearWorkspaceCache drops it. Then the fields are read from the
    CATALOG PATH rather than the layer object, because the layer
    carries its own stale view.
    """
    try:
        arcpy.management.ClearWorkspaceCache()
    except Exception:                                # pragma: no cover
        pass
    for target in (where, layer):
        try:
            got = {f.name for f in arcpy.ListFields(target)}
            if got:
                return got
        except Exception:
            continue
    return set()


def _target_fields(layer):
    """BACKLOG 463. The fields the TARGET has now: lower-cased name ->
    the Field as the target spells it, read from the CATALOG PATH
    (after dropping Pro's schema cache) and from the layer, together.

    The result writer used to ask the LAYER, by exact name:

        flds = {f.name: f for f in arcpy.ListFields(layer)}
        clash = [c for c in names.values() if c in flds]

    and then wrote through the catalog path. Two ways for those to
    disagree, and John's Gdansk run (9 November 2026) met one of them:
    "field 'T_pharma_200' exist", raised by ExtendTable for a column
    the clash check had not seen. GIS field names ignore case, so an
    earlier T_Pharma_200 is the same field; and the layer carries its
    own cached view of the schema (BACKLOG 309), which can lag the
    file. Either way the field was treated as new, ExtendTable refused
    it, and the message blamed a lock.
    """
    try:
        arcpy.management.ClearWorkspaceCache()
    except Exception:                                # pragma: no cover
        pass
    out = {}
    for target in (_catalog_of(layer), layer):
        if not target:
            continue
        try:
            for f in arcpy.ListFields(target):
                out.setdefault(f.name.lower(), f)
        except Exception:
            continue
    return out


def _utm_from_lonlat(lon, lat):
    """Fitting metric CRS straight from coordinate VALUES - the table
    path has no CRS object to ask (field-test gap: degree tables were
    refused without a suggestion)."""
    from equipop.doors.loader import metric_crs_hint
    return metric_crs_hint(lon, lat)


def _sample_lonlat(value, gx, gy):
    try:
        a = arcpy.da.TableToNumPyArray(value, [gx, gy],
                                       skip_nulls=False,
                                       null_value=np.nan)
        return (float(np.nanmedian(np.asarray(a[gx], float))),
                float(np.nanmedian(np.asarray(a[gy], float))))
    except Exception:
        return (None, None)


def _resolve_xy_fields(value, xf, yf, context):
    """User choice first; package guess second; loud advice third.
    Never tells the user to rename columns."""
    D = _doors()
    from equipop.doors.loader import resolve_xy_fields
    try:
        return resolve_xy_fields(
            _table_fields(value), xf, yf, context,
            sample_lonlat=lambda gx, gy: _sample_lonlat(value, gx, gy))
    except D.DoorError as e:
        raise arcpy.ExecuteError(str(e))


def _check_fields_exist(layer, fields, context):
    """Every field box must hold a REAL field of this layer. Typing a
    number (a k value in a field box - the '55' field-test error) or
    a leftover name from another layer is caught here with advice,
    instead of arcpy's bare "Cannot find field"."""
    D = _doors()
    from equipop.doors.loader import check_fields_exist
    try:
        have = list(_table_fields(layer))
    except Exception:
        return
    try:
        check_fields_exist(have, fields, context)
    except D.DoorError as e:
        raise arcpy.ExecuteError(str(e))


def _numeric(arr, field, context):
    a = np.asarray(arr, dtype=object)
    try:
        return np.asarray(arr, float)
    except (TypeError, ValueError):
        pass
    out = np.full(len(a), np.nan)
    bad = 0
    for i, v in enumerate(a):
        try:
            out[i] = float(v)
        except (TypeError, ValueError):
            bad += 1
    if bad == len(a):
        raise arcpy.ExecuteError(
            f"{context}: field '{field}' is not numeric - pick a "
            "numeric field.")
    return out


def _column_array(values):
    """A list of raw cursor values as one usable column.

    Numbers come back as float with None -> NaN, which is what the
    missing-coordinate convention downstream reads. Anything else comes
    back as text with None -> "", which is what the category code
    already expects (it filters on str(v).strip()).
    """
    numeric = True
    for v in values:
        if v is None:
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            numeric = False
            break
    if numeric:
        return np.array([np.nan if v is None else float(v)
                         for v in values], dtype=float)
    return np.array(["" if v is None else str(v) for v in values],
                    dtype=object)


def _read_columns(layer, fields, messages, sr=None, table=False,
                  context="input"):
    """Read these fields as {name: array}, tolerating what arcpy will
    not.

    BACKLOG 380, v1.53.3. John's field finding, 8 October 2026:

        ValueError: cannot create NumPyArray. geometry type found

    from FeatureClassToNumPyArray on a layer holding NULL GEOMETRY.
    **THE HANDLING FOR THAT ALREADY EXISTED AND COULD NOT BE REACHED.**
    Forty lines below the failing call, in this same function, is

        n_missing = ... "rows with missing coordinates -> Null results
                         (EquiPop convention)."

    and `skip_nulls=False, null_value=np.nan` was passed *deliberately*
    so the rows would survive as NaN and land there. The QGIS door does
    exactly that - `if g is None or g.isEmpty(): xs.append(np.nan)` -
    so one door honoured the convention, the engine announced it, and
    Pro died before reaching it.
    Fourth release in a row of that shape: 353 a guard unreachable from
    the path that could trip it, 368 a hint classified and never
    rendered, 373 a parse fixed downstream of the parse that breaks.

    TWO DELIBERATE CHOICES HERE.

    The fast path is kept, because FeatureClassToNumPyArray is far
    quicker than a cursor on millions of rows, and the fallback only
    runs when it refuses.

    AND THE FALLBACK TRIGGERS ON ANY FAILURE, NEVER ON THE MESSAGE
    TEXT. `if "geometry type" in str(exc)` would break the day Esri
    rewords it - and 1.51.2 was already bitten by tests that matched a
    phrase of the messages that release improved. It also means the
    neighbouring arcpy limitation is covered for free: `null_value`
    does not apply to TEXT fields, so a null in a category field can
    kill the same call for an entirely different reason.
    """
    fast = (arcpy.da.TableToNumPyArray if table
            else arcpy.da.FeatureClassToNumPyArray)
    kw = {"skip_nulls": False, "null_value": np.nan}
    if sr is not None and not table:
        kw["spatial_reference"] = sr
    try:
        arr = fast(layer, fields, **kw)
        return {f: arr[f] for f in arr.dtype.names}
    except BaseException as exc:                 # noqa: BLE001
        first = str(exc).strip().splitlines()[0] if str(exc).strip() \
            else exc.__class__.__name__
        messages.addWarningMessage(
            f"The fast reader refused this {context} - \"{first}\" - "
            "so EquiPop is reading it row by row instead. That is "
            "slower and the ANSWER IS THE SAME: a row whose "
            "coordinates cannot be read keeps its place and gets Null "
            "results, which is EquiPop's convention for a row it "
            "cannot locate. The usual cause is NULL GEOMETRY, or a "
            "null in a text field.")

    cur_kw = {}
    if sr is not None and not table:
        cur_kw["spatial_reference"] = sr
    cols = {f: [] for f in fields}
    with arcpy.da.SearchCursor(layer, fields, **cur_kw) as cur:
        for row in cur:
            for f, v in zip(fields, row):
                cols[f].append(v)
    return {f: _column_array(v) for f, v in cols.items()}


def _read_input(layer, coord_source, xf, yf, extra_fields, messages,
                context="input", auto_project=False, table_sr=None):
    """THE SHARED LOADER (v1.16): one behaviour for both machines.
    Returns the door contract object (equipop.doors.loader.
    PointInput), which still unpacks as (kind, data dict incl.
    'x'/'y', oid name or None) - so every door hands the engines the
    same thing while the reading stays arcpy's business."""
    _doors()
    from equipop.doors.loader import PointInput
    desc = arcpy.Describe(layer)
    kind = _kind(desc)
    src = coord_source or _COORD_AUTO
    # BACKLOG 535: a field chosen in two boxes - tool 1b's count AND
    # value field, say - is read once. Asked for twice, the fast reader
    # refuses the repeated name and the row-by-row one returned the
    # column twice its length.
    extra = list(dict.fromkeys(f for f in extra_fields if f))
    _check_fields_exist(layer, extra, f"The {context}")
    _check_metric(desc, f"The {context}", auto_project)

    if kind == "table" and src == _COORD_GEOM:
        raise arcpy.ExecuteError(
            f"The {context} is a plain table - it has no geometry. "
            "Choose Auto or Attribute fields.")
    use_geom = kind != "table" and src in (_COORD_AUTO, _COORD_GEOM)

    if use_geom:
        if kind != "point":
            raise arcpy.ExecuteError(
                f"The {context} layer is {kind.upper()} geometry - "
                "this machine analyses POINTS (one per person/place)."
                " Lines and polygons belong in the barrier input.")
        oid = desc.OIDFieldName
        sr_used = _check_metric(desc, f"The {context}", auto_project)
        _read_input.last_sr = sr_used
        proj = (sr_used is not None
                and str(getattr(desc.spatialReference, "type", ""))
                == "Geographic")
        data = _read_columns(layer, list(dict.fromkeys(
                                 [oid, "SHAPE@X", "SHAPE@Y"] + extra)),
                             messages, sr=sr_used if proj else None,
                             context=context)
        if proj:
            messages.addWarningMessage(
                f"Input was in degrees - AUTO-PROJECTED to "
                f"{_utm_advice(desc)} for this analysis. The input "
                "data itself is untouched; distances are metres in "
                "that projection.")
        data["x"] = np.asarray(data["SHAPE@X"], float)
        data["y"] = np.asarray(data["SHAPE@Y"], float)
        sr_name = getattr(sr_used, "name", None) or getattr(
            getattr(desc, "spatialReference", None), "name", "unknown")
        sr_code = getattr(sr_used, "factoryCode", None) or getattr(
            getattr(desc, "spatialReference", None), "factoryCode", 0)
        _read_input.last_crs_text = (
            f"{sr_name}" + (f" (EPSG:{sr_code})" if sr_code else ""))
        # BACKLOG 160: say the unit the CRS actually uses. Nothing here
        # ever read it, so a survey-feet projection was told its
        # distances were metres - wrong by 3.28.
        _read_input.last_unit = _crs_unit_name(
            getattr(getattr(desc, "spatialReference", None),
                    "linearUnitName", None))
        messages.addMessage(
            f"Coordinates read from feature geometry "
            f"({len(data['x'])} points). Working CRS: "
            f"{_read_input.last_crs_text} - all distances are "
            f"{_read_input.last_unit} in this projection.")
        return PointInput("point", data, oid,
                          crs_text=_read_input.last_crs_text,
                          note="feature geometry")

    # tabular path (a real table, or the user insisted on fields)
    xf, yf, how = _resolve_xy_fields(layer, xf, yf,
                                     f"The {context}")
    oid = desc.OIDFieldName if kind != "table" else None
    read = list(dict.fromkeys([xf, yf] + extra + ([oid] if oid else [])))
    data = _read_columns(layer, read, messages, table=True,
                         context=context)
    data["x"] = _numeric(data[xf], xf, f"The {context}")
    data["y"] = _numeric(data[yf], yf, f"The {context}")
    messages.addMessage(
        f"Coordinates from attribute fields: X = '{xf}', Y = '{yf}'"
        f" ({how}). X is the easting, Y the northing.")
    # BACKLOG 329. A TABLE'S CRS IS SET HERE OR IT IS UNKNOWN - never
    # inherited. last_crs_text and last_unit are attributes ON THIS
    # FUNCTION, so they survive from one tool run to the next inside
    # one Pro session, and the tabular branch used to set NEITHER: it
    # read them with getattr(..., "unknown"), which returns the value
    # left behind by the last FEATURE CLASS read in that session. A
    # table run's manifest could therefore record "SWEREF99 TM
    # (EPSG:3006)" for a CSV of Irish Grid coordinates, and the
    # messages could promise distances in a unit nothing had declared.
    # A manifest exists to make a run reproducible a year later; one
    # that names the wrong CRS is worse than one that says it does not
    # know.
    _declared = table_sr if table_sr is not None else (
        # a FEATURE CLASS read through its attribute columns still
        # carries a projection of its own; only a real table carries
        # none at all
        getattr(desc, "spatialReference", None) if kind != "table"
        else None)
    # BACKLOG 466. The same fault as 329, one attribute over. last_sr
    # is what the barriers are converted INTO and what the elevation
    # raster is checked against, and this branch never set it - so a
    # table run after a feature-class run in the same Pro session
    # converted its barriers into the EARLIER layer's coordinate
    # system. Set here on every read: the declared system, or None.
    _read_input.last_sr = _declared
    if _declared is not None:
        _nm = getattr(_declared, "name", None) or str(_declared)
        _cd = getattr(_declared, "factoryCode", 0) or 0
        _read_input.last_crs_text = (
            f"{_nm}" + (f" (EPSG:{_cd})" if _cd else ""))
        _read_input.last_unit = _crs_unit_name(
            getattr(_declared, "linearUnitName", None))
        messages.addMessage(
            "Coordinate system for these columns: "
            f"{_read_input.last_crs_text} - distances are "
            f"{_read_input.last_unit}."
            + (" (you declared it)" if table_sr is not None
               else " (the layer's own)"))
    else:
        _read_input.last_crs_text = "unknown - a table declares none"
        _read_input.last_unit = "map units"
    return PointInput("table" if kind == "table" else "point",
                      data, oid,
                      crs_text=getattr(_read_input, "last_crs_text",
                                       "unknown"),
                      note=f"attribute fields ({how})",
                      # BACKLOG 329: the RESOLVED names, because the
                      # boxes may have been left blank and guessed
                      # from - and XYTableToPoint has to be told which
                      # columns to build the geometry from.
                      extras={"x_field": xf, "y_field": yf})


def _target_exists(path):
    """arcpy.Exists, never raising. A missing target is a fact worth
    knowing BEFORE a write, not a RuntimeError after one."""
    try:
        return bool(arcpy.Exists(path))
    except Exception:                                # pragma: no cover
        return False


def _recover_dataset(value, bad_path):
    """Find the real dataset when catalogPath points at nothing.

    Two routes, in order of how much they assume:

    1. `dataSource`. For a GeoPackage this is the connection
       description arcpy itself refuses as a path -
       `Instance=...\\la_blocks.gpkg,Dataset=main.la_blocks` - but it
       carries the TRUE table name, which is the one thing
       catalogPath got wrong. Compose it with the workspace.
    2. Ask the workspace what it holds, and take a single obvious
       match. Only when there is exactly one candidate: guessing
       between two datasets is worse than reporting the problem.
    """
    # ntpath, NOT os.path. This file only ever RUNS on Windows, where
    # the two are the same - but the test suite runs on Linux, where
    # ntpath.dirname(r"C:\x\y.gpkg\main.t") returns "" and the whole
    # recovery silently does nothing. That is exactly how this route
    # passed its first test while being deleted: the fixture recovered
    # by another path and nobody could see that this one was dead.
    # ntpath splits both separators and is right in both places.
    import ntpath
    import re

    ws = ntpath.dirname(str(bad_path))
    src = getattr(value, "dataSource", None)
    if isinstance(src, str) and src:
        m = re.search(r"Dataset\s*=\s*([^,;]+)", src)
        if m:
            cand = ntpath.join(ws, m.group(1).strip())
            if _target_exists(cand):
                return cand
    name = ntpath.basename(str(bad_path))
    stripped = re.sub(r"_\d+$", "", name)
    if stripped != name:
        cand = ntpath.join(ws, stripped)
        if _target_exists(cand):
            return cand
    try:
        old_ws = arcpy.env.workspace
        arcpy.env.workspace = ws
        try:
            held = list(arcpy.ListFeatureClasses() or [])
            held += list(arcpy.ListTables() or [])
        finally:
            arcpy.env.workspace = old_ws
    except Exception:                                # pragma: no cover
        return None
    hits = [h for h in held
            if re.sub(r"_\d+$", "", str(h)) == stripped
            or str(h) == stripped]
    if len(hits) == 1:
        cand = ntpath.join(ws, str(hits[0]))
        if _target_exists(cand):
            return cand
    return None


def _ref(value):
    """arcpy is inconsistent: Describe() and cursors accept a Layer
    OBJECT, while RasterToNumPyArray insists on a path or a Raster
    (v1.16.7 field finding: 'Expected a Raster instance or path
    name'). Normalise to something every call accepts.

    v1.22.1, Malta - this is THE GeoPackage fix. `catalogPath` was
    already listed below, but it does not live on the Layer: it
    lives on its DESCRIBE, so that branch never fired and every
    caller fell through to `dataSource`, which for a GeoPackage is a
    connection DESCRIPTION arcpy itself refuses:

        Instance=C:\\...\\malta.gpkg,Dataset=main.%gis_osm_pois_free

    while the catalog path is an ordinary, workable path:

        C:\\...\\malta.gpkg\\malta.gpkg\\main.gis_osm_pois_free

    John proved the difference directly: AddField refused the layer
    object and accepted the catalog path. One missing Describe()
    behind an empty dropdown, a refused write, and a whole evening.
    """
    if value is None:
        return value
    # Describe FIRST, and for names as well as objects: a layer name
    # describes to its catalog path, and a path describes to itself,
    # so this is safe for both and is the only route that reaches a
    # GeoPackage's workable path.
    try:
        desc = arcpy.Describe(value)
        p = getattr(desc, "catalogPath", None)
        if isinstance(p, str) and p:
            # BACKLOG 310. TRUST, THEN VERIFY. catalogPath is normally
            # authoritative and for a GeoPackage it is the ONLY
            # workable form (see above) - but Pro opens a GeoPackage
            # as a GENERIC SQLITE workspace, and there it reports a
            # path that does not exist: John's `main.la_blocks` drags
            # into the map as a layer called `main.la_blocks_1`, with
            # the _1 appended on the FIRST drag, against no duplicate,
            # and catalogPath follows the LAYER name rather than the
            # table. Catalog shows one table; Contents showed two
            # layers both called ..._1.
            # Handed to ExtendTable that path gives "cannot open",
            # which then read as a LOCK and sent John hunting for an
            # open attribute table after a five-minute run.
            if _target_exists(p):
                return p
            better = _recover_dataset(value, p)
            if better:
                return better
            return p
    except Exception:
        pass
    if isinstance(value, str):
        return value
    for attr in ("value", "catalogPath", "dataSource"):
        v = getattr(value, attr, None)
        if isinstance(v, str) and v:
            return v
    try:
        return str(value)
    except Exception:
        return value


#: The version of THIS FILE. Declared, not inferred.
#:
#: BACKLOG 314. Pro CACHES .pyt MODULES: replacing the file does not
#: replace what is running, and only a full restart reloads it. John
#: lost most of an evening to that - the file on disk had the fix, the
#: module in memory did not, and the only way either of us could tell
#: was by counting lines in a traceback.
#: The manifest has always recorded the PACKAGE version and never the
#: TOOLBOX version, and this whole episode is the gap between those
#: two. Now every run says both, and says so loudly when they differ.
TOOLBOX_VERSION = "1.70.0"


def _vtuple(v):
    """A version as numbers to compare: 1.66.0 -> (1, 66, 0, 1, 0).

    BACKLOG 513: a TRY BUILD, 1.66.0.dev7+g3fa21c9 -> (1, 66, 0, 0, 7),
    sorts after 1.65.0 and before 1.66.0, the release it leads to - so
    a 1.66.0 toolbox over a try-build package is refused as the newer
    half, as it should be. The same rule as _version_key in the QGIS
    plugin's base.py. None for what cannot be read.
    """
    m = re.match(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\.\d+)*(?:\.?dev(\d+))?",
                 str(v).strip())
    if not m:
        return None
    major, minor, patch, dev = m.groups()
    nums = (int(major), int(minor or 0), int(patch or 0))
    return nums + ((0, int(dev)) if dev is not None else (1, 0))


def _announce_version(messages):
    """Say which toolbox and which package are actually running - and
    REFUSE when the package is the older of the two.

    v1.60.3. John, 19 October, machine 4 from the 1.60.2 toolbox:
    "TypeError: run_folder() got an unexpected keyword argument
    'vital'". The toolbox was 1.60.2; the package in Pro's environment
    was still 1.59.2 (its demography.py line 867 is 1.59.2's), so the
    toolbox asked it for rates it has never heard of. Two gaps made
    that a puzzle rather than a sentence: only machines 1 and 2 ever
    called this (3 to 6 said nothing at all), and a mismatch was only
    a warning. A package OLDER than its toolbox cannot do what the
    toolbox asks, so the run stops before it starts and says how to
    install the right one. A NEWER package is usually a toolbox Pro has
    cached (BACKLOG 314) - still a warning, since the run can work.
    """
    try:
        import equipop
        pkg = getattr(equipop, "__version__", "unknown")
        where = os.path.dirname(getattr(equipop, "__file__", "") or "")
    except Exception:                                # pragma: no cover
        pkg, where = "not installed", ""
    messages.addMessage(
        f"EquiPop toolbox {TOOLBOX_VERSION}, package {pkg}.")
    old, new = _vtuple(pkg), _vtuple(TOOLBOX_VERSION)
    if old and new and old < new:
        raise arcpy.ExecuteError(
            f"THE EQUIPOP PACKAGE IN PRO'S PYTHON IS OLDER THAN THIS "
            f"TOOLBOX - toolbox {TOOLBOX_VERSION}, package {pkg}"
            + (f" (in {where})" if where else "") + ". The toolbox "
            f"asks for things {pkg} does not have, so the run would "
            "fail part-way, typically with 'unexpected keyword "
            f"argument'. Match them in Pro's environment: Start menu -> "
            "ArcGIS -> Python Command Prompt, then EITHER the wheel "
            "from the release\n"
            f"    pip install --no-deps --force-reinstall "
            f"\"C:\\path\\to\\equipop-{TOOLBOX_VERSION}-py3-none-any.whl\"\n"
            "OR, once that release is on PyPI,\n"
            "    pip install --upgrade --no-deps equipop\n"
            "and restart Pro.")
    if pkg not in ("unknown", "not installed") and pkg != TOOLBOX_VERSION:
        messages.addWarningMessage(
            f"THE TOOLBOX AND THE PACKAGE ARE DIFFERENT VERSIONS - "
            f"toolbox {TOOLBOX_VERSION}, package {pkg}. They are "
            "released together and should match. If you have just "
            "replaced EquiPop.pyt, RESTART PRO: it caches toolbox "
            "modules, and removing the toolbox from the project is "
            "not enough. If you have just upgraded the package, "
            "replace EquiPop.pyt and its .pyt.xml files too.")
    return pkg


def _calibration(pm):
    """The box's text -> the engine's name. Blank or unknown falls to
    half-life, the default, rather than guessing."""
    try:
        from equipop.doors.decaynames import calibration_value
        return calibration_value(_txt(pm, "calibration") or None)
    except Exception:                                # pragma: no cover
        return "half-life"


def _report_calibration(model, calibration, half_life, messages):
    """Which reading of the half-life runs, and BOTH betas (317).

    Shown on every decaying run so the difference is visible even to a
    user who kept the default and never saw the choice.
    """
    try:
        from equipop.decay import Decay
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            d = Decay(model=model, half_life_m=float(half_life or 1000.0),
                      calibration=calibration)
    except Exception:                                # pragma: no cover
        return
    note = ""
    if d.calibration != d.calibration_requested:
        note = (" Power has no half-life - its curve never encloses a "
                "finite area - so half-probability was used.")
    messages.addMessage(
        f"Decay {model}: the half-life distance is read as "
        f"{d.calibration.upper()}.{note}")
    if half_life and half_life > 0:
        hl, hp = d.both_betas()
        used = d.calibration
        messages.addMessage(
            f"  at {float(half_life):g} m:  half-life beta = "
            + ("not defined" if hl is None else f"{hl:.6g}")
            + ("  <- used" if used == "half-life" else "")
            + f";  half-probability beta = {hp:.6g}"
            + ("  <- used" if used == "half-probability" else ""))


def _same_crs(a, b):
    """Do two spatial references describe the same system?

    Compared by factoryCode where both have one, else by name. A
    missing or 0 code means UNDEFINED, which is never "the same as"
    anything - see _require_crs.
    """
    ca = getattr(a, "factoryCode", 0) or 0
    cb = getattr(b, "factoryCode", 0) or 0
    if ca and cb:
        return int(ca) == int(cb)
    na = (getattr(a, "name", "") or "").strip()
    nb = (getattr(b, "name", "") or "").strip()
    return bool(na) and na == nb


def _require_crs(desc, what):
    """An undefined coordinate system is refused, never assumed.

    BACKLOG 313, John's ruling: "no crs should not be silent - a loud
    error there". A dataset with no .prj has coordinates that mean
    nothing on their own, and arcpy's `spatial_reference=` can only
    TRANSFORM - it cannot invent a source. So the numbers pass through
    untouched and land wherever they land, with nothing to notice.
    """
    sr = getattr(desc, "spatialReference", None)
    name = (getattr(sr, "name", "") or "").strip()
    code = getattr(sr, "factoryCode", 0) or 0
    if sr is None or not name or name.lower() == "unknown" or (
            not code and name.lower().startswith("unknown")):
        raise arcpy.ExecuteError(
            f"{what} has NO COORDINATE SYSTEM. Its numbers cannot be "
            "placed on the earth, and nothing downstream can detect "
            "that - the coordinates would simply be used as they are "
            "and land somewhere wrong. Define the projection on the "
            "dataset (Define Projection, if you know what it is) and "
            "run again. EquiPop refuses rather than guess, because a "
            "guess here is invisible.")
    return sr


def _barrier_crs_ok(desc, main_sr, what, raster=False):
    """A barrier's coordinate system against the analysis's.

    Nothing to compare with (the input is a table that declares no
    coordinate system): nothing is checked here - _run_tool says so
    once, for every ingredient. Otherwise an undefined system is
    refused (BACKLOG 313), and a RASTER in a different one is refused
    too, because converting it means resampling. A vector in a
    different one is fine: the reader converts it, exactly.
    """
    if main_sr is None:
        return
    sr = _require_crs(desc, what)
    if raster and not _same_crs(sr, main_sr):
        raise arcpy.ExecuteError(
            f"{what} is in {getattr(sr, 'name', '?')} but the "
            f"analysis is running in {getattr(main_sr, 'name', '?')}. "
            "EquiPop will not reproject a raster for you: that means "
            "resampling it, which moves and blends its cells. Project "
            "the raster yourself (Project Raster, choosing the "
            "resampling you want), or run the analysis in the "
            "raster's coordinate system. Vector barriers need no such "
            "step; they are converted on read, which is exact.")


def _raster_payload(value, messages, main_sr=None):
    """Read a raster HERE (arcpy) and hand the package plain numbers.
    The package must never open GIS files itself - installing
    rasterio into a Pro clone means two GDALs fighting over DLLs
    (field-test finding: ModuleNotFoundError 'rasterio')."""
    src = _ref(value)
    d = arcpy.Describe(src)
    _check_metric(d, "The elevation raster")
    dem_sr = _require_crs(d, "The elevation raster")
    if main_sr is not None and not _same_crs(dem_sr, main_sr):
        # BACKLOG 313, John's ruling: "DEM should not [be
        # auto-projected], add a loud error". Reprojecting a raster
        # means RESAMPLING - a method, a cell size, and interpolation
        # error - and a slope computed from a resampled DEM is not the
        # slope of the original. That is an analytical decision, not a
        # formatting step, and not ours to make silently.
        # Vector barriers are different and ARE projected on read, by
        # arcpy's cursor, because transforming a coordinate is exact.
        raise arcpy.ExecuteError(
            f"The elevation raster is in "
            f"{getattr(dem_sr, 'name', '?')} but the analysis is "
            f"running in {getattr(main_sr, 'name', '?')}. EquiPop "
            "will not reproject it for you: resampling a DEM changes "
            "the elevations, and a slope computed from a resampled "
            "raster is not the slope of the original - that is your "
            "decision, not ours. Project the raster yourself "
            "(Project Raster, choosing the resampling you want), or "
            "run the analysis in the raster's coordinate system. "
            "Vector barriers need no such step; they are converted on "
            "read, which is exact.")
    arr = arcpy.RasterToNumPyArray(src)
    ext = d.extent
    pay = {"array": np.asarray(arr, float),
           "x_min": float(ext.XMin), "y_max": float(ext.YMax),
           "cell_w": float(d.meanCellWidth),
           "cell_h": float(d.meanCellHeight),
           "nodata": getattr(d, "noDataValue", None)}
    messages.addMessage(
        f"Elevation raster read by ArcGIS: {pay['array'].shape[0]} x "
        f"{pay['array'].shape[1]} pixels at {pay['cell_w']:g} m.")
    return pay


def _report_values(vals, field, messages):
    """Say what the barrier was actually worth.

    BACKLOG 312. A value field with a typo, a class left out, or a
    Calculate Field that did not take produces a barrier that is
    quietly weaker than intended - and the run looks identical. Naming
    the distinct values costs one line and makes a wrong table
    visible before the several minutes, not after.
    """
    import math
    seen = {}
    for v in vals:
        if v is None or (isinstance(v, float) and math.isnan(v)):
            seen["(empty -> 0)"] = seen.get("(empty -> 0)", 0) + 1
        else:
            key = f"{float(v):g}"
            seen[key] = seen.get(key, 0) + 1
    if not seen:
        return
    bits = ", ".join(f"{k} x{n:,}" for k, n in
                     sorted(seen.items(), key=lambda kv: -kv[1])[:10])
    messages.addMessage(
        f"Barrier values in '{field}': {bits}"
        + ("" if len(seen) <= 10 else f" (+{len(seen) - 10} more)"))


def _barrier_frame(value, friction_field, agg, unit, main_sr,
                   bxf, byf, messages, class_field=None, role=None):
    """Geometry-aware barrier ingredient (v1.16): route by WHAT the
    input is - never through an X/Y-column resolver for spatial
    data. Returns DataFrame(x, y, friction, role) ready for the
    engine; inside a WAY features never add up (R-57)."""
    from equipop.friction import agg_for
    return _barrier_cells(value, friction_field, agg_for(role, agg)
                          if role == "way" else agg, unit, main_sr, bxf,
                          byf, messages, class_field).assign(role=role)


def _barrier_cells(value, friction_field, agg, unit, main_sr,
                   bxf, byf, messages, class_field=None):
    """_barrier_frame before roles (1.65.0 and earlier)."""
    import pandas as pd
    from equipop.friction import (points_to_friction, paths_to_friction,
                                  raster_to_friction)
    value = _ref(value)
    desc = arcpy.Describe(value)
    kind = _kind(desc)
    aggk = _agg_key(agg)

    if kind == "raster":
        # BACKLOG 466. John's ruling of 313 was written for the
        # elevation raster and never reached this one: a raster is not
        # reprojected (that is resampling), so one in another
        # coordinate system - or in none - is refused, not placed
        # wherever its numbers happen to land.
        _barrier_crs_ok(desc, main_sr, "The barrier raster", raster=True)
        low = arcpy.RasterToNumPyArray(_ref(value))
        ext = desc.extent
        fr = raster_to_friction(
            low, float(ext.XMin), float(ext.YMax),
            float(desc.meanCellWidth), float(desc.meanCellHeight),
            unit_size=float(unit),
            nodata=getattr(desc, "noDataValue", None))
        messages.addMessage(
            f"Barrier raster sampled at analysis-cell midpoints -> "
            f"{len(fr)} friction cells (NoData/zero = free).")
        return fr

    if kind == "table":
        if not friction_field:
            raise arcpy.ExecuteError(
                "Barrier table: pick the friction value field.")
        bxf, byf, how = _resolve_xy_fields(value, bxf, byf,
                                           "The barrier table")
        # BACKLOG 380, second call site. Through the shared reader, so
        # a barrier table with a null in it reaches the mask below
        # instead of dying in arcpy.
        arr = _read_columns(value, [bxf, byf, friction_field], messages,
                            table=True, context="barrier table")
        fr = points_to_friction(
            _numeric(arr[bxf], bxf, "The barrier table"),
            _numeric(arr[byf], byf, "The barrier table"),
            _numeric(arr[friction_field], friction_field,
                     "The barrier table"),
            unit_size=float(unit), agg=aggk)
        messages.addMessage(
            f"Barrier table: X = '{bxf}', Y = '{byf}' ({how}), "
            f"friction = '{friction_field}' -> {len(fr)} cells "
            f"(overlap rule: {aggk}).")
        return fr

    _check_metric(desc, "The barrier layer")
    _barrier_crs_ok(desc, main_sr, "The barrier layer")
    if not friction_field:
        raise arcpy.ExecuteError(
            "Barrier layer: pick the numeric friction value field "
            "(crossing cost in rounds).")

    if kind in ("point", "multipoint"):
        # BACKLOG 380, THIRD CALL SITE AND THE ONE THAT PROVES THE
        # POINT. The mask four lines below is already correct - it uses
        # isfinite, counts the bad rows and reports them - and this
        # call died before reaching it, with the very message John sent
        # in. The first fix of this release went into _read_input only,
        # which is how a sibling path goes unfixed in this codebase; a
        # subagent audit of the property found this one, not me.
        # BACKLOG 466: sr=main_sr. Lines and polygons were converted
        # into the analysis coordinate system on read (the cursor
        # below) and POINTS were not - a point barrier layer in
        # another projection was placed by its own numbers.
        arr = _read_columns(value, ["SHAPE@X", "SHAPE@Y", friction_field],
                            messages, sr=main_sr, context="barrier layer")
        xs = np.asarray(arr["SHAPE@X"], float)
        ys = np.asarray(arr["SHAPE@Y"], float)
        vs = _numeric(arr[friction_field], friction_field,
                      "The barrier layer")
        ok = np.isfinite(xs) & np.isfinite(ys) & np.isfinite(vs)
        if (~ok).any():
            messages.addWarningMessage(
                f"{int((~ok).sum())} barrier points with missing "
                "coordinates or friction dropped.")
        fr = points_to_friction(xs[ok], ys[ok], vs[ok],
                                unit_size=float(unit), agg=aggk)
        messages.addMessage(f"Barrier points -> {len(fr)} cells "
                            f"(overlap rule: {aggk}).")
        return fr

    if kind in ("line", "polygon"):
        feats, vals, n_bad = [], [], 0
        classes = [] if class_field else None        # BACKLOG 306
        _cols = ["SHAPE@", friction_field]
        if class_field:
            _check_fields_exist(value, [class_field],
                                "The barrier layer")
            _cols.append(class_field)
        with arcpy.da.SearchCursor(
                value, _cols,
                spatial_reference=main_sr) as cur:
            for row in cur:
                geom, v = row[0], row[1]
                _cl = row[2] if class_field else None
                if geom is None:
                    n_bad += 1
                    continue
                parts = []
                for part in geom:            # MULTIPART: all parts
                    if kind == "line":
                        pts = [(p.X, p.Y) for p in part
                               if p is not None]
                        if len(pts) >= 2:
                            parts.append(pts)
                    else:                    # rings split on None
                        rings, ring = [], []
                        for p in part:
                            if p is None:
                                rings.append(ring)
                                ring = []
                            else:
                                ring.append((p.X, p.Y))
                        if ring:
                            rings.append(ring)
                        rings = [r for r in rings if len(r) >= 3]
                        if rings:
                            parts.append(rings)
                if not parts:
                    n_bad += 1
                    continue
                feats.append({"type": kind, "parts": parts})
                if classes is not None:
                    classes.append("" if _cl is None else str(_cl))
                # BACKLOG 312. EMPTY IS NOT AN ERROR; it means NO
                # OBSTACLE. Friction is additive and a cell costs
                # 1 + friction, so 0 is unambiguously "nothing here" -
                # and requiring 700,000 road features to say so was a
                # tax for a purity that helped nobody. All-empty is
                # still refused, downstream, because that means the
                # field was never populated.
                # The old message said "non-numeric OR missing", which
                # led John to think fractions were being refused. They
                # are not: -0.9 is a motorway.
                if v is None or (isinstance(v, float) and v != v):
                    vals.append(float("nan"))
                    continue
                try:
                    vals.append(float(v))
                except (TypeError, ValueError):
                    raise arcpy.ExecuteError(
                        f"The barrier layer: field '{friction_field}' "
                        f"holds {v!r}, which is not a number. "
                        "FRACTIONS ARE FINE - -0.9 is a motorway, 0 is "
                        "open ground, 3 is a river. What cannot be "
                        "used is text. Empty cells are read as 0 (no "
                        "obstacle) and need no fixing.")
        if n_bad:
            messages.addWarningMessage(
                f"{n_bad} empty/invalid barrier geometries skipped.")
        if not feats:
            raise arcpy.ExecuteError(
                "The barrier layer holds no usable geometries "
                "(empty selection?).")
        _report_values(vals, friction_field, messages)
        if classes is not None:
            # BACKLOG 306. EACH CLASS ONCE, not each feature - the
            # same rule 298 gave machine 3's join, reaching machine
            # 1's barrier at last. OSM cuts one street into a new
            # record wherever a tag changes, so per-feature counting
            # charges a junction as many times as it has records: on
            # downtown LA, 3,975 costed features produced cell costs
            # from 1 to 166 where the friction table tops out at 8.
            # That number was mostly a fact about how OSM fragmented
            # the roads.
            from equipop.vectorjoin import paths_to_cells, CLASS
            fr = paths_to_cells(feats, vals, classes,
                                unit_size=float(unit),
                                fidelity=CLASS, agg=aggk)
            # paths_to_cells names its column "value" (it serves
            # machine 3's join, where the quantity is not friction);
            # everything downstream of a barrier expects "friction".
            fr = fr.rename(columns={"value": "friction"})
            if "friction" not in fr.columns:         # pragma: no cover
                raise arcpy.ExecuteError(
                    "the class-collapsing join returned "
                    f"{list(fr.columns)} - expected a value column")
            n_cls = len({c for c in classes})
            messages.addMessage(
                f"Barrier {kind}s: {len(feats)} features in "
                f"{n_cls} {_plural_en(n_cls, 'class')} -> {len(fr)} "
                f"grid cells, EACH CLASS CHARGED ONCE per cell "
                f"(overlap rule: {aggk}). Without the class field "
                f"every feature would be charged separately, which "
                f"on fragmented road data is a fact about the data "
                f"rather than about the world.")
            return fr
        fr = paths_to_friction(feats, vals, unit_size=float(unit),
                               agg=aggk, say=messages.addMessage)
        messages.addMessage(
            f"Barrier {kind}s: {len(feats)} features -> {len(fr)} "
            f"grid cells (EVERY cell genuinely crossed/covered; "
            f"overlap rule: {aggk}). NO CLASS FIELD WAS GIVEN, so "
            f"each FEATURE is charged separately - on OSM roads, "
            f"where one street is many records, set the class field "
            f"or dissolve first.")
        return fr

    raise arcpy.ExecuteError(
        f"Barrier input of type '{kind}' is not supported - use a "
        "point/line/polygon layer, a table, or a raster.")


def _predict_result_fields(engine, k_text, r_text, tau_text,
                           treat_names, value_fields, stats_wanted,
                           decaying, efforting, decomposing=False):
    """The columns a run WILL produce (validated against dispatch in
    the simulator suite) - so shapefile targets can be refused
    BEFORE the computation, not after (field-test finding A4).

    Runs at DIALOG time as well as at run time. With the package
    missing there is nothing to predict from, and an empty list
    simply means no pre-check; the run itself still refuses loudly.
    A half-working dialog is more use than one that will not open."""
    if _doors(strict=False) is None:
        return []
    from equipop.doors.fields import predict_result_fields
    try:
        return predict_result_fields(engine, k_text, r_text, tau_text,
                                     treat_names, value_fields,
                                     stats_wanted, decaying, efforting,
                                     decomposing=decomposing)
    except Exception:                                # pragma: no cover
        # BACKLOG 373, v1.53.2. THIS RUNS INSIDE updateMessages, so an
        # exception here breaks the DIALOG, not the run - and it did:
        # a radius typed '500,5' raised `could not convert string to
        # float` out of field-name prediction while the user was still
        # typing, in both Pro doors. The prediction now parses
        # properly, so a bad number raises BadNumber and the k/r check
        # reports it against the right box. Nothing should reach here
        # any more; it is caught because a half-working dialog is more
        # use than one that will not open, which is the same argument
        # the docstring above already makes about a missing package.
        return []


def _save_name_map(cat, rows, messages):
    """The field-name mapping, beside the output.

    A mapping that lives only in a run log is useless a year later.
    Rows are (name_asked_for, name_written, why) - so a reader can
    tell a shapefile truncation from a keep-both rename without
    guessing.
    """
    if not rows:
        return
    try:
        import csv as _csv
        side, moved = _sidecar_path(cat, "_EquiPop_fields.csv")
        if moved:
            os.makedirs(os.path.dirname(side), exist_ok=True)
        with open(side, "w", newline="", encoding="utf-8-sig") as fh:
            w = _csv.writer(fh)
            w.writerow(["name_asked_for", "name_written", "why"])
            for r in rows:
                w.writerow(list(r))
        messages.addMessage(f"Name mapping also saved to {side}")
    except Exception as exc:
        messages.addWarningMessage(
            f"Could not save the name mapping next to the output "
            f"({exc}) - it is printed above.")


#: BACKLOG 316. "Keep both" is a THIRD choice, not a new default:
#: Overwrite stays first so re-running to fix a typo behaves as it
#: always has. John ruled the choice explicit rather than inferred
#: from the settings - "Re-running the same analysis to fix a typo is
#: normal and should overwrite, and deciding that by inference is the
#: kind of cleverness this project has been punished for."
KEEP_MODES = ["Overwrite",
              "Keep both - add a new column (b, c, d...)",
              "Stop with a message"]


def _plural_en(n, word):
    return word if n == 1 else (word + "es" if word.endswith("s")
                                else word + "s")


def _keep_both_names(names, taken, messages=None):
    """BACKLOG 316. THE LOGIC LIVES IN equipop.doors.fields so both
    doors reach one implementation - the lesson of 320, where Pro had
    a locale-proof number reader from 1.16.7 and QGIS never got one
    because the code sat in the .pyt. This is the Pro-side wrapper:
    it reports through `messages`, and falls back to leaving the names
    alone if the package is older than the toolbox."""
    try:
        from equipop.doors.fields import keep_both, keep_both_message
    except Exception:                                # pragma: no cover
        return dict(names), {}
    out, renamed = keep_both(names, taken)
    if renamed and messages is not None:
        messages.addMessage(keep_both_message(renamed))
    return out, renamed


# BACKLOG 463. A SECOND _save_name_map, KEEP_MODES, _letter_suffix
# and _keep_both_names stood here, from before 1.49.1 moved the
# keep-both logic into equipop.doors.fields. Python keeps the LAST
# definition, so this older copy - exact-case, and with the unbounded
# loop 1.49.1 bounded - was the one Pro actually ran, behind a wrapper
# whose docstring said the opposite. Removed: one implementation, in
# the package, for both doors.


def _shorten_names(names, cap: int = 10):
    """Collision-free abbreviation for shapefile targets (opt-in).
    Keeps the statistic prefix and the suffix (k/radius) - the parts
    that distinguish results - and uniquifies by construction, so
    P25_income_400 and P75_income_400 can never collapse into one
    field. Returns {original: short}."""
    from equipop.doors.fields import shorten_names
    return shorten_names(names, cap)



def _shapefile_cannot_hold_nulls(target, keepoutside_text):
    """BACKLOG 147. dBASE has no null for a numeric field, so the
    "leave their results Null" rung cannot be written to a shapefile
    at all - ExtendTable answers "The field is not nullable. [N100]".

    John met it after the run: the rung worked, the engine produced
    its NaNs ("192 rows with missing coordinates -> missing results"),
    and then the write refused them - and the failure message blamed
    OneDrive. It is a FORMAT LIMIT and it is knowable in the dialog.

    Returns a sentence, or None.
    """
    if not target or not str(target).lower().endswith(".shp"):
        return None
    if "null" not in str(keepoutside_text or "").lower():
        return None
    return ("A shapefile cannot store nulls - dBASE has no empty "
            "value for a number - so 'leave their results Null' "
            "cannot be written there. Either choose 'give them "
            "results, counting as zero', or set Output = 'New "
            "feature class' and point it at a file geodatabase, "
            "where nulls work.")

def _refuse_shp_overflow(target, names, messages=None):
    """dBASE (shapefile) field names cap at 10 characters - refuse
    with the fix instead of failing after minutes of compute."""
    if _doors(strict=False) is None:
        return None
    from equipop.doors.fields import refuse_short_target
    return refuse_short_target(target, names)


def _values_from_table(rows, cat_values, messages, what, field=None,
                       norm=None):
    """One column: which values belong to a population (v1.22).

    An EMPTY table means EVERY value belongs - which is what makes
    "fast food per POI" and "fast food per eating place" one edit
    apart, with no tick to misread.

    BACKLOG 462: the refusal names the FIELD it looked in. John met
    "These values are not in the category field" twice on a Polish
    POI layer and could not tell which field "the category field"
    was - the second time it was a box he could not even see.
    """
    if not rows:
        return []
    vals, unknown = [], []
    for row in rows:
        v = str((row[0] if isinstance(row, (list, tuple)) else row)
                or "").strip()
        if not v:
            continue
        # BACKLOG 467: compared in the column's own form (norm), so
        # 1 and 1.0 both name the number one
        key = norm(v) if norm else v
        if key in cat_values:
            vals.append(key)
        else:
            unknown.append(v)
    if unknown:
        where = f"the type field '{field}'" if field else \
            "the category field"
        raise arcpy.ExecuteError(
            f"These values are not in {where}, so the "
            f"{what} would be empty: {', '.join(sorted(set(unknown)))}."
            f" Pick from the dropdown - the field's own values are "
            "offered there. If the values look right, the type field "
            "is probably the wrong column.")
    if vals:
        messages.addMessage(
            f"{what.capitalize()}: {len(set(vals))} value(s) - "
            + ", ".join(sorted(set(vals))[:8])
            + ("..." if len(set(vals)) > 8 else ""))
    return sorted(set(vals))


def _groups_from_table(rows, cat_values, messages, field=None,
                       norm=None):
    """Two columns: value, group name. Rows sharing a group name
    merge, which is how one group is built from several values."""
    groups, unknown = {}, []
    for row in (rows or []):
        if not isinstance(row, (list, tuple)) or len(row) < 2:
            continue
        val = str(row[0] or "").strip()
        grp = str(row[1] or "").strip()
        if not val or not grp:
            continue
        key = norm(val) if norm else val             # BACKLOG 467
        if key not in cat_values:
            unknown.append(val)
            continue
        groups.setdefault(grp, []).append(key)
    if unknown:
        where = f"the type field '{field}'" if field else \
            "the category field"                     # BACKLOG 462
        raise arcpy.ExecuteError(
            f"These values are not in {where}: "
            f"{', '.join(sorted(set(unknown)))}. Pick from the "
            "dropdown - the field's own values are offered there. If "
            "the values look right, the type field is probably the "
            "wrong column.")
    if groups:
        messages.addMessage(
            "Treatment groups: "
            + "; ".join(f"{g} ({len(v)} value(s))"
                        for g, v in groups.items()))
    return groups


def _categories_from_table(rows, cat_values, messages):
    """Value-table rows -> (population values, {group: [values]}).

    Columns: category value | group name | in population? The grid
    retires the ';' / ',' / ':' syntax that produced a group called
    'shop, school' matching nothing (field test, v1.16.8).
    """
    pop_vals, groups = [], {}
    known = set(cat_values or [])
    unknown = []
    for row in rows:
        val = row[0] if row else ""
        grp = row[1] if len(row) > 1 else ""
        inpop = (row[2] if len(row) > 2 else "true").strip().lower()
        if not val:
            continue
        if known and val not in known:
            unknown.append(val)
        if inpop not in ("false", "no", "0", "n"):
            pop_vals.append(val)
        if grp:
            groups.setdefault(grp, []).append(val)
    if unknown:
        raise arcpy.ExecuteError(
            f"These values are not in the category field: "
            f"{', '.join(unknown[:6])}. The field holds: "
            f"{', '.join(sorted(known)[:12])}"
            + ("..." if len(known) > 12 else ""))
    empty = [g for g, vs in groups.items() if not vs]
    if empty:
        raise arcpy.ExecuteError(
            f"Group(s) {', '.join(empty)} have no values - a group "
            "that matches nothing would only produce columns of "
            "zeros.")
    messages.addMessage(
        f"Categories: population = "
        f"{', '.join(pop_vals) if pop_vals else '(all rows)'}; "
        + "; ".join(f"{g} = {', '.join(v)}" for g, v in groups.items())
        if groups else "no groups")
    return pop_vals, groups


def _collect_barriers(rows, agg, unit, main_sr, messages):
    """Several barrier sources -> ONE friction frame (v1.17). Each
    source is read by its own route (lines, polygons, points, table,
    raster); the overlap rule then combines whatever lands in the
    same cell - which is what finally makes additive stacking
    reachable: a river, a railway AND a lake in one run.

    v1.66.0 (BACKLOG 516): each row may carry a ROLE (R-57) - ground,
    obstacle or way - and the engine's combine_sources() puts them
    together, with the floor of R-58."""
    from equipop.friction import combine_sources, role_of
    parts = []
    for row in rows:
        src = row[0]
        fld = row[1] if len(row) > 1 else None
        cls = row[2] if len(row) > 2 else None       # BACKLOG 306
        try:
            role = role_of(row[3] if len(row) > 3 else None)
        except ValueError as exc:
            raise arcpy.ExecuteError(f"Barrier table, {src}: {exc}")
        parts.append(_barrier_frame(src, fld or None, agg, unit,
                                    main_sr, None, None, messages,
                                    class_field=(str(cls) or None)
                                    if cls else None, role=role))
    out = combine_sources(parts, _agg_key(agg),
                          say=messages.addMessage)
    messages.addMessage(
        f"{len(parts)} barrier sources -> {len(out)} friction cells "
        f"(overlap rule: {_agg_key(agg)}).")
    return out


def _write_failure(exc, what, target):
    """Say which of the three things went wrong, in the words the
    1.17 field round earned - and never throw the original away.

    v1.24: the add-fields path had no lock handling at all. The
    UPDATE path has retried and explained since 1.17; adding NEW
    fields fell straight through to a message about geodatabases,
    which was wrong for John's shapefile (locked by being open in a
    map) and wrong again for his geodatabase (sitting in OneDrive).
    A previous version also swallowed the original error entirely,
    so the real reason had to be rediscovered by hand.
    """
    text = str(exc)
    low = text.lower()
    path = str(target)
    if ("cannot open" in low or "does not exist" in low
            or "000732" in low):
        # BACKLOG 310. A MISSING TARGET IS NOT A LOCK, and saying so
        # cost John a hunt for an open attribute table after a
        # five-minute run. "cannot open" means the path is wrong or
        # the dataset is gone - waiting, closing tables and leaving
        # OneDrive will not help.
        why = ("That dataset could not be opened. The path above does "
               "not point at anything ArcGIS can find. If it ends in "
               "an underscore and a number, it is probably a LAYER "
               "NAME rather than a table name - Pro does that to "
               "GeoPackage layers - so pick the dataset from the "
               "Catalog pane instead of the map, or write to a file "
               "geodatabase.")
    elif "lock" in low or "000852" in low or "schema" in low:
        why = ("Something is holding this data, so new fields cannot "
               "be added. Usual causes: an open ATTRIBUTE TABLE for "
               "this layer, an active edit session, the file open in "
               "another program, or a sync client (OneDrive, Dropbox) "
               "touching it. A SHAPEFILE also takes a schema lock "
               "simply by being in an open map - remove the layer, or "
               "write somewhere else.")
        if ".shp" in path.lower():
            why += (" (Shapefiles are the strictest here; a file "
                    "geodatabase is not affected by being in a map.)")
    elif "not nullable" in low:
        # BACKLOG 147: dBASE has no empty value for a number
        why = ("A shapefile cannot store nulls, so the 'leave their "
               "results Null' rung cannot be written there. Choose "
               "'give them results, counting as zero' instead, or "
               "write to a file geodatabase, where nulls work.")
    elif ("cannot add field" in low or "already exist" in low
          or ("field '" in low and "exist" in low)):
        # BACKLOG 144/135: a FIELD refusal, not a busy target
        why = ("ArcGIS refused one of the result fields by name. The "
               "usual causes are two names that differ only in "
               "upper/lower case (GIS field names ignore case), a "
               "field of that name already present, or the format's "
               "own limits. This is not a lock, so waiting will not "
               "help.")
    elif "not supported" in low:
        why = ("This format does not support the operation at all.")
    else:
        why = "The target refused the change."
    # BACKLOG 145: the sync-folder note used to be appended to EVERY
    # failure, asserting a cause with certainty. It fired on three of
    # John's failures in one evening and was the cause of NONE of
    # them - the causes were a held file, a case collision, and a
    # shapefile's inability to hold nulls. A note that names a
    # probable cause must not name it as the cause, and it has no
    # business appearing when the reason is already known.
    if _in_sync_folder(path) and ("lock" in low or "000852" in low
                                  or "schema" in low):
        why += (" This path is also inside a cloud-synced folder "
                "(OneDrive, Dropbox), which Esri does not support and "
                "which can cause exactly this - but it is only one of "
                "the possibilities above.")
    return arcpy.ExecuteError(
        f"Could not {what} on {path}. {why} You can also choose "
        f"Output = 'New feature class' and point it at a file "
        f"geodatabase, which writes somewhere fresh and needs no "
        f"lock on the input. "
        f"(ArcGIS said: {text.strip()})")


def _in_sync_folder(path):
    """OneDrive, Dropbox and friends - named by Esri as a cause of
    exactly this class of failure."""
    low = str(path).lower()
    return any(m in low for m in ("onedrive", "dropbox", "google drive",
                                  "sharepoint", "icloud", "box sync"))



def _field_names(target):
    """The names a target carries right now, lower-cased. Used to
    tell what a failed write left behind (BACKLOG 145)."""
    try:
        return {f.name.lower() for f in arcpy.ListFields(target)}
    except Exception:
        return set()


def _is_field_refusal(exc) -> bool:
    """Is this ArcGIS refusing a FIELD, rather than a busy target?

    BACKLOG 135. A field refusal cannot be cured by waiting, so it
    must not go down the retry path. John met three in one evening
    and all three were retried pointlessly:
        TypeError:    cannot add field: 'N246'      (held file)
        TypeError:    cannot add field: 'Tba400'    (case collision)
        RuntimeError: The field is not nullable. [N100]
    ExecuteError 000852 is Esri's generic "cannot add field", which
    covers a locked file too - so it stays out of this list and keeps
    its retries.
    """
    t = str(exc).lower()
    # BACKLOG 463: "field 'T_pharma_200' exist" (ExtendTable, Pro 3.x)
    # was matched only for names starting with N, so it went down the
    # retry path and was reported as a refused change.
    return ("cannot add field" in t and "000852" not in t) or \
           "not nullable" in t or "already exist" in t or \
           ("field '" in t and "exist" in t)


def _undo_partial(target, before, messages):
    """Remove fields a failed write left behind (BACKLOG 145).

    ExtendTable is not atomic. John's run added N400, Dist400 and
    TBa400, hit a clash on the fourth, and EquiPop then told him
    "Nothing was changed" - the single most damaging sentence it can
    get wrong, because someone who believes it will not go looking.
    Either the claim is true or it is not made.
    """
    after = _field_names(target)
    added = sorted(after - before)
    if not added:
        return []
    try:
        arcpy.management.DeleteField(target, added)
        left = sorted(_field_names(target) - before)
    except Exception:
        left = added
    if left:
        messages.addWarningMessage(
            "The write failed part way and left these fields behind, "
            "which could not be removed: " + ", ".join(left) +
            ". They hold no results - delete them before running "
            "again.")
    else:
        messages.addMessage(
            "The write failed part way; the " + str(len(added)) +
            " field(s) it had already added have been removed, so "
            "the target is as it was.")
    return left

def _set_aliases(where, names, kw, messages):
    """Give each result field its description as a FIELD ALIAS.

    v1.56.0, BACKLOG 410. John's first live run of the between/within
    split showed MLDb_ / MLDw_ / MLDsh_ in the table header and
    nothing to say what they were. Pro shows a field's alias in the
    header, so the description goes where he looked.

    Only a GEODATABASE keeps an alias; a shapefile cannot, and a
    GeoPackage is not dependable, so other targets are told once where
    the descriptions are instead. Keyed on the ENGINE's name, so a
    field renamed or shortened on the way in keeps its meaning (the
    same rule as the run record, BACKLOG 348). And it may never fail a
    run: the results are written and verified before this starts.
    """
    where_said = "in the [columns] lines above and in the run manifest"
    if not _keeps_aliases(where, messages, where_said):
        return
    try:
        from equipop.describe import describe_all
        said = describe_all(list(names), kw)
    except Exception as exc:                         # pragma: no cover
        messages.addWarningMessage(
            f"Field descriptions could not be prepared ({exc}); the "
            "results are complete.")
        return
    _alias_each(where, {field: said.get(key)
                        for key, field in names.items()}, messages,
                where_said)


def _keeps_aliases(where, messages, where_said=None):
    """A geodatabase keeps aliases; any other target is told so once
    (BACKLOG 410)."""
    if _in_container(where, (".gdb", ".sde")):
        return True
    messages.addMessage(
        "Field aliases - a description on each new field - need a "
        "geodatabase target; this one cannot keep them."
        + (f" What each column holds is {where_said}." if where_said
           else ""))
    return False


def _alias_each(where, texts, messages, where_said=None):
    """Each field's alias set after the results are written, the first
    refusal ending the aliases and never the run (BACKLOG 410)."""
    done = 0
    for field, text in texts.items():
        if not text:
            continue
        if len(text) > 255:                      # a geodatabase's limit
            text = text[:252] + "..."
        try:
            arcpy.management.AlterField(where, field,
                                        new_field_alias=text)
            done += 1
        except Exception as exc:
            messages.addWarningMessage(
                f"Field aliases could not be set ({exc}) - the results "
                "are complete and verified; only the descriptions in "
                "the table header are missing."
                + (f" They are {where_said}." if where_said else ""))
            return
    if done:
        messages.addMessage(
            f"{done} field(s) carry a description as their alias - "
            "Pro shows it in the table header.")


@contextlib.contextmanager
def _staged_feature_class(out, shape, sr, messages):
    """A NEW feature class that a tool then writes row by row - 1b's
    hexagons, tool 7's trips, tool 7b's layers (BACKLOG 535) - yielding
    the path to write to.

    BACKLOG 541, the external reviews of 1.69.0.dev7 and dev9 (F01): an
    output of the name was DELETED FIRST, so a rerun that failed while
    writing left an empty feature class where the last good one had
    been. Now, when `out` exists, the new one is written BESIDE it -
    the same place, its name with _eqp_new - and takes `out`'s name
    only when it is complete: the old one is deleted, the new one
    renamed, and only then is "replaced" said. A run that fails before
    that leaves the old one as it was and removes its own half; an old
    one that cannot be deleted - open in a map, or held by another
    program - stops the run with a message, the new results complete
    under their own name. (The first 1.69.0 builds called
    CreateFeatureclass over the old one, and Pro itself stopped - John,
    3 December 2026; 535 says what was and was not found.)"""
    staged = out
    if _target_exists(out):
        staged = _staging_name(out)
    _note_step(f"creating {staged}")
    ws, name = os.path.split(str(staged).replace("\\", "/"))
    arcpy.management.CreateFeatureclass(ws, name, shape,
                                        spatial_reference=sr)
    try:
        yield staged
    except BaseException:
        if staged != out:
            try:
                arcpy.management.Delete(staged)
            except Exception:                        # pragma: no cover
                pass
            messages.addWarningMessage(
                f"The run stopped before its new output was complete; "
                f"{out} is left as it was.")
        raise
    if staged == out:
        return
    _note_step(f"replacing {out} with {staged}")
    # BACKLOG 557, the external review of 1.69.0.dev20 (F01, again):
    # the old output was DELETED and then the new one renamed, so a
    # rename that failed left the old name empty. Now the old one is
    # moved aside first, the new one takes the name, and only then is
    # the old one deleted: at every step one complete output has the
    # name or is put back under it, and a message says where each is.
    aside = _staging_name(out, "_eqp_old")
    try:
        arcpy.management.Rename(out, aside)
    except Exception as exc:
        first = (str(exc).strip().splitlines()
                 or [exc.__class__.__name__])[0]
        raise arcpy.ExecuteError(
            f"{out} already exists and could not be replaced ({first}). "
            "It may be open in a map or in another program: remove it "
            "from the map, or give the output a new name, and run "
            f"again. This run's results are complete in {staged}.")
    try:
        arcpy.management.Rename(staged, out)
    except Exception as exc:
        first = (str(exc).strip().splitlines()
                 or [exc.__class__.__name__])[0]
        try:
            arcpy.management.Rename(aside, out)
            old = f"The old {out} is back under its name"
        except Exception:
            old = f"The old {out} is kept, complete, as {aside}"
        raise arcpy.ExecuteError(
            f"The new output could not take the name {out} ({first}). "
            f"{old}; this run's results are complete in {staged}.")
    try:
        arcpy.management.Delete(aside)
    except Exception:
        messages.addWarningMessage(
            f"The old {out} could not be deleted: it is kept as "
            f"{aside}. Delete it when Pro has let go of it.")
    messages.addMessage(f"{out} existed and was replaced.")


def _staging_name(out, mark="_eqp_new"):
    """`out`'s place and name, with _eqp_new (or _eqp_old, for the old
    output moved aside: BACKLOG 557) before any extension - a name not
    taken there (BACKLOG 541)."""
    ws, name = os.path.split(str(out).replace("\\", "/"))
    base, ext = os.path.splitext(name)
    for i in range(1, 100):
        cand = f"{ws}/{base}{mark}{'' if i == 1 else i}{ext}"
        if not _target_exists(cand):
            return cand
    raise arcpy.ExecuteError(                        # pragma: no cover
        f"{ws} holds {base}{mark} to {base}{mark}99 - left by "
        "earlier runs that stopped. Delete them, and run again.")


def _dataset_key(path):
    """BACKLOG 556: one spelling for one dataset, to tell whether an
    output is one of a tool's inputs - capital letters and slashes
    aside (Windows), a GeoPackage table with or without Pro's 'main.',
    a shapefile with or without .shp.

    BACKLOG 571: and the folders it is in spelled one way - no doubled
    slash, no "." or "x/.." on the way - and, where the workspace is
    on this disk, as the disk itself names it: a mapped drive and its
    \\\\server\\share, a link and what it leads to, are one place."""
    import posixpath
    p = str(path).strip().replace("\\", "/").rstrip("/")
    ws, _, name = p.rpartition("/")
    if ws.lower().endswith(".gpkg") and name.lower().startswith("main."):
        name = name[5:]
    if name.lower().endswith(".shp"):
        name = name[:-4]
    if not ws:
        return name.lower()
    try:
        if os.path.exists(ws):
            ws = os.path.realpath(ws).replace("\\", "/")
    except (OSError, ValueError):                    # pragma: no cover
        pass
    return f"{posixpath.normpath(ws)}/{name}".lower()


def _input_keys(value):
    """The place, or places, an input can be said to be at: what was
    given, when that is a path, and what Pro's Describe says its
    dataset is - a layer in the map is given by its NAME, which is no
    place at all (BACKLOG 571)."""
    text = str(value or "").strip()
    keys = set()
    if not text:
        return keys
    # as given: a path is a place. A bare name is the layer's name in
    # the map - and it is kept too, so that an output given by the
    # same bare name, which Pro puts in the current workspace, is
    # refused and not guessed at
    keys.add(_dataset_key(text))
    try:
        cat = getattr(arcpy.Describe(value), "catalogPath", None)
    except Exception:
        cat = None
    if cat:
        keys.add(_dataset_key(cat))
    return keys


def _place_clash(inputs, outputs):
    """EVERY INPUT AND OUTPUT OF A RUN, RESOLVED TOGETHER (BACKLOG 571,
    the external review of 1.71.0.dev8, its G4). Returns None, or
    (which output, a sentence) for the first output that is another
    output's place or an input's.

    `inputs` and `outputs` are lists of (what it is called, its value);
    an empty value is passed over. The staged writer protects ONE
    output from a failed run (541); it cannot know that the place it
    is told to replace was written a moment ago by the same run. Tool
    7b with the chain and the people both given memory/p wrote the
    people, replaced them with the chain, and said "replaced"."""
    def cap(text):
        return text[:1].upper() + text[1:]
    seen = {}
    for i, (what, path) in enumerate(outputs):
        if not path:
            continue
        key = _dataset_key(path)
        if key in seen:
            other, typed = seen[key]
            twice = ("" if str(typed) == str(path) else
                     f" (also given as {typed}: it is one place)")
            return i, (
                f"{cap(other)} and {what} are both to be written to "
                f"{path}{twice}. The second would replace the first. "
                "Give each output a place of its own.")
        seen[key] = (what, path)
    read = [(what, value, _input_keys(value))
            for what, value in inputs if value]
    for i, (what, path) in enumerate(outputs):
        if not path:
            continue
        key = _dataset_key(path)
        for in_what, value, keys in read:
            if key in keys:
                named = ("" if str(value) == str(path)
                         else f" ({value})")
                return i, (
                    f"{cap(what)}, {path}, is {in_what}{named}: the run "
                    "would write over what it reads. Give the output a "
                    "new name.")
    return None


def _keep_apart(inputs, outputs):
    """Stop the run, BEFORE ANYTHING IS COPIED OR WRITTEN, when two of
    its outputs are one place or an output is one of its inputs."""
    hit = _place_clash(inputs, outputs)
    if hit:
        raise arcpy.ExecuteError(hit[1] + " Nothing was written.")


def _say_place_clash(pm, inputs, outputs):
    """The same, while the dialog is still open: on the box at fault.
    `inputs` and `outputs` are lists of (what it is called, the box's
    name)."""
    try:
        hit = _place_clash([(w, _txt(pm, b)) for w, b in inputs],
                           [(w, _txt(pm, b)) for w, b in outputs])
    except Exception:                                # pragma: no cover
        return
    if hit and pm.get(outputs[hit[0]][1]) is not None:
        pm[outputs[hit[0]][1]].setErrorMessage(hit[1])


class _one_run:
    """THE OUTPUTS OF ONE RUN, AND HOW FAR THEIR WRITING GOT (BACKLOG
    571). A tool with several outputs writes them one after another,
    and each replaces what an earlier run left at its place as soon as
    it is complete. A run that stops at its LAST output has then
    replaced the others: tool 7b, run a second time into the same four
    places and stopped while writing the chain, left this run's
    people, destinations and trips beside the first run's chain - and
    said only that the chain was "left as it was". Four feature
    classes that look like one result and are two.

    So when a run stops while writing, it says which outputs are its
    own and which are not:

        with _one_run(messages, [(what, place, staged), ...]) as own:
            own.start(place)
            ... write it ...
            own.done(place)

    `staged` says how the output is written: True for a new feature
    class that is made beside an old one and swapped in when complete
    (_staged_feature_class: unfinished, it leaves the old one as it
    was - and where there was none, its own half under the name);
    False for a copy of an input, which replaces an old output at once
    and is then given its results."""

    def __init__(self, messages, outputs):
        self.messages = messages
        self.outputs = [(w, p, bool(st)) for w, p, st in outputs if p]
        self.begun, self.finished, self.before = [], [], {}

    def __enter__(self):
        # what was at each place before this run wrote anything
        self.before = {_dataset_key(p): _target_exists(p)
                       for _, p, _ in self.outputs}
        return self

    def start(self, place):
        self.begun.append(_dataset_key(place))

    def done(self, place):
        self.finished.append(_dataset_key(place))

    def __exit__(self, kind, exc, tb):
        if kind is None:
            return False
        try:
            self.messages.addWarningMessage(self._account())
        except Exception:                            # pragma: no cover
            pass
        return False

    def _account(self):
        mine, not_mine, mixed = [], [], False
        for what, path, staged in self.outputs:
            key = _dataset_key(path)
            there = _target_exists(path)
            if key in self.finished:
                mine.append(f"{what} ({path})")
                mixed = True
                continue
            if key in self.begun and there and not staged:
                state = "a copy that did not get all its results"
                mixed = True
            elif key in self.begun and there and not self.before.get(key):
                state = ("begun by this run and NOT whole: delete it")
                mixed = True
            elif there:
                state = "what is there is an earlier run's"
            else:
                state = "nothing is there"
            not_mine.append(f"{what} ({path}) - {state}")
        if not mixed:
            return ("The run stopped before any of its outputs was "
                    "complete: " + "; ".join(not_mine) + ".")
        return (
            "THE RUN STOPPED WHILE IT WAS WRITING, SO ITS OUTPUTS DO "
            "NOT BELONG TOGETHER. "
            + ("Complete, and this run's: " + "; ".join(mine) + ". "
               if mine else "")
            + "NOT complete, or not this run's: " + "; ".join(not_mine)
            + ". Do not use them together: run again, into the same "
            "places or new ones.")


def _names_for(out, names, messages):
    """The names `names` take in `out`'s workspace (BACKLOG 536). A file
    geodatabase reserves SQL words - GROUP, FROM, ORDER, WHERE... - and
    Pro gives such a field a trailing underscore when it is added: tool
    7b's Group became Group_, and the run stopped at its first row with
    "Cannot find field 'Group'" (John, 4 December 2026). Each name is
    asked of arcpy.ValidateFieldName first and written as it answers;
    the run says which changed."""
    ws = os.path.dirname(str(out).replace("\\", "/"))
    fields = []
    for c in names:
        try:
            v = arcpy.ValidateFieldName(c, ws)
        except Exception:
            v = c
        fields.append(str(v) if v else c)
    changed = [(c, f) for c, f in zip(names, fields) if f != c]
    if changed:
        messages.addWarningMessage(
            f"{ws} does not take these field names - they are reserved "
            "words there - so they are written as "
            + ", ".join(f"{c} -> {f}" for c, f in changed) + ".")
    return fields


def _aliases_after(out, texts, names, messages):
    """The new writers' aliases, after their rows: AddField gets none,
    and only a geodatabase gets any (BACKLOG 410's rule, which 1.69.0's
    writers broke by giving every AddField an alias on any target)."""
    _note_step(f"field aliases on {out}")
    if _keeps_aliases(out, messages):
        _alias_each(out, {c: texts.get(c) for c in names}, messages)


def _add_columns(layer, oid, sub, fresh, messages):
    """Add result columns to a layer, whichever way the target allows.

    Everything goes through the CATALOG PATH, not the layer object: a
    GeoPackage refuses both ExtendTable and AddField when handed the
    layer and accepts the path (v1.22.1, John proved it directly).
    """
    target = _ref(layer)
    first = None
    before = _field_names(target)
    try:
        arcpy.da.ExtendTable(target, oid, sub, str(oid))
        return "bulk"
    except Exception as exc:
        first = exc
        # BACKLOG 135. This used to read `if "not supported" not in
        # str(exc)` and treat EVERYTHING else as a transient lock,
        # retrying twice. Three of John's 1.29.6 field failures came
        # through here and NONE was a lock: a held file, group names
        # colliding on case, and nulls in a shapefile. Retrying a
        # FIELD-LEVEL refusal cannot help, and it ran against a
        # half-written table each time.
        if _is_field_refusal(exc):
            _undo_partial(target, before, messages)   # BACKLOG 145
            raise _write_failure(first, "add the result fields",
                                 target)
        if "not supported" not in str(exc).lower():
            # a genuine lock or a busy target: transient, so retry -
            # the way the update path has since 1.17.
            for attempt in range(2):
                time.sleep(1.5)
                messages.addWarningMessage(
                    f"The target refused the write (attempt "
                    f"{attempt + 1}/2) - retrying...")
                try:
                    arcpy.da.ExtendTable(target, oid, sub, str(oid))
                    return "bulk"
                except Exception as exc2:
                    first = exc2
            _undo_partial(target, before, messages)   # BACKLOG 145
            raise _write_failure(first, "add the result fields",
                                 target)
    messages.addMessage(
        "This target does not support the fast bulk write, so the "
        "results are written row by row instead. Same numbers, "
        "slower - a large layer will take noticeably longer.")
    def _is_text(nm):                   # tool 1b's area names, BACKLOG 521
        return sub.dtype[nm].kind in "US"

    for name in fresh:
        try:
            arcpy.management.AddField(target, name,
                                      "TEXT" if _is_text(name)
                                      else "DOUBLE")
        except Exception as exc:
            raise _write_failure(exc, f"add the result field "
                                 f"'{name}'", target)
    pos = {int(r): i for i, r in enumerate(sub[str(oid)])}
    try:
        with arcpy.da.UpdateCursor(target, [str(oid)] + fresh) as cur:
            for row in cur:
                i = pos.get(int(row[0]))
                if i is None:
                    continue
                for j, nm in enumerate(fresh, start=1):
                    row[j] = (str(sub[nm][i]) if _is_text(nm)
                              else float(sub[nm][i]))
                cur.updateRow(row)
    except Exception as exc:
        raise _write_failure(exc, "fill the new result fields",
                             target)
    return "row-by-row"


def _run_tool(engine, layer, messages, treat_fields=(), value_fields=(),
              weight_field=None, k_text="", r_text="", tau_text="",
              stats_list=(), pct_text="", half_life=0.0,
              decay_model="negexp", decay_calibration="half-life",
              unit=100.0,
              self_potential=1.0,
              coord_source=None, x_field=None, y_field=None,
              barrier=None, barrier_field=None, barrier_agg="",
              barrier_x=None, barrier_y=None,
              cat_field=None, pop_values_text="", treat_values_text="",
              existing="Overwrite", out_mode="Append to input",
              out_fc=None, out_table=None, extra_dem=None,
              roundtrip=False, auto_project=False,
              short_names=False, decay_eps: float = 1e-6,
              cat_rows=None, barrier_rows=None,
              ref_rows=None, treat_rows=None, treat_value_field=None,
              ref_mode=None, treat_mode=None, treat_cat_field=None,
              keep_outside=True, typed_as_rows=False,
              rest_group=None, rest_in_population=True,
              groups_count="persons", half_life_field=None,
              half_life_from_dist=None, decay_bins: int = 10,
              seed=None, overshoot=None, originrule=None,
              table_crs=None, decompose_field=None, min_group=None):
    """The single glue path both machines share (stub-validated)."""
    _announce_version(messages)        # BACKLOG 314, first line of
                                       # every run: which code is this?
    # BACKLOG 571: every place of the run, together, before anything
    # is read or written. The results table is written with no
    # question asked: given the input table's own file, it would have
    # replaced the input with two coordinates and the results.
    _keep_apart(
        [("the input", layer), ("the barrier layer", barrier),
         ("the elevation raster", extra_dem)]
        + [("a barrier layer", r[0]) for r in (barrier_rows or [])
           if r],
        [("the new feature class",
          out_fc if str(out_mode).startswith("New") else None),
         ("the results table", out_table)])
    import pandas as pd
    from equipop.stata_bridge import dispatch

    extra = list(treat_fields) + list(value_fields) \
        + ([weight_field] if weight_field else []) \
        + ([cat_field] if cat_field else []) \
        + ([treat_cat_field] if treat_cat_field else []) \
        + ([half_life_field] if half_life_field else []) \
        + ([decompose_field] if decompose_field else [])    # 405
    # the same column can now be named by more than one box (the two
    # type fields are usually the same), and arcpy refuses a field
    # list with a repeat
    extra = list(dict.fromkeys(f for f in extra if f))
    t_all = time.time()
    stages = []
    with _stage(messages, "reading input", stages), _speaking(messages):
        got = _read_input(layer, coord_source, x_field,
                          y_field, extra, messages,
                          auto_project=auto_project,
                          table_sr=table_crs)
        kind, data, oid = got

    # BACKLOG 329. THE CAPABILITY DID NOT EXIST, only the refusal.
    # 1.49.1 fixed the DIALOG check for 327 - the .csv is demanded only
    # when the mode is Append to input - and John's next run met the
    # SAME SENTENCE from line 1570, inside this function. The message
    # was not duplicated: it was the only thing here. These four lines
    # read
    #     if kind == "table":  ...  elif out_mode.startswith("New"):
    # so a TABLE input could never reach the New-feature-class branch
    # at all. The dialog had stopped refusing and the execution path
    # had nothing to run. Fixing a validator does not build a feature.
    #
    # A table input now has three honest destinations - a .csv, a new
    # feature class, or both - and the refusal survives only for the
    # one case that has nowhere to go.
    new_points = kind == "table" and out_mode.startswith("New")
    if kind == "table":
        if not out_table and not new_points:
            raise arcpy.ExecuteError(
                "A table input cannot be appended to - a .csv on disk "
                "is not a feature class. Either set the output table "
                "(.csv), where the results arrive with your "
                "coordinates, or choose Output = New feature class "
                "and give it a path.")
        if new_points and not out_fc:
            raise arcpy.ExecuteError("New feature class chosen - "
                                     "please set the output name/path.")
        if new_points:
            # XYTableToPoint carries EVERY column of the table across,
            # not just the ones EquiPop read, so the points arrive
            # usable: the census counts are on the layer beside the
            # results that came from them. After this the input IS a
            # feature class with an identifier of its own, so `kind`
            # changes and the whole ordinary write path below runs
            # unaltered - the shapefile name check, keep-both,
            # ExtendTable, the verification and the manifest.
            #
            # THE SPATIAL REFERENCE IS PASSED EXPLICITLY EVEN WHEN
            # UNKNOWN. arcpy's own default for coordinate_system is
            # GCS_WGS_1984, so omitting it would stamp Irish Grid
            # eastings as degrees of longitude and the layer would
            # claim a projection it does not have. An EMPTY
            # SpatialReference() says "unknown", which is true, and
            # BACKLOG 313's rule - never guess a CRS, never be silent
            # about a missing one - is kept in the direction that
            # applies here: the numbers are metres either way, it is
            # only the map that cannot place them.
            sr = table_crs if table_crs is not None \
                else arcpy.SpatialReference()
            _ex = getattr(got, "extras", None) or {}
            _xf = _ex.get("x_field") or x_field
            _yf = _ex.get("y_field") or y_field
            arcpy.management.XYTableToPoint(layer, out_fc, _xf,
                                            _yf, None, sr)
            messages.addMessage(
                f"Table turned into points at {out_fc} ("
                f"{len(data['x'])} rows, every column carried across);"
                " results go there, the input table untouched.")
            if table_crs is None:
                messages.addWarningMessage(
                    "NO COORDINATE SYSTEM WAS DECLARED for the X/Y "
                    "columns, so the new feature class is written with "
                    "an UNKNOWN one. EquiPop refuses to guess: your "
                    "numbers are unaffected - the distances are in "
                    "whatever unit the columns are - but Pro cannot "
                    "place the layer on a basemap or reproject it "
                    f"until it knows. Fix it either way: fill "
                    "'Coordinate system of the X/Y columns' and run "
                    "again, or run Define Projection on "
                    f"{out_fc}. For a UK/Ireland grid that is usually "
                    "Irish Grid (EPSG:29902) or British National Grid "
                    "(EPSG:27700).")
            layer, kind = out_fc, "point"
            # BACKLOG 164 all over again, and it bites HARDER here
            # than for a copy: a table has no identifier to preserve,
            # so the new feature class numbers its rows from scratch -
            # 1 in a geodatabase, 0 in a shapefile - and `oid` was
            # None a moment ago. The results are matched by POSITION,
            # so the row count must agree or nothing is written.
            oid = arcpy.Describe(layer).OIDFieldName
            fresh = arcpy.da.TableToNumPyArray(layer, [oid])[oid]
            if len(fresh) != len(data["x"]):
                raise arcpy.ExecuteError(
                    f"The points at {out_fc} number {len(fresh):,} "
                    f"where the table had {len(data['x']):,} rows. "
                    "Results are matched to rows by position, so "
                    "EquiPop will not guess which row is which. "
                    "Nothing was written. A row whose X or Y is empty "
                    "is dropped by the conversion - remove or fill "
                    "those rows and run again.")
            data[oid] = np.asarray(fresh, np.int64)
    elif out_mode.startswith("New"):
        if not out_fc:
            raise arcpy.ExecuteError("New feature class chosen - "
                                     "please set the output name/path.")
        arcpy.management.CopyFeatures(layer, out_fc)
        messages.addMessage(f"Copied input to {out_fc}; results go "
                            "there, input untouched.")
        layer = out_fc
        new_oid = arcpy.Describe(layer).OIDFieldName
        # BACKLOG 164. A copy carries the rows across but NOT the
        # identifiers: the destination assigns its own, from scratch,
        # in row order - a geodatabase from 1, a shapefile from 0.
        # So the copy's ids are not the input's ids, and until 1.30.1
        # this carried the INPUT's values over and joined the results
        # on them.
        #
        # John's field run, 682 points: the input was a shapefile
        # numbered FID 0..681, the copy a geodatabase numbered
        # OBJECTID 1..682. Every result landed ONE ROW EARLY and the
        # last row received nothing. Only the Null was visible, and
        # only because he looked - the run was in `proportional`, so
        # N_25 read 25 and N_50 read 50 in every row and the shift
        # could not be seen in them at all. Live since v1.20.
        #
        # The old message said results were "matched on row order,
        # which the copy preserves". They were matched on VALUES.
        # That sentence was the reassurance that stopped anyone
        # looking, so the fix makes it true rather than deleting it:
        # the copy's own ids are read back IN ROW ORDER and used.
        # This also repairs the case that never printed a message at
        # all - a geodatabase input whose OBJECTIDs have GAPS from
        # deleted rows, copied to a fresh contiguous 1..n.
        fresh = arcpy.da.TableToNumPyArray(layer, [new_oid])[new_oid]
        if len(fresh) != len(data["x"]):
            raise arcpy.ExecuteError(
                f"The copy at {out_fc} has {len(fresh):,} rows where "
                f"the input had {len(data['x']):,}. Results are "
                "matched to rows by position, so EquiPop will not "
                "guess which row is which. Nothing was written.")
        data[new_oid] = np.asarray(fresh, np.int64)
        if new_oid != oid:
            messages.addMessage(
                f"The copy names its row identifier '{new_oid}' where "
                f"the input called it '{oid}', and RENUMBERS it "
                f"({fresh[0]}..{fresh[-1]} where the input ran "
                f"{np.min(data[oid])}..{np.max(data[oid])}). Results "
                "are matched on row order, which the copy preserves.")
        oid = new_oid

    # BACKLOG 165. Truncation is a property of the TARGET, not of the
    # input, and until 1.30.2 this warning was raised in _read_input
    # on the INPUT. John's field run of 1.30.1 read a shapefile and
    # wrote to a geodatabase: he was warned that names would truncate,
    # and then N_33, Dist_33, T_LowInc_33 and R_LowInc_33 were written
    # in full, because nothing was ever going to truncate. A warning
    # that cannot come true teaches people to ignore warnings.
    #
    # QGIS has always got this right - check_target() asks about the
    # target - so Pro was the odd door out, which is the BACKLOG 103
    # shape again: the two doors disagreeing about when to speak.
    if kind != "table":
        _tgt = str(_catalog_of(layer) or layer)
        if _tgt.lower().endswith(".shp"):
            messages.addWarningMessage(
                "Shapefile target: field names cap at 10 characters. "
                "EquiPop will shorten them collision-free and print "
                "the mapping, but a file geodatabase keeps the full "
                "names.")

    x, y = data["x"], data["y"]
    n_missing = int((~(np.isfinite(x) & np.isfinite(y))).sum())
    if n_missing:
        messages.addMessage(f"{n_missing} rows with missing coordinates"
                            " -> Null results (EquiPop convention).")

    ref_weight = None
    cat_treats = {}          # v1.29.3: defined whether or not a
    pop_mask = None          # category field was given
    members = None           # BACKLOG 555: the rows each group names
    # v1.29.3, BACKLOG 85/86: this used to be `if cat_field:` - the
    # REFERENCE type field - so asking for grouped treatments without
    # restricting the reference population produced distances only,
    # silently. Found in QGIS by John (field, 3.42.1); the behavioural
    # parity test added for 86 then found the SAME fault here, in the
    # door that had been declared correct from reading the code. The
    # two ladders are independent: either type field is enough to
    # start.
    if cat_field or treat_cat_field:
        from equipop.categorical import categories_to_binary
        from equipop import categorical as _cat
        col = np.asarray(data[cat_field if cat_field
                              else treat_cat_field])
        # BACKLOG 467: the column's values in the form they are
        # matched by - a number is "1", not "1.0" - and what is typed
        # against them put in the same form (norm). The dropdown shows
        # an integer field as 1 and the reader holds it as 1.0, so a
        # value PICKED FROM THE DROPDOWN was refused as "not in the
        # type field".
        known = _cat.known(col)
        norm = _cat.matcher(col)
        if ref_rows is not None or treat_rows is not None:
            # v1.22: two tables, one per population. An EMPTY
            # reference table means every row belongs - which is how
            # "fast food per POI" and "fast food per eating place"
            # differ, without a tick to misread.
            pop_vals = _values_from_table(
                ref_rows, known, messages, "reference population",
                field=cat_field or treat_cat_field, norm=norm)
            # the treatment names its OWN type column (v1.23): it is
            # usually the same one, but reading it from a box in
            # another section was the hidden dependency John hit
            tcol = (np.asarray(data[treat_cat_field])
                    if treat_cat_field and treat_cat_field != cat_field
                    else col)
            tknown = _cat.known(tcol)
            groups = _groups_from_table(
                treat_rows, tknown, messages,
                field=treat_cat_field or cat_field,
                norm=_cat.matcher(tcol))
            # BACKLOG 144: names differing only in case cannot both
            # become columns - GIS field names ignore case. Refuse
            # here, not eight seconds later in the write, where John
            # met it as "cannot add field: 'Tba400'".
            from equipop.doors.fields import refuse_case_clashes
            try:
                refuse_case_clashes(
                    list(groups.values()) + ([rest_group] if rest_group
                                             else []),
                    "Two group names")
            except ValueError as e:
                raise arcpy.ExecuteError(str(e))
            pop_mask, _ = categories_to_binary(
                col, {},
                pop_values=(pop_vals or None) if cat_field else None)
            # BACKLOG 468: pop_mask, not pop_values. The reference
            # types are values of the REFERENCE type field; handed in
            # as pop_values they were looked for in the TREATMENT's
            # type field. With one field for both that is the same
            # thing. With two - shops by type, among the places in
            # one country - nothing matched, the population was
            # empty, and every T_ and R_ column was zero.
            _, cat_treats = categories_to_binary(
                tcol, groups, pop_mask=pop_mask,
                rest_group=rest_group, rest_in_population=None)
            # BACKLOG 555: which rows each group names, before the
            # reference population - to say why a group is 0
            members = _cat.group_members(tcol, groups,
                                         rest_group=rest_group)
        elif cat_rows:
            pop_vals, groups = _categories_from_table(
                cat_rows, known, messages)
            pop_mask, cat_treats = categories_to_binary(
                col, groups, pop_values=pop_vals or None,
                rest_group=rest_group,
                rest_in_population=rest_in_population)
        else:
            pop_vals = [v.strip() for v in
                        pop_values_text.replace(";", ",").split(",")
                        if v.strip()] or None
            pop_mask, cat_treats = categories_to_binary(
                col, treat_values_text or "", pop_values=pop_vals)

        # HOW MUCH each row counts in the treatment population.
        # Its own field, or the reference's if none was given
        # (v1.22, John: "the same should be possible for the
        # treatment population").
        # k is confined to the REFERENCE population (John, v1.23),
        # so the treatment is counted in the reference's own units -
        # which is what makes every R_ column a share by construction
        # rather than a ratio of two different things.
        tvf = weight_field
        if tvf and typed_as_rows and cat_treats:
            # BACKLOG 553, R-75: the user chose to count places - each
            # row of a group once, whatever the count field holds.
            from equipop.doors import rungs as _r
            messages.addMessage(_r.typed_as_places(tvf))
        elif tvf:
            tcol = np.nan_to_num(_numeric(data[tvf], tvf, "Input"))
            cat_treats = {g: v * tcol for g, v in cat_treats.items()}
            if treat_value_field and weight_field and \
                    treat_value_field != weight_field:
                messages.addWarningMessage(
                    f"The treatment population is counted in "
                    f"'{treat_value_field}' while the reference "
                    f"population is counted in '{weight_field}'. The "
                    f"R_ columns are then a RATIO of two different "
                    f"things, not a share, and can go above 1. That "
                    "is a real measure - just not a percentage.")
            else:
                messages.addMessage(
                    f"Treatment population counted in '{tvf}', the "
                    "same units as the reference - so every R_ column "
                    "is a share between 0 and 1.")
        else:
            messages.addMessage(
                "No value field given, so every row counts as one: "
                "the shares are shares of PLACES, not of people.")
        if cat_treats and members is not None:
            # BACKLOG 555, R-76 (John, 9 December 2026: "Run, but
            # warn"): a group that is 0 in every row is written as it
            # is, and the reason is said beside it
            from equipop.doors import rungs as _r
            counted = (np.nan_to_num(_numeric(data[tvf], tvf, "Input"))
                       if tvf and not typed_as_rows else None)
            for g, n, cause in _cat.zero_group_causes(
                    cat_treats, members, pop_mask, counted):
                messages.addWarningMessage(
                    _r.typed_group_zero(g, n, cause, tvf))
        outside = int((~pop_mask).sum())
        if keep_outside:
            # v1.22.2, John's rule: a row outside the reference
            # population counts as ZERO people - it is nobody's
            # neighbour - but it still gets results of its own. "If
            # it was a library it was counted as zero but it got the
            # results (fastfood / all eating establishments)."
            base = (_numeric(data[weight_field], weight_field, "Input")
                    if weight_field else np.ones(len(x)))
            ref_weight = np.nan_to_num(base) * pop_mask
            if outside:
                messages.addMessage(
                    f"{outside} row(s) are outside the reference "
                    "population: they count as zero people, so they "
                    "are nobody's neighbour - but they still get "
                    "their own results (what is around THEM). Untick "
                    "'keep rows outside...' to drop them instead.")
        else:
            x = np.where(pop_mask, x, np.nan)
            y = np.where(pop_mask, y, np.nan)
            if outside:
                messages.addMessage(
                    f"{outside} row(s) are outside the reference "
                    "population and are DROPPED: they get Null "
                    "results.")
        messages.addMessage(
            f"Reference population: {int(pop_mask.sum())} rows; "
            f"treatments: {', '.join(cat_treats) or '(none)'}")

    treat_names = list(treat_fields) + (list(cat_treats)
                                        if cat_field else [])
    if kind != "table":
        target = (out_fc if out_mode.startswith("New") and out_fc
                  else getattr(arcpy.Describe(layer), "catalogPath",
                               ""))
        wanted_pred = []
        if engine == "stats":
            for m in stats_list:
                m = (m or "").strip().lower()
                if m == "percentiles":
                    wanted_pred += [f"p{q}" for q in
                                    (pct_text or "").replace(",", " ")
                                    .split()]
                elif m:
                    wanted_pred.append(_MEASURE_KEY.get(m, m))
        txt = None if short_names else _refuse_shp_overflow(
            target, _predict_result_fields(
            engine, k_text, r_text, tau_text, treat_names,
            list(value_fields),
            wanted_pred or ["mean", "median", "gini"],
            decaying=bool(half_life), efforting=bool(
                barrier is not None or extra_dem),
            decomposing=bool(decompose_field and engine == "stats")))
        if txt:
            raise arcpy.ExecuteError(txt)

    _u = getattr(_read_input, "last_unit", "map units")   # 160
    # BACKLOG 155 + 160 + 445: any size above 0 since 1.63.0 - no part
    # of EquiPop rounds a fractional size any more, and a 2.5 m town
    # gives what a 100 m one does, scaled.
    if not float(unit) > 0:
        raise ValueError(
            f"[equipop] cell size must be greater than 0 {_u}; got "
            f"{float(unit):g}. It is the grid the neighbourhoods are "
            "built on, so there is no sensible zero.")
    unit = float(unit)
    kw = dict(unit_size=float(unit),
              self_potential=float(self_potential))
    # BACKLOG 99. None means "the dialog did not ask", which
    # only happens on the Python/Stata routes and in older
    # saved models; the engine then applies its own default.
    # A named mode is passed through untranslated, so the word
    # in the box is the word in the message, the manifest and
    # the manual.
    if overshoot is not None:
        kw["overshoot_mode"] = str(overshoot)
    if originrule is not None:
        # BACKLOG 290. Passed EXPLICITLY, like the overshoot mode and
        # for the same reason: a door that names no rule cannot be
        # measured against an answer key pinned to one.
        kw["self_rule"] = str(originrule)
    # BACKLOG 377, v1.53.2. `int(round(v))` on a float list was the
    # project's FOURTH k parser, and it is precisely the behaviour
    # equipop.doors.numbers.to_int was written to refuse - its own
    # docstring has said "a silently rounded k is a wrong answer that
    # looks right" since 1.47, and no Pro door ever called it. So
    # '1.000' in the k box ran with a neighbourhood of ONE PERSON and
    # wrote Mean_<field>_1, which reads as plausible unless you are
    # looking for it. John found it in machine 2 on 7 October 2026.
    # Radii keep going through the measurement reader: 500,5 metres is
    # a real distance and must stay valid - John's ruling, same day.
    kw["k_values"] = _intlist(k_text) or None
    kw["r_values"] = _numlist(r_text) or None
    if tau_text:
        kw["tau_values"] = _numlist(tau_text)
    if treat_fields:
        kw["treat"] = {f: _numeric(data[f], f, "Input")
                       for f in treat_fields}
    if cat_treats:                       # v1.29.3: not `cat_field and`
        kw.setdefault("treat", {}).update(cat_treats)
    if weight_field:
        kw["weight"] = _numeric(data[weight_field], weight_field,
                                "Input")
    if ref_weight is not None:
        # rows outside the reference population weigh nothing, so they
        # are nobody's neighbour - and this must win over the plain
        # population field, which knows nothing about the reference
        kw["weight"] = ref_weight

    if engine == "counts":
        kw["treat_are_counts"] = True
        fr_df = None
        # the CRS the POINTS were read in - not the layer's stored
        # one. Under auto-projection those differ, and handing the
        # barrier reader the stored (degree) CRS produced a grid
        # domain spanning metres-to-degrees: 290 million cells and
        # a 17 GiB allocation error (field test v1.16.5).
        # BACKLOG 466: worked out ONCE, for the barriers and for the
        # elevation raster alike, from what THIS run's read recorded.
        main_sr = getattr(_read_input, "last_sr", None) or \
            getattr(arcpy.Describe(layer), "spatialReference", None)
        if main_sr is None and (barrier_rows or barrier is not None
                                or extra_dem):
            messages.addWarningMessage(
                "The input declares NO COORDINATE SYSTEM (a table, "
                "with the box 'Coordinate system of the X/Y columns' "
                "left empty). Barriers and the elevation raster can "
                "therefore not be converted into it or checked "
                "against it: their coordinates are used as they are. "
                "If they are in another coordinate system than the "
                "table's X/Y columns, the result is wrong and nothing "
                "will say so - fill that box to have it handled.")
        if barrier_rows:
            with _stage(messages, "building barriers", stages), \
                    _speaking(messages):
                fr_df = _collect_barriers(barrier_rows, barrier_agg,
                                          unit, main_sr, messages)
        elif barrier is not None:
            from equipop.friction import combine_sources
            with _stage(messages, "building barriers", stages), \
                    _speaking(messages):
                fr_df = combine_sources(
                    [_barrier_frame(barrier, barrier_field,
                                    barrier_agg, unit, main_sr,
                                    barrier_x, barrier_y, messages)],
                    _agg_key(barrier_agg), say=messages.addMessage)
        if fr_df is not None or extra_dem:
            engine = "slope" if extra_dem else "friction"
            messages.addMessage(
                f"Distance ingredients: "
                f"{'barriers ' if fr_df is not None else ''}"
                f"{'terrain' if extra_dem else ''} -> effort engine "
                "(runtime grows with data; Rounds/N_tau columns "
                "replace/join Dist).")
            if fr_df is not None:
                kw["friction_file"] = fr_df
            if extra_dem:
                with _stage(messages, "reading elevation raster",
                            stages):
                    kw["dem"] = _raster_payload(
                        extra_dem, messages, main_sr)
            kw["roundtrip"] = bool(roundtrip)
            kw.pop("r_values", None)      # r on effort: not defined
            if half_life and half_life > 0:
                messages.addWarningMessage(
                    "Decay over effort is not available - decay "
                    "ignored for this run (backlogged).")
                half_life = 0.0
    if engine == "counts" and half_life_field:
        _check_fields_exist(layer, [half_life_field], "The input")
        kw["half_life_field"] = _numeric(
            data[half_life_field], half_life_field, "Input")
        kw["decay_bins"] = int(decay_bins or 10)
        messages.addMessage(
            f"Variable bandwidth: half-life from '{half_life_field}' "
            f"({np.nanmin(kw['half_life_field']):,.0f}-"
            f"{np.nanmax(kw['half_life_field']):,.0f} m), "
            f"{kw['decay_bins']} bins.")
    elif engine == "counts" and half_life_from_dist:
        kw["half_life_from_dist"] = int(half_life_from_dist)
        kw["decay_bins"] = int(decay_bins or 10)
        messages.addMessage(
            f"Self-calibrating bandwidth: each point's own "
            f"Dist_{int(half_life_from_dist)} becomes its half-life, "
            "so urban form sets the kernel.")
    if seed is not None:
        kw["seed"] = int(seed)
    # BACKLOG 318. THE MODEL WAS DROPPED ON THE VARIABLE ROUTES. It was
    # only forwarded when a FIXED half-life was given, so a half-life
    # taken from a field or from hlfromdist ran as NEGEXP whatever
    # model the user had chosen - silently. Found wiring 317, when
    # the calibration needed the same forwarding and the gap showed.
    # Now set once, for every route that decays.
    if engine == "counts" and ((half_life and half_life > 0)
                               or half_life_field
                               or half_life_from_dist):
        kw["decay_model"] = decay_model
        kw["decay_calibration"] = decay_calibration
        _report_calibration(decay_model, decay_calibration,
                            half_life, messages)
    if engine == "counts" and half_life and half_life > 0:
        kw["half_life_m"] = float(half_life)
        kw["decay_eps"] = float(decay_eps)
        messages.addMessage(
            f"Distance decay: {decay_model}, half-life "
            f"{float(half_life):g} m, cutoff {float(decay_eps):g} - "
            "the truncation distance is reported by the engine below "
            "(a bigger cutoff means a smaller search and a faster "
            "run).")

    if engine == "stats":
        vals = {f: _numeric(data[f], f, "Input")
                for f in value_fields}
        kw["values"] = vals
        wanted = []
        for m in stats_list:
            m = m.strip().lower()
            if not m:
                continue
            if m == "percentiles":
                qs = [q for q in (pct_text or "").replace(",", " ")
                      .split() if q]
                if not qs:
                    raise arcpy.ExecuteError(
                        "Percentiles ticked but none given - enter "
                        "plain numbers like: 10 25 75 90")
                wanted += [f"p{q}" for q in qs]
            else:
                wanted.append(_MEASURE_KEY.get(m, m))
        wanted = wanted or ["mean", "median", "gini"]
        if "gini" in wanted:
            for f, a in vals.items():
                if np.nanmin(a) < 0 if np.isfinite(a).any() else False:
                    raise arcpy.ExecuteError(
                        f"Gini is not defined for negative values and "
                        f"field '{f}' has some - untick Gini or use "
                        "a non-negative field.")
        kw["stats"] = {f: wanted for f in vals}
        messages.addMessage("Measures: " + " ".join(wanted) +
                            " (only these are calculated).")
        # BACKLOG 405. The group arrives as read - text or numbers -
        # and the engine checks the measures, the groups and the
        # minimum, so the wording is the same in every door.
        if decompose_field:
            kw["decompose_by"] = {decompose_field: data[decompose_field]}
            kw["min_group"] = min_group
        # BACKLOG 118, v1.31: the note that stood here - the two
        # machines using different modes - retired when machine 2
        # gained the ability to take a fraction of a cell. They
        # share one default again.

    messages.addMessage(
        f"Calculating ({engine} engine, {len(x)} rows, cell size "
        f"{float(unit):g} m). Progress and engine notes follow; "
        "bigger cells mean fewer origins and faster runs.")
    # BACKLOG 293. Pro has written a manifest since 1.26 and it was
    # HAND-MAINTAINED - which is why `overshoot` moved every k-based
    # number from 1.30 and appeared in no record until 1.47, and why
    # BACKLOG 148's complaint was possible at all. The engine now
    # describes its own arguments, and those rows are appended to the
    # same CSV under an `engine.` prefix, so a setting added to the
    # engine appears in the record with nothing here touched. No
    # second sidecar: Pro's CSV is the record a user already looks
    # for, and two files describing one run is how the project ended
    # up with two provenance systems in the first place.
    _runlog = None
    try:
        from equipop.meta import record
        _runlog = record(engine, len(x), {},
                         source=_catalog_of(layer) or str(layer))
    except Exception:                                # pragma: no cover
        _runlog = None
    with _stage(messages, "calculating", stages), _speaking(messages):
        res = dispatch(engine, x, y, provenance=_runlog, **kw)

    if kind == "table":
        with _stage(messages, "writing output table", stages):
            _results_csv(data, res, out_table, messages)
        _write_manifest(out_table, _manifest_rows(
            engine, layer, unit, k_text, r_text, tau_text, stats_list,
            pct_text, half_life, decay_model, decay_eps, barrier,
            barrier_field, barrier_agg, auto_project, len(x),
            list(res), stages, time.time() - t_all,
            population=_settings_rows(
                engine, ref_mode, treat_mode, weight_field,
                cat_field, treat_cat_field, keep_outside,
                self_potential, rest_group, groups_count,
                treat_fields, value_fields),
            source=_catalog_of(layer) or str(layer),
            overshoot=overshoot, originrule=originrule,
            seed=seed,
            engine_record=_finished(_runlog, res)), messages)
        messages.addMessage("[time] TOTAL: " + _hms(time.time()
                                                    - t_all))
        _unit_advice(messages, x, y, kw, float(unit))
        return

    names = {c: _field(c) for c in res}
    # BACKLOG 316. KEEP BOTH, and do it HERE - before the shortener,
    # for the reason in _keep_both_names.
    kept_both = {}
    if existing.startswith("Keep both"):
        # BACKLOG 463: the target's own list, case and all
        _already = {f.name for f in _target_fields(layer).values()}
        # AN EMPTY FIELD LIST IS NOT EVIDENCE THAT NOTHING EXISTS
        # (BACKLOG 311): with nothing read, nothing is renamed and the
        # run behaves as Overwrite would, which is the safe direction.
        names, kept_both = _keep_both_names(names, _already, messages)
    cat = getattr(arcpy.Describe(layer), "catalogPath", "")
    txt = _refuse_shp_overflow(cat, list(names.values()))
    if txt and not short_names:    # safety net: exact names
        raise arcpy.ExecuteError(txt)
    if txt and short_names:
        short = _shorten_names(list(names.values()))
        messages.addWarningMessage(
            "Shapefile target: result names shortened to 10 "
            "characters (collision-free). Mapping: "
            + "; ".join(f"{k} -> {v}" for k, v in short.items()))
        names = {c: short[n] for c, n in names.items()}
        _save_name_map(cat, [(k, v, "shortened for a shapefile")
                             for k, v in short.items()]
                       + [(k, v, "kept both - a column of this name "
                                 "already existed")
                          for k, v in kept_both.items()], messages)
    elif kept_both:
        # BACKLOG 316, John: record the mapping in the manifest,
        # beside the shortened-name mapping. The CSV used to be
        # written ONLY when a shapefile forced a shortening; a
        # keep-both rename is the same kind of fact and needs the same
        # record, so it is written whenever there is a mapping at all.
        _save_name_map(cat, [(k, v, "kept both - a column of this "
                                    "name already existed")
                             for k, v in kept_both.items()], messages)
    dtype = [(str(oid), np.int64)] + [(names[c], np.float64)
                                      for c in res]
    out = np.empty(len(x), dtype=dtype)
    out[str(oid)] = np.asarray(data[oid], np.int64)
    for c, v in res.items():
        out[names[c]] = v
    # BACKLOG 463: what the TARGET holds, matched without regard to
    # case - see _target_fields. `spelled` is each clashing name as
    # the target spells it, which is what a cursor must be given.
    have = _target_fields(layer)
    clash = [c for c in names.values() if c.lower() in have]
    spelled = {c: have[c.lower()].name for c in clash}
    if clash and not existing.startswith("Overwrite") \
            and not existing.startswith("Keep both"):
        raise arcpy.ExecuteError(
            f"Result fields already exist ({', '.join(clash[:4])}...). "
            "Choose Overwrite, Keep both, or write to a new feature "
            "class.")
    reusable = [c for c in clash
                if str(getattr(have[c.lower()], "type", "")).lower()
                in ("double", "single", "float")]
    stale = [c for c in clash if c not in reusable]
    # The layer's own view may lag the file (BACKLOG 309): a field it
    # cannot see is reached through the catalog path instead. When it
    # sees them all, the layer is used, as it always was.
    try:
        _seen = {f.name.lower() for f in arcpy.ListFields(layer)}
    except Exception:                                # pragma: no cover
        _seen = set()
    _via = layer
    if any(c.lower() not in _seen for c in clash):
        _via = _catalog_of(layer) or layer
    if reusable:
        # v1.16.5: UPDATE the existing columns instead of deleting
        # them. DeleteField rewrites the entire table, which is both
        # the slowest step there is AND what desynchronises a map
        # layer from its own file (field-test: symbology offering
        # fields the table no longer had).
        messages.addMessage(
            f"Updating {len(reusable)} existing EquiPop fields in "
            "place - no schema change, so the layer and its file stay "
            "in step.")
        back = {names[c]: c for c in res}
        with _stage(messages, "updating existing fields", stages):
            pos = {o: i for i, o in enumerate(
                np.asarray(data[oid], np.int64))}
            last = None
            for attempt in range(3):        # locks are often transient
                try:
                    with arcpy.da.UpdateCursor(
                            _via, [str(oid)]
                            + [spelled[c] for c in reusable]) as cur:
                        for row in cur:
                            i = pos.get(int(row[0]))
                            if i is None:
                                continue
                            for j, nm in enumerate(reusable, start=1):
                                row[j] = float(res[back[nm]][i])
                            cur.updateRow(row)
                    last = None
                    break
                except RuntimeError as exc:
                    last = exc
                    if "lock" not in str(exc).lower():
                        raise
                    time.sleep(1.5)
                    messages.addWarningMessage(
                        f"Could not get a write lock (attempt "
                        f"{attempt + 1}/3) - retrying...")
            if last is not None:
                raise arcpy.ExecuteError(
                    "Cannot get a write lock on the target, so the "
                    "existing EquiPop fields cannot be updated. "
                    "Something else is holding the data: an open "
                    "ATTRIBUTE TABLE for this layer, an active edit "
                    "session, the file open in another program, or "
                    "a sync client (OneDrive) touching it. Close "
                    "those and run again - or choose Output = New "
                    "feature class, which writes somewhere fresh and "
                    "needs no lock on the input. Nothing was "
                    "changed.")
    if stale:
        messages.addWarningMessage(
            f"{len(stale)} existing fields have the wrong type and "
            "must be replaced - this rewrites the table; if the "
            "layer is open in a map, remove and re-add it afterwards: "
            + ", ".join(stale[:6]))
        with _stage(messages, "deleting mistyped fields", stages):
            arcpy.management.DeleteField(
                _via, [spelled[c] for c in stale])
    fresh = [c for c in names.values() if c not in reusable]
    if fresh:
        keep = [str(oid)] + fresh
        sub = out[[c for c in out.dtype.names if c in keep]]
        with _stage(messages, "writing results to the layer", stages):
            _add_columns(layer, oid, sub, fresh, messages)
    where = _catalog_of(layer) or str(layer)
    after = _fields_after_writing(layer, where)
    _after = {a.lower() for a in after}              # BACKLOG 463
    missing = [c for c in names.values() if c.lower() not in _after]
    if missing:
        messages.addWarningMessage(
            f"{len(missing)} result fields are NOT in the target "
            f"after writing ({', '.join(missing[:6])}). The dataset "
            f"written to was: {where}. If your map shows something "
            "else, that is the mismatch - check the layer's source."
            + ("\n\nTHEY MAY WELL BE THERE. This target is not a file "
               "geodatabase, and on GeoPackage or SQLite workspaces "
               "Pro caches the schema - the fields are written and "
               "the check cannot see them yet. Remove the layer and "
               "add the dataset again; if the columns are present, "
               "the write succeeded and only this message was wrong. "
               "Writing to a FILE GEODATABASE avoids both the cache "
               "and the speed penalty."
               if not _in_container(where) else ""))
    else:
        messages.addMessage(
            f"EquiPop: {len(res)} fields written and VERIFIED present "
            f"in {where} ({', '.join(names.values())}).")
        # BACKLOG 410: a description on every field, where Pro's table
        # shows it - the header - when the target can keep one.
        _set_aliases(where, names, kw, messages)
    if new_points and out_table:
        # BACKLOG 329. Both boxes filled, so both are honoured.
        with _stage(messages, "writing output table", stages):
            _results_csv(data, res, out_table, messages)
    _man = _manifest_rows(
        engine, layer, unit, k_text, r_text, tau_text, stats_list,
        pct_text, half_life, decay_model, decay_eps, barrier,
        barrier_field, barrier_agg, auto_project, len(x),
        list(names.values()), stages, time.time() - t_all,
        population=_settings_rows(
            engine, ref_mode, treat_mode, weight_field,
            cat_field, treat_cat_field, keep_outside,
            self_potential, rest_group, groups_count,
            treat_fields, value_fields),
        source=_catalog_of(layer) or str(layer),
        overshoot=overshoot, originrule=originrule,
        seed=seed,
        engine_record=_finished(_runlog, res))
    _write_manifest(_catalog_of(layer) or out_fc, _man, messages)
    if new_points and out_table:
        # one beside EACH output, because a manifest exists so that an
        # output can be traced and the .csv is often the one that
        # travels to somebody else
        _write_manifest(out_table, _man, messages)
    if stages:
        slow = max(stages, key=lambda p: p[1])
        messages.addMessage(
            "[time] TOTAL: " + _hms(time.time() - t_all)
            + f" - most of it in '{slow[0]}' ({_hms(slow[1])}).")
    if any(c.startswith("Dist_") for c in res):
        _u = getattr(_read_input, "last_unit", "map units")
        messages.addMessage(f"Note: Dist_k is in {_u.upper()} - it is "
                            "the radius each point needed to gather "
                            "its k people (k fixes population, the "
                            "radius floats). Not an error - a finding.")
    _unit_advice(messages, x, y, kw, float(unit))


def _unit_advice(messages, x, y, kw, unit, default=100.0):
    """BACKLOG 385. What cell size did this data want? Last, and
    usually nothing.

    John, 9 October 2026: "knowing the unit size is a battle between
    computing time and detail." The run has just measured both sides,
    so the only cost here is saying so.

    CALLED FROM BOTH EXITS of the machine-1 tool. Pro returns early
    for a table output and again at the end for a feature class, and a
    note added at one of them only is this project's most repeated bug
    - a thing that exists which the path cannot reach, five releases
    running (BACKLOG 353, 368, 373, 380). One helper, two call sites,
    so there is one place to look.

    `unit_was_set` is "did they move it off the default", the same
    question the Stata door asks about a missing unit().

    SILENT ON FAILURE: the output is already written by the time this
    runs, and an advisory must never turn a finished run into an
    error.
    """
    try:
        from equipop import unitsize

        adv = unitsize.advise_unit(
            x, y, kw.get("weight"),
            k_values=kw.get("k_values") or [100], current=unit,
            self_rule=kw.get("self_rule") or "include")
        # door="pro": the lines name the Cell size box of this
        # dialog, not Stata's unit() option (BACKLOG 559).
        for line in unitsize.advise_on_run(
                adv, unit=unit,
                unit_was_set=abs(unit - float(default)) > 1e-9,
                door="pro"):
            messages.addMessage(line)
    except Exception:
        pass


def _manifest_rows(engine, layer, unit, k_text, r_text, tau_text,
                   stats_list, pct_text, half_life, decay_model,
                   decay_eps, barrier, barrier_field, barrier_agg,
                   auto_project, n_rows, out_fields, stages, total,
                   population=None, source=None, overshoot=None,
                   originrule=None,
                   seed=None, engine_record=None):
    """BACKLOG 148: `population` carries the settings that DEFINE the
    numbers - the reference and treatment rungs, the count field, the
    types, the keepoutside rung and self-potential. Until 1.29.6 the
    manifest recorded k, cell size, decay and barriers and NONE of
    those, so two runs could carry identical manifests and different
    answers. Claude tried to use two of John's to settle which of his
    runs had differed, and could not.
    `source` is the data ANALYSED. The `input` row records the
    catalog path of the target, which for a New-feature-class run is
    the COPY EquiPop just wrote - John's read "...gdb\\testingNo6",
    which is the output. The source was absent from the record."""
    import datetime
    try:
        import equipop
        ver = equipop.__version__
    except Exception:
        ver = "unknown"
    rows = [
        ("equipop_version", ver),
        ("run_utc", datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec="seconds")),
        ("engine", engine),
        ("input", _catalog_of(layer) or str(layer)),
        ("working_crs", getattr(_read_input, "last_crs_text",
                                "unknown")),
        ("auto_projected", bool(auto_project)),
        ("cell_size_m", unit),
        ("k_values", k_text), ("radii_m", r_text),
        ("effort_budgets_tau", tau_text),
        ("decay_model", decay_model if half_life else "no decay"),
        ("decay_half_life_m", half_life or ""),
        ("decay_cutoff_eps", decay_eps if half_life else ""),
        ("measures", ";".join(stats_list) if stats_list else ""),
        ("percentiles", pct_text if stats_list else ""),
        ("barrier_source", _catalog_of(barrier) if barrier
         is not None else ""),
        ("barrier_field", barrier_field or ""),
        ("barrier_overlap_rule", _agg_key(barrier_agg)
         if barrier is not None else ""),
        # BACKLOG 99 + 148. The overshoot mode moves EVERY k-based
        # number, and under `sampled` the seed decides which cells
        # were taken. A manifest that records k and cell size but not
        # these describes a run it cannot reproduce - which is the
        # exact complaint 148 was raised on.
        ("overshoot", overshoot or ""),
        ("originrule", originrule or ""),
        ("overshoot_seed", "" if seed is None else seed),
        # BACKLOG 148 - the settings that define the POPULATION, and
        # therefore the numbers. A manifest without them cannot
        # reproduce the run it describes.
        *[(k, v) for k, v in (population or {}).items()],
        ("source_analysed", source or ""),          # BACKLOG 148
        ("rows_analysed", n_rows),
        ("result_fields", ";".join(out_fields)),
        ("total_seconds", round(float(total), 1)),
    ]
    rows += [(f"time_{lbl.replace(' ', '_')}_seconds", round(dt, 1))
             for lbl, dt in stages]
    # BACKLOG 293. WHAT THE ENGINE WAS ACTUALLY GIVEN, under its own
    # prefix and beside the door's rows rather than instead of them.
    # The two overlap on purpose - cell_size_m against
    # engine.unit_size - because a disagreement between what the
    # dialog believes it sent and what the engine received is exactly
    # the bug class nobody could see before.
    if engine_record is not None:
        try:
            from equipop.meta import flat_rows
            rows += [("engine." + k, v)
                     for k, v in flat_rows(engine_record)]
        except Exception:                            # pragma: no cover
            pass
    return rows


def _settings_rows(engine, ref_mode, treat_mode, weight_field,
                   cat_field, treat_cat_field, keep_outside,
                   self_potential, rest_group, groups_count,
                   treat_fields, value_fields):
    """The dialog settings that DEFINE the numbers, as manifest rows.

    BACKLOG 148 added the `population` argument to _manifest_rows in
    1.29.6, wrote its reasoning into the docstring - and NEITHER CALL
    SITE EVER PASSED IT. Found in 1.30 while adding the overshoot
    mode. The item's own complaint was that Claude could not use two
    of John's manifests to settle which of his runs had differed;
    that complaint was still true after the fix, because the fix was
    a parameter with no argument. The manifest test asked for engine,
    k, cell size and version only, so nothing objected.

    A reminder for the next reader: a default argument is the easiest
    place in this codebase for a feature to disappear.
    """
    def _rung(modes, i):
        return "" if i is None else modes[int(i)]
    rows = {
        "reference_rung": _rung(REF_MODES, ref_mode),
        "reference_count_field": weight_field or "",
        "reference_type_field": cat_field or "",
        "rows_outside_reference": ("" if keep_outside is None else
                                   OUTSIDE_MODES[0 if keep_outside
                                                 else 1]),
        "self_potential": self_potential,
    }
    if engine == "stats":
        rows["value_fields"] = ";".join(value_fields or ())
    else:
        rows["treatment_rung"] = _rung(TREAT_MODES, treat_mode)
        rows["treatment_count_fields"] = ";".join(treat_fields or ())
        rows["treatment_type_field"] = treat_cat_field or ""
        rows["remainder_group"] = rest_group or ""
        rows["groups_counted_as"] = groups_count or ""
    return rows


#: Container formats that LOOK like a folder to the file system but
#: are presented as a database by ArcGIS Catalog.
_CONTAINERS = (".gdb", ".gpkg", ".sde", ".mdb")


def _in_container(path, exts=(".gdb",)):
    """Is some PART of this path a geodatabase (or one of `exts`)?

    v1.59.2, external review of 1.59.1: these checks asked whether
    ".gdb" appeared ANYWHERE in the text, so a folder called
    data.gdb_backup counted as a geodatabase - 5c refused it as a
    download folder, and 5a wrote a dBASE table into it. A part of
    the path must END in .gdb. Both separators, as in _sidecar_path.
    """
    parts = [q for q in re.split(r"[\\/]+", str(path or "")) if q]
    return any(q.lower().endswith(tuple(exts)) for q in parts)


def _sidecar_path(target, suffix):
    """Where a small CSV written BESIDE an output should actually go.

    BACKLOG 166. A file geodatabase is a FOLDER. So
    `...\\testingEQP.gdb\\testaMig` + '_EquiPop_run.csv' is a loose
    file written INSIDE the .gdb, and ArcGIS Catalog presents a
    geodatabase as a database rather than a directory: it does not
    list foreign files, so the manifest is invisible in Pro. John,
    field, 1.30.1: "I can't see the csv's" - they were on disk, and
    only Windows Explorer would show them.

    Two faults in one: the user cannot find their own manifest, and
    EquiPop is dropping litter inside a geodatabase. Same shape as the
    `malta.gpkg\\malta.gpkg\\...csv` files in the test litter of
    BACKLOG 101.

    So for a target inside a container the sidecars go to an
    EquiPop_runs folder BESIDE the container - John's ruling, to keep
    a run-per-CSV from scattering through the project folder. For a
    shapefile or a CSV target NOTHING CHANGES: they land beside the
    file exactly as before, which is where he already found them.
    """
    base = str(target)
    for ext in (".shp", ".csv") + _CONTAINERS:
        if base.lower().endswith(ext):
            base = base[: -len(ext)]
    # BOTH separators: ArcGIS hands back forward slashes in some
    # places and backslashes in others, sometimes in the same path,
    # and a geodatabase reached through the wrong one would go
    # undetected and put the manifest back inside the .gdb.
    parts = [q for q in re.split(r"[\\/]+", base) if q != ""]
    # the FIRST container, not the last: the point is to get OUT of
    # every container, and anchoring on the last one would drop the
    # folder inside an outer one where Catalog still hides it.
    holder = None
    for i, part in enumerate(parts[:-1]):
        if part.lower().endswith(_CONTAINERS):
            holder = i
            break
    if holder is None:                      # a plain file - unchanged
        return base + suffix, False
    # NOT created here: working out WHERE a file goes must not make
    # a folder. A path-computing function with a side effect got the
    # 1.30.2 release zip refused, because the test suite called it
    # thousands of times and left directories behind (BACKLOG 101).
    # The caller creates it, once, when it really is about to write.
    # SLICE THE ORIGINAL STRING, do not rejoin the split pieces.
    # os.sep.join(parts[:holder]) rebuilt the path from fragments and
    # so lost whatever preceded the first fragment: on POSIX a leading
    # '/' vanished and an absolute path silently became a relative one,
    # which is why this wrote its manifest into a junk tree under the
    # working directory on Linux while LOOKING correct. A drive letter
    # survived only by luck, because 'C:' carries its own root.
    # Slicing keeps the root, the drive and the separators exactly as
    # the caller wrote them (BACKLOG 208).
    spans, pos = [], 0
    for q in parts:
        i = base.index(q, pos)
        spans.append(i)
        pos = i + len(q)
    stem = base[:spans[holder]].rstrip("\\/")
    folder = os.path.join(stem, "EquiPop_runs")
    return os.path.join(folder, parts[-1] + suffix), True


def _finished(runlog, res):
    """Close a RunLog without writing a file, and hand back its doc.

    BACKLOG 293. Pro keeps ONE provenance file - the _EquiPop_run.csv
    a user already looks for - so the record is completed in memory
    and its rows are appended to that CSV. RunLog.finalize() writes a
    .meta.json, which is right for QGIS, where there was no record at
    all, and would be a second file saying the same thing here.
    Returns None on any failure: a provenance step must never lose a
    finished analysis.
    """
    if runlog is None:
        return None
    try:
        import time as _t
        runlog.doc["run"]["status"] = "completed"
        runlog.doc["run"]["duration_s"] = round(
            _t.time() - runlog._t0, 2)
        runlog.doc["data"].setdefault("output_columns", len(res))
        return runlog.doc
    except Exception:                                # pragma: no cover
        return None


def _results_csv(data, res, out_table, messages):
    """The results beside the coordinates, as a plain CSV.

    BACKLOG 329: lifted out of _run_tool so that a table input asked
    for BOTH a .csv and a new feature class gets both. Until 1.49.2
    only one of the two boxes could be honoured, because the CSV was
    written inside `if kind == "table":` and the feature-class path
    had already changed `kind` - so filling both boxes silently threw
    one away. A box that does nothing is the fault this whole release
    is about.
    """
    import pandas as pd
    out_df = pd.DataFrame({k: v for k, v in data.items()
                           if k in ("x", "y")})
    for c, v in res.items():
        out_df[_field(c)] = v
    out_df.to_csv(out_table, index=False, encoding="utf-8-sig")
    messages.addMessage(
        f"EquiPop: {len(res)} result columns written with x/y to "
        f"{out_table} ({len(out_df)} rows, row order preserved).")
    return out_df


def _write_manifest(target, rows, messages):
    """One small CSV per run beside the output: which EquiPop, which
    CRS (and whether it was auto-projected), which parameters, how
    many rows and cells, how long. Results should still be
    reproducible a year later without archaeology (John's C# runs
    kept a metadata text file - same idea, more complete)."""
    if not target:
        return
    try:
        import csv as _csv
        path, moved = _sidecar_path(target, "_EquiPop_run.csv")
        if moved:
            os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = _csv.writer(fh)
            w.writerow(["item", "value"])
            for k, v in rows:
                w.writerow([k, "" if v is None else str(v)])
        messages.addMessage(
            f"Run manifest written to {path}"
            + (" - beside the geodatabase rather than inside "
               "it, where ArcGIS Catalog would not show it."
               if moved else ""))
    except Exception as exc:
        messages.addWarningMessage(
            f"Could not write the run manifest ({exc}).")


def _vt_rows(param):
    """Rows of a value table as lists of plain strings (v1.17).
    Pro hands back a list of lists whose members may be Value
    objects, so everything is normalised through _ref/str."""
    v = getattr(param, "value", None)
    if not v:
        return []
    out = []
    for row in v:
        cells = row if isinstance(row, (list, tuple)) else [row]
        out.append([("" if c is None else str(_ref(c))).strip()
                    for c in cells])
    return [r for r in out if any(r)]


def _distinct_values(layer, field, cap: int = 200, messages=None):
    """The values a category field actually holds - so the dialog can
    OFFER them instead of asking the user to spell them (v1.17).

    v1.20.1, Malta: a GeoPackage layer's own dataSource is a
    connection DESCRIPTION - "Instance=...,Dataset=main.%pois" - and
    arcpy will not reopen it, so turning the layer into a path
    emptied this list and the dropdown silently never appeared. Every
    other read in the run passes the layer OBJECT straight through,
    which works; this one now does the same, and falls back to a path
    only if the object is refused. It also SAYS when it fails, rather
    than returning an empty list and leaving the box looking broken.
    """
    if not (layer is not None and field):
        return []
    tried, last = [], None
    for cand in (layer, str(layer), _ref(layer)):
        if cand is None or cand in tried:
            continue
        tried.append(cand)
        try:
            arr = arcpy.da.TableToNumPyArray(cand, [field],
                                             skip_nulls=False)
        except Exception as exc:
            last = exc
            continue
        vals, seen = [], set()
        for v in arr[field]:
            t = str(v).strip()
            if t and t.lower() != "none" and t not in seen:
                seen.add(t)
                vals.append(t)
            if len(vals) >= cap:
                break
        if messages is not None and vals:
            more = " (first 200)" if len(vals) >= cap else ""
            messages.addMessage(
                f"'{field}': {len(vals)} distinct values offered in "
                f"the category table{more}.")
        return sorted(vals)
    if messages is not None:
        messages.addWarningMessage(
            f"Could not read the values of '{field}' from this layer, "
            f"so the category table cannot offer them - type them by "
            f"hand, or export the layer to a file geodatabase. "
            f"({last})")
    return []


# BACKLOG 105: duplicated, pinned by test_rungs.py. Pro carries NO
# "(fill 2a)" hints, because it greys out the boxes a rung does not
# use and those letters name QGIS boxes that do not exist here.
REF_MODES = ["every point counts as one - or as the value in the "
             "count field, if filled",
             "a field holds the count",
             "only selected types, with a count field"]
TREAT_MODES = ["not measuring one - distances and counts only",
               "one column per group, counts inside",
               "types from a type field, grouped"]
OUTSIDE_MODES = ["give them results, counting as zero",
                 "leave their results Null"]
# BACKLOG 553, R-75: how a typed group counts. Duplicated from
# equipop/doors/rungs.py (TYPED_COUNT) and pinned by test_rungs.py.
TYPED_COUNT_MODES = ["in the count field, like the reference - R_ is "
                     "a share",
                     "one per row (places) - R_ is places per person"]
# BACKLOG 141: a three-way choice, not a free number. Duplicated
# from equipop/doors/rungs.py and pinned by test_rungs.py.
SELFPOT_MODES = [
    "0 - no distance at all; Dist_k can come out as zero",
    "0.71 - the median: half of what your cell holds is nearer than this",
    "1 - the radius at which k of it is reached (recommended)",
]
SELFPOT_VALUES = [0.0, 2 ** -0.5, 1.0]
# BACKLOG 99: the ring that crosses k. Duplicated from
# equipop/doors/rungs.py and pinned by test_rungs.py, for the reason
# recorded there - neither door may import the package to learn what
# its own dropdowns say (BACKLOG 78/105).
OVERSHOOT_MODES = [
    "whole ring - every cell at that distance",
    "proportional share - the same fraction of each cell",
    "sampled, seeded - whole cells, one at a time",
]
OVERSHOOT_VALUES = ["whole", "proportional", "sampled"]

# BACKLOG 290. Is a place its own neighbour? Two rules, John's ruling
# 1.47. Spelled the SAME WAY as the QGIS door - a box the two doors
# word differently is this project's oldest failure (see
# tests/door_parity.py), and this one is worse than most because the
# means barely move, so no user could notice the disagreement.
ORIGIN_MODES = [
    "include the origin (i=j)",
    "exclude the origin cell (i!=j)",
]
ORIGIN_VALUES = ["include", "exclude"]

#: v1.47.6, BACKLOG 299. Machine 3's join, worded exactly as in QGIS -
#: a box the two doors word differently is this project's oldest
#: failure, and this one arrived a release late in Pro because nobody
#: checked whether the box existed here at all.
JOIN_MODES = [
    "centroid only - the feature's midpoint, one cell",
    "each class once - any cell the feature genuinely touches",
    "length or share - metres of line, or fraction of cell covered",
]
JOIN_VALUES = ["centroid", "class", "measure"]
JOIN_COMBINE = [
    "add them up (a river AND a railway cost both)",
    "keep the largest",
    "keep the smallest",
    "average them",
]
JOIN_AGG = ["sum", "max", "min", "mean"]


def _mode_key(label):
    """The leading words a label is recognised by when its exact
    wording is not found."""
    return label.split(" -")[0][:18].strip().lower()


def _mode_index(text, modes, default=0):
    """Which entry of `modes` the text names.

    The EXACT label first. Only a text that is none of today's labels
    - a tool saved under an older wording - is matched on its leading
    words, and then by the LONGEST key that fits, never the first.

    BACKLOG 465. Until 1.63.7 this was "the first label whose leading
    words the text starts with". The self-potential labels lead with
    "0", "0.71" and "1", and "0.71 - the median ..." starts with "0":
    the median choice ran as 0 in tools 1 and 2, with no message - the
    log even printed the label the user had picked. The test of the
    box tried the first and the last choice and not the middle one.
    """
    txt = (text or modes[default]).strip().lower()
    for i, m in enumerate(modes):
        if txt == m.strip().lower():
            return i
    best, width = default, 0
    for i, m in enumerate(modes):
        key = _mode_key(m)
        if key and txt.startswith(key) and len(key) > width:
            best, width = i, len(key)
    return best


def _mode(pm, name, modes, default=0):
    """Which rung of the ladder the user is on.

    `default` exists because machine 3's join defaults to rung 1 -
    "each class once", John's ruling - and an unset box must not
    silently fall to rung 0 and take the centroid instead.
    """
    return _mode_index(_txt(pm, name), modes, default)


def _check_output_target(parameters, i_layer, desc):
    """Both gates, not just the second one (v1.24).

    Three things were only discovered after pressing Run and waiting:
    an empty output path when New feature class was chosen, a target
    inside a cloud-synced folder, and a shapefile that cannot gain
    fields while it sits in an open map. All three are knowable at
    the dialog.
    """
    pm = _byname(parameters)
    mode = _txt(pm, "outmode")
    out = pm.get("outfc")
    if mode == "New feature class" and out is not None:
        if not _txt(pm, "outfc"):
            out.setErrorMessage(
                "Choose where the new feature class goes - a name "
                "and path, for example "
                r"C:\Data\work.gdb\points_eqp. A file geodatabase "
                "keeps full-length field names; a shapefile caps "
                "them at ten characters.")
        elif _in_sync_folder(_txt(pm, "outfc")):
            out.setWarningMessage(
                "This output is inside a cloud-synced folder "
                "(OneDrive, Dropbox). Esri does not support working "
                "there: the sync client alters files that are meant "
                "to stay locked, which shows up as 'cannot add "
                "field' and, at worst, as a damaged geodatabase. An "
                "ordinary local folder is safer.")

    try:
        path = str(getattr(desc, "catalogPath", "") or "")
    except Exception:
        return
    if _in_sync_folder(path):
        parameters[i_layer].setWarningMessage(
            "This layer lives in a cloud-synced folder (OneDrive, "
            "Dropbox). Esri does not support working there and it "
            "commonly blocks adding fields. Consider copying the "
            "data to an ordinary local folder.")
    elif path.lower().endswith(".shp") and mode != "New feature class":
        parameters[i_layer].setWarningMessage(
            "This is a SHAPEFILE in an open map, and Pro holds a "
            "schema lock on it while the layer is loaded - so new "
            "result fields may be refused. If that happens, either "
            "remove the layer from the map and run again, or set "
            "Output = 'New feature class'.")


def _warn_if_geopackage(parameters, i_layer, desc):
    """Say it BEFORE the run, not after (v1.22.2).

    ArcGIS Pro will not show new fields added to a GeoPackage layer
    that sits in a map: the layer holds a read-only view of the
    schema, and Add Field is greyed out with "the table or its schema
    is read only" on a freshly opened project. Esri's own community
    has this open as an enhancement request, unresolved from Pro
    3.0.2 through 3.5.2, so it is a host limitation and not something
    a toolbox can repair.

    The results DO get written - arcpy adds fields to a GeoPackage
    happily through its catalog path - they just never appear in the
    map until the layer is added again. Telling the user first turns
    a mystery into a choice.
    """
    try:
        path = str(getattr(desc, "catalogPath", "") or "")
    except Exception:
        return
    if ".gpkg" not in path.lower():
        return
    parameters[i_layer].setWarningMessage(
        "This layer comes from a GEOPACKAGE. The results will be "
        "written correctly, but ArcGIS Pro does not show new fields "
        "added to a GeoPackage layer already in the map - you would "
        "have to remove the layer and add it again to see them. That "
        "is a Pro limitation, not an EquiPop one. Set Output = 'New "
        "feature class' and point it at a file geodatabase to avoid "
        "it entirely.")


def _grey_the_unused_group_route(pm):
    """Show only the boxes the chosen rung of the ladder needs.

    John's design, v1.23: each population is built one of three ways,
    from the simplest upward, and the earlier flat list made the
    ladder invisible - every box was on screen whether it meant
    anything or not.

        REFERENCE      1 every point counts as one   (or as the count
                                                      field, if filled
                                                      - BACKLOG 485)
                       2 a field holds the count     (count field)
                       3 only selected types         (+ type field,
                                                      types, and what
                                                      happens to the
                                                      rest)
        TREATMENT      1 not measuring one           (nothing else)
                       2 one column per group        (group columns)
                       3 types from a type field     (+ type field,
                                                      groups, rest)

    The treatment has NO count field of its own: k is confined to the
    reference population, so the treatment is counted in the same
    units and every R_ column is a share by construction. One
    exception since 1.70.0 (BACKLOG 553, R-75): on the third treatment
    rung, "Count each typed group as" may count each row once - places
    - and R_ is then places per person.
    """
    ref = _mode(pm, "refmode", REF_MODES)
    tre = _mode(pm, "treatmode", TREAT_MODES)
    for name, enabled in _boxes_for_rungs(ref, tre).items():
        p = pm.get(name)
        if p is not None:
            p.enabled = enabled


def _boxes_for_rungs(ref, tre):
    """Which boxes each rung actually reads (BACKLOG 138 / 146).

    This map used to live inside _grey_the_unused_group_route and be
    used for one thing: greying boxes out. But GREYING DOES NOT CLEAR
    THEM and _run_tool reads them anyway, so a value left from an
    earlier rung reaches the engine while the user cannot even see
    the box. John, 1.29.6: "we should make sure that we close the
    door to previous settings if they are not selected."
    Lifted out so the run can consult the same map the dialog does.
    """
    return {
        # BACKLOG 485: the count field is read on EVERY reference rung
        # - optional on the first, required on the second - so it is
        # never greyed out. It was greyed on the first rung and read
        # all the same (462): a box that could not be seen or emptied.
        "pop": True,
        "catfield": ref == 2,
        "reftable": ref == 2,
        "keepoutside": ref == 2,
        "treatcatfield": tre == 2,
        "treattable": tre == 2,
        "restgroup": tre == 2,
        "typecount": tre == 2,                       # BACKLOG 553
        "treat": tre == 1,
    }


def _rung_boxes_needed(ref, tre):
    """The boxes a rung cannot work without (BACKLOG 138).

    QGIS refuses these; Pro ran on regardless, so John chose a
    treatment rung, received N_ and Dist_ with no T_ and no R_, and
    was told nothing. Same dialog state, two answers.
    """
    need = {}
    if ref == 1:
        need["pop"] = "1a, the count field"
    if ref == 2:
        need["catfield"] = "the type field"
    if tre == 1:
        need["treat"] = "the group count fields"
    return need



def _guard_rungs(pm, messages, machine="counts"):
    """Refuse a rung whose box is empty; ignore-and-announce a box the
    rung does not read (BACKLOG 138 and 146).

    Both faults were found by John in the 1.29.5 Pro field test.
    Choosing "one column per group, counts inside" with the group
    count fields empty ran to completion and returned N_ and Dist_
    with no T_ and no R_ - the same dialog state QGIS refuses. And a
    box greyed out by a rung change keeps its value and is still read,
    so 'fclass' from a previous layer reached the engine.

    Ignoring is deliberately preferred to CLEARING: someone may be
    about to switch the rung back, and silently emptying their work
    would be a second fault. What matters is that nothing unseen
    reaches the engine unannounced.
    """
    ref = _mode(pm, "refmode", REF_MODES)
    tre = _mode(pm, "treatmode", TREAT_MODES) if machine == "counts" else 0
    from equipop.doors import rungs as _r

    for name, what in _rung_boxes_needed(ref, tre).items():
        if name in pm and not _txt(pm, name):
            ladder = ("the reference population" if name in
                      ("pop", "catfield") else "the treatment population")
            rung = REF_MODES[ref] if ladder.startswith("the ref") \
                else TREAT_MODES[tre]
            raise arcpy.ExecuteError(_r.missing(what, ladder, rung))

    # BACKLOG 462. A type field for the groups is needed by the
    # grouped rung. It may come from the reference type field ONLY
    # when that box is in use: a greyed-out box is no longer read
    # (_live_boxes), so a run that leaned on one would otherwise give
    # distances and no shares, and say nothing.
    if (tre == 2 and not _txt(pm, "treatcatfield")
            and not (ref == 2 and _txt(pm, "catfield"))):
        raise arcpy.ExecuteError(_r.missing(
            "the type field for the groups", "the treatment population",
            TREAT_MODES[tre]))

    # BACKLOG 462. Only what the run really drops is called IGNORED.
    # Until 1.63.5 this list was printed and then every box in it was
    # handed to _run_tool anyway: John, 8 November 2026, chose "every
    # point counts as one", was told the reference table was IGNORED,
    # and the run died on that very table - which Pro had hidden, so
    # it could not even be emptied. The count field (1a) and the group
    # count fields (2a) ARE still used off their rungs, as they always
    # were in both doors (scripts and saved models pass them with the
    # default rungs), so they are told truthfully instead.
    ignored, honoured = [], []
    for name, used in _boxes_for_rungs(ref, tre).items():
        if used or name not in pm:
            continue
        if machine != "counts" and name.startswith("treat"):
            continue
        val = _txt(pm, name)
        if not val:
            continue
        if name == "keepoutside" and val == OUTSIDE_MODES[0]:
            continue                 # its default, not something typed
        if name == "typecount" and val == TYPED_COUNT_MODES[0]:
            continue                 # the same (BACKLOG 553)
        (honoured if name in _HONOURED_OFF_RUNG else ignored).append(name)
    if ignored:
        messages.addWarningMessage(
            "These boxes hold values that the rungs you chose do NOT "
            "read, so they are IGNORED: " + ", ".join(sorted(ignored)) +
            ". They are left as you typed them in case you switch "
            "back - but nothing in them reaches the results.")
    # BACKLOG 485: on the first rung a filled count field is what the
    # rung says it reads. One plain line, where 462 had a warning
    # about a box that was greyed out and used.
    if ref == 0 and "pop" in pm and _txt(pm, "pop"):
        messages.addMessage(_r.counted_by_field(_txt(pm, "pop")))
    if "treat" in honoured:
        messages.addWarningMessage(
            f"Box 2a, the group count fields, holds "
            f"'{_txt(pm, 'treat')}'. The treatment population is on "
            f"'{TREAT_MODES[tre]}', which greys the box out, but those "
            "columns ARE used and you will get results from them. If "
            f"that is not what you meant, switch to '{TREAT_MODES[1]}' "
            "to see the box, clear it, and switch back.")
    return ignored


# BACKLOG 462. Greyed out but still used, in both doors, since before
# the rungs existed - see _guard_rungs.
_HONOURED_OFF_RUNG = ("treat",)        # "pop" until 1.63.8: see 485


def _live_boxes(pm, machine="counts"):
    """BACKLOG 462. The type boxes as the run may read them: a box the
    chosen rungs do not read is handed over EMPTY.

    _boxes_for_rungs was "lifted out so the run can consult the same
    map the dialog does" (146) - and then nothing in the run consulted
    it. The dialog greyed the boxes, _guard_rungs said IGNORED, and
    execute() passed every one of them to _run_tool regardless. These
    are the boxes the QGIS door has always dropped off their rungs, so
    the two doors now agree.
    """
    ref = _mode(pm, "refmode", REF_MODES)
    tre = _mode(pm, "treatmode", TREAT_MODES) if machine == "counts" \
        else 0
    use = _boxes_for_rungs(ref, tre)
    live = {
        "cat_field": (_txt(pm, "catfield") or None)
        if use["catfield"] else None,
        "ref_rows": _vt_rows(pm["reftable"]) if use["reftable"] else [],
        "keep_outside": (_mode(pm, "keepoutside", OUTSIDE_MODES) == 0)
        if use["keepoutside"] else True,
    }
    if machine == "counts":
        live.update(
            treat_cat_field=(_txt(pm, "treatcatfield") or None)
            if use["treatcatfield"] else None,
            treat_rows=(_vt_rows(pm["treattable"])
                        if use["treattable"] else []),
            rest_group=(_txt(pm, "restgroup") or None)
            if use["restgroup"] else None,
            # BACKLOG 553, R-75
            typed_as_rows=(_mode(pm, "typecount", TYPED_COUNT_MODES) == 1)
            if use.get("typecount") and "typecount" in pm else False)
    return live

def _decay_model(pm):
    """The ENGINE's model name out of the dropdown label.

    BACKLOG 151. Pro filled this dropdown from decaynames.choices() -
    labels like "negexp (steady decline - the classic; each extra
    kilometre costs the same proportion)" - and then handed the whole
    label to Decay(), which knows only "negexp". QGIS has routed it
    through model_from_choice() since 1.28; Pro never did.

    It only ever fired when someone PICKED a model, because leaving
    the box alone falls through to the "negexp" default. So it
    survived every run that used decay without choosing a curve.
    """
    try:
        from equipop.doors.decaynames import model_from_choice
    except Exception:                       # BACKLOG 78: no core, no crash
        raw = _txt(pm, "model", "").strip()
        first = raw.split(" (")[0].strip()
        return None if not first or first.lower().startswith("no decay") \
            else first
    return model_from_choice(_txt(pm, "model", ""))


# BACKLOG 486. The two boxes that carry a half-life of their own. The
# plain half-life box is not among them: it is greyed out on "no
# decay" and has never been read there.
_HALF_LIFE_BOXES = (
    ("hlfield", "the box 'half-life from a field'"),
    ("hlfromdist", "the box 'self-calibrating' half-life (a k)"),
)


def _decay_blocked(pm):
    """'no decay' with a half-life box filled: the refusal for each
    such box, {box name: text}. Empty when there is nothing to refuse.

    John's ruling, 11 November 2026: "it should not [decay] - let us
    block that". Until 1.63.8 the run read these two boxes whatever
    'Distance decay' said, so "no decay" with a half-life field filled
    DECAYED - as negexp, the model nobody had chosen - and the only
    trace was a line in the log about a variable bandwidth. Stata has
    always refused the same pair (halflife() without decay()).

    REFUSED, not ignored: ignoring would turn a run that decayed
    yesterday into one that does not, without a word. The boxes stay
    visible, so the message can be acted on.
    """
    if _decay_model(pm) is not None:
        return {}
    out = {}
    for name, what in _HALF_LIFE_BOXES:
        val = _txt(pm, name) if name in pm else ""
        if val:
            out[name] = (
                f"'Distance decay' is set to 'no decay', but {what} "
                f"holds '{val}'. A half-life means nothing without a "
                "decay curve, so the run stops here rather than "
                "guess which you meant. TO DECAY: choose a curve in "
                "'Distance decay' (until 1.63.8 this combination ran "
                "as 'negexp' without saying so). FOR NO DECAY: empty "
                "that box. Nothing was computed.")
    return out


def _byname(parameters):
    """Parameters by NAME, not position. Inserting one parameter used
    to shift every index after it (v1.16.6 - it has caused two bugs
    already); names cannot slip."""
    return {p.name: p for p in parameters}


def _txt(pm, name, default=""):
    p = pm.get(name)
    return (p.valueAsText or default) if p is not None else default


def _flag(pm, name):
    return str(_txt(pm, name)).lower() in ("true", "1", "yes")


def _flag_or(pm, name, default):
    """A tick-box whose default is TRUE.

    _flag() reads an unset box as False, which is right for boxes
    that default off and wrong for these two: leaving "list the class
    values" untouched should list them. BACKLOG 116's family - an
    idiom that eats a meaningful value - so the default is passed in
    rather than assumed.
    """
    raw = _txt(pm, name)
    if raw is None or str(raw).strip() == "":
        return bool(default)
    return str(raw).lower() in ("true", "1", "yes")


def _write_table(rows, columns, target, messages):
    """A list of dicts as a standalone table.

    NOT a feature class: an inventory has no geometry, and inventing
    a point for it would put ninety files at the origin of the map.
    arcpy.da.NumPyArrayToTable is the one call for this.
    """
    import numpy as np
    if not target:
        raise arcpy.ExecuteError("Choose an output table.")
    dt = []
    for nm, kind in columns:
        if kind == "LONG":
            dt.append((nm, "<i8"))
        else:
            width = max([len(str(r.get(nm) or "")) for r in rows]
                        + [1])
            dt.append((nm, f"<U{width}"))
    arr = np.empty(len(rows), dtype=dt)
    for nm, kind in columns:
        if kind == "LONG":
            arr[nm] = [int(r.get(nm) or 0) for r in rows]
        else:
            arr[nm] = [str(r.get(nm) or "") for r in rows]
    if arcpy.Exists(target):
        arcpy.management.Delete(target)
    arcpy.da.NumPyArrayToTable(arr, target)
    messages.addMessage(f"[out] {len(rows)} row(s) -> {target}")


def _num(pm, name, default=None):
    """Numbers from a dialog box, locale-proof (v1.16.7).

    Pro renders numbers in the USER's locale, so valueAsText returns
    '0,000001' on a Swedish machine and float() refuses it. The real
    value is on .value; the text is only a fallback, and there a
    lone comma is a decimal comma while several commas are thousands
    separators."""
    p = pm.get(name)
    if p is None:
        return default
    v = getattr(p, "value", None)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    return _to_float(p.valueAsText, default)


def _to_float(text, default=None):
    """BACKLOG 320: the same reader QGIS uses, so the two doors cannot
    drift apart again. Kept as a thin wrapper because the Pro door
    must raise arcpy.ExecuteError, not ValueError, for the message to
    reach the user. The fallback keeps the toolbox working against a
    package older than this."""
    try:
        from equipop.doors.numbers import to_float, BadNumber
    except Exception:                                # pragma: no cover
        return _to_float_local(text, default)
    try:
        return to_float(text, default)
    except BadNumber as bad:
        raise arcpy.ExecuteError(str(bad))


def _to_float_local(text, default=None):
    t = str(text or "").strip()
    if not t:
        return default
    t = t.replace("\u00a0", "").replace(" ", "")
    if "," in t and "." in t:              # 1,234.56 -> 1234.56
        t = t.replace(",", "")
    elif t.count(",") == 1:                # 12,5 -> 12.5
        t = t.replace(",", ".")
    else:
        t = t.replace(",", "")
    try:
        return float(t)
    except ValueError:
        raise arcpy.ExecuteError(
            f"'{text}' is not a number. Use digits only - a decimal "
            "comma or point both work, e.g. 12,5 or 12.5.")


def _numlist(text):
    """A space/semicolon separated list of numbers, locale-proof:
    '344,5 500' and '344.5;500' both give [344.5, 500.0].

    FOR MEASUREMENTS - radii, tau. k has its own reader below, and
    the difference is deliberate (BACKLOG 375)."""
    out = []
    for tok in str(text or "").replace(";", " ").split():
        v = _to_float(tok)
        if v is not None:
            out.append(v)
    return out


def _intlist(text):
    """k values, through the shared COUNT reader.

    BACKLOG 377. Thin on purpose, exactly like _to_float: the rule
    lives in equipop.doors.numbers so the four doors cannot drift,
    and this wrapper exists only to turn BadNumber into the
    arcpy.ExecuteError that Pro will actually show a user. The
    fallback keeps the toolbox usable against an older package.
    """
    try:
        from equipop.doors.numbers import intlist, BadNumber
    except Exception:                                # pragma: no cover
        return [int(round(v)) for v in _numlist(text)]
    try:
        return intlist(text)
    except BadNumber as bad:
        raise arcpy.ExecuteError(str(bad))



def _k_or_r_message(pm, need_one=True, k_required=False):
    """Attach the shared k/r verdict to the box it belongs to.

    BACKLOG 378, v1.53.2. ONE CALL, EVERY DOOR. The hand-written
    version of this lived in CountsShares only, and tested
    `if not _txt(pm, "k")` - which a single SPACE walks past, because
    _txt does not strip and Pro's own `Required` is satisfied by any
    value at all. machine 2 had no version of it whatsoever, which is
    how a k box holding a space reached the engine as None and came
    back as a traceback naming `k_values`.
    """
    try:
        from equipop.doors.numbers import check_k_and_r
    except Exception:                                # pragma: no cover
        return
    bad = check_k_and_r(_txt(pm, "k"), _txt(pm, "r"),
                        need_one=need_one and pm.get("r") is not None,
                        k_required=k_required)
    if bad and pm.get(bad[0]) is not None:
        pm[bad[0]].setErrorMessage(bad[1])


def _p(name, display, dtype, **kw):
    """One parameter, with the direction stated.

    v1.24, John's field finding: every box here was declared as an
    INPUT, including the two that name an output. Pro then opens the
    browse dialog in "pick an existing thing" mode - existing feature
    classes can be chosen, which made overwriting look possible, but
    typing a NEW name gives "Cannot access <name>". So a new feature
    class could never be created from the dialog. True since the
    toolbox was written; it only surfaced once Output = New feature
    class became the advice for locked and GeoPackage targets.
    """
    p = arcpy.Parameter(name=name, displayName=display,
                        datatype=dtype, parameterType=kw.pop(
                            "required", True) and "Required" or "Optional",
                        direction=kw.pop("direction", "Input"))
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def _TABLECRS():
    """The coordinate system of the X/Y COLUMNS (BACKLOG 329).

    A table carries no projection: a CSV of eastings and northings is
    two columns of numbers and nothing more. EquiPop does not need one
    to compute - every distance is in whatever unit the columns are -
    but it needs one to WRITE A FEATURE CLASS, and to record an
    honest CRS in the run manifest instead of the words "unknown".

    Blank is allowed and stays allowed: the run proceeds, the feature
    class is written with an unknown coordinate system, and the
    message says so loudly and names both ways to fix it. That is
    BACKLOG 313's rule kept in the direction that applies here -
    never guess a CRS, never be silent about a missing one - without
    refusing a run whose NUMBERS are unaffected.
    """
    return _p("tablecrs", "Coordinate system of the X/Y columns "
              "(a table carries none - needed to write a new feature "
              "class, and recorded in the run manifest)",
              "GPCoordinateSystem", required=False)


def _coord_trio(ps, dep="layer"):
    """The shared coordinate-source parameters (v1.16)."""
    a = _p("coordsrc", "Coordinate source", "GPString", required=False)
    a.filter.type = "ValueList"
    a.filter.list = _COORD_CHOICES
    a.value = _COORD_AUTO
    bx = _p("xfield", "X field (easting) - tables/attribute mode",
            "Field", required=False)
    by = _p("yfield", "Y field (northing) - tables/attribute mode",
            "Field", required=False)
    bx.parameterDependencies = [dep]
    by.parameterDependencies = [dep]
    ps += [a, bx, by]


def _trio_update(parameters, i_layer, i_src, i_x, i_y):
    """Enable X/Y selectors when they matter; preguess; and CLEAR
    stale picks that Pro remembered from a previous layer (field-
    test finding: 'it seems to remember... a refresh will be
    needed')."""
    src = parameters[i_src].valueAsText or _COORD_AUTO
    is_attr = src == _COORD_ATTR
    val = parameters[i_layer].value
    is_table = False
    if val is not None:
        try:
            is_table = _kind(arcpy.Describe(val)) == "table"
        except Exception:
            # BACKLOG 308: UNREADABLE IS NOT "A TABLE". Falling
            # through with is_table False leaves the X/Y boxes
            # disabled, which is right - the error belongs on the
            # layer box, and _shared_messages puts it there. What
            # must not happen is treating a dangling CIMPATH as a
            # table and demanding coordinate columns for it.
            is_table = False
        try:
            names = set(_table_fields(val))
            for i in (i_x, i_y):
                pv = parameters[i].valueAsText
                if pv and pv not in names:
                    parameters[i].value = None    # stale: other layer
        except Exception:
            pass
    on = is_attr or is_table
    parameters[i_x].enabled = on
    parameters[i_y].enabled = on
    # BACKLOG 329: the projection box belongs to the COLUMN route -
    # geometry already carries one - so it lives and dies with the
    # X/Y boxes.
    _crs = _byname(parameters).get("tablecrs")
    if _crs is not None:
        _crs.enabled = on
    if on and val is not None and not parameters[i_x].valueAsText \
            and not parameters[i_y].valueAsText:
        try:
            from equipop.io import guess_xy_fields
            gx, gy, deg = guess_xy_fields(_table_fields(val))
            if gx and gy and not deg:
                parameters[i_x].value = gx
                parameters[i_y].value = gy
        except Exception:
            pass


def _catalog_of(value):
    try:
        return getattr(arcpy.Describe(value), "catalogPath", "") or ""
    except Exception:
        return ""


def _clear_stale_fields(parameters, i_layer, idxs):
    """Field boxes remembered by Pro from ANOTHER layer are cleared
    (v1.16.3) - the coordinate trio got this in 1.16.2, every other
    field box gets it now."""
    val = parameters[i_layer].value
    if val is None:
        return
    try:
        have = set(_table_fields(val))
    except Exception:
        return
    if not have:
        # BACKLOG 311. AN EMPTY FIELD LIST IS NOT EVIDENCE THAT THE
        # PICKS ARE STALE - it is evidence that the layer could not be
        # enumerated, which is a different thing and must not be acted
        # on. ListFields returns [] rather than raising for a layer
        # Pro cannot properly resolve (see 310: a GeoPackage layer
        # whose catalogPath names a dataset that does not exist), so
        # the `except` above never fired and every field box was
        # emptied instead.
        # John lost the group field between filling the dialog and
        # pressing Run, and the tool then refused with "the treatment
        # population ... needs the group count fields - but that box
        # is empty". It was empty because we had cleared it.
        return
    for i in idxs:
        txt = parameters[i].valueAsText
        if not txt:
            continue
        picks = [p.strip("' ") for p in txt.split(";") if p.strip("' ")]
        keep = [p for p in picks if p in have]
        if len(keep) != len(picks):
            parameters[i].value = ";".join(keep) if keep else None


def _shared_messages(parameters, i_layer, i_src, i_x, i_y,
                     i_outtable, i_autoproj=None):
    """Dialog-time (pre-Run) validation shared by both machines: the
    loud refusals appear as red X:es IN the dialog (field-test
    finding A2), not as tracebacks after Run."""
    for p in parameters:
        try:
            p.clearMessage()
        except Exception:
            pass
    val = parameters[i_layer].value
    if val is None:
        return
    try:
        desc = arcpy.Describe(val)
        kind = _kind(desc)
    except Exception:
        # BACKLOG 308. THE LAYER CANNOT BE RESOLVED AT ALL, which is
        # not the same as "it has no geometry" and must not be
        # reported as one. Pro holds map layers as
        # CIMPATH=Map/<name>.json, and that reference DANGLES once the
        # layer leaves the map - which happens when a run rewrites
        # the dataset the layer points at. The box still shows a
        # plausible name.
        # Without this the failure surfaced as "X field (easting) is
        # required", sending the user to look for coordinate columns
        # in a dataset that has geometry and needs none. John hit it
        # re-running on the previous lecture's output.
        parameters[i_layer].setErrorMessage(
            "This layer cannot be read. If the name looks right, it "
            "is probably a MAP LAYER THAT IS NO LONGER IN THE MAP - "
            "Pro keeps the reference after the layer is gone. Pick "
            "the dataset again from the Catalog pane, or browse to it "
            "on disk, rather than choosing it from the drop-down.")
        return
    txt = _geographic_text(desc, "The input")
    if txt:
        auto_on = (i_autoproj is not None
                   and str(parameters[i_autoproj].valueAsText or "")
                   .lower() in ("true", "1", "yes"))
        # A ticked auto-project box must UNBLOCK the dialog - the
        # execution path honoured it while validation still refused,
        # so Run stayed greyed out (field-test finding).
        if auto_on and getattr(desc, "shapeType", None):
            # v1.22: the message goes BOTH places. Beside the tick
            # that fixes it, because that is where the answer is
            # (John's suggestion) - and a short pointer on the input,
            # because Pro does NOT show a warning while its section is
            # collapsed (John, field), so a message living only inside
            # Coordinates would be invisible exactly when it matters.
            parameters[i_layer].setWarningMessage(
                "Input is in degrees - see Coordinates below, where it "
                "will be auto-projected for this analysis.")
            if i_autoproj is not None:
                parameters[i_autoproj].setWarningMessage(
                    "Input is in degrees - it will be AUTO-PROJECTED "
                    f"to {_utm_advice(desc)} for this analysis. The "
                    "stored data is not modified. Untick to refuse "
                    "degree input instead.")
        else:
            parameters[i_layer].setErrorMessage(txt)
    _warn_if_geopackage(parameters, i_layer, desc)
    _check_output_target(parameters, i_layer, desc)
    src = parameters[i_src].valueAsText or _COORD_AUTO
    # BACKLOG 327. THE CHECK IGNORED THE OUTPUT MODE. It demanded a
    # .csv path whenever the INPUT was a table, so asking a CSV input
    # for a NEW FEATURE CLASS - the obvious thing to do with a table
    # of coordinates, and what John did with the Northern Ireland grid
    # - was refused with "Table input has no feature class to append
    # to" while the New feature class box sat filled in right above
    # it. The message was true of appending and false of the run.
    # A .csv output is needed only when there is nowhere else for the
    # results to go: a table input APPENDED to, which cannot be done,
    # because a CSV on disk is not a feature class.
    _om = _txt(_byname(parameters), "outmode")
    if kind == "table" and not parameters[i_outtable].valueAsText \
            and _om in ("", "Append to input"):
        parameters[i_outtable].setErrorMessage(
            "A table input cannot be appended to - a .csv on disk is "
            "not a feature class. Either set the output table (.csv), "
            "where the results arrive with your coordinates, or "
            "choose Output = New feature class and give it a path.")
    # BACKLOG 329. A table declares no projection, so turning one into
    # points needs to be TOLD which. The warning sits on the OUTPUT
    # box as well as on the projection box, for the reason the
    # auto-projection warning does: Pro does not show a message while
    # its section is collapsed, and Coordinates is collapsed by
    # default - so a warning living only there is invisible exactly
    # when it matters.
    _byn = _byname(parameters)
    if kind == "table" and _om.startswith("New") \
            and _byn.get("tablecrs") is not None \
            and not _byn["tablecrs"].valueAsText:
        _msg = ("The X/Y columns carry no coordinate system, so the "
                "new feature class will be written with an UNKNOWN "
                "one: the numbers are unaffected, but Pro cannot "
                "place it on a basemap or reproject it. Set "
                "'Coordinate system of the X/Y columns' in "
                "Coordinates - for a UK/Ireland grid usually Irish "
                "Grid (EPSG:29902) or British National Grid "
                "(EPSG:27700).")
        _byn["tablecrs"].setWarningMessage(_msg)
        if _byn.get("outfc") is not None:
            _byn["outfc"].setWarningMessage(_msg)
    if kind == "table" or src == _COORD_ATTR:
        xf = parameters[i_x].valueAsText
        yf = parameters[i_y].valueAsText
        if not (xf and yf):
            gx = gy = None
            deg = False
            try:
                from equipop.io import guess_xy_fields
                gx, gy, deg = guess_xy_fields(_table_fields(val))
            except Exception:
                pass
            if deg:
                parameters[i_layer].setErrorMessage(
                    f"'{gx}'/'{gy}' look like DEGREES (lon/lat) - "
                    "EquiPop needs metres. Project the data first.")
            elif not (gx and gy):
                if not xf:
                    parameters[i_x].setErrorMessage(
                        "Pick the X field (easting) - the coordinate "
                        "columns could not be guessed. No renaming "
                        "needed.")
                if not yf:
                    parameters[i_y].setErrorMessage(
                        "Pick the Y field (northing).")


def _epsg_of(param):
    """The EPSG code behind a GPCoordinateSystem box, or None."""
    if param is None or not getattr(param, "value", None):
        return None
    try:
        code = int(getattr(param.value, "factoryCode", 0) or 0)
    except Exception:
        return None
    return code or None


def _sr_of(param):
    """The SpatialReference OBJECT behind a GPCoordinateSystem box.

    BACKLOG 329. _epsg_of reduces the box to a number, which is
    enough for the continental machine - it hands the code to a
    projection library. Here the object itself is wanted, because a
    projection chosen from Pro's picker may have NO EPSG CODE AT ALL
    (a custom or a deprecated one: factoryCode 0), and reducing it to
    a code would throw the user's choice away and then write the
    layer as "unknown". An UNPROJECTED box - a geographic coordinate
    system - is refused here rather than at the write, because
    EquiPop measures in metres and degrees are not a length.
    """
    if param is None:
        return None
    val = getattr(param, "value", None)
    if not val:
        return None
    if isinstance(val, str):                         # a saved model
        try:                                         # may hold a name
            val = arcpy.SpatialReference(val)
        except Exception:
            try:
                val = arcpy.SpatialReference(int(val))
            except Exception:
                raise arcpy.ExecuteError(
                    f"'{val}' is not a coordinate system EquiPop can "
                    "read. Pick one from the box, or give an EPSG "
                    "code (Irish Grid is 29902, British National "
                    "Grid 27700).")
    if str(getattr(val, "type", "")) == "Geographic":
        raise arcpy.ExecuteError(
            f"'{getattr(val, 'name', val)}' is a GEOGRAPHIC coordinate "
            "system - degrees of latitude and longitude. EquiPop "
            "measures neighbourhoods in metres, and a degree is not a "
            "length (it is about 111 km north-south and anything from "
            "111 km to nothing east-west). Declare the PROJECTED "
            "system your X/Y columns are actually in, or project the "
            "coordinates first.")
    return val


#: BACKLOG 551: how many rows _write_points hands to Pro at a time.
_WRITE_BATCH = 100_000


def _text_width(col):
    """The longest text a column holds, as it is written (at least 1)."""
    import pandas as pd
    if isinstance(col.dtype, pd.CategoricalDtype):
        codes = np.unique(np.asarray(col.cat.codes))
        longest = [len(str(col.cat.categories[i])) for i in codes if i >= 0]
        if (codes < 0).any():
            longest.append(len(str(float("nan"))))
        return max(longest + [1])
    return max([len(str(v)) for v in col] + [1])


def _shapefile_names(names):
    """Field names as a shapefile's table can hold them: the first ten
    characters, numbered where two names would become one. The one-call
    writer left the cutting to Pro; a field added by name has to be
    asked for by the name it gets."""
    out, used = [], set()
    for nm in names:
        cand, i = nm[:10], 0
        while cand.lower() in used:
            i += 1
            cand = nm[:10 - len(str(i))] + str(i)
        used.add(cand.lower())
        out.append(cand)
    return out


#: A shapefile's parts cannot be larger than 2 GB each. A point costs
#: 28 bytes in the .shp; in the .dbf every number is written as text,
#: 19 characters in a field Pro adds as DOUBLE.
_SHP_LIMIT = 2 ** 31 - 1
_SHP_POINT, _DBF_NUMBER = 28, 19


def _shapefile_room(target, n, widths, messages):
    """Refuse a shapefile that cannot hold n points, and say so when
    its table looks too large - before anything is written."""
    if not str(target).lower().endswith(".shp"):
        return
    if 100 + _SHP_POINT * n > _SHP_LIMIT:
        raise arcpy.ExecuteError(
            f"A shapefile cannot hold {n:,} points: its .shp part would "
            f"be {(100 + _SHP_POINT * n) / 2 ** 30:.1f} GB, and the "
            "format stops at 2 GB (about 76 million points). Write to a "
            "feature class in a file geodatabase instead.")
    table = n * (1 + sum(widths))
    if table > _SHP_LIMIT:
        messages.addWarningMessage(
            f"The shapefile's table (.dbf) will be about "
            f"{table / 2 ** 30:.1f} GB for {n:,} rows and {len(widths)} "
            "fields, and the format stops at 2 GB. If the writing "
            "stops, write to a feature class in a file geodatabase "
            "instead.")


def _point_rows(table, cols, text, x, y, a, b):
    """Rows a to b of the table as InsertCursor takes them: the point,
    then each column's value - a text as it stands, a number as a
    float, and no value (NULL) where the number is not finite."""
    out = [list(zip(x[a:b].tolist(), y[a:b].tolist()))]
    for c in cols:
        part = table[c].iloc[a:b]
        if c in text:
            # a missing text goes in as the word it prints as ('nan'),
            # as the one-call writer put it there
            out.append([str(v) for v in part.tolist()])
            continue
        v = part.to_numpy(dtype=float)
        values = v.tolist()
        for i in np.flatnonzero(~np.isfinite(v)).tolist():
            values[i] = None
        out.append(values)
    return zip(*out)


def _write_points(table, man, target, messages):
    """The results table as a NEW point feature class, in the rasters'
    own projection: tools 3 and 4.

    BACKLOG 551. Until 1.70.0 this made a second copy of the whole
    table as one array and gave it to arcpy.da.NumPyArrayToFeatureClass
    in a single call. On John's points over the United Kingdom (8
    December 2026) that call "returned NULL without setting an
    exception" - Pro's writer stopped and gave no reason. So the table
    is written as tools 1b, 7 and 7b write theirs: the feature class is
    made, its fields are added one by one, and the rows go in through
    an InsertCursor, _WRITE_BATCH at a time, with no copy of the table.
    A long write says how far it is; a write that stops says at which
    row and what Pro said. An output of the name is replaced only when
    the new one is complete (BACKLOG 541) - this writer deleted it
    first.
    """
    import pandas.api.types as pdt
    cols = [c for c in table.columns
            if c not in ("EastWest", "NorthSouth", "CellId")]
    names = [c[:31] for c in cols]
    if str(target).lower().endswith(".shp"):
        short = _shapefile_names(names)
        cut = [f"{a} -> {b}" for a, b in zip(names, short) if a != b]
        if cut:
            messages.addMessage(
                "A shapefile's field names hold 10 characters, so these "
                "are cut: " + ", ".join(cut) + ".")
        names = short
    # NOT EVERY COLUMN IS A NUMBER - iso3 is text in the point table.
    # The QGIS writer has decided per column since 1.43; this one cast
    # the lot to float, which nothing reached while Pro's k box was
    # Required (v1.59.1: the point table is reachable from Pro now).
    text = {c for c in cols if not pdt.is_numeric_dtype(table[c])}
    # WRITE IN THE RASTERS' OWN PROJECTION, as the QGIS door does.
    # BACKLOG 235: the two doors had DRIFTED. The false-northing fix
    # (227) went into the QGIS writer and was never carried here, so
    # Pro would have written metric coordinates - and a UTM southern
    # zone carries a false northing of 10,000,000 m, which lands the
    # layer off the top of a European basemap. That is precisely the
    # failure John reported in QGIS, waiting to happen again in Pro.
    from equipop.doors.continental import to_output_crs

    work = (man.get("projection") or {}).get("epsg")
    src = str(man.get("crs") or "")
    epsg = (int(src.split(":", 1)[1])
            if src.upper().startswith("EPSG:") else work)
    x, y = to_output_crs(table, work, epsg)
    sr = arcpy.SpatialReference(int(epsg)) if epsg else None
    n = len(table)
    width = {c: _text_width(table[c]) for c in cols if c in text}
    _shapefile_room(target, n, [width.get(c, _DBF_NUMBER) for c in cols],
                    messages)
    said_every = max(_WRITE_BATCH, -(-n // 10 // _WRITE_BATCH)
                     * _WRITE_BATCH)
    with _staged_feature_class(target, "POINT", sr, messages) as fc:
        fields = _names_for(fc, names, messages)
        _note_step(f"adding {len(fields)} fields to {fc}")
        for c, f in zip(cols, fields):
            if c in text:
                arcpy.management.AddField(fc, f, "TEXT",
                                          field_length=width[c])
            else:
                arcpy.management.AddField(fc, f, "DOUBLE")
        _note_step(f"writing {n:,} points to {fc}")
        done = 0
        try:
            with arcpy.da.InsertCursor(fc, ["SHAPE@XY"] + fields) as cur:
                for a in range(0, n, _WRITE_BATCH):
                    b = min(a + _WRITE_BATCH, n)
                    for row in _point_rows(table, cols, text, x, y, a, b):
                        cur.insertRow(row)
                        done += 1
                    if b < n and b % said_every == 0:
                        _note_step(f"{b:,} of {n:,} points written")
                        messages.addMessage(
                            f"{b:,} of {n:,} rows written.")
        except Exception as exc:
            first = (str(exc).strip().splitlines()
                     or [exc.__class__.__name__])[0]
            left = ("" if _same_path(fc, target) else
                    " The new output was not finished and is removed.")
            raise arcpy.ExecuteError(
                f"The writing stopped at row {done + 1:,} of {n:,}: "
                f"{first}.{left}"
                + ("" if left else
                   f" {target} holds the first {done:,} rows only: "
                   "delete it, and run again."))
    messages.addMessage(
        f"{n:,} rows written to {target}.")


def _same_path(a, b):
    return (str(a).replace("\\", "/").lower()
            == str(b).replace("\\", "/").lower())


class FolderInventory:
    """MACHINE 6 for Pro. BACKLOG 269.

    Thin, like machines 3 and 4. Everything about what an inventory
    MEANS lives in equipop.doors.inventory, which the QGIS tool calls
    with the same arguments. What is Pro's own here: picking a folder
    and writing a table.

    THE CAPABILITY SHIPPED IN 1.45.0 WITH NO DOOR ANYWHERE - not Pro,
    not QGIS, not Stata, not a runner script. It was reachable only by
    writing Python. First of the five unreachable things found in
    session 12, and this is half of its answer.
    """

    def __init__(self):
        self.label = "6. What is in this folder? (reads, changes nothing)"
        self.category = "E. Finding and fetching data"  # BACKLOG 517
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["FolderInventory"]

    def getParameterInfo(self):
        return [_p("folder", "The folder to look at (subfolders "
                             "included)", "DEFolder"),
                _p("deep", "Also list the distinct values of class "
                           "columns (fclass, highway, landuse...)",
                   "GPBoolean", required=False),
                _p("write", "Save equipop_inventory.json in the "
                            "folder, so other tools can read it",
                   "GPBoolean", required=False),
                _p("out", "Output table", "DETable",
                   direction="Output")]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    def updateMessages(self, parameters):
        return

    def execute(self, parameters, messages):
        _announce_version(messages)    # v1.60.3: every machine
        from equipop.doors.inventory import inventory

        pm = _byname(parameters)
        ch = _channel(messages)
        folder = _txt(pm, "folder")
        if not folder:
            raise arcpy.ExecuteError("Choose a folder to look at.")

        got = inventory(folder, say=ch.info,
                        deep=_flag_or(pm, "deep", True),
                        write=_flag_or(pm, "write", True))
        rows = _inventory_rows(got)
        _write_table(rows, INVENTORY_COLUMNS, pm["out"].valueAsText,
                     messages)
        lattices = {r["lattice"] for r in rows if r.get("lattice")}
        ch.info(f"{len(rows)} file(s) listed, {len(lattices)} "
                f"distinct lattice(s).")
        if _flag_or(pm, "write", True):
            ch.info(
                "equipop_inventory.json written into the folder. IT "
                "IS READ BY THE OTHER TOOLS: machine 3 fills its "
                "class and grouping lists from it, so you never type "
                "class names. Keep it with the data.")
        if len(lattices) > 1:
            ch.warning(
                f"THE FOLDER HOLDS {len(lattices)} DIFFERENT "
                "LATTICES. Files on different lattices cannot be "
                "merged by index without a resample - sort the table "
                "by the lattice column to see which sets go together.")


class PixelReach:
    """TOOL 3b for Pro: pixels as mass - green reach and share
    (BACKLOG 509). The QGIS twin is qgis/equipop_qgis/alg_pixels.py.

    Thin. Every number is made in equipop.doors.pixelsdoor and
    equipop.pixels, which QGIS calls with the same boxes. What is Pro's
    own: reading the people from a layer, reading the bands a formula
    needs of each raster with arcpy - never rasterio, which would bring a second GDAL
    into Pro's Python (the elevation raster's lesson, BACKLOG 313) -
    and comparing the two spatial references.

    The people are COPIED to the new feature class first and read back
    from the copy, so the results are matched on the copy's own
    identifiers (BACKLOG 164: a copy renumbers its rows).
    """

    def __init__(self):
        self.label = "3b. Pixels as mass: green reach and share"
        self.category = "C. Rasters and pixels"  # BACKLOG 517
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["PixelReach"]

    def getParameterInfo(self):
        # v1.66.0, BACKLOG 510: the chain. ANY NUMBER of rasters, which a
        # formula names by their layer names in quotes - no list order
        # to read two ways (John, 22 November 2026). Base and treatment
        # replace 1.65.0's "which pixels count". Same names as QGIS's.
        value = _p("value", 'Pixel value: empty = the raster as it is; '
                            'or a formula naming rasters in quotes, such '
                            'as ndvi("nir", "red")', "GPString",
                   required=False)
        hectares = _p("hectares", "Hectares to gather, with spaces "
                                  "between (1 5 20)", "GPString",
                      required=False)
        hectares.value = "1 5 20"
        return [_p("layer", "The people - a point layer in metres",
                   "GPFeatureLayer"),
                _p("rasters", "Rasters: the image, or several for a "
                              "formula (same coordinate system as the "
                              "people)",
                   ["GPRasterLayer", "DERasterDataset"], multiValue=True),
                value,
                _p("base", "Base: which pixels count (10 20, or 0,01 to "
                           "1; empty = all)", "GPString", required=False),
                _p("treatment", "Treatment: which of them to look for "
                                "(0,7 to 1; optional)", "GPString",
                   required=False),
                hectares,
                _p("radius", "Radius in metres, with spaces between "
                             "(100 200; optional)", "GPString",
                   required=False),
                _p("cell", "Analysis cell in metres (optional; empty = "
                           "the image's pixel)", "GPString",
                   required=False),
                _p("outfc", "New feature class (name/path)",
                   "DEFeatureClass", direction="Output")]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    def updateMessages(self, parameters):
        """The typed boxes refused while the dialog is still open."""
        if _doors(strict=False) is None:
            return
        from equipop.doors.numbers import BadNumber
        from equipop.doors.pixelsdoor import (bands_needed, parse_cell,
                                              parse_hectares,
                                              parse_radius, parse_range,
                                              parse_value)
        pm = _byname(parameters)
        rp, vp = pm.get("rasters"), pm.get("value")
        if rp is not None and vp is not None and rp.valueAsText:
            try:                # every name the formula uses is there
                bands_needed(vp.valueAsText or "",
                             [_raster_name(e)
                              for e in _many(rp.valueAsText)])
            except BadNumber as bad:
                vp.setErrorMessage(str(bad))
                return
        for name, parse in (("value", parse_value),
                            ("base", lambda t: parse_range(t, "base")),
                            ("treatment",
                             lambda t: parse_range(t, "treatment")),
                            ("hectares", parse_hectares),
                            ("radius", parse_radius),
                            ("cell", parse_cell)):
            p = pm.get(name)
            if p is None:
                continue
            try:
                parse(p.valueAsText or "")
            except BadNumber as bad:
                p.setErrorMessage(str(bad))

    def execute(self, parameters, messages):
        _announce_version(messages)
        _doors()
        import pandas as pd

        from equipop.doors.numbers import BadNumber
        from equipop.doors.pixelsdoor import (bands_needed, result_names,
                                              run, unused)

        pm = _byname(parameters)
        ch = _channel(messages)
        layer, out = _txt(pm, "layer"), _txt(pm, "outfc")
        by_name = [(_raster_name(e), e) for e in _many(_txt(pm,
                                                            "rasters"))]
        for value, box in ((layer, "the people layer"),
                           (by_name, "a raster"),
                           (out, "the new feature class")):
            if not value:
                raise arcpy.ExecuteError(f"Choose {box}.")
        # BACKLOG 571: every place of the run, together, before the
        # people are copied
        _keep_apart([("the people layer", layer)]
                    + [(f'the raster "{n}"', e) for n, e in by_name],
                    [("the new feature class", out)])
        boxes = {name: _txt(pm, name) for name in
                 ("value", "base", "treatment", "hectares", "radius",
                  "cell")}
        try:
            names = result_names(boxes["hectares"], boxes["radius"],
                                 boxes["treatment"])
            wanted = bands_needed(boxes["value"],
                                  [n for n, _ in by_name])
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))
        txt = _refuse_shp_overflow(out, names)
        if txt:
            raise arcpy.ExecuteError(txt)

        # Both systems checked BEFORE anything is copied or read
        sr = _require_crs(arcpy.Describe(layer), "The people layer")
        used = [(n, e) for n, e in by_name if n in wanted]
        descs = {n: arcpy.Describe(_ref(e)) for n, e in used}
        rsrs = {n: _require_crs(d, f'Raster "{n}"')
                for n, d in descs.items()}
        # metres, or a unit the system does not state; a projection
        # in FEET is refused - a pixel's hectares are its width times
        # its height in the system's units (BACKLOG 160)
        metric = (str(getattr(sr, "type", "")) != "Geographic"
                  and _crs_unit_name(getattr(sr, "linearUnitName",
                                             None))
                  in ("metres", "map units"))
        # R-59: a raster in DEGREES is not "another system" - its
        # pixels are placed in the people's by Pro's own projection
        other = [n for n, r in rsrs.items()
                 if str(getattr(r, "type", "")) != "Geographic"
                 and not _same_crs(sr, r)]
        same = not other
        if not (metric and same):
            if metric:
                messages.addWarningMessage(
                    f"The people are in {getattr(sr, 'name', '?')}, "
                    f'raster "{other[0]}" in '
                    f"{getattr(rsrs[other[0]], 'name', '?')}.")
            try:
                run(pd.DataFrame({"x": [], "y": []}), None,
                    layer_is_metric=metric, same_crs=same, say=ch.info,
                    **boxes)
            except BadNumber as bad:
                raise arcpy.ExecuteError(str(bad))

        with _stage(messages, "reading the people"):
            arcpy.management.CopyFeatures(layer, out)
            kind, data, oid = _read_input(out, _COORD_GEOM, None, None,
                                          [], messages,
                                          context="people layer")
        idle = unused(boxes["value"], [n for n, _ in by_name])
        if idle:
            messages.addMessage("Not in the pixel value, so not read: "
                                + ", ".join(f'"{n}"' for n in idle)
                                + ".")
        with _stage(messages, "reading the rasters"):
            payloads = [(n, _pixel_payload(e, descs[n], wanted[n],
                                           messages, name=n, to_sr=sr))
                        for n, e in used]
        people = pd.DataFrame({"x": data["x"], "y": data["y"]})
        try:
            with _stage(messages, "calculating"):
                res = run(people, rasters=payloads, say=ch.info,
                          **boxes)
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))
        order = [c for c in res.columns if c not in ("x", "y")]
        sub = np.empty(len(res), dtype=[(str(oid), "<i8")]
                       + [(c, "<f8") for c in order])
        sub[str(oid)] = np.asarray(data[oid], np.int64)
        for c in order:
            sub[c] = res[c].to_numpy(float)
        with _stage(messages, "writing output"):
            _add_columns(out, oid, sub, order, messages)
        messages.addMessage(f"Wrote {len(res):,} rows with "
                            f"{len(order)} new columns to {out}: "
                            + ", ".join(order))


def _read_bands(desc, src, bands, name=None):
    """{band: array} for the bands asked, plus "count". A multiband
    raster is read ONE BAND AT A TIME through <dataset>\\Band_<n>, so
    one band of a 13-band Sentinel-2 tile costs one band's memory, not
    thirteen (BACKLOG 512 e). Where a band cannot be read that way, or
    the band count is unknown, the whole raster is read and the bands
    picked from it, as before."""
    label = f'"{name}"' if name else "The raster"

    def refuse(count):
        missing = [b for b in bands if b > count]
        if missing:
            raise arcpy.ExecuteError(
                f"{label} has {count} band{'s' if count != 1 else ''}; "
                f"band {missing[0]} does not exist.")

    count = getattr(desc, "bandCount", None)
    if isinstance(count, int) and count > 1:
        refuse(count)
        base = getattr(desc, "catalogPath", None) or src
        got = {}
        try:
            for b in bands:
                got[b] = np.asarray(arcpy.RasterToNumPyArray(
                    os.path.join(str(base), f"Band_{b}")))
            got["count"] = count
            return got
        except Exception:
            pass                        # the whole raster, below
    arr = np.asarray(arcpy.RasterToNumPyArray(src))
    count = arr.shape[0] if arr.ndim == 3 else 1
    refuse(count)
    got = {b: (arr[b - 1] if arr.ndim == 3 else arr) for b in bands}
    got["count"] = count
    return got


def _band_describe(desc, src, band):
    """Describe of one band of a raster: <dataset>\\Band_<n>, the dataset
    found from a layer through catalogPath. None when there is none."""
    base = getattr(desc, "catalogPath", None) or src
    for path in (os.path.join(str(base), f"Band_{band}"),
                 f"{base}/Band_{band}"):
        try:
            return arcpy.Describe(path)
        except Exception:
            continue
    return None


def _many(text):
    """A multivalue box's text -> its entries. Pro joins them with ';'
    and puts one holding a space in single quotes:
    "red;'S2 stack';C:\\data\\B08.tif" -> red, S2 stack, C:\\data\\B08.tif.
    """
    s, out, i = str(text or ""), [], 0
    while i < len(s):
        if s[i] == "'":
            j = s.find("';", i + 1)
            if j < 0:
                j = len(s) - 1 if s.endswith("'") and len(s) > i + 1 \
                    else len(s)
            out.append(s[i + 1:j])
            i = j + 2
        else:
            j = s.find(";", i)
            j = len(s) if j < 0 else j
            out.append(s[i:j])
            i = j + 1
    return [e.strip() for e in out if e.strip()]


def _raster_name(entry):
    """What a formula calls a raster in Pro: its layer name as Contents
    shows it, or, for a dataset browsed to, its file name - the name
    Pro gives the layer when that file is added to a map (BACKLOG
    510). A layer inside a group arrives as Group\\Layer; Contents
    shows Layer."""
    e = str(entry).strip().rstrip("\\/")
    return e.replace("/", "\\").split("\\")[-1] or e


def _pixel_payload(raster, desc, bands, messages, name=None, to_sr=None):
    """The bands a value box needs, read by arcpy, as the payload
    equipop.doors.pixelsdoor.run takes (BACKLOG 509, 510): {"bands":
    {n: array}}, the elevation raster's keys (_raster_payload) for where
    the grid lies, each band's nodata, and `geographic`. A multiband
    raster comes back from RasterToNumPyArray as a stack; the bands are
    picked from it, counted from 1."""
    src = _ref(raster)
    got = _read_bands(desc, src, bands, name)
    count = got.pop("count")
    # A MULTIBAND raster (a Sentinel-2 download, an orthophoto) keeps
    # its pixel size and nodata on each BAND, not on the dataset: its
    # Describe has no meanCellWidth at all (John, 21 November 2026,
    # "DescribeData: Method meanCellWidth does not exist"). So the band
    # is described when the dataset does not say.
    cell_w = getattr(desc, "meanCellWidth", None)
    cell_h = getattr(desc, "meanCellHeight", None)
    nd_all = getattr(desc, "noDataValue", None)
    nodata = {}
    for b in bands:
        nodata[b] = nd_all
        if cell_w is None or cell_h is None or nd_all is None:
            bd = _band_describe(desc, src, b)
            if cell_w is None:
                cell_w = getattr(bd, "meanCellWidth", None)
            if cell_h is None:
                cell_h = getattr(bd, "meanCellHeight", None)
            if nd_all is None:
                nodata[b] = getattr(bd, "noDataValue", None)
    if cell_w is None or cell_h is None:
        try:                        # the Raster object knows it too
            r = arcpy.Raster(getattr(desc, "catalogPath", None) or src)
            cell_w, cell_h = r.meanCellWidth, r.meanCellHeight
        except Exception:
            pass
    if cell_w is None or cell_h is None:
        raise arcpy.ExecuteError(
            "ArcGIS does not say this raster's pixel size. Export the "
            "bands you want as a GeoTIFF (Export Raster) and run again "
            "on that.")
    ext = desc.extent
    sr = getattr(desc, "spatialReference", None)
    pay = {"bands": got, "x_min": float(ext.XMin),
           "y_max": float(ext.YMax),
           "cell_w": float(cell_w), "cell_h": float(cell_h),
           "nodata": nodata, "count": count,
           "source": os.path.basename(str(getattr(desc, "catalogPath",
                                                  None) or src)),
           "geographic": str(getattr(sr, "type", "")) == "Geographic"}
    if pay["geographic"] and to_sr is not None:
        # R-59: Pro's own projection places each counting pixel's
        # centre in the people's system; nothing is resampled
        pay["to_people"] = _pro_mover(sr, to_sr)
        pay["moved_by"] = (f"ArcGIS Pro ({getattr(sr, 'name', '?')} to "
                           f"{getattr(to_sr, 'name', '?')})")
    shape = next(iter(got.values())).shape[-2:]
    label = f'"{name}"' if name else "The raster"
    messages.addMessage(
        f"Raster {label} read by ArcGIS: band(s) "
        f"{', '.join(map(str, bands))} "
        f"of {count}, {shape[0]:,} x {shape[1]:,} pixels of "
        f"{pay['cell_w']:g} x {pay['cell_h']:g}.")
    return pay


def _pro_mover(raster_sr, people_sr):
    """R-59 (decision d, John, 26 November 2026: "(b)"): pixel centres
    in degrees, placed in the people's system by Pro's own projection
    engine. The points go into a memory feature class in the raster's
    system and come back through FeatureClassToNumPyArray with the
    people's spatial reference, which projects them - all of them in
    one call, with arcpy.env.geographicTransformations if set."""
    def to_people(lon, lat):
        n = len(lon)
        arr = np.zeros(n, dtype=[("eqp_i", "<i4"), ("eqp_x", "<f8"),
                                 ("eqp_y", "<f8")])
        arr["eqp_i"] = np.arange(n)
        arr["eqp_x"], arr["eqp_y"] = lon, lat
        fc = "memory\\eqp_pixel_centres"
        if arcpy.Exists(fc):
            arcpy.management.Delete(fc)
        arcpy.da.NumPyArrayToFeatureClass(arr, fc, ("eqp_x", "eqp_y"),
                                          raster_sr)
        try:
            got = arcpy.da.FeatureClassToNumPyArray(
                fc, ["eqp_i", "SHAPE@X", "SHAPE@Y"],
                spatial_reference=people_sr)
        finally:
            try:
                arcpy.management.Delete(fc)
            except Exception:                        # pragma: no cover
                pass
        x, y = np.full(n, np.nan), np.full(n, np.nan)
        i = np.asarray(got["eqp_i"], int)
        x[i] = np.asarray(got["SHAPE@X"], float)
        y[i] = np.asarray(got["SHAPE@Y"], float)
        return x, y
    return to_people


#: The inventory table's columns, in the order a person reads them.
#: Shared with the QGIS door through tests/door_parity.py so the two
#: cannot drift.
INVENTORY_COLUMNS = [
    ("file", "TEXT"), ("kind", "TEXT"), ("layer", "TEXT"),
    ("crs", "TEXT"), ("geometry", "TEXT"), ("features", "LONG"),
    ("lattice", "TEXT"), ("cell_size", "TEXT"),
    ("class_column", "TEXT"), ("sidecars", "TEXT"),
    ("class_values", "TEXT"),
    ("problem", "TEXT"),
]


def _join_layer(pm, table, ch, messages):
    """Put a vector layer onto the raster lattice (BACKLOG 299).

    ARRIVED A RELEASE LATE. 1.47.11 gave QGIS three fidelities and Pro
    had no join box AT ALL - nine parameters, none of them a layer.
    Claude recorded that gap as "Pro's join box still takes the
    centroid only", written from the QGIS door's shape on the
    assumption the two machines matched because they ARE the same
    machine. John opened the dialog on his first test and asked; the
    answer took one grep.

    The engine is shared and geopandas-free, so this is dialog work:
    read the geometries, hand them to the same paths_to_cells QGIS
    calls, and join on the lattice INDEX.
    """
    layer = _txt(pm, "joinlayer")
    if not layer:
        return table
    import numpy as np
    import pandas as pd

    from equipop.latticejoin import (join_to_points, lattice_of,
                                     snap_to_lattice)
    from equipop.vectorjoin import VectorJoinError, paths_to_cells

    if "gx" not in getattr(table, "columns", []):
        raise arcpy.ExecuteError(
            "The lattice join needs the point table, so leave the "
            "neighbourhood sizes empty. Run the join first, then feed "
            "the result to machine 1.")
    how = JOIN_VALUES[_mode(pm, "joinhow", JOIN_MODES, 1)]
    agg = JOIN_AGG[_mode(pm, "joincombine", JOIN_COMBINE, 0)]
    klass = _txt(pm, "joinclass")
    field = _txt(pm, "joinfield")
    name = _txt(pm, "joinname") or "joined"
    lat = lattice_of(_txt(pm, "folder"))
    sr = arcpy.SpatialReference(lat["crs"].split(":")[-1]) \
        if ":" in str(lat["crs"]) else None

    feats, vals, classes, _ = read_shapes(layer, klass, field, sr,
                                          messages)
    if feats is None:
        # A POINT HAS NO LENGTH AND NO AREA, so the three rules mean
        # the same thing for it. Detected, not asked - the same rule
        # QGIS follows.
        return _join_points(layer, sr, field, name, lat, table,
                            messages, join_to_points, snap_to_lattice)
    if how == "centroid":
        return _join_points(layer, sr, field, name, lat, table,
                            messages, join_to_points, snap_to_lattice,
                            centroids=True)
    if how == "class" and not klass:
        raise arcpy.ExecuteError(
            "'Each class once' needs the class field - fclass on an "
            "OSM layer. Without one there is nothing to collapse on, "
            "and every SEGMENT would be charged separately: OSM cuts "
            "one street into many records wherever a tag changes, so "
            "a junction holding five pieces of the same road would "
            "cost five times.")

    # Into LATTICE SPACE, exactly as the QGIS door does: the cutter
    # works on a unit grid anchored at zero and a raster lattice has
    # an arbitrary origin and a negative e.
    c, f_, a, e = (float(lat["c"]), float(lat["f"]),
                   float(lat["a"]), float(lat["e"]))
    for shape in feats:
        if shape["type"] == "line":
            shape["parts"] = [[((x - c) / a, (y - f_) / e)
                               for x, y in part]
                              for part in shape["parts"]]
        else:
            shape["parts"] = [[[((x - c) / a, (y - f_) / e)
                                for x, y in ring] for ring in part]
                              for part in shape["parts"]]
    try:
        charged = paths_to_cells(feats, vals, classes=classes,
                                 unit_size=1.0, fidelity=how, agg=agg)
    except VectorJoinError as exc:
        raise arcpy.ExecuteError(str(exc))

    if how == "measure" and feats[0]["type"] == "line" \
            and abs(abs(a) - abs(e)) < 1e-12:
        charged["value"] = charged["value"] * abs(a)
    snapped = pd.DataFrame({
        "gx": np.floor(charged["x"]).astype("int64"),
        "gy": np.floor(charged["y"]).astype("int64"),
        name: charged["value"].astype(float)})
    out = join_to_points(table, snapped, name)
    messages.addMessage(
        f"[join] {len(feats):,} features -> {len(snapped):,} cells, "
        f"column {name!r}. Joined on the LATTICE INDEX, not by "
        "distance, so cells the layer never touched carry a real 0.0.")
    if klass and classes:
        worth = {}
        for cl, v in zip(classes, vals):
            worth.setdefault(cl, set()).add(round(float(v), 6))
        split = [cl for cl, w in worth.items() if len(w) > 1]
        messages.addMessage(
            f"[join] {len(worth)} class(es) charged.")
        if split:
            messages.addWarningMessage(
                f"{len(split)} class(es) carry MORE THAN ONE value. "
                "Under 'each class once' only the first feature of a "
                "class in a cell is charged, so which value wins "
                "depends on the order the features come in. Give each "
                "class ONE value, or use 'length or share'.")
    return out


def _join_points(layer, sr, field, name, lat, table, messages,
                 join_to_points, snap_to_lattice, centroids=False):
    """Points, or anything reduced to its midpoint."""
    cols = ["SHAPE@XY"] if not centroids else ["SHAPE@TRUECENTROID"]
    cols += [field] if field else []
    xs, ys, vals = [], [], []
    with arcpy.da.SearchCursor(layer, cols,
                               spatial_reference=sr) as cur:
        for row in cur:
            xy = row[0]
            if xy is None:
                continue
            xs.append(float(xy[0]))
            ys.append(float(xy[1]))
            if field:
                v = row[1]
                vals.append(0.0 if v is None else float(v))
    if not xs:
        raise arcpy.ExecuteError("That layer has no usable geometry.")
    snapped = snap_to_lattice(xs, ys, lattice=lat, name=name,
                              values=vals if field else None,
                              how="sum" if field else "count")
    messages.addMessage(
        f"[join] {len(xs):,} features -> {len(snapped):,} cells, "
        f"column {name!r}.")
    return join_to_points(table, snapped, name)


def read_shapes(layer, class_field, value_field, sr, messages,
                keep=None, seen=None):
    """A feature layer as friction.feature_cells' `parts` shape.

    v1.70.0, BACKLOG 548 (tool 3c): with `keep`, a feature whose class
    it does not accept is not kept at all - a country's roads are
    millions of features and a run asks for a few classes - and `seen`
    counts the features of every class, kept or not. Classes are then
    read as equipop.doors.griddoor.class_text reads them.

    EXTRACTED IN v1.47.11 from the barrier reader above, which had
    done exactly this since 1.15 - multipart lines, polygon rings
    split on None - and was about to be written a second time for the
    lattice join. BACKLOG 120's standing lesson: two copies of a
    reader drift, and the drift is invisible because both look right.

    Returns (features, values, classes, n_skipped). A NULL value is
    read as 1.0, which leaves an additive run's total unchanged; a
    non-numeric one is refused by name rather than coerced.
    """
    kind = str(arcpy.Describe(layer).shapeType).lower()
    if kind.startswith("point"):
        return None, None, None, 0          # the centroid path
    kind = "polygon" if kind.startswith("polygon") else "line"
    cols = ["SHAPE@"]
    cols += [class_field] if class_field else []
    cols += [value_field] if value_field else []
    feats, vals, classes, bad = [], [], [], 0
    with arcpy.da.SearchCursor(layer, cols,
                               spatial_reference=sr) as cur:
        for row in cur:
            geom = row[0]
            if keep is not None:
                from equipop.doors.griddoor import class_text
                c = class_text(row[1]) if class_field else ""
                if seen is not None and class_field:
                    seen[c] = seen.get(c, 0) + 1
                if not keep(c):
                    continue
            if geom is None:
                bad += 1
                continue
            parts = []
            for part in geom:               # MULTIPART: every part
                if kind == "line":
                    pts = [(p.X, p.Y) for p in part if p is not None]
                    if len(pts) >= 2:
                        parts.append(pts)
                else:
                    rings, ring = [], []
                    for p in part:
                        if p is None:
                            rings.append(ring)
                            ring = []
                        else:
                            ring.append((p.X, p.Y))
                    if ring:
                        rings.append(ring)
                    rings = [r for r in rings if len(r) >= 3]
                    if rings:
                        parts.append(rings)
            if not parts:
                bad += 1
                continue
            feats.append({"type": kind, "parts": parts})
            at = 1
            if class_field:
                c = row[at]
                if keep is not None:
                    from equipop.doors.griddoor import class_text
                    classes.append(class_text(c))
                else:
                    classes.append("" if c is None else str(c))
                at += 1
            if value_field:
                v = row[at]
                if v is None:
                    vals.append(1.0)
                else:
                    try:
                        vals.append(float(v))
                    except (TypeError, ValueError):
                        raise arcpy.ExecuteError(
                            f"Field '{value_field}' holds a value "
                            f"that is not a number ({v!r}). The join "
                            "needs one number per feature - fix or "
                            "filter the layer first.")
            else:
                vals.append(1.0)
    if bad:
        messages.addWarningMessage(
            f"{bad} feature(s) had a geometry this join cannot use "
            "and were left out.")
    return feats, vals, (classes or None), bad


def _inventory_rows(got):
    """The package's records, one row each. The SAME shape the QGIS
    door builds - pinned by a test, because a table whose columns
    differ between doors is the oldest failure in this project."""
    out = []
    for rec in got.get("files", []):
        classes = rec.get("classes") or {}
        col = next(iter(classes), "")
        info = classes.get(col) or {}
        vals = info.get("values") or []
        note = info.get("note") or ""
        px = rec.get("pixel_size") or []
        try:
            n = int(rec.get("features"))
        except (TypeError, ValueError):
            n = None
        out.append({
            "file": rec.get("file") or "",
            "kind": rec.get("kind") or "",
            "layer": rec.get("layer") or "",
            "crs": rec.get("crs") or "",
            "geometry": rec.get("geometry") or "",
            "features": n,
            "lattice": rec.get("lattice") or "",
            "cell_size": (f"{abs(float(px[0])):g} x "
                          f"{abs(float(px[1])):g}")
                         if len(px) == 2 else "",
            "class_column": col,
            "sidecars": (", ".join(rec["sidecars"])
                         if rec.get("sidecars") else ""),
            "class_values": (note if note else
                             ", ".join(map(str, vals[:12]))
                             + (" ..." if len(vals) > 12 else "")),
            "problem": rec.get("error") or "",
        })
    return out


class AreaSummaries:
    """TOOL 1b for Pro: points summarised over areas - wards, tracts,
    municipalities, counties (BACKLOG 521; rulings R-61 and R-62) - or
    over hexagons the tool makes, EquiPop's own or H3 (BACKLOG 533,
    R-64). The QGIS twin is qgis/equipop_qgis/alg_areas.py.

    Thin. Which area a point counts in is equipop.zones and
    equipop.doors.areasdoor (equipop.hexareas for hexagons), which QGIS
    calls with the same boxes. What is Pro's own: reading the points,
    reading the areas' rings in the points' spatial reference (arcpy
    projects them on the way in), and writing results onto COPIES of
    the areas and, if asked, the points, matched on the copies' own
    identifiers (BACKLOG 164) - or the hexagons as a new polygon
    feature class.
    """

    def __init__(self):
        self.label = "1b. Summaries by area"
        self.category = "A. Neighbourhoods"  # BACKLOG 521
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["AreaSummaries"]

    def getParameterInfo(self):
        from equipop.doors.areasdoor import (HEX_LABELS, OUTSIDE_LABELS,
                                             STAT_LABELS)
        num = ["Short", "Long", "Float", "Double"]
        areas = _p("areas", "The areas - wards, tracts, municipalities "
                            "(may overlap); or hexagons below",
                   "GPFeatureLayer", required=False)
        areas.filter.list = ["Polygon"]
        hexes = _p("areahex", "Or hexagons, made by the tool where the "
                              "points are", "GPString")
        hexes.filter.type = "ValueList"
        hexes.filter.list = list(HEX_LABELS)
        hexes.value = HEX_LABELS[0]
        hexwidth = _p("areahexwidth", "Width of own hexagons, metres "
                                      "across the flats (for the typed "
                                      "line above)", "GPString",
                      required=False)
        name = _p("areaname", "The field that names each area "
                              "(optional)", "Field", required=False)
        name.parameterDependencies = ["areas"]
        level = _p("arealevel", "Level field - which areas belong "
                                "together, when they overlap (optional)",
                   "Field", required=False)
        level.parameterDependencies = ["areas"]
        people = _p("areapeople", "People per point (empty = one each)",
                    "Field", required=False)
        counts = _p("areacounts", "Count fields to sum and share "
                                  "(optional)", "Field", required=False,
                    multiValue=True)
        values = _p("areavalues", "Value fields to summarise (optional)",
                    "Field", required=False, multiValue=True)
        for f in (people, counts, values):
            f.parameterDependencies = ["areapoints"]
            f.filter.list = num
        stats = _p("areastats", "Statistics of the value fields",
                   "GPString", required=False, multiValue=True)
        stats.filter.type = "ValueList"
        stats.filter.list = [w for _, w in STAT_LABELS]
        stats.value = "Mean;Median"
        outside = _p("areaoutside", "Points in no area", "GPString")
        outside.filter.type = "ValueList"
        outside.filter.list = list(OUTSIDE_LABELS)
        outside.value = OUTSIDE_LABELS[0]
        return [_p("areapoints", "The points - people, addresses, grid "
                                 "centres, or a tool's output",
                   "GPFeatureLayer"),
                areas, hexes, hexwidth, name, level, people, counts,
                values, stats,
                _p("areahide", "Hide areas with fewer than ... people "
                               "(empty = hide none)", "GPString",
                   required=False),
                outside,
                _p("areasnap", "Snap only within ... metres (empty = any "
                               "distance)", "GPString", required=False),
                _p("out_areas", "The areas - or hexagons - with their "
                                "results (new feature class)",
                   "DEFeatureClass", direction="Output"),
                _p("out_points", "The points, with their area's results "
                                 "(optional new feature class)",
                   "DEFeatureClass", direction="Output",
                   required=False)]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    @staticmethod
    def _boxes(pm):
        return dict(stats=_multi(pm, "areastats"),
                    min_people=_txt(pm, "areahide"),
                    outside=_txt(pm, "areaoutside"),
                    snap_within=_txt(pm, "areasnap"))

    @staticmethod
    def _reads(points, areas):
        return [("the points layer", points), ("the areas layer", areas)]

    @staticmethod
    def _writes(out_a, out_p):
        return [("the output for the areas", out_a),
                ("the output for the points", out_p)]

    def updateMessages(self, parameters):
        """The typed boxes refused while the dialog is still open, on
        the box that is wrong."""
        pm = _byname(parameters)
        # BACKLOG 571: two outputs in one place, or an output that is
        # an input - on the output box, before Run is pressed
        _say_place_clash(pm, self._reads("areapoints", "areas"),
                         self._writes("out_areas", "out_points"))
        if _doors(strict=False) is None:
            return
        from equipop.doors.areasdoor import (areas_or_hexagons, hex_of,
                                             parse_boxes)
        from equipop.doors.numbers import BadNumber
        try:
            parse_boxes(**self._boxes(pm))
        except BadNumber as bad:
            text = str(bad)
            box = ("areahide" if text.startswith("Hide") else
                   "areasnap" if text.startswith("Snap") else
                   "areaoutside" if text.startswith("Points") else
                   "areastats")
            if pm.get(box) is not None:
                pm[box].setErrorMessage(text)
            return
        try:
            grid = hex_of(_txt(pm, "areahex"), _txt(pm, "areahexwidth"))
        except BadNumber as bad:
            box = ("areahex" if "not a hexagon choice" in str(bad)
                   or "0 to 15" in str(bad) else "areahexwidth")
            if pm.get(box) is not None:
                pm[box].setErrorMessage(str(bad))
            return
        text = areas_or_hexagons(
            bool(_txt(pm, "areas")), grid,
            bool(_txt(pm, "areaname") or _txt(pm, "arealevel")),
            _txt(pm, "areasnap"))
        # "choose the areas" waits for the run: a fresh dialog has
        # neither, and is not wrong yet
        if text and grid is not None and pm.get("areahex") is not None:
            pm["areahex"].setErrorMessage(text)

    def execute(self, parameters, messages):
        _announce_version(messages)
        _doors()
        import pandas as pd

        from equipop.doors.areasdoor import (areas_or_hexagons, describe,
                                             hex_of, parse_boxes, run,
                                             run_hexagons)
        from equipop.doors.numbers import BadNumber
        from equipop.zones import Areas

        pm = _byname(parameters)
        ch = _channel(messages)
        points, areas = _txt(pm, "areapoints"), _txt(pm, "areas")
        out_a, out_p = _txt(pm, "out_areas"), _txt(pm, "out_points")
        for value, box in ((points, "the points layer"),
                           (out_a, "a new feature class for the areas")):
            if not value:
                raise arcpy.ExecuteError(f"Choose {box}.")
        # BACKLOG 571: every place of the run, together, before
        # anything is read or written
        _keep_apart(self._reads(points, areas),
                    self._writes(out_a, out_p))
        name_f, level_f = _txt(pm, "areaname"), _txt(pm, "arealevel")
        people_f = _txt(pm, "areapeople")
        counts, values = _multi(pm, "areacounts"), _multi(pm, "areavalues")
        try:
            kw = parse_boxes(**self._boxes(pm))
            grid = hex_of(_txt(pm, "areahex"), _txt(pm, "areahexwidth"))
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))
        text = areas_or_hexagons(bool(areas), grid,
                                 bool(name_f or level_f),
                                 _txt(pm, "areasnap"))
        if text:
            raise arcpy.ExecuteError(text)
        if grid is not None:
            return self._hexagons(points, out_a, out_p, grid, people_f,
                                  counts, values, kw, messages, ch)
        desc_a = arcpy.Describe(areas)
        if _kind(desc_a) != "polygon":
            raise arcpy.ExecuteError(
                "The areas box takes POLYGONS - the areas to summarise "
                "over.")
        _require_crs(arcpy.Describe(points), "The points layer")
        _require_crs(desc_a, "The areas layer")

        with _stage(messages, "reading the points"):
            # in degrees, placed in metres as every tool does
            _, data, _ = _read_input(
                points, _COORD_GEOM, None, None,
                [people_f] + counts + values, messages,
                context="points layer", auto_project=True)
            sr = _read_input.last_sr
            unit = _read_input.last_unit
        if unit not in ("metres", "map units") and \
                kw["snap_within"] is not None:
            raise arcpy.ExecuteError(
                f"The points are in {unit}, and 'snap only within' is "
                "read in metres. Leave that box empty, or save the "
                "points in a system in metres.")
        with _stage(messages, "reading the areas"):
            rings, names, levels = _area_rings(areas, sr, name_f,
                                               level_f)
        # one row per point even with every optional field blank (the
        # 1.67.0 review: a frame from no columns has no rows, and the
        # run said "The points layer has no points")
        frame = pd.DataFrame(index=pd.RangeIndex(len(data["x"])))
        for c in [people_f] + counts + values:
            if c:
                frame[c] = np.asarray(_numeric(data[c], c,
                                               "The points layer"), float)
        try:
            with _stage(messages, "calculating"):
                table, pts, _ = run(
                    frame, data["x"], data["y"], Areas(rings),
                    names=names, levels=levels, people=people_f or None,
                    counts=counts, values=values,
                    want_points=bool(out_p), say=ch.info,
                    unit={"metres": "m", "feet": "ft",
                          "US survey feet": "ft (US)"}.get(unit, unit),
                    **kw)
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))
        texts = describe(counts, values, kw["stats"], levels)

        # BACKLOG 571: a run that stops part-way says which of the two
        # copies is its own
        with _stage(messages, "writing output"), _one_run(messages, [
                ("the areas", out_a, False),
                ("the points", out_p if pts is not None else "",
                 False)]) as own:
            # each copy is made, then given its results, then the next
            # - and the results are matched on the COPY's identifiers
            for src, out, frame_ in ((areas, out_a, table),
                                     (points, out_p, pts)):
                if not out or frame_ is None:
                    continue
                own.start(out)
                arcpy.management.CopyFeatures(src, out)
                oid = arcpy.Describe(out).OIDFieldName
                with arcpy.da.SearchCursor(out, [oid]) as cur:
                    ids = [int(r[0]) for r in cur]
                if len(ids) != len(frame_):
                    raise arcpy.ExecuteError(
                        f"The copy {out} holds {len(ids):,} rows and the "
                        f"run made {len(frame_):,}. Clear any selection "
                        "or definition query that changed between "
                        "reading and copying, and run again.")
                words = [c for c in frame_.columns
                         if not pd.api.types.is_numeric_dtype(frame_[c])]
                _extend_copy(out, oid, ids, frame_, messages,
                             text_columns=words)
                own.done(out)
        ch.info("The new columns: " + "; ".join(
            f"{c} = {texts[c]}" for c in table.columns if c in texts))

    @staticmethod
    def _hexagons(points, out_a, out_p, grid, people_f, counts, values,
                  kw, messages, ch):
        """Tool 1b over hexagons (BACKLOG 533, R-64): the hexagons the
        points fall in, made in the points' own spatial reference and
        written as a NEW polygon feature class; the points, if asked,
        as a copy with their hexagon's id and results."""
        import pandas as pd

        from equipop.doors.areasdoor import describe, run_hexagons
        from equipop.doors.numbers import BadNumber

        _require_crs(arcpy.Describe(points), "The points layer")
        with _stage(messages, "reading the points"):
            _, data, _ = _read_input(
                points, _COORD_GEOM, None, None,
                [people_f] + counts + values, messages,
                context="points layer", auto_project=True)
            sr = _read_input.last_sr
            unit = _read_input.last_unit
        frame = pd.DataFrame(index=pd.RangeIndex(len(data["x"])))
        for c in [people_f] + counts + values:
            if c:
                frame[c] = np.asarray(_numeric(data[c], c,
                                               "The points layer"), float)
        try:
            with _stage(messages, "calculating"):
                table, hx, pts, _ = run_hexagons(
                    frame, data["x"], data["y"], grid, crs=_sr_text(sr),
                    people=people_f or None, counts=counts, values=values,
                    stats=kw["stats"], min_people=kw["min_people"],
                    want_points=bool(out_p), say=ch.info,
                    unit={"metres": "m", "feet": "ft",
                          "US survey feet": "ft (US)"}.get(unit, unit))
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))
        texts = describe(counts, values, kw["stats"])
        with _stage(messages, "writing output"), _one_run(messages, [
                ("the hexagons", out_a, True),
                ("the points", out_p if pts is not None else "",
                 False)]) as own:
            own.start(out_a)
            _write_hexagons(out_a, sr, hx, table, texts, messages)
            own.done(out_a)
            if out_p and pts is not None:
                own.start(out_p)
                arcpy.management.CopyFeatures(points, out_p)
                oid = arcpy.Describe(out_p).OIDFieldName
                with arcpy.da.SearchCursor(out_p, [oid]) as cur:
                    ids = [int(r[0]) for r in cur]
                if len(ids) != len(pts):
                    raise arcpy.ExecuteError(
                        f"The copy {out_p} holds {len(ids):,} rows and "
                        f"the run made {len(pts):,}. Clear any selection "
                        "or definition query that changed between "
                        "reading and copying, and run again.")
                _extend_copy(out_p, oid, ids, pts, messages,
                             text_columns=["Hexagon"])
                own.done(out_p)
        ch.info("The new columns: " + "; ".join(
            f"{c} = {texts[c]}" for c in ["Hexagon"] + list(table.columns)
            if c in texts))


def _sr_text(sr):
    """A spatial reference as pyproj reads it: its EPSG code, or for a
    system without one, its definition."""
    if sr is None:
        return None
    try:
        code = int(getattr(sr, "factoryCode", 0) or 0)
    except (TypeError, ValueError):
        code = 0
    if code > 0:
        return f"EPSG:{code}"
    try:
        return sr.exportToString() or None
    except Exception:
        return None


def _write_hexagons(out, sr, hx, table, texts, messages):
    """The hexagons as a NEW polygon feature class (BACKLOG 533):
    Hexagon - the id, H3's index or q|r - and then the results, written
    row by row as tool 7's trips are; written beside an old output of
    the name and swapped in when complete (BACKLOG 541), and the
    aliases set last (BACKLOG 535)."""
    order = list(table.columns)
    names = ["Hexagon"] + order
    txt = _refuse_shp_overflow(str(out), names)
    if txt:
        raise arcpy.ExecuteError(txt)
    with _staged_feature_class(out, "POLYGON", sr, messages) as fc:
        fields = _names_for(fc, names, messages)
        _note_step(f"adding {len(names)} fields to {fc}")
        width = max([1] + [len(str(h)) for h in hx.ids])
        arcpy.management.AddField(fc, fields[0], "TEXT",
                                  field_length=max(16, width))
        for f in fields[1:]:
            arcpy.management.AddField(fc, f, "DOUBLE")
        _note_step(f"writing {len(hx.ids):,} hexagons to {fc}")
        cols = {c: table[c].to_numpy(float) for c in order}
        with arcpy.da.InsertCursor(fc, ["SHAPE@"] + fields) as cur:
            for j, (hid, ring) in enumerate(zip(hx.ids, hx.rings)):
                poly = arcpy.Polygon(arcpy.Array(
                    [arcpy.Point(float(a), float(b)) for a, b in ring]),
                    sr)
                cur.insertRow([poly, str(hid)] + [
                    None if not np.isfinite(cols[c][j])
                    else float(cols[c][j]) for c in order])
        _aliases_after(fc, {f: texts.get(c)
                            for c, f in zip(names, fields)},
                       fields, messages)
    messages.addMessage(f"Wrote {len(hx.ids):,} hexagons with their "
                        f"results to {out}.")


def _area_rings(layer, sr, name_field, level_field):
    """Every area's rings in the points' spatial reference, in the
    layer's own order - an empty geometry keeps its place with no
    rings, so row j of the results is area j of the copy. Rings split
    on None (the holes), every part kept, as read_shapes does."""
    cols = ["SHAPE@"] + [f for f in (name_field, level_field) if f]
    rings, names, levels = [], [], []
    with arcpy.da.SearchCursor(layer, cols, spatial_reference=sr) as cur:
        for row in cur:
            geom, at = row[0], 1
            area = []
            for part in (geom or []):
                ring = []
                for p in part:
                    if p is None:
                        area.append(ring)
                        ring = []
                    else:
                        ring.append((p.X, p.Y))
                area.append(ring)
            rings.append([r for r in area if len(r) >= 3])
            if name_field:
                names.append("" if row[at] is None else str(row[at]))
                at += 1
            if level_field:
                levels.append("" if row[at] is None else str(row[at]))
    return rings, (names or None), (levels if level_field else None)


class Assignment:
    """TOOL 7 for Pro: who goes where when destinations fill up
    (machine 7, step 1; BACKLOG 515; ruling R-56). The QGIS twin is
    qgis/equipop_qgis/alg_assign.py.

    Thin. Every number is made in equipop.assign and
    equipop.doors.assigndoor, which QGIS calls with the same boxes.
    What is Pro's own: reading two point layers and their fields,
    comparing their spatial references, and writing three feature
    classes - the people and the destinations COPIED and given their
    results (matched on the copies' own identifiers, BACKLOG 164), and
    the trips of the first run as lines.
    """

    def __init__(self):
        self.label = "7. Who goes where: destinations that fill up"
        self.category = "F. Simulation"  # BACKLOG 517
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["Assignment"]

    def getParameterInfo(self):
        from equipop.doors.assigndoor import METHOD_LABELS
        people = _p("peoplefield", "How many live at each point (empty = "
                                   "one each)", "Field", required=False)
        people.parameterDependencies = ["origins"]
        people.filter.list = ["Short", "Long", "Float", "Double"]
        cap = _p("capfield", "How many each destination takes (empty = "
                             "no limit)", "Field", required=False)
        cap.parameterDependencies = ["dests"]
        cap.filter.list = ["Short", "Long", "Float", "Double"]
        choose = _p("choose", "How people choose", "GPString")
        choose.filter.type = "ValueList"
        choose.filter.list = list(METHOD_LABELS)
        choose.value = METHOD_LABELS[0]
        runs = _p("runs", "Runs - the random queue drawn this many times",
                  "GPString", required=False)
        runs.value = "20"
        speed = _p("speed", "Speed in km/h, for minutes (5 walking, 15 "
                            "cycling)", "GPString", required=False)
        speed.value = "5"
        group = _p("groupsize", "Agent size - people who move together "
                                "in the queue, as one agent", "GPString",
                   required=False, category="More settings")
        group.value = "10"
        seed = _p("runseed", "Seed - the same seed gives the same "
                             "numbers", "GPString", required=False,
                  category="More settings")
        seed.value = "1"
        return [_p("origins", "The people - a point layer in metres",
                   "GPFeatureLayer"),
                people,
                _p("dests", "The destinations - a point layer, same "
                            "system", "GPFeatureLayer"),
                cap, choose,
                _p("decayhalf", "Half-life in metres (for distance decay "
                                "and flows)", "GPString", required=False),
                _p("farthest", "Farthest anyone goes, in metres (empty = "
                               "no limit)", "GPString", required=False),
                runs, speed, group, seed,
                _p("out_origins", "The people, with their results (new "
                                  "feature class)", "DEFeatureClass",
                   direction="Output"),
                _p("out_dests", "The destinations, with their load (new "
                                "feature class)", "DEFeatureClass",
                   direction="Output"),
                _p("out_trips", "The trips of the first run, as lines "
                                "(new feature class)", "DEFeatureClass",
                   direction="Output")]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    @staticmethod
    def _boxes(pm):
        return dict(method=_txt(pm, "choose"),
                    half_life=_txt(pm, "decayhalf"),
                    farthest=_txt(pm, "farthest"),
                    group_size=_txt(pm, "groupsize"),
                    runs=_txt(pm, "runs"), seed=_txt(pm, "runseed"),
                    speed=_txt(pm, "speed"))

    @staticmethod
    def _reads(origins, dests):
        return [("the people layer", origins),
                ("the destinations layer", dests)]

    @staticmethod
    def _writes(outs):
        return [("the output for the people", outs["out_origins"]),
                ("the output for the destinations", outs["out_dests"]),
                ("the output for the trips", outs["out_trips"])]

    def updateMessages(self, parameters):
        """The typed boxes refused while the dialog is still open, on
        the box that is wrong."""
        pm = _byname(parameters)
        # BACKLOG 571: two outputs in one place, or an output that is
        # an input - on the output box, before Run is pressed
        _say_place_clash(
            pm, self._reads("origins", "dests"),
            self._writes({k: k for k in ("out_origins", "out_dests",
                                         "out_trips")}))
        if _doors(strict=False) is None:
            return
        from equipop.doors.assigndoor import parse_boxes
        from equipop.doors.numbers import BadNumber
        try:
            parse_boxes(**self._boxes(pm))
        except BadNumber as bad:
            text = str(bad)
            box = ("decayhalf" if "half-life" in text else
                   "farthest" if "farthest" in text else
                   "groupsize" if "agent size" in text else
                   "runs" if text.startswith("Runs") else
                   "runseed" if "seed" in text else
                   "speed" if "speed" in text else "choose")
            if pm.get(box) is not None:
                pm[box].setErrorMessage(text)

    def execute(self, parameters, messages):
        _announce_version(messages)
        _doors()
        import pandas as pd

        from equipop.doors.assigndoor import (describe, parse_boxes, run,
                                              tables)
        from equipop.doors.numbers import BadNumber

        pm = _byname(parameters)
        ch = _channel(messages)
        origins, dests = _txt(pm, "origins"), _txt(pm, "dests")
        outs = {k: _txt(pm, k) for k in ("out_origins", "out_dests",
                                          "out_trips")}
        for value, box in ((origins, "the people layer"),
                           (dests, "the destinations layer"),
                           (outs["out_origins"], "a new feature class "
                                                 "for the people"),
                           (outs["out_dests"], "a new feature class "
                                               "for the destinations"),
                           (outs["out_trips"], "a new feature class "
                                               "for the trips")):
            if not value:
                raise arcpy.ExecuteError(f"Choose {box}.")
        # BACKLOG 571: every place of the run, together, before
        # anything is copied. The people are copied to their output
        # BEFORE the destinations are read: an output for the people
        # that was the destinations layer would have put the people in
        # the destinations' place, and sent them to themselves.
        _keep_apart(self._reads(origins, dests), self._writes(outs))
        pf, cf = _txt(pm, "peoplefield"), _txt(pm, "capfield")
        boxes = self._boxes(pm)
        try:
            kw = parse_boxes(**boxes)
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))

        # both systems checked BEFORE anything is copied or read
        sr = _require_crs(arcpy.Describe(origins), "The people layer")
        srd = _require_crs(arcpy.Describe(dests),
                           "The destinations layer")
        metric = (str(getattr(sr, "type", "")) != "Geographic"
                  and _crs_unit_name(getattr(sr, "linearUnitName",
                                             None))
                  in ("metres", "map units"))
        same = _same_crs(sr, srd)
        if not (metric and same):
            try:
                run(pd.DataFrame({"x": [0.0], "y": [0.0]}),
                    pd.DataFrame({"x": [0.0], "y": [0.0]}),
                    layer_is_metric=metric, same_crs=same, say=ch.info,
                    **boxes)
            except BadNumber as bad:
                raise arcpy.ExecuteError(str(bad))

        # BACKLOG 571: the people's copy is made first of all, so the
        # account of the run's outputs starts here
        with _one_run(messages, [
                ("the people", outs["out_origins"], False),
                ("the destinations", outs["out_dests"], False),
                ("the trips", outs["out_trips"], True)]) as own:
            self._run_and_write(origins, dests, outs, pf, cf, boxes, kw,
                                sr, messages, ch, own)

    @staticmethod
    def _run_and_write(origins, dests, outs, pf, cf, boxes, kw, sr,
                       messages, ch, own):
        import pandas as pd

        from equipop.doors.assigndoor import describe, run, tables
        from equipop.doors.numbers import BadNumber
        with _stage(messages, "reading the people"):
            own.start(outs["out_origins"])
            arcpy.management.CopyFeatures(origins, outs["out_origins"])
            _, data_o, oid_o = _read_input(
                outs["out_origins"], _COORD_GEOM, None, None, [pf],
                messages, context="people layer")
        with _stage(messages, "reading the destinations"):
            _, data_d, _ = _read_input(dests, _COORD_GEOM, None, None,
                                       [cf], messages,
                                       context="destinations layer")
        try:
            with _stage(messages, "calculating"):
                a = run(pd.DataFrame({"x": data_o["x"],
                                      "y": data_o["y"]}),
                        pd.DataFrame({"x": data_d["x"],
                                      "y": data_d["y"]}),
                        people=data_o[pf] if pf else None,
                        capacity=data_d[cf] if cf else None,
                        say=ch.info, **boxes)
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))
        t = tables(a, bool(cf), kw["speed_kmh"])
        texts = describe(a.method, a.runs, bool(cf), kw["speed_kmh"])

        def extend(out, oid, ids, frame):
            _extend_copy(out, oid, ids, frame, messages)

        with _stage(messages, "writing output"):
            extend(outs["out_origins"], oid_o, data_o[oid_o],
                   t["origins"])
            own.done(outs["out_origins"])
            # the destinations are copied now, after the people's copy
            # is finished, and read back for the COPY's identifiers
            own.start(outs["out_dests"])
            arcpy.management.CopyFeatures(dests, outs["out_dests"])
            _, back, oid_d = _read_input(outs["out_dests"], _COORD_GEOM,
                                         None, None, [], messages,
                                         context="destinations copy")
            extend(outs["out_dests"], oid_d, back[oid_d],
                   t["destinations"])
            own.done(outs["out_dests"])
            own.start(outs["out_trips"])
            _write_trips(outs["out_trips"], sr, t["trips"], data_o,
                         data_d, dict(texts["trips"]), messages)
            own.done(outs["out_trips"])


def _extend_copy(out, oid, ids, frame, messages, text_columns=()):
    """Results onto a COPY, matched on the copy's own identifiers
    (BACKLOG 164). Written for tool 7 (BACKLOG 515) and shared with tool
    1b (BACKLOG 521), which also writes text: the area's name.

    A result name the copy already has - a second run on a first run's
    output - is written beside it under another name, and the run says
    so (BACKLOG 316, as Counts does); ExtendTable refuses an existing
    field outright."""
    names, _ = _keep_both_names(
        {c: c for c in frame.columns},
        {f.name for f in _target_fields(out).values()}, messages)
    text = {names[c] for c in text_columns}
    frame = frame.rename(columns=names)
    # a renamed name can pass a shapefile's ten characters: say so
    # plainly rather than let the format refuse it
    txt = _refuse_shp_overflow(str(out), list(names.values()))
    if txt:
        raise arcpy.ExecuteError(txt)
    order = list(frame.columns)
    words = {c: ["" if v is None or v != v else str(v)
                 for v in frame[c].tolist()] for c in order if c in text}
    sub = np.empty(len(frame), dtype=[(str(oid), "<i8")] + [
        (c, f"<U{max([1] + [len(w) for w in words[c]])}") if c in text
        else (c, "<f8") for c in order])
    sub[str(oid)] = np.asarray(ids, np.int64)
    for c in order:
        sub[c] = words[c] if c in text else frame[c].to_numpy(float)
    _add_columns(out, oid, sub, order, messages)
    messages.addMessage(f"Wrote {len(frame):,} rows with {len(order)} "
                        f"new columns to {out}: " + ", ".join(order))


def _write_trips(out, sr, trips, o, d, texts, messages):
    """The trips of the first run, as straight lines from the people
    point to the destination, written row by row (BACKLOG 515); written
    beside an old output of the name and swapped in when complete
    (BACKLOG 541), and the aliases set last (BACKLOG 535)."""
    fields = (("Origin", "LONG"), ("Dest", "LONG"), ("People", "DOUBLE"),
              ("Metres", "DOUBLE"), ("Minutes", "DOUBLE"))
    with _staged_feature_class(out, "POLYLINE", sr, messages) as fc:
        _note_step(f"adding {len(fields)} fields to {fc}")
        for f, kind in fields:
            arcpy.management.AddField(fc, f, kind)
        _note_step(f"writing {len(trips):,} trips to {fc}")
        ox, oy = np.asarray(o["x"], float), np.asarray(o["y"], float)
        dx, dy = np.asarray(d["x"], float), np.asarray(d["y"], float)
        with arcpy.da.InsertCursor(fc, ["SHAPE@", "Origin", "Dest",
                                        "People", "Metres",
                                        "Minutes"]) as cur:
            for row in trips.itertuples(index=False):
                i, j = int(row.Origin) - 1, int(row.Dest) - 1
                line = arcpy.Polyline(arcpy.Array(
                    [arcpy.Point(ox[i], oy[i]),
                     arcpy.Point(dx[j], dy[j])]), sr)
                cur.insertRow([line, int(row.Origin), int(row.Dest),
                               float(row.People), float(row.Metres),
                               float(row.Minutes)])
        _aliases_after(fc, texts, [f for f, _ in fields], messages)
    messages.addMessage(f"Wrote {len(trips):,} trips (the first run) as "
                        f"lines to {out}.")


class Day:
    """TOOL 7b for Pro: a day - necessities first, then stops in time
    slots (machine 7, step 2; BACKLOG 534; ruling R-65). The QGIS twin
    is qgis/equipop_qgis/alg_day.py.

    Thin. Every number is made in equipop.day and
    equipop.doors.daydoor, which QGIS calls with the same boxes. What is
    Pro's own: reading two point layers and their fields, comparing
    their spatial references, and writing four feature classes - the
    people with this activity's results, the destinations COPIED and
    given their load (matched on the copy's own identifiers, BACKLOG
    164), the trips of the first run as lines, and the chain: every
    agent's day so far, which the next run starts from.
    """

    def __init__(self):
        self.label = "7b. A day: necessities first, then stops in time slots"
        self.category = "F. Simulation"  # BACKLOG 517
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["Day"]

    def getParameterInfo(self):
        from equipop.doors.daydoor import (DAY_LABELS, METHOD_LABELS,
                                           TIER_LABELS)
        people = _p("peoplefield", "How many live at each point (people "
                                   "layer; empty = one each)", "Field",
                    required=False)
        people.parameterDependencies = ["start"]
        people.filter.list = ["Short", "Long", "Float", "Double"]
        who = _p("whofield", "Who: a field saying what kind of people each "
                             "point holds - children, workers... (people "
                             "layer; empty = everyone alike)",
                 "Field", required=False)
        who.parameterDependencies = ["start"]
        cap = _p("capfield", "How many each destination takes a day "
                             "(empty = no limit)", "Field",
                 required=False)
        cap.parameterDependencies = ["dests"]
        cap.filter.list = ["Short", "Long", "Float", "Double"]
        tier = _p("tier", "The activity", "GPString")
        tier.filter.type = "ValueList"
        tier.filter.list = list(TIER_LABELS)
        tier.value = TIER_LABELS[0]
        opens = _p("opens", "From, hh:mm - tier 1: when it starts; a "
                            "stop: when its slot opens", "GPString")
        opens.value = "08:00"
        days = _p("days", "Days", "GPString")
        days.filter.type = "ValueList"
        days.filter.list = list(DAY_LABELS)
        days.value = DAY_LABELS[0]
        choose = _p("daychoose", "How people choose", "GPString")
        choose.filter.type = "ValueList"
        choose.filter.list = list(METHOD_LABELS)
        choose.value = METHOD_LABELS[0]
        runs = _p("dayruns", "Runs - possible worlds (when the chain "
                          "starts)", "GPString", required=False,
                  category="More settings")
        runs.value = "20"
        group = _p("daygroup", "Agent size - people who travel together "
                                "as one agent (when the chain starts)",
                   "GPString",
                   required=False, category="More settings")
        group.value = "10"
        seed = _p("runseed", "Seed - the same seed gives the same "
                             "numbers", "GPString", required=False,
                  category="More settings")
        seed.value = "1"
        return [_p("start", "Start: the people - or the chain an earlier "
                            "run of 7b wrote", "GPFeatureLayer"),
                people, who,
                _p("who", "Who takes part: the Who values that do this "
                          "activity, separated by commas - children for "
                          "school, workers for work (empty = everyone)",
                   "GPString",
                   required=False),
                _p("dests", "The destinations - a point layer, same "
                            "system", "GPFeatureLayer"),
                cap, tier, opens,
                _p("closes", "To, hh:mm - a stop: when its slot closes",
                   "GPString", required=False),
                _p("hours", "Hours - tier 1: hours there; a stop: how "
                            "long it lasts (a number, or a field of the "
                            "start layer)", "GPString", required=False),
                _p("breakat", "Break at, hh:mm (tier 1 only; empty = no "
                              "break)", "GPString", required=False),
                _p("breakmin", "Break minutes (tier 1 only)", "GPString",
                   required=False),
                days, choose,
                _p("dayhalf", "Half-life in metres (for distance "
                                "decay)", "GPString", required=False),
                _p("dayfar", "Farthest, in metres - tier 1: the trip; a "
                               "stop: the detour (empty = no limit)",
                   "GPString", required=False),
                _p("dayspeed", "Speed in km/h - a number, or a field of the "
                            "start layer (empty = 5, or the chain's own)",
                   "GPString", required=False),
                runs, group, seed,
                _p("out_people", "The people, with this activity's "
                                 "results (new feature class)",
                   "DEFeatureClass", direction="Output"),
                _p("out_dests", "The destinations, with their load (new "
                                "feature class)", "DEFeatureClass",
                   direction="Output"),
                _p("out_daytrips", "The trips of the first run, as lines (new "
                                "feature class)", "DEFeatureClass",
                   direction="Output"),
                _p("out_chain", "The chain - every agent's day so far: "
                                "start the next activity from it (new "
                                "feature class)", "DEFeatureClass",
                   direction="Output")]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    @staticmethod
    def _boxes(pm):
        return dict(tier=_txt(pm, "tier"), days=_txt(pm, "days"),
                    method=_txt(pm, "daychoose"), who=_txt(pm, "who"),
                    opens=_txt(pm, "opens"), closes=_txt(pm, "closes"),
                    hours=_txt(pm, "hours"), break_at=_txt(pm, "breakat"),
                    break_minutes=_txt(pm, "breakmin"),
                    half_life=_txt(pm, "dayhalf"),
                    farthest=_txt(pm, "dayfar"),
                    speed=_txt(pm, "dayspeed"), runs=_txt(pm, "dayruns"),
                    group_size=_txt(pm, "daygroup"),
                    seed=_txt(pm, "runseed"))

    @staticmethod
    def _reads(start, dests):
        return [("the start layer", start),
                ("the destinations layer", dests)]

    @staticmethod
    def _writes(outs):
        return [("the output for the people", outs["out_people"]),
                ("the output for the destinations", outs["out_dests"]),
                ("the output for the trips", outs["out_daytrips"]),
                ("the output for the chain", outs["out_chain"])]

    def updateMessages(self, parameters):
        """The typed boxes refused while the dialog is still open, on
        the box that is wrong."""
        pm = _byname(parameters)
        # BACKLOG 571: two outputs in one place, or an output that is
        # an input - on the output box, before Run is pressed
        _say_place_clash(
            pm, self._reads("start", "dests"),
            self._writes({k: k for k in (
                "out_people", "out_dests", "out_daytrips",
                "out_chain")}))
        if _doors(strict=False) is None:
            return
        from equipop.doors.daydoor import parse_boxes
        from equipop.doors.numbers import BadNumber
        try:
            parse_boxes(**self._boxes(pm))
        except BadNumber as bad:
            text = str(bad)
            box = ("dayhalf" if "half-life" in text else
                   "dayfar" if "dayfar" in text else
                   "daygroup" if "agent size" in text else
                   "dayruns" if text.startswith("Runs") else
                   "runseed" if "seed" in text else
                   "dayspeed" if "dayspeed" in text else
                   "breakmin" if text.startswith("Break minutes") else
                   "breakat" if "break" in text.lower() else
                   "hours" if text.startswith("Hours") else
                   "closes" if text.startswith("To") or "closes" in text
                   else "opens" if text.startswith("From") else
                   "days" if text.startswith("Days") else
                   "tier" if "tier" in text.lower() else "daychoose")
            if pm.get(box) is not None:
                pm[box].setErrorMessage(text)

    def execute(self, parameters, messages):
        _announce_version(messages)
        _doors()
        import pandas as pd

        from equipop.doors.daydoor import (describe, is_chain,
                                           number_or_field, run, tables)
        from equipop.doors.numbers import BadNumber

        pm = _byname(parameters)
        ch = _channel(messages)
        start, dests = _txt(pm, "start"), _txt(pm, "dests")
        outs = {k: _txt(pm, k) for k in ("out_people", "out_dests",
                                          "out_daytrips", "out_chain")}
        for value, box in ((start, "the start layer: the people, or a "
                                   "chain"),
                           (dests, "the destinations layer"),
                           (outs["out_people"], "a new feature class "
                                                "for the people"),
                           (outs["out_dests"], "a new feature class "
                                               "for the destinations"),
                           (outs["out_daytrips"], "a new feature class "
                                               "for the trips"),
                           (outs["out_chain"], "a new feature class "
                                               "for the chain")):
            if not value:
                raise arcpy.ExecuteError(f"Choose {box}.")
        # BACKLOG 571: every place of the run, together, before
        # anything is read or written
        _keep_apart(self._reads(start, dests),
                    self._writes(outs))
        pf, wf = _txt(pm, "peoplefield"), _txt(pm, "whofield")
        cf = _txt(pm, "capfield")
        boxes = self._boxes(pm)

        sr = _require_crs(arcpy.Describe(start), "The start layer")
        srd = _require_crs(arcpy.Describe(dests),
                           "The destinations layer")
        metric = (str(getattr(sr, "type", "")) != "Geographic"
                  and _crs_unit_name(getattr(sr, "linearUnitName",
                                             None))
                  in ("metres", "map units"))
        same = _same_crs(sr, srd)
        if not (metric and same):
            try:
                run(pd.DataFrame({"x": [0.0], "y": [0.0]}),
                    pd.DataFrame({"x": [0.0], "y": [0.0]}),
                    layer_is_metric=metric, same_crs=same, say=ch.info,
                    **boxes)
            except BadNumber as bad:
                raise arcpy.ExecuteError(str(bad))

        # which fields of the start layer to read: a chain's every
        # field; a people layer's people and who fields, and Hours and
        # Speed where they name a field
        import re
        have = [f.name for f in arcpy.ListFields(start)]
        try:
            chained = is_chain(have)
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))
        if chained:
            from equipop.day import BASE, T1
            want = [f for f in have if f in BASE or f in T1
                    or re.match(r"^S\d+_", f)]
        else:
            want = [pf, wf]
        for box in ("hours", "speed"):
            try:
                kind, v = number_or_field(boxes[box], box, default=1.0)
            except BadNumber as bad:
                raise arcpy.ExecuteError(str(bad))
            if kind == "field" and v not in want:
                want.append(v)
        with _stage(messages, "reading the start layer"):
            _, data_s, _ = _read_input(start, _COORD_GEOM, None, None,
                                       [w for w in want if w], messages,
                                       context="start layer")
        with _stage(messages, "reading the destinations"):
            _, data_d, _ = _read_input(dests, _COORD_GEOM, None, None,
                                       [cf], messages,
                                       context="destinations layer")
        frame = pd.DataFrame({k: list(v) for k, v in data_s.items()})
        try:
            with _stage(messages, "calculating"):
                a = run(frame, pd.DataFrame({"x": data_d["x"],
                                             "y": data_d["y"]}),
                        capacity=data_d[cf] if cf else None,
                        people_field=pf, who_field=wf, say=ch.info,
                        **boxes)
        except BadNumber as bad:
            raise arcpy.ExecuteError(str(bad))
        t = tables(a, bool(cf))
        texts = describe(a, bool(cf))
        # BACKLOG 571: in the order written; a run that stops part-way
        # says which of the four are its own
        with _stage(messages, "writing output"), _one_run(messages, [
                ("the destinations", outs["out_dests"], False),
                ("the people", outs["out_people"], True),
                ("the trips", outs["out_daytrips"], True),
                ("the chain", outs["out_chain"], True)]) as own:
            own.start(outs["out_dests"])
            arcpy.management.CopyFeatures(dests, outs["out_dests"])
            _, back, oid_d = _read_input(outs["out_dests"], _COORD_GEOM,
                                         None, None, [], messages,
                                         context="destinations copy")
            _extend_copy(outs["out_dests"], oid_d, back[oid_d],
                         t["destinations"], messages)
            own.done(outs["out_dests"])
            own.start(outs["out_people"])
            _write_day_layer(outs["out_people"], sr, t["people"], "POINT",
                             dict(texts["people"]), messages,
                             "people points")
            own.done(outs["out_people"])
            own.start(outs["out_daytrips"])
            _write_day_layer(outs["out_daytrips"], sr, t["trips"],
                             "POLYLINE", dict(texts["trips"]), messages,
                             "trips (the first run) as lines")
            own.done(outs["out_daytrips"])
            own.start(outs["out_chain"])
            _write_day_layer(outs["out_chain"], sr, t["chain"], "POINT",
                             dict(texts["chain"]), messages,
                             "rows of the chain")
            own.done(outs["out_chain"])


def _write_day_layer(out, sr, frame, shape, texts, messages, what):
    """A NEW feature class for tool 7b (BACKLOG 534), written row by row:
    POINT at x, y, or POLYLINE through x0 y0, x1 y1 and x2 y2 where
    there is one. Whole numbers LONG, words TEXT, the rest DOUBLE, as
    equipop.doors.daydoor.kind_of says. Written beside an old output
    of the name and swapped in when complete (BACKLOG 541), and the
    aliases set last (BACKLOG 535)."""
    from equipop.doors.daydoor import kind_of
    geo = ("x", "y") if shape == "POINT" else ("x0", "y0", "x1", "y1",
                                               "x2", "y2")
    names = [c for c in frame.columns if c not in geo]
    txt = _refuse_shp_overflow(str(out), names)
    if txt:
        raise arcpy.ExecuteError(txt)
    with _staged_feature_class(out, shape, sr, messages) as fc:
        fields = _names_for(fc, names, messages)
        _note_step(f"adding {len(names)} fields to {fc}")
        kinds = {c: kind_of(c) for c in names}
        for c, f in zip(names, fields):
            if kinds[c] == "text":
                width = max([16] + [len(str(v)) for v in frame[c]
                                    if v is not None])
                arcpy.management.AddField(fc, f, "TEXT",
                                          field_length=width)
            else:
                arcpy.management.AddField(
                    fc, f, "LONG" if kinds[c] == "int" else "DOUBLE")
        _note_step(f"writing {len(frame):,} {what} to {fc}")

        def value(v, kind):
            # an empty text is "", not NULL, as in the QGIS door
            missing = v is None or (isinstance(v, float) and v != v)
            if kind == "text":
                return "" if missing else str(v)
            if missing:
                return None
            if kind == "int":
                return int(v)
            v = float(v)
            return v if np.isfinite(v) else None

        cols = [frame[c].to_numpy() for c in names]
        pts = {c: frame[c].to_numpy(float) for c in geo}
        field = "SHAPE@XY" if shape == "POINT" else "SHAPE@"
        with arcpy.da.InsertCursor(fc, [field] + fields) as cur:
            for i in range(len(frame)):
                if shape == "POINT":
                    g = (float(pts["x"][i]), float(pts["y"][i]))
                else:
                    line = [arcpy.Point(pts["x0"][i], pts["y0"][i]),
                            arcpy.Point(pts["x1"][i], pts["y1"][i])]
                    if np.isfinite(pts["x2"][i]):
                        line.append(arcpy.Point(pts["x2"][i],
                                                pts["y2"][i]))
                    g = arcpy.Polyline(arcpy.Array(line), sr)
                cur.insertRow([g] + [value(col[i], kinds[c])
                                     for col, c in zip(cols, names)])
        _aliases_after(fc, {f: texts.get(c)
                            for c, f in zip(names, fields)},
                       fields, messages)
    messages.addMessage(f"Wrote {len(frame):,} {what} to {out}.")


class GridLayers:
    """Tool 3c, LAYERS ONTO THE POPULATION GRID (BACKLOG 548; rulings
    R-66 to R-69): another layer's classes as columns of a grid table,
    one row per grid cell.

    THIN, as the QGIS tool is. What a cell gets, which cells are new
    and every sentence of the report are equipop.doors.griddoor's,
    which the QGIS tool calls with the same arguments. Pro's own here:
    reading the table and the layer - the layer placed in the table's
    coordinate system by arcpy as it is read - and WRITING INTO THE
    TABLE ITSELF (R-69): the new columns on the rows it has, the way
    tools 1 and 2 write theirs, then the rows that are new. A write
    that fails takes its rows and columns away again.
    """

    def __init__(self):
        self.label = "3c. Layers onto the population grid"
        self.category = "C. Rasters and pixels"  # BACKLOG 548
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["GridLayers"]

    def getParameterInfo(self):
        from equipop.doors.griddoor import HOW_LABELS
        table = _p("gridtable", "The grid table - tool 3's points (its "
                                "k box left empty), or a table this "
                                "tool has added to. The new columns go "
                                "INTO it", "GPFeatureLayer")
        table.filter.list = ["Point"]
        klass = _p("gridclass", "The class field - fclass, highway, "
                                "landuse (empty = the layer whole, as "
                                "one column)", "Field", required=False)
        klass.parameterDependencies = ["gridlayer"]
        how = _p("gridhow", "What a cell gets", "GPString")
        how.filter.type = "ValueList"
        how.filter.list = list(HOW_LABELS)
        how.value = HOW_LABELS[0]
        return [table,
                _p("gridlayer", "The layer to add - points, lines or "
                                "areas, in any coordinate system",
                   "GPFeatureLayer"),
                klass,
                _p("gridclasses", "The classes you want, separated by "
                                  "commas - pharmacy, school; several "
                                  "under a name of your own: "
                                  "food=cafe+restaurant", "GPString",
                   required=False),
                _p("gridname", "Short name for this layer - it starts "
                               "each new column: pois gives "
                               "pois_pharmacy", "GPString"),
                how]

    def updateMessages(self, parameters):
        """Boxes that contradict each other, said on the box. An empty
        short name waits for Pro's own 'required' mark."""
        if _doors(strict=False) is None:
            return
        from equipop.doors.griddoor import box_problem
        pm = _byname(parameters)
        if not _txt(pm, "gridname").strip():
            return
        text = box_problem(_txt(pm, "gridclass"),
                           _txt(pm, "gridclasses"), _txt(pm, "gridname"))
        if not text:
            return
        box = ("gridname" if "short name" in text.lower()
               else "gridclass" if "no class field" in text
               else "gridclasses")
        if pm.get(box) is not None:
            pm[box].setErrorMessage(text)

    def execute(self, parameters, messages):
        _announce_version(messages)
        _doors()
        from equipop.doors.griddoor import (GridMergeError, as_whole,
                                            check_found, class_text,
                                            how_of, plan, run, written)

        pm = _byname(parameters)
        ch = _channel(messages)
        table, layer = _txt(pm, "gridtable"), _txt(pm, "gridlayer")
        for value, box in ((table, "the grid table"),
                           (layer, "the layer to add")):
            if not value:
                raise arcpy.ExecuteError(f"Choose {box}.")
        desc, desc_l = arcpy.Describe(table), arcpy.Describe(layer)
        if _kind(desc) != "point":
            raise arcpy.ExecuteError(
                "The grid table box takes POINTS, one per grid cell - "
                "tool 3's output with its k box left empty.")
        kind = _kind(desc_l)
        if kind not in ("point", "line", "polygon"):
            raise arcpy.ExecuteError(
                "The layer to add has to hold points, lines or areas."
                + (" A multipoint layer is not read: make single "
                   "points of it first (Multipart To Singlepart)."
                   if kind == "multipoint" else ""))
        sr = _require_crs(desc, "The grid table")
        sr_l = _require_crs(desc_l, "The layer to add")
        target = _ref(table)
        oid = str(desc.OIDFieldName)
        every = list(arcpy.ListFields(target))
        own = _grid_fields(every, desc)
        names = [f.name for f in own]
        class_f = _txt(pm, "gridclass")
        try:
            how = how_of(_txt(pm, "gridhow"))
            pl = plan(class_f, _txt(pm, "gridclasses"),
                      _txt(pm, "gridname"), [f.name for f in every],
                      cap=10 if str(target).lower().endswith(
                          (".shp", ".dbf")) else None)
        except GridMergeError as bad:
            raise arcpy.ExecuteError(str(bad))
        ws = os.path.dirname(str(target))
        for n in pl.names:
            v = arcpy.ValidateFieldName(n, ws)
            if v != n:
                raise arcpy.ExecuteError(
                    f"The table's format would turn the column name "
                    f"'{n}' into '{v}'. Type another short name. "
                    "Nothing was changed.")

        same = _same_crs(sr_l, sr)
        if not same:
            messages.addMessage(
                f"The layer is in {sr_l.name}; it is placed in the "
                f"table's system ({sr.name}) by Pro for this run. The "
                "layer itself is not changed.")
        to_sr = None if same else sr
        counts = {}
        with _stage(messages, "reading the layer to add"):
            if kind == "point":
                cols = ["SHAPE@X", "SHAPE@Y"] + ([class_f] if class_f
                                                 else [])
                xs, ys, classes = [], [], []
                with arcpy.da.SearchCursor(
                        layer, cols, spatial_reference=to_sr) as cur:
                    for row in cur:
                        c = class_text(row[2]) if class_f else ""
                        if class_f:
                            counts[c] = counts.get(c, 0) + 1
                            if not pl.wants(c):
                                continue
                        xs.append(np.nan if row[0] is None
                                  else float(row[0]))
                        ys.append(np.nan if row[1] is None
                                  else float(row[1]))
                        classes.append(c)
                shapes = (np.asarray(xs, float), np.asarray(ys, float))
            else:
                feats, _v, classes, _bad = read_shapes(
                    layer, class_f or None, None, to_sr, messages,
                    keep=pl.wants, seen=counts)
                shapes = [f["parts"] for f in feats]
                classes = classes or []
        try:
            check_found(pl, counts, class_f)
        except GridMergeError as bad:
            raise arcpy.ExecuteError(str(bad))

        numbers = ("SmallInteger", "Integer", "BigInteger", "Single",
                   "Double")
        numeric = {f.name: str(f.type) in numbers for f in own}
        ids, x, y = [], [], []
        cols = {n: [] for n in names}
        with _stage(messages, "reading the grid table"):
            with arcpy.da.SearchCursor(
                    target, [oid, "SHAPE@X", "SHAPE@Y"] + names) as cur:
                for row in cur:
                    if row[1] is None or row[2] is None:
                        raise arcpy.ExecuteError(
                            "The grid table has a row without a point, "
                            "so its cell is not known. Remove the rows "
                            "without geometry first.")
                    ids.append(int(row[0]))
                    x.append(float(row[1]))
                    y.append(float(row[2]))
                    for n, v in zip(names, row[3:]):
                        if numeric[n]:
                            cols[n].append(np.nan if v is None
                                           else float(v))
                        else:
                            cols[n].append("" if v is None else str(v))
        columns = {n: (np.asarray(cols[n], float) if numeric[n]
                       else np.asarray(cols[n], object)) for n in names}
        try:
            with _stage(messages, "calculating"):
                res = run(pl, x, y, columns, kind, shapes,
                          classes if class_f else None, how=how,
                          crs=_pyproj_crs(sr), counts=counts,
                          layer_name=os.path.basename(str(layer)),
                          say=ch.info, warn=ch.warning)
        except GridMergeError as bad:
            raise arcpy.ExecuteError(str(bad))

        before = _field_names(target)
        sub = np.empty(len(ids), dtype=[(oid, "<i8")] + [
            (n, "<f8") for n in res.names])
        sub[oid] = np.asarray(ids, np.int64)
        for n in res.names:
            sub[n] = res.old[n]
        whole = {f.name for f in own if str(f.type) in numbers[:3]}
        with _stage(messages, "writing into the table"):
            _add_columns(table, oid, sub, list(res.names), messages)
            made = []
            try:
                if len(res.new_x):
                    put = names + list(res.names)
                    with arcpy.da.InsertCursor(
                            target, ["SHAPE@XY"] + put) as cur:
                        for r in range(len(res.new_x)):
                            row = [(float(res.new_x[r]),
                                    float(res.new_y[r]))]
                            for n in put:
                                v = res.rows[n][r]
                                if n in numeric and not numeric[n]:
                                    row.append(str(v) if str(v) != ""
                                               else None)
                                elif n in whole:
                                    row.append(as_whole(v))
                                else:
                                    row.append(float(v))
                            made.append(cur.insertRow(row))
            except Exception as exc:
                _take_back_rows(target, oid, made, messages)
                _undo_partial(target, before, messages)
                raise _write_failure(exc, "add the new rows", target)
        for line in written(res, len(ids)):
            ch.info(line)


def _grid_fields(fields, desc):
    """The table's own fields: not its row number, not its shape, not
    what the format keeps for itself."""
    skip = {str(getattr(desc, "OIDFieldName", "") or "").lower(),
            str(getattr(desc, "shapeFieldName", "") or "").lower()}
    out = []
    for f in fields:
        if f.name.lower() in skip or "@" in f.name:
            continue
        if str(getattr(f, "type", "")) in ("OID", "Geometry", "GlobalID",
                                           "Blob", "Raster"):
            continue
        if getattr(f, "editable", True) is False:
            continue
        out.append(f)
    return out


def _take_back_rows(target, oid, made, messages):
    """Delete the rows a failed write had already added."""
    gone = {int(i) for i in made if i is not None}
    if not gone:
        return
    try:
        with arcpy.da.UpdateCursor(target, [oid]) as cur:
            for row in cur:
                if int(row[0]) in gone:
                    cur.deleteRow()
    except Exception:
        messages.addWarningMessage(
            f"{len(gone):,} rows the failed write had added could not "
            "be removed again. They are the last rows of the table: "
            "delete them before running again.")


def _merge_kind(f):
    """What a field holds, as equipop.pointmerge names it, and the type
    it is written as - or None for a kind the merged layer does not
    carry (a picture, a shape). A whole number too large for LONG is
    written as a decimal number."""
    t = str(getattr(f, "type", ""))
    if t in ("SmallInteger", "Integer"):
        return "int", "LONG"
    if t in ("Single", "Double", "BigInteger"):
        return "num", "DOUBLE"
    if t in ("String", "GUID"):
        return "text", "TEXT"
    if t == "Date":
        return "date", "DATE"
    return None


class MergePoints:
    """Tool 3d, POINT LAYERS INTO ONE LAYER (BACKLOG 549; rulings R-70
    to R-74): every point of every layer one row of a new layer, all
    the layers' fields its columns, and 0 - or an empty text - where a
    point's own layer has no such field.

    THIN, as the QGIS tool is. Which columns the result has, what each
    is called and what fills a gap are equipop.pointmerge's, which the
    QGIS tool calls with the same arguments. Pro's own here: reading
    the layers - each placed in the first layer's coordinate system by
    arcpy as it is read, and only its selected rows when it has a
    selection - and writing the NEW feature class, beside an old one
    of the name until it is complete (BACKLOG 541). The layers
    themselves are only read.
    """

    def __init__(self):
        self.label = "3d. Point layers into one layer"
        self.category = "C. Rasters and pixels"  # BACKLOG 549
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["MergePoints"]

    def getParameterInfo(self):
        layers = _p("mergelayers", "The point layers - two or more, in "
                                   "any coordinate systems. The result "
                                   "takes the FIRST one's",
                    "GPFeatureLayer", multiValue=True)
        layers.filter.list = ["Point"]
        return [layers,
                _p("mergenames", "Short names, one per layer in the "
                                 "same order, separated by commas - "
                                 "pop, poi (empty = the layers' own "
                                 "names)", "GPString", required=False),
                _p("out_merged", "The merged layer (new feature class)",
                   "DEFeatureClass", direction="Output")]

    def execute(self, parameters, messages):
        _announce_version(messages)
        _doors()
        from equipop.pointmerge import (SOURCE, MergeError, own_value,
                                        plan, said_about_names,
                                        said_at_the_end, short_names)

        pm = _byname(parameters)
        ch = _channel(messages)
        chosen = _multi(pm, "mergelayers")
        out = _txt(pm, "out_merged")
        if len(chosen) < 2:
            raise arcpy.ExecuteError(
                "Choose at least two point layers - the ones that are "
                "to become one.")
        if not out:
            raise arcpy.ExecuteError(
                "Choose where the merged layer is written.")
        descs = [arcpy.Describe(c) for c in chosen]
        srs = []
        for k, (c, d) in enumerate(zip(chosen, descs), 1):
            kind = _kind(d)
            if kind != "point":
                raise arcpy.ExecuteError(
                    f"Layer {k} ({c}): this tool takes POINT layers "
                    "only for now. Lines and areas are not merged."
                    + (" A multipoint layer is not read: make single "
                       "points of it first (Multipart To Singlepart)."
                       if kind == "multipoint" else ""))
            srs.append(_require_crs(d, f"Layer {k} ({c})"))
        # BACKLOG 556, the external review of 1.69.0.dev20: the merged
        # layer named as one of the layers it merges was written over
        # it - R-71 says the layers merged are left as they are
        own_key = _dataset_key(out)
        for k, (c, d) in enumerate(zip(chosen, descs), 1):
            if own_key in (_dataset_key(c), _dataset_key(
                    getattr(d, "catalogPath", None) or c)):
                raise arcpy.ExecuteError(
                    f"The merged layer, {out}, is layer {k} ({c}), one "
                    "of the layers it merges - it would be written over "
                    "it. Tool 3d leaves the layers it merges as they "
                    "are: give the merged layer a new name.")
        # as Pro calls them - a path, points.shp, or main.workers for a
        # GeoPackage's table: equipop.pointmerge.layer_name reads all
        # three (BACKLOG 550)
        try:
            shorts = short_names([str(c) for c in chosen],
                                 _txt(pm, "mergenames"))
        except MergeError as bad:
            raise arcpy.ExecuteError(str(bad)) from None

        own, skipped, wide = [], [], []
        for k, (c, d) in enumerate(zip(chosen, descs)):
            mine = []
            own_row = {str(getattr(d, "OIDFieldName", "") or "").lower(),
                       str(getattr(d, "shapeFieldName", "") or "").lower()}
            for f in arcpy.ListFields(c):
                # not the layer's row number, nor its shape
                if f.name.lower() in own_row or "@" in f.name or str(
                        getattr(f, "type", "")) in ("OID", "Geometry"):
                    continue
                got = _merge_kind(f)
                if got is None:
                    skipped.append(f"{shorts[k]}'s {f.name}")
                    continue
                if str(getattr(f, "type", "")) == "BigInteger":
                    wide.append(f"{shorts[k]}'s {f.name}")
                mine.append((f.name, got[0], got[1],
                             int(getattr(f, "length", 0) or 0)))
            own.append(mine)
        try:
            pl = plan([[(n, kind) for n, kind, _t, _w in mine]
                       for mine in own], shorts)
        except MergeError as bad:
            raise arcpy.ExecuteError(str(bad)) from None
        txt = _refuse_shp_overflow(str(out), pl.names())
        if txt:
            raise arcpy.ExecuteError(txt)

        sr = srs[0]
        for k, c in enumerate(chosen):
            where = (f"in {sr.name} - the result's system" if k == 0
                     else f"in {srs[k].name}"
                     + ("" if _same_crs(srs[k], sr) else
                        f", placed in {sr.name} by Pro for this run"))
            messages.addMessage(
                f"Layer {k + 1}, '{shorts[k]}' ({c}): {where}.")
        for line in said_about_names(pl):
            messages.addMessage(line)
        if skipped:
            messages.addWarningMessage(
                "Not carried into the result, because the field holds "
                "neither numbers, text nor dates: "
                + ", ".join(skipped) + ".")
        if wide:
            messages.addMessage(
                "Whole numbers too large for a LONG field are written "
                "as decimal numbers: " + ", ".join(wide) + ".")

        made = {(k, n): (t, w) for k, mine in enumerate(own)
                for n, _kind, t, w in mine}
        fills, kinds = pl.fills(), [c.kind for c in pl.columns]
        counts, left_out = [], []
        with _staged_feature_class(out, "POINT", sr, messages) as fc:
            fields = _names_for(fc, pl.names(), messages)
            _note_step(f"adding {len(fields)} fields to {fc}")
            marks = [made[(k, m)][1] for k, m in enumerate(pl.carried)
                     if m]
            arcpy.management.AddField(
                fc, fields[0], "TEXT",
                field_length=max([64] + [len(s) for s in shorts] + marks))
            for c, f in zip(pl.columns, fields[1:]):
                typ, width = made[(c.layer, c.field)]
                if typ == "TEXT":
                    arcpy.management.AddField(fc, f, "TEXT",
                                              field_length=width or 255)
                else:
                    arcpy.management.AddField(fc, f, typ)
            with arcpy.da.InsertCursor(fc, ["SHAPE@XY"] + fields) as cur:
                for k, c in enumerate(chosen):
                    picks = pl.picks(k)
                    src = [p for p in picks if p is not None]
                    at = {p: i + 2 for i, p in enumerate(src)}
                    cols = ["SHAPE@X", "SHAPE@Y"] + src
                    mark = None
                    if pl.carried[k]:
                        mark = len(cols)
                        cols.append(pl.carried[k])
                    to_sr = None if _same_crs(srs[k], sr) else sr
                    n = gone = 0
                    with _stage(messages, "writing the points of "
                                          f"'{shorts[k]}'"):
                        with arcpy.da.SearchCursor(
                                c, cols, spatial_reference=to_sr) as rows:
                            for row in rows:
                                if row[0] is None or row[1] is None:
                                    gone += 1
                                    continue
                                name = shorts[k]
                                if mark is not None and row[mark] \
                                        is not None and \
                                        str(row[mark]).strip():
                                    name = str(row[mark])
                                new = [(float(row[0]), float(row[1])),
                                       name]
                                for p, fill, kind in zip(picks, fills,
                                                         kinds):
                                    new.append(
                                        fill if p is None else
                                        own_value(row[at[p]], kind))
                                cur.insertRow(new)
                                n += 1
                    counts.append(n)
                    left_out.append(gone)
        for line in said_at_the_end(pl, counts, left_out, str(out)):
            messages.addMessage(line)
        if SOURCE != fields[0]:                      # pragma: no cover
            messages.addWarningMessage(
                f"The column '{SOURCE}' is called '{fields[0]}' here.")


class ContinentalRasters:
    """BACKLOG 38. A folder of population rasters, at continental scale.

    DELIBERATELY THIN, exactly as the QGIS tool is. Every decision
    about what a continental run means lives in
    equipop.doors.continental.run_folder, which the QGIS tool calls
    with the same arguments - John's ruling, "one ring to rule them
    all, and different doors that can use it". What is genuinely Pro's
    own here is reading boxes and writing a feature class.
    """

    def __init__(self):
        self.label = "3. Raster Data Curation"
        self.category = "C. Rasters and pixels"  # BACKLOG 517
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["ContinentalRasters"]

    def getParameterInfo(self):
        ps = [_p("folder", "Folder of population rasters (.tif) - "
                 "subfolders are searched, so a country-per-folder "
                 "download can stay as it is", "DEFolder"),
              # v1.59.1, John's first Pro run of a fetched folder:
              # REQUIRED here and optional in QGIS since 1.43 - a blank
              # k is a real choice, "just give me the points", and Pro
              # could not make it. The lattice join below needs that
              # point table, so it was unreachable in Pro as well.
              _p("k", "Neighbourhood sizes, in PEOPLE (blank = just "
                 "give me the points)", "GPString", required=False),
              _p("unit", "Analysis cell size, in metres", "GPDouble",
                 required=False),
              _p("crs", "Projection to work in (blank = suggested "
                 "from the data)", "GPCoordinateSystem",
                 required=False, category="Advanced"),
              # worded as QGIS words it, and as the refusal names it
              _p("weight", "Which people define the neighbourhood - "
                 "blank = everybody, when the folder settles who that "
                 "is; or 'total', 'sexes', or one column name", "GPString",
                 required=False, category="Advanced"),
              _p("sumcohorts", "Add all cohorts into one population",
                 "GPBoolean", required=False, category="Advanced"),
              _p("pattern", "Your own filename pattern (blank = the "
                 "known conventions)", "GPString", required=False,
                 category="Advanced"),
              _p("tiles", "Folder for a TILED, resumable run (blank "
                 "= run in memory)", "DEFolder", required=False,
                 category="Advanced"),
              # v1.47.6, BACKLOG 299. Pro had NO join box at all -
              # nine parameters, none of them a layer - while QGIS
              # had had one since 1.16 and gained three fidelities in
              # 1.47.11. Worded identically to the QGIS door.
              _p("joinlayer", "A layer to put on the same grid - "
                              "points, roads, land use, water...",
                 "GPFeatureLayer", required=False,
                 category="Advanced"),
              _p("joinhow", "How a feature charges a cell",
                 "GPString", required=False, category="Advanced"),
              _p("joinclass", "The class field (fclass, highway, "
                              "landuse) - needed for 'each class "
                              "once'", "Field", required=False,
                 category="Advanced"),
              _p("joinfield", "The value field you prepared (blank "
                              "= 1 per charge)", "Field",
                 required=False, category="Advanced"),
              _p("joincombine", "When several charges land in one "
                                "cell", "GPString", required=False,
                 category="Advanced"),
              _p("joinname", "Name for the new column", "GPString",
                 required=False, category="Advanced"),
              _p("out", "Output feature class", "DEFeatureClass",
                 direction="Output")]
        ps[2].value = 1000.0
        pmj = {q.name: q for q in ps}
        pmj["joinhow"].filter.type = "ValueList"
        pmj["joinhow"].filter.list = JOIN_MODES
        pmj["joinhow"].value = JOIN_MODES[1]
        pmj["joincombine"].filter.type = "ValueList"
        pmj["joincombine"].filter.list = JOIN_COMBINE
        pmj["joincombine"].value = JOIN_COMBINE[0]
        return ps

    def updateMessages(self, parameters):
        """BACKLOG 378, v1.53.2. This door had no updateMessages at
        all, so a k box holding one space - which Pro's `Required`
        accepts, because a space is a value - reached the tiled engine with a silently truncated k. A BLANK k is a real choice here - it means the point table - so only the
        parse is checked.
        """
        _k_or_r_message(_byname(parameters), need_one=False,
                        k_required=False)
        return

    def execute(self, parameters, messages):
        _announce_version(messages)    # v1.60.3: every machine
        from equipop.doors.continental import (ContinentalError,
                                               run_folder)
        pm = _byname(parameters)
        ch = _channel(messages)
        # BACKLOG 571: the output is not the layer that is read
        _keep_apart([("the layer to put on the grid",
                      _txt(pm, "joinlayer"))],
                    [("the output feature class", _txt(pm, "out"))])

        # BACKLOG 377, v1.53.2. A SIXTH and SEVENTH open-coded k
        # parser lived here, one per door, and the property test
        # written for the other five is what found them - a per-door
        # test could not have. `int(float(piece))` truncated silently,
        # so '1.000' here asked for a neighbourhood of one person
        # across a whole continent.
        ks = _intlist(_txt(pm, "k"))

        epsg = _epsg_of(pm.get("crs"))
        try:
            man = run_folder(
                _txt(pm, "folder"), k_values=ks,
                unit_size=_num(pm, "unit", 1000.0) or 1000.0,
                epsg=epsg, weight=_txt(pm, "weight") or None,
                sum_cohorts=bool(pm["sumcohorts"].value),
                pattern=_txt(pm, "pattern") or None,
                out_dir=_txt(pm, "tiles") or None, channel=ch)
        except (ContinentalError, ValueError) as exc:
            # The spine refuses in plain words. Do not add to them.
            # ValueError too, as in QGIS since 1.43: the LOADER refuses
            # that way, and John's first Pro run of machine 3 (16 Oct)
            # showed its refusal as a Python traceback (v1.59.2).
            raise arcpy.ExecuteError(str(exc))

        if "points_table" in man:
            # NO k: the rasters as one point layer, every cohort a
            # field - written where the rasters are, in THEIR OWN CRS,
            # exactly as the QGIS door has written it since 1.43.
            # its two coordinate columns renamed where they stand:
            # `rename` gave a COPY, one more whole table in memory
            # (BACKLOG 551)
            table = man["points_table"]
            table.columns = [{"lon": "EastWest", "lat": "NorthSouth"}.get(c, c)
                             for c in table.columns]
            src = str(man.get("crs") or "EPSG:4326")
            code = (int(src.split(":", 1)[1])
                    if src.upper().startswith("EPSG:")
                    and src.split(":", 1)[1].isdigit() else None)
            if code is None:
                ch.warning(
                    f"The rasters are in {src!r}, which is not a plain "
                    "EPSG code. The output carries no projection - set "
                    "it by hand before using the coordinates.")
            man.setdefault("projection", {})["epsg"] = code
        elif _txt(pm, "tiles"):
            from equipop.bigrun import load_tiled
            table = load_tiled(_txt(pm, "tiles"))
        else:
            table = man["results"]
        table = _join_layer(pm, table, ch, messages)
        _write_points(table, man, pm["out"].valueAsText, messages)


# The tick-box list and the pre-filled measure table, WRITTEN DOWN.
# getParameterInfo runs while Pro builds the dialog and the toolbox
# must still open when equipop is absent. A test pins both against the
# package's own definitions.
INDEX_ROWS = [
    "Ageing index",      "65-",      "0-14",
    "Child-woman ratio", "0-4",      "f:15-49",
    "Dependency ratio",  "0-14,65-", "15-64",
    "Sex ratio",         "m:",       "f:",
]

# v1.60.0, BACKLOG 416: rates and life expectancy, read from each
# neighbourhood's age pyramid against its nation's. Written down, as
# the QGIS door writes them down, and pinned against vital.MEASURES
# and against the QGIS lists by tests/test_vital_doors.py.
RATE_NAMES = ["life_expectancy_60", "life_expectancy_50",
              "life_expectancy_30", "life_expectancy_0",
              "total_fertility_rate", "crude_birth_rate",
              "crude_death_rate"]
RATE_LABELS = ["Life expectancy at 60",
               "Life expectancy at 50 (UNRELIABLE)",
               "Life expectancy at 30 (UNRELIABLE)",
               "Life expectancy at birth (UNRELIABLE)",
               "Total fertility rate", "Crude birth rate",
               "Crude death rate"]
RATE_SEXES = ["both", "women", "men"]
RATE_SEX_LABELS = ["Both sexes", "Women", "Men"]
# v1.61.0: the engine's VITAL_REFERENCES, in this order (a test pins it)
RATE_REFS = ["own", "cell"]
RATE_REF_LABELS = ["Each person's own country (pools across a border)",
                   "The country of the neighbourhood's cell"]


def _machine3_points(layer, messages):
    """The point layer machine 3 wrote, as a table for the engine:
    coordinates from the geometry in the layer's OWN coordinate system
    (the engine projects them as it projects a folder's pixels, so the
    two routes agree), iso3, and every cohort field. A table without
    geometry is read through its EastWest/NorthSouth fields."""
    desc = arcpy.Describe(layer)
    names = [f.name for f in arcpy.ListFields(layer)]
    keep = [n for n in names
            if n in ("iso3", "cohort", "population")
            or re.match(r"^[fmt]_\d+_\d{4}$", n)]
    geom = str(getattr(desc, "shapeType", "")) == "Point"
    if geom:
        data = _read_columns(layer, ["SHAPE@X", "SHAPE@Y"] + keep,
                             messages, context="point layer")
        data["EastWest"] = np.asarray(data.pop("SHAPE@X"), float)
        data["NorthSouth"] = np.asarray(data.pop("SHAPE@Y"), float)
    else:
        xy = [n for n in ("EastWest", "NorthSouth") if n in names]
        data = _read_columns(layer, xy + keep, messages, table=True,
                             context="point table")
    import pandas as pd
    table = pd.DataFrame(data)
    # not read, but named in the log by the engine (review of 1.60.1)
    table.attrs["fields_not_used"] = [
        n for n in names if n not in keep
        and n not in ("EastWest", "NorthSouth", "Shape", "SHAPE")
        and n != getattr(desc, "OIDFieldName", None)
        and n != getattr(desc, "shapeFieldName", None)]
    return table, _pyproj_crs(getattr(desc, "spatialReference", None))


def _pyproj_crs(sr):
    """arcpy's spatial reference as text pyproj can read, or None.

    factoryCode alone is not enough: Esri numbers its own projections
    (World Mollweide 54009, Web Mercator 102100 ...) in the same field
    as EPSG's, and 'EPSG:54009' does not exist. So the code is tried
    under EPSG and then ESRI; a projection with no code at all goes as
    its definition (exportToString's first part is Esri WKT)."""
    if sr is None:
        return None
    code = getattr(sr, "factoryCode", 0) or 0
    if code:
        try:
            from pyproj import CRS
        except ImportError:                           # pragma: no cover
            return f"EPSG:{code}"
        for auth in ("EPSG", "ESRI"):
            try:
                CRS.from_user_input(f"{auth}:{code}")
                return f"{auth}:{code}"
            except Exception:
                continue
    try:
        wkt = str(sr.exportToString()).split(";")[0].strip()
    except Exception:
        wkt = ""
    return wkt or None


class SpatialDemography:
    """MACHINE 4 for Pro. BACKLOG 235.

    Thin, like the QGIS tool it mirrors: every decision about what an
    index means lives in equipop.doors.demography, which both doors
    call with the same arguments. What is Pro's own here is reading
    boxes and writing a feature class.
    """

    def __init__(self):
        self.label = "4. Spatial Demographic Analysis"
        self.category = "D. Demography"  # BACKLOG 517
        from equipop.doors.help import SUMMARY
        self.description = SUMMARY["SpatialDemography"]

    def getParameterInfo(self):
        # The tick-box list is WRITTEN DOWN, not read from the
        # package: getParameterInfo runs while Pro builds the dialog,
        # and the toolbox must still OPEN when equipop is absent. The
        # QGIS door broke exactly this way (BACKLOG 218), and a test
        # pins this list against the package's own.
        names = ["Ageing index", "Child-woman ratio",
                 "Dependency ratio", "Sex ratio"]
        ps = [_p("folder", "Folder of population rasters (.tif) - "
                 "subfolders are searched", "DEFolder", required=False),
              # v1.60.1, John: the curated raster-to-point files should
              # do as well as the rasters. Either box, not both.
              _p("points", "...or the point layer machine 3 made from "
                 "such a folder (instead of the folder)",
                 "GPFeatureLayer", required=False),
              _p("indices", "Which indices (tick several - they cost "
                 "one pass, not one each)", "GPString", required=False),
              _p("k", "Neighbourhood sizes, in PEOPLE (e.g. 1000)",
                 "GPString"),
              _p("unit", "Analysis cell size, in metres", "GPDouble",
                 required=False),
              _p("rates", "Rates and life expectancy - MODEL-BASED, "
                 "read from the age pyramid against the nation's (tick "
                 "several)", "GPString", required=False),
              # v1.62.0, John: in the main dialog, not under Advanced
              _p("rateref", "Read the rates against", "GPString",
                 required=False),
              _p("year", "Which year (blank = the only one present)",
                 "GPString", required=False, category="Advanced"),
              _p("crs", "Projection to work in (blank = suggested)",
                 "GPCoordinateSystem", required=False,
                 category="Advanced"),
              _p("ratesex", "Life tables and death rate for",
                 "GPString", required=False, category="Advanced"),
              # v1.61.0, John: tiles for merged regions, as machine 3
              _p("tiles", "Folder for a TILED, resumable run (blank "
                 "= run in memory)", "DEFolder", required=False,
                 category="Advanced"),
              _p("settings", "Change a measure - one row per index. "
                 "Ages as '0-4', '65-', 'f:15-49', or two ranges "
                 "'0-14,65-'. Edit a cell to alter that half.",
                 "GPValueTable", required=False, category="Advanced"),
              _p("out", "Output feature class", "DEFeatureClass",
                 direction="Output")]
        # PARITY WITH QGIS (John: "In Pro, these options are not
        # available > they should"). Same table, same pre-filled
        # values, same meaning - and the values are the measures' own,
        # so the table opens showing the truth.
        ps[-2].columns = [["GPString", "Index"],
                          ["GPString", "Numerator ages"],
                          ["GPString", "Denominator ages"]]
        ps[-2].value = [list(r) for r in
                        (INDEX_ROWS[i:i + 3]
                         for i in range(0, len(INDEX_ROWS), 3))]
        by = {p.name: p for p in ps}
        by["indices"].filter.type = "ValueList"
        by["indices"].filter.list = names
        by["indices"].multiValue = True
        by["indices"].value = "Child-woman ratio"
        by["unit"].value = 1000.0
        by["rates"].filter.type = "ValueList"
        by["rates"].filter.list = list(RATE_LABELS)
        by["rates"].multiValue = True
        by["ratesex"].filter.type = "ValueList"
        by["ratesex"].filter.list = list(RATE_SEX_LABELS)
        by["ratesex"].value = RATE_SEX_LABELS[0]
        by["rateref"].filter.type = "ValueList"
        by["rateref"].filter.list = list(RATE_REF_LABELS)
        by["rateref"].value = RATE_REF_LABELS[0]
        return ps

    def updateMessages(self, parameters):
        """BACKLOG 378, v1.53.2. This door had no updateMessages at
        all, so a k box holding one space - which Pro's `Required`
        accepts, because a space is a value - reached the engine as nothing at all. k is compulsory here and has no radius to fall back on, so a
        whitespace-only box is refused by name.
        """
        pm = _byname(parameters)
        _k_or_r_message(pm, need_one=False, k_required=True)
        # Either the folder or the points: said in the dialog, before
        # Run, the moment both are filled in.
        if pm.get("folder") is not None and pm.get("points") is not None \
                and pm["folder"].valueAsText and pm["points"].valueAsText:
            pm["points"].setErrorMessage(
                "Give the folder OR machine 3's point layer, not both.")
        return

    def execute(self, parameters, messages):
        _announce_version(messages)    # v1.60.3: every machine
        from equipop.doors.continental import ContinentalError
        from equipop.doors.demography import (INDICES, DemographyError,
                                              run_indices)
        pm = _byname(parameters)
        ch = _channel(messages)
        # BACKLOG 571: the output is not the layer that is read
        _keep_apart([("the point layer machine 3 made",
                      _txt(pm, "points"))],
                    [("the output feature class", _txt(pm, "out"))])

        by_label = {v["label"]: k for k, v in INDICES.items()}
        picked, raw = [], _txt(pm, "indices")
        for piece in raw.replace(";", ",").split(","):
            piece = piece.strip().strip("'\"")
            if not piece:
                continue
            if piece not in by_label:
                raise arcpy.ExecuteError(
                    f"No such index: {piece!r}. Use one of: "
                    + "; ".join(sorted(by_label)))
            picked.append(by_label[piece])
        rates, raw = [], _txt(pm, "rates")
        for piece in raw.replace(";", ",").split(","):
            piece = piece.strip().strip("'\"")
            if not piece:
                continue
            if piece not in RATE_LABELS:
                raise arcpy.ExecuteError(
                    f"No such rate: {piece!r}. Use one of: "
                    + "; ".join(RATE_LABELS))
            rates.append(RATE_NAMES[RATE_LABELS.index(piece)])
        if not picked and not rates:
            raise arcpy.ExecuteError(
                "Tick at least one index or rate.")
        sex_label = _txt(pm, "ratesex") or RATE_SEX_LABELS[0]
        if sex_label not in RATE_SEX_LABELS:
            raise arcpy.ExecuteError(
                f"Life tables for {sex_label!r}? Use one of: "
                + ", ".join(RATE_SEX_LABELS))
        sex = RATE_SEXES[RATE_SEX_LABELS.index(sex_label)]
        ref_label = _txt(pm, "rateref") or RATE_REF_LABELS[0]
        if ref_label not in RATE_REF_LABELS:
            raise arcpy.ExecuteError(
                f"Read the rates against {ref_label!r}? Use one of: "
                + "; ".join(RATE_REF_LABELS))
        rule = RATE_REFS[RATE_REF_LABELS.index(ref_label)]

        # BACKLOG 377, v1.53.2. A SIXTH and SEVENTH open-coded k
        # parser lived here, one per door, and the property test
        # written for the other five is what found them - a per-door
        # test could not have. `int(float(piece))` truncated silently,
        # so '1.000' here asked for a neighbourhood of one person
        # across a whole continent.
        ks = _intlist(_txt(pm, "k"))

        over = {}
        rows = pm["settings"].value or []
        by_label = {v["label"]: k for k, v in INDICES.items()}
        default = {r[0]: r[1:] for r in
                   (INDEX_ROWS[i:i + 3]
                    for i in range(0, len(INDEX_ROWS), 3))}
        for row in rows:
            row = [str(c or "").strip() for c in row]
            if len(row) < 3 or row[0] not in by_label:
                continue
            key = by_label[row[0]]
            if key not in picked:
                if row[1:3] != list(default[row[0]]):
                    messages.addWarningMessage(
                        f"{row[0]} was changed but is not ticked - the "
                        "row was ignored.")
                continue
            edit = {}
            if row[1]:
                edit["numerator_ages"] = row[1]
            if row[2]:
                edit["denominator_ages"] = row[2]
            if edit:
                over[key] = edit

        folder, layer = _txt(pm, "folder"), _txt(pm, "points")
        if bool(folder) == bool(layer):
            raise arcpy.ExecuteError(
                "Give EITHER the folder of rasters OR the point layer "
                "machine 3 made from one"
                + (" - not both." if folder else "."))
        points = points_crs = None
        if layer:
            points, points_crs = _machine3_points(layer, messages)
            folder = None
        try:
            man = run_indices(
                folder, picked, k_values=ks,
                unit_size=_num(pm, "unit", 1000.0) or 1000.0,
                year=_txt(pm, "year") or None,
                epsg=_epsg_of(pm.get("crs")),
                overrides=over or None, channel=ch,
                vital=rates, vital_sex=sex, vital_reference=rule,
                points=points, points_crs=points_crs,
                out_dir=_txt(pm, "tiles") or None)
        except (DemographyError, ContinentalError, ValueError) as exc:
            raise arcpy.ExecuteError(str(exc))

        if _txt(pm, "tiles"):
            from equipop.bigrun import load_tiled
            table = load_tiled(_txt(pm, "tiles"))
        else:
            table = man["results"]
        _write_points(table, man, pm["out"].valueAsText, messages)


# ====================================================================
# MACHINE 5 IN PRO: LOOK, SELECT, FETCH (BACKLOG 414, v1.59.0)
#
# The same three tools QGIS has had since 1.58.0, on the same engine
# (equipop/doors/catalogue.py and fetchrows.py). What is Pro's own:
#
#   * the catalogue is a STANDALONE TABLE written with real NULLs. The
#     inventory's writer (_write_table) puts 0 in an empty integer,
#     which here would turn the open top band "90+" into "90 to 0".
#   * 5c reads a TABLE VIEW, and Pro hands a tool only the SELECTED
#     rows of a table view - every row when none is selected. That is
#     QGIS's "Selected features only" without the tick-box, so 5c says
#     which of the two it got.
#
# Labels and option lists are WRITTEN DOWN, as everywhere in this file:
# the toolbox must open when equipop is absent. Tests pin each list
# against the package and against the QGIS door.
# ====================================================================

#: catalogue.COLUMNS as Pro field types.
CATALOGUE_COLUMNS = [
    ("provider", "TEXT"), ("theme", "TEXT"), ("series", "TEXT"),
    ("place", "TEXT"), ("place_code", "TEXT"), ("year", "LONG"),
    ("date", "TEXT"), ("layer", "TEXT"), ("sex", "TEXT"),
    ("age_from", "LONG"), ("age_to", "LONG"), ("resolution", "TEXT"),
    ("format", "TEXT"), ("crs", "TEXT"), ("size_mb", "DOUBLE"),
    ("size_is", "TEXT"), ("file", "TEXT"), ("url", "TEXT"),
    ("inside", "TEXT"), ("md5_url", "TEXT"), ("licence", "TEXT"),
    ("citation", "TEXT"), ("doi", "TEXT"), ("source_page", "TEXT"),
    ("record_id", "TEXT"), ("note", "TEXT"),
]

WP_THEMES = ["age_sex", "population"]
WP_THEME_LABELS = [
    "Age and sex - one file per sex and age band (0, 1-4, 5-9 ... 90+): "
    "40 per country and year",
    "Total population only - ONE file per country and year, not split "
    "by age or sex",
]
WP_RESOLUTIONS = ["1km", "100m"]
WP_RESOLUTION_LABELS = [
    "1 km - small: Sweden is about 2 MB a file",
    "100 m - large: Sweden is about 47 MB a file",
]
#: Pro shows a multi-value list as a checklist, and quotes any entry
#: holding a space - so the OSM layers are offered by their plain
#: names; the help says what each holds.
OSM_THEMES = ["buildings", "roads", "railways", "pois", "places",
              "landuse", "water", "natural", "transport", "traffic",
              "worship", "protected", "admin"]


def _catalogue_modules():
    """The 1.58 modules, or a refusal that says how to get them -
    `_doors()` passes on any package since 1.18, which may be older
    than the catalogue."""
    _doors()
    try:
        from equipop.doors import catalogue, fetchrows
    except ImportError as exc:
        import equipop
        raise arcpy.ExecuteError(
            "These tools need EquiPop 1.58.0 or later, and the package "
            f"in this ArcGIS Pro environment is {equipop.__version__} "
            f"({exc}). In its Python Command Prompt run:  pip install "
            "--upgrade equipop  - then close and reopen ArcGIS Pro.")
    return catalogue, fetchrows


def _catalogue_target_problem(target):
    """Why a catalogue cannot go to `target`, or None. Asked by the
    dialog (updateMessages) as well as at Run, so the box says so
    while it is still in front of you (John, 16 Oct: the refusal was
    clear, but it came only after OK)."""
    if not target or str(target).lower().endswith(".csv"):
        return None
    parts = [q for q in re.split(r"[\\/]+", str(target)) if q]
    name, folder = (parts[-1] if parts else ""), parts[:-1]
    if _in_container("/".join(folder), (".gdb", ".sde")) or (
            len(folder) == 1 and folder[0].lower() in ("memory",
                                                       "in_memory")):
        return None
    return (f"Save the catalogue in a geodatabase or in memory "
            f"(memory\\{os.path.splitext(name)[0] or 'catalogue'}), or "
            "as a .csv - not in a folder. A table in a folder is a "
            "dBASE table, which cuts column names to ten characters "
            "and text to 254, and the fetch reads both.")


def _check_catalogue_box(parameters):
    for p in parameters:
        if p.name == "CATALOGUE" and p.valueAsText:
            why = _catalogue_target_problem(p.valueAsText)
            if why:
                p.setErrorMessage(why)


def _check_folder_box(parameters):
    """5c's folder must be a folder on disk: GeoTIFFs and shapefiles do
    not go into a geodatabase (John, 16 Oct)."""
    for p in parameters:
        if p.name == "FOLDER" and p.valueAsText and \
                _in_container(p.valueAsText):
            p.setErrorMessage(
                "Choose a folder on disk, not a geodatabase: the fetched "
                "files are GeoTIFFs and shapefiles, which a geodatabase "
                "cannot hold as they are.")


def _write_catalogue(rows, target, messages):
    """The catalogue as a standalone table, empty cells as NULL.

    A .csv is written as it is - the same file a recipe is - and Pro
    opens it as a table. A dBASE table is refused: it cuts column names
    to ten characters (source_page) and text to 254 (citations, rules),
    and 5c reads both.
    """
    if not target:
        raise arcpy.ExecuteError("Choose where the catalogue table goes.")
    if target.lower().endswith(".csv"):
        from equipop.doors.catalogue import write_csv
        write_csv(rows, target)
        messages.addMessage(f"[out] {len(rows)} row(s) -> {target}")
        return target
    # Split on EITHER separator, as Pro hands back both - the same
    # answer on every system (v1.59.2).
    whole = target.rstrip("\\/")
    name = re.split(r"[\\/]", whole)[-1]
    folder = whole[:len(whole) - len(name)].rstrip("\\/")
    why = _catalogue_target_problem(target)
    if why:
        raise arcpy.ExecuteError(why)
    if arcpy.Exists(target):
        arcpy.management.Delete(target)
    arcpy.management.CreateTable(folder, name)
    for nm, kind in CATALOGUE_COLUMNS:
        if kind == "TEXT":
            width = max([len(str(r.get(nm) or "")) for r in rows] + [1])
            arcpy.management.AddField(target, nm, "TEXT",
                                      field_length=max(50, width + 10))
        else:
            arcpy.management.AddField(target, nm, kind)
    names = [nm for nm, _ in CATALOGUE_COLUMNS]
    with arcpy.da.InsertCursor(target, names) as cur:
        for r in rows:
            cur.insertRow([r.get(nm) for nm in names])
    messages.addMessage(f"[out] {len(rows)} row(s) -> {target}")
    return target


def _pick(pm, name, labels, keys):
    """A dropdown's choice, as the package's key."""
    text = _txt(pm, name)
    if text in labels:
        return keys[labels.index(text)]
    if text in keys:
        return text
    return keys[0]


def _multi(pm, name):
    """A multi-value box's entries. Pro joins them with ';' and quotes
    any entry with a space in it."""
    p = pm.get(name)
    vals = getattr(p, "values", None) if p is not None else None
    if vals:
        return [str(v).strip("'\" ") for v in vals if str(v).strip()]
    text = _txt(pm, name)
    return [v.strip("'\" ") for v in str(text).split(";") if v.strip()]


def _table_note(ch):
    ch.info("NEXT: open this table, select the rows you want (Select By "
            "Attributes, or by hand) and run 5c on it - Pro passes only "
            "the selected rows to a tool.")


class WorldPopCatalogue:
    """5a. What WorldPop has, one row per GeoTIFF. Downloads nothing."""

    def __init__(self):
        self.label = "5a. WorldPop - what is there? (lists, downloads nothing)"
        self.category = "E. Finding and fetching data"  # BACKLOG 517
        try:
            from equipop.doors.help import summary_for
            self.description = summary_for("WorldPopCatalogue")
        except Exception:
            self.description = self.label

    def getParameterInfo(self):
        theme = _p("wp_theme", "1a. What", "GPString")
        theme.filter.type = "ValueList"
        theme.filter.list = list(WP_THEME_LABELS)
        theme.value = WP_THEME_LABELS[0]
        res = _p("wp_resolution", "1d. Resolution", "GPString")
        res.filter.type = "ValueList"
        res.filter.list = list(WP_RESOLUTION_LABELS)
        res.value = WP_RESOLUTION_LABELS[0]
        totals = _p("wp_totals", "1e. Age and sex: also list the totals - "
                    "both sexes per band (t_), and all ages per sex "
                    "(T_F, T_M; 100 m only)", "GPBoolean", required=False)
        totals.value = False
        exact = _p("wp_exact", "2a. Measure every file's size (one "
                   "request each; otherwise one per country and year)",
                   "GPBoolean", required=False)
        exact.value = False
        out = _p("CATALOGUE", "WorldPop catalogue - a table in a "
                 "geodatabase or in memory, or a .csv (not a folder)",
                 "DETable", direction="Output")
        out.value = "memory\\worldpop_catalogue"
        return [theme,
                _p("wp_places", "1b. Countries - names or three-letter "
                   "codes, separated by commas (Sweden, KEN, Burundi)",
                   "GPString"),
                _p("wp_years", "1c. Years - such as 2015, 2020 or "
                   "2010-2020. Empty: every year there is", "GPString",
                   required=False),
                res, totals, exact, out]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    def updateMessages(self, parameters):
        _check_catalogue_box(parameters)
        return

    def execute(self, parameters, messages):
        _announce_version(messages)    # v1.60.3: every machine
        cat, _fr = _catalogue_modules()
        from equipop.doors.fetching import FetchError
        pm = _byname(parameters)
        ch = _channel(messages)
        places = _txt(pm, "wp_places").strip()
        if not places:
            raise arcpy.ExecuteError(
                "Box 1b: name at least one country - Sweden, or SWE.")
        try:
            rows = cat.browse_worldpop(
                _pick(pm, "wp_theme", WP_THEME_LABELS, WP_THEMES), places,
                _txt(pm, "wp_years"),
                _pick(pm, "wp_resolution", WP_RESOLUTION_LABELS,
                      WP_RESOLUTIONS),
                include_totals=_flag(pm, "wp_totals"),
                exact_sizes=_flag(pm, "wp_exact"), say=ch.info)
        except FetchError as exc:
            raise arcpy.ExecuteError(str(exc))
        _write_catalogue(rows, pm["CATALOGUE"].valueAsText, messages)
        _table_note(ch)


class OsmCatalogue:
    """5b. What Geofabrik has, one row per layer. Downloads nothing."""

    def __init__(self):
        self.label = "5b. OpenStreetMap (Geofabrik) - what is there? (lists, downloads nothing)"
        self.category = "E. Finding and fetching data"  # BACKLOG 517
        try:
            from equipop.doors.help import summary_for
            self.description = summary_for("OsmCatalogue")
        except Exception:
            self.description = self.label

    def getParameterInfo(self):
        layers = _p("osm_layers", "1b. Layers", "GPString",
                    multiValue=True)
        layers.filter.type = "ValueList"
        layers.filter.list = list(OSM_THEMES)
        layers.value = ["buildings"]
        latest = _p("osm_latest", "1d. With years: also list today's "
                    "extract", "GPBoolean", required=False)
        latest.value = True
        out = _p("CATALOGUE", "OpenStreetMap catalogue - a table in a "
                 "geodatabase or in memory, or a .csv (not a folder)",
                 "DETable", direction="Output")
        out.value = "memory\\osm_catalogue"
        return [_p("osm_places", "1a. Regions - names, two-letter codes "
                   "or Geofabrik ids, separated by commas (Sweden, KE, "
                   "bayern)", "GPString"),
                layers,
                _p("osm_years", "1c. Past years, as 1 January extracts - "
                   "such as 2018, 2022. Empty: today's extract only",
                   "GPString", required=False),
                latest, out]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    def updateMessages(self, parameters):
        _check_catalogue_box(parameters)
        return

    def execute(self, parameters, messages):
        _announce_version(messages)    # v1.60.3: every machine
        cat, _fr = _catalogue_modules()
        from equipop.doors.fetching import FetchError
        pm = _byname(parameters)
        ch = _channel(messages)
        places = _txt(pm, "osm_places").strip()
        if not places:
            raise arcpy.ExecuteError(
                "Box 1a: name at least one region - Sweden, KE, bayern.")
        picked = [t for t in _multi(pm, "osm_layers") if t]
        if not picked:
            raise arcpy.ExecuteError("Box 1b: tick at least one layer.")
        try:
            rows = cat.browse_geofabrik(
                places, picked, _txt(pm, "osm_years"),
                latest=_flag_or(pm, "osm_latest", True), say=ch.info)
        except FetchError as exc:
            raise arcpy.ExecuteError(str(exc))
        _write_catalogue(rows, pm["CATALOGUE"].valueAsText, messages)
        _table_note(ch)


class FetchSelected:
    """5c. Download the selected catalogue rows into a folder."""

    def __init__(self):
        self.label = "5c. Fetch the rows you selected (downloads into a folder)"
        self.category = "E. Finding and fetching data"  # BACKLOG 517
        try:
            from equipop.doors.help import summary_for
            self.description = summary_for("FetchSelected")
        except Exception:
            self.description = self.label

    def getParameterInfo(self):
        lim = _p("max_mb", "2. Size limit in MB - stop if the selection, "
                 "or what arrives, is larger (0: no limit)", "GPDouble",
                 required=False)
        lim.value = 5000
        keep = _p("keep_pbf", "3. Keep the OpenStreetMap .pbf after its "
                  "layers are written out", "GPBoolean", required=False)
        keep.value = True
        return [_p("rows", "1. The catalogue table from 5a or 5b (or a "
                   "saved equipop_recipe.csv) - with the rows you want "
                   "selected", "GPTableView"),
                lim, keep,
                _p("FOLDER", "Folder to fetch into - a folder on disk, "
                   "not a geodatabase (the files are GeoTIFFs and "
                   "shapefiles)", "DEFolder")]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    def updateMessages(self, parameters):
        _check_folder_box(parameters)
        return

    def execute(self, parameters, messages):
        _announce_version(messages)    # v1.60.3: every machine
        cat, fr = _catalogue_modules()
        from equipop.doors.fetching import FetchError
        pm = _byname(parameters)
        ch = _channel(messages)
        table = _txt(pm, "rows")
        folder = _txt(pm, "FOLDER")
        if not table:
            raise arcpy.ExecuteError("Box 1: choose the catalogue table.")
        if not folder:
            raise arcpy.ExecuteError("Choose a folder to fetch into.")
        names = [f.name for f in arcpy.ListFields(table)]
        gone = [c for c in ("provider", "url", "file") if c not in names]
        if gone:
            raise arcpy.ExecuteError(
                f"This table has no {', '.join(gone)} column, so it is not "
                "a catalogue. Make one with 5a or 5b, or add an "
                "equipop_recipe.csv to the map.")
        fields = [n for n in names if n in cat.COLUMN_NAMES]
        rows = []
        with arcpy.da.SearchCursor(table, fields) as cur:
            for rec in cur:
                rows.append(dict(zip(fields, rec)))
        try:
            chosen = str(getattr(arcpy.Describe(table), "FIDSet", "") or "")
        except Exception:
            chosen = ""
        ch.info(f"{len(rows)} row(s) selected in the table."
                if chosen else
                f"NO ROWS ARE SELECTED, so all {len(rows)} are taken - the "
                "size limit in box 2 is there for exactly this.")

        def stop_asked():
            env = getattr(arcpy, "env", None)
            return bool(env is not None
                        and getattr(env, "isCancelled", False))

        def say(line):
            # Cancel between steps; inside a download, `cancelled`
            # below asks after every 1 MiB (v1.59.2).
            if stop_asked():
                raise arcpy.ExecuteError(
                    "Cancelled. What had arrived is recorded in "
                    "equipop_fetch.json, so running again continues.")
            ch.info(line)
        max_mb = _num(pm, "max_mb", 5000)
        try:
            fr.fetch_rows(rows, folder, say=say, max_mb=max_mb or None,
                          keep_pbf=_flag_or(pm, "keep_pbf", True),
                          cancelled=stop_asked)
        except FetchError as exc:
            raise arcpy.ExecuteError(str(exc))


#: v1.62.0, BACKLOG 438: tool 0's two answers. WRITTEN DOWN, not
#: imported, so the dialog opens even under an older package; the same
#: words as equipop.doors.toolset.CHOICES - a test pins it.
SHOW_CHOICES = ["Only tools 1 and 2 (the standard set)",
                "All tools, 1 to 7"]


class ShowTools:
    """TOOL 0 - show or hide tools 3 to 7 (v1.62.0, BACKLOG 438).

    John, 25 October 2026: the same toolbox for everybody, differing
    in one thing - whether tools 3 to 7 are listed - and "let us make
    the default to hide - but please indicate in help etc., how it can
    be lifted". The rule and the saved choice are in
    equipop.doors.toolset, shared with QGIS. A Python toolbox has no
    way to hide a tool it lists, so a hidden tool is simply not in the
    list; Pro re-reads the list when the toolbox is refreshed.
    """

    def __init__(self):
        self.label = "0. Show or hide tools 3-7"
        try:
            from equipop.doors.help import summary_for
            self.description = summary_for("ShowTools")
        except Exception:                            # pragma: no cover
            self.description = ("Shows or hides tools 3 to 7 in this "
                                "toolbox.")
        self.canRunInBackground = False

    def getParameterInfo(self):
        p = _p("show", "Which tools the toolbox shows", "GPString")
        p.filter.type = "ValueList"
        p.filter.list = list(SHOW_CHOICES)
        try:
            from equipop.doors.toolset import show_all
            p.value = SHOW_CHOICES[1 if show_all() else 0]
        except Exception:
            p.value = SHOW_CHOICES[0]
        return [p]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        return

    def updateMessages(self, parameters):
        return

    def execute(self, parameters, messages):
        _announce_version(messages)
        from equipop.doors.toolset import set_show_all, state_sentence
        pm = _byname(parameters)
        pick = _txt(pm, "show") or SHOW_CHOICES[0]
        if pick not in SHOW_CHOICES:
            raise arcpy.ExecuteError(
                f"'{pick}' is not one of the two choices: "
                + "; ".join(SHOW_CHOICES))
        try:
            where = set_show_all(pick == SHOW_CHOICES[1])
        except OSError as exc:
            raise arcpy.ExecuteError(
                f"The choice could not be saved ({exc}). Nothing has "
                "changed.")
        messages.addMessage(f"Saved in {where}.")
        messages.addMessage(state_sentence())
        messages.addMessage(
            "To see the change, right-click the EquiPop toolbox in the "
            "Catalog pane and choose Refresh (or restart Pro).")


def _shown_tools(every):
    """The tools the toolbox lists: tools 3 to 7 only when shown. If
    the rule cannot be read - an older package - every tool is listed,
    because a tool hidden by an error could not be found at all."""
    try:
        from equipop.doors.toolset import is_shown
        return [t for t in every if is_shown(t.__name__)]
    except Exception:
        return list(every)


class Toolbox:
    def __init__(self):
        self.label = "EquiPop"
        self.alias = "equipop"
        # BACKLOG 235. Registered at last. They were held back
        # because the arcpy simulator could not exercise a DEFolder
        # box or NumPyArrayToFeatureClass, so NOTHING had ever run
        # them - and registering an untested tool puts it in front of
        # users on the strength of a reading. The simulator now covers
        # both, and tests/test_arcgis_continental.py EXECUTES them.
        # v1.59.0, BACKLOG 414: machine 5 at last - 5a, 5b, 5c.
        # v1.62.0, BACKLOG 438: EVERY tool, in order. The help files
        # and the tests read THIS list, so a hidden tool still gets
        # its '?' page and its tests. What Pro LISTS is `tools`: tool
        # 0 and tools 1 and 2, and 3 to 6 once tool 0 shows them.
        # v1.66.0, BACKLOG 515: machine 7, step 1 - Assignment, tool 7
        # v1.69.0, BACKLOG 534: machine 7, step 2 - Day, tool 7b
        # v1.66.0, BACKLOG 517: each tool names its toolset in its own
        # self.category (equipop.doors.toolset.GROUPS is the table, a
        # test pins it). Tool 0 has none, so it stays at the top.
        # v1.70.0, BACKLOG 548: GridLayers, tool 3c, is NOT in this
        # list. John, 9 December 2026: "leave the 3c out for now" -
        # withheld from 1.70.0 while he decides what becomes of it
        # (the queue's item 13). The class stays and its tests run on
        # it; putting it back here brings it back.
        self.all_tools = [ShowTools, CountsShares, AreaSummaries,
                          ValueStatistics,
                          ContinentalRasters, PixelReach,
                          MergePoints, SpatialDemography,
                          WorldPopCatalogue, OsmCatalogue, FetchSelected,
                          FolderInventory, Assignment, Day]
        self.tools = _shown_tools(self.all_tools)
        # two machines, one shared loader (v1.16). Friction/slope
        # stay DISTANCE INGREDIENTS on machine 1, not tools.


class CountsShares:
    def __init__(self):
        self.label = "1. Counts and Shares (k / radius / decay)"
        self.category = "A. Neighbourhoods"  # BACKLOG 517
        self.description = (
            "Egocentric neighbourhoods around every point. OUTPUT "
            "FIELDS: N_k = persons among the k nearest (whole squares "
            "enter, so slightly above k is honest); T_<g>_k and "
            "R_<g>_k = group count and share; Dist_k = the RADIUS in "
            "metres that the k-search needed; N_r### = persons within "
            "the radius. INPUT: a point layer (coordinates come from "
            "the GEOMETRY - no X/Y columns needed) or a plain table "
            "(X/Y fields guessed, always overridable). BARRIERS: "
            "point/line/polygon layers, tables or rasters - every "
            "grid cell a feature genuinely crosses/covers is charged "
            "its friction value. Coordinates must be METRIC.")

    def getParameterInfo(self):
        ps = [_p("layer", "Input points (layer) or table",
                 ["GPFeatureLayer", "GPTableView"])]
        _coord_trio(ps)
        ps += [_p("refmode", "How is the reference population "
                  "defined?", "GPString", required=False),
               _p("pop", "Count field - how many people (or guests, "
                  "jobs, dwellings) each row stands for", "Field",
                  required=False),
               _p("catfield", "Type field - the column holding the "
                  "kind of each object (POI type, tenure, country of "
                  "birth...)", "Field", required=False),
               _p("reftable", "Types to INCLUDE in the reference "
                  "population - one per row, picked from the type "
                  "field's own values", "GPValueTable",
                  required=False),
               _p("keepoutside", "Rows whose type is NOT included",
                  "GPString", required=False),
               _p("treatmode", "How is the treatment population "
                  "defined?", "GPString", required=False),
               _p("treatcatfield", "Type field for the groups (often "
                  "the same column as above - choose it here too)",
                  "Field", required=False),
               _p("treattable", "Groups: one row per type - the type, "
                  "and the group name it joins. Rows sharing a group "
                  "name merge.", "GPValueTable", required=False),
               _p("restgroup", "Name a group for every OTHER type "
                  "(optional; for example: other)", "GPString",
                  required=False),
               _p("treat", "Group count fields - one column per "
                  "group, holding how many of that group each row "
                  "stands for (TOTALS, not averages)", "Field",
                  required=False, multiValue=True),
               _p("k", "k values (space-separated, e.g. 200 1600)",
                  "GPString", required=False),
               _p("r", "Radii in metres (e.g. 500 1000)", "GPString",
                  required=False),
               _p("model", "Distance decay", "GPString",
                  required=False),
               _p("halflife", "Decay half-life in metres (one value "
                  "for everybody)", "GPDouble", required=False),
               _p("hlfield", "OR: half-life from a field - each point "
                  "keeps its own bandwidth (estimated median "
                  "distance, group potential...)", "Field",
                  required=False),
               # BACKLOG 140: the instruction used to sit fifteen
               # words in, after an opening clause that reads like a
               # description of a field - and the box directly above
               # IS a field box. John misread it twice, and he wrote
               # the software. Say what to type, first.
               _p("hlfromdist", "OR: self-calibrating - ENTER A k, "
                  "and each point's own Dist_k becomes its half-life "
                  "(a number, not a field; urban form sets the "
                  "bandwidth)", "GPLong", required=False),
               _p("hlbins", "Bandwidth bins (variable half-life "
                  "only; more bins = finer, slower)", "GPLong",
                  required=False),
               # BACKLOG 317. John, session 12: offered only when a
               # user DELIBERATELY picks a model where it matters.
               # Unlike QGIS, Pro can grey a box on the fly, so it is
               # enabled only for expnormal, expsqrt and lognormal.
               _p("calibration", "Your distance is...", "GPString",
                  required=False),
               _p("decayeps", "Decay cutoff - ignore weights below "
                  "this (smaller = wider search = slower; the "
                  "truncation distance is reported in the messages)",
                  "GPDouble", required=False),
               _p("barriertable", "Barriers: one row per point/line/"
                  "polygon layer or table of cells, with the field "
                  "holding its friction", "GPValueTable",
                  required=False),
               _p("barrierrasters", "Barrier rasters (cell value = "
                  "friction); combined with the rows above by the "
                  "same overlap rule", "DERasterDataset",
                  required=False, multiValue=True),
               _p("barrieragg", "Barrier overlap rule (features "
                  "sharing a cell)", "GPString", required=False),
               _p("rasterrole", "The barrier rasters' role (R-57)",
                  "GPString", required=False),

               _p("dem", "Distance ingredient: elevation raster (DEM)",
                  ["DERasterDataset", "GPRasterLayer"],
                  required=False),
               _p("tau", "Effort budgets in rounds (e.g. 3 8)",
                  "GPString", required=False),
               _p("roundtrip", "Round trip (journey home included)",
                  "GPBoolean", required=False),
               _p("existing", "If result fields already exist",
                  "GPString", required=False),
               _p("outmode", "Output", "GPString", required=False),
               _p("outfc", "New feature class (name/path)",
                  "DEFeatureClass", required=False,
                  direction="Output"),
               _p("outtable", "Output table (.csv) - for TABLE inputs",
                  "DEFile", required=False, direction="Output"),
               _p("unit", "Cell size in map units",
                  "GPDouble", required=False),
               _p("selfpot", "Self-potential - the distance to "
                  "what is LOCAL, inside your own cell",
                  "GPString", required=False),
               _p("overshoot", "The ring that crosses k",
                  "GPString", required=False),
               _p("originrule", "Is a place its own neighbour?",
                  "GPString", required=False),
               _p("autoproj", "Auto-project degree data to a suitable "
                  "metric CRS (layers only - the fitting UTM zone is "
                  "computed from the data; input untouched)",
                  "GPBoolean", required=False),
               _p("shortnames", "Allow shortened field names when the "
                  "target is a shapefile (10-character cap; names "
                  "stay collision-free and the mapping is printed)",
                  "GPBoolean", required=False),
               _p("seed", "Seed - used by 'sampled' and by "
                  "permutations; empty draws one and prints it",
                  "GPLong", required=False),
               # BACKLOG 329. LAST IN THE LIST, FIRST IN THE
               # COORDINATES SECTION: Pro places a box by its
               # category and not by its position, and a new
               # parameter inserted mid-list renumbers every
               # parameter after it - which silently rewires a saved
               # ModelBuilder model and any script that calls the
               # tool positionally. New boxes go on the end.
               _TABLECRS(),
               # BACKLOG 553, R-75. On the end, as BACKLOG 329 says a
               # new box must be; its category puts it with the
               # treatment boxes on screen.
               _p("typecount", "Count each typed group as",
                  "GPString", required=False)]
        pm = _byname(ps)
        # BACKLOG 143. This list used to be written out by hand -
        # ("pop", "treat", "catfield") - and treatcatfield was simply
        # missing, so Pro was never told which layer to read its
        # fields from and left it as FREE TEXT. That is not cosmetic:
        # John changed layers and 'fclass', a field of the PREVIOUS
        # layer, survived into the run, because a free-text box is not
        # revalidated when its layer changes and a real picker is.
        # DERIVED, not listed, so a new Field box cannot be forgotten.
        for prm in ps:
            if getattr(prm, "datatype", "") == "Field":
                prm.parameterDependencies = ["layer"]
        for nm, modes in (("refmode", REF_MODES),
                          ("treatmode", TREAT_MODES),
                          ("keepoutside", OUTSIDE_MODES)):
            pm[nm].filter.type = "ValueList"
            pm[nm].filter.list = list(modes)
            pm[nm].value = modes[0]
        pm["reftable"].columns = [["GPString", "Type"]]
        pm["treattable"].columns = [["GPString", "Type"],
                                    ["GPString", "Group name"]]
        for nm, modes in (("refmode", REF_MODES),
                          ("treatmode", TREAT_MODES),
                          ("keepoutside", OUTSIDE_MODES),
                          ("typecount", TYPED_COUNT_MODES)):
            pm[nm].filter.type = "ValueList"
            pm[nm].filter.list = list(modes)
            pm[nm].value = modes[0]
        pm["reftable"].columns = [["GPString", "Type"]]
        pm["treattable"].columns = [["GPString", "Type"],
                                    ["GPString", "Group name"]]
        # v1.17.1: a GPComposite column took ArcGIS Pro down on Run
        # (the value table is serialised even when empty). Only
        # plain, long-supported column types here; rasters get their
        # own parameter below.
        pm["barriertable"].columns = [
            ["GPTableView", "Barrier layer or table"],
            ["Field", "Friction field"],     # dropdown per row
            # BACKLOG 306. OPTIONAL CLASS FIELD. Without it a cell is
            # charged ONCE PER FEATURE, and OSM cuts one street into a
            # new record wherever a tag changes - measured on downtown
            # LA, 3,975 costed features gave cell costs from 1 to 166
            # where the table tops out at 8. With it, each CLASS is
            # charged once, which is John's ruling from 298 and what
            # machine 3's join has done since 1.47.4.
            ["Field", "Class field (optional) - charge each class "
                      "once, not each feature"],
            # v1.66.0, R-57 (BACKLOG 516): THE ROW'S ROLE - ground
            # (what you move on), obstacle (what you cross; adds to the
            # ground) or way (what carries you; the best way wins).
            # Empty: the overlap rule, as before.
            ["GPString", "Role (optional): ground, obstacle or way"]]
        try:                      # a dropdown where Pro offers one
            pm["barriertable"].filters[3].type = "ValueList"
            pm["barriertable"].filters[3].list = _ROLE_CHOICES
        except Exception:         # pragma: no cover - typed is fine
            pass
        pm["rasterrole"].filter.type = "ValueList"
        pm["rasterrole"].filter.list = _ROLE_CHOICES
        pm["rasterrole"].value = _ROLE_CHOICES[0]
        pm["hlfield"].parameterDependencies = ["layer"]
        pm["hlbins"].value = 10
        # v1.17: collapsible sections instead of 29 boxes at once
        SECTION = {
            "coordsrc": "Coordinates", "xfield": "Coordinates",
            "yfield": "Coordinates", "autoproj": "Coordinates",
            "tablecrs": "Coordinates",               # BACKLOG 329
            "k": "Neighbourhood", "r": "Neighbourhood",
            "unit": "Neighbourhood", "selfpot": "Neighbourhood",
            "model": "Neighbourhood",
            "halflife": "Neighbourhood", "hlfield": "Neighbourhood",
            "hlfromdist": "Neighbourhood", "hlbins": "Neighbourhood",
            "calibration": "Neighbourhood",      # BACKLOG 317
            "decayeps": "Neighbourhood",
            # TWO POPULATIONS (v1.22.0, John's design). EquiPop
            # measures one population against another: the REFERENCE
            # population is who is around (the k nearest of these),
            # and the TREATMENT population is what you are counting
            # among them. The result columns have always said so -
            # T_ is the treatment, R_ the ratio of the two - but the
            # dialog spoke of "groups" and "population fields", so
            # the screen and the results used different words.
            # A reference population needs no treatment at all: ask
            # only for Dist_k and you are asking how far away the
            # k nearest are.
            "refmode": "Reference population - who is around",
            "pop": "Reference population - who is around",
            "catfield": "Reference population - who is around",
            "reftable": "Reference population - who is around",
            "keepoutside": "Reference population - who is around",
            "treatmode": "Treatment population - what you measure",
            "treatcatfield": "Treatment population - what you measure",
            "treattable": "Treatment population - what you measure",
            "restgroup": "Treatment population - what you measure",
            "treat": "Treatment population - what you measure",
            "typecount": "Treatment population - what you measure",
            "barriertable": "Barriers and terrain",
            "barrierrasters": "Barriers and terrain",
            "barrieragg": "Barriers and terrain",
            "rasterrole": "Barriers and terrain",
            "dem": "Barriers and terrain", "tau": "Barriers and terrain",
            "roundtrip": "Barriers and terrain",
            "existing": "Output", "outmode": "Output",
            "outfc": "Output", "outtable": "Output",
            "shortnames": "Output", "seed": "Advanced",
            # BACKLOG 99. ANALYTICAL, not plumbing - it moves
            # every k-based number - so it sits with the
            # neighbourhood boxes rather than in Advanced.
            "overshoot": "Neighbourhood",
            # BACKLOG 290. Also Neighbourhood, and NOT Advanced:
            # it decides who is counted.
            "originrule": "Neighbourhood",
        }
        for nm, cat in SECTION.items():
            if nm in pm:
                pm[nm].category = cat
        pm["model"].filter.type = "ValueList"
        # from the ENGINE, so a door can never offer a model that
        # does not exist (v1.28 - the QGIS list had invented two)
        try:
            from equipop.doors.decaynames import choices
            pm["model"].filter.list = choices()
        except Exception:
            pm["model"].filter.list = ["no decay", "negexp"]
        pm["model"].value = "no decay"
        pm["decayeps"].value = 1e-6
        try:
            from equipop.doors.decaynames import CALIBRATION_CHOICES
            pm["calibration"].filter.type = "ValueList"
            pm["calibration"].filter.list = list(CALIBRATION_CHOICES)
            pm["calibration"].value = CALIBRATION_CHOICES[0]
        except Exception:                            # pragma: no cover
            pass
        pm["barrieragg"].filter.type = "ValueList"
        pm["barrieragg"].filter.list = _AGG_CHOICES
        pm["barrieragg"].value = _AGG_CHOICES[0]
        pm["existing"].filter.type = "ValueList"
        pm["existing"].filter.list = KEEP_MODES
        pm["existing"].value = KEEP_MODES[0]
        pm["outmode"].filter.type = "ValueList"
        pm["outmode"].filter.list = ["Append to input",
                                     "New feature class"]
        pm["outmode"].value = "Append to input"
        pm["outtable"].direction = "Output"
        pm["unit"].value = 100.0
        pm["selfpot"].filter.type = "ValueList"
        pm["selfpot"].filter.list = SELFPOT_MODES
        pm["selfpot"].value = SELFPOT_MODES[2]
        # BACKLOG 99. Machine 1 defaults to PROPORTIONAL - the
        # engine default from 1.30, John's ruling - so the box
        # reports what the run will do rather than offering a
        # second opinion on it.
        pm["overshoot"].filter.type = "ValueList"
        pm["overshoot"].filter.list = OVERSHOOT_MODES
        pm["overshoot"].value = OVERSHOOT_MODES[1]
        pm["originrule"].filter.type = "ValueList"
        pm["originrule"].filter.list = ORIGIN_MODES
        pm["originrule"].value = ORIGIN_MODES[0]
        return ps

    def updateParameters(self, parameters):
        pm = _byname(parameters)
        _trio_update(parameters, 0, 1, 2, 3)
        _grey_the_unused_group_route(pm)
        # offer the category field's OWN values in the table's first
        # column, so nothing has to be spelled by hand (v1.17.3)
        cat = _txt(pm, "catfield")
        for field_name, tbl_name in (("catfield", "reftable"),
                                     ("treatcatfield", "treattable")):
            fld = _txt(pm, field_name)
            tbl = pm.get(tbl_name)
            if not fld or tbl is None:
                continue
            vals = _distinct_values(pm["layer"].value, fld)
            try:
                if vals and getattr(tbl, "filters", None):
                    tbl.filters[0].type = "ValueList"
                    tbl.filters[0].list = vals
            except Exception:
                pass
        _clear_stale_fields(parameters, 0, [i for i, p in
                                            enumerate(parameters)
                                            if p.name in
                                            ("pop", "treat",
                                             "catfield")])
        decaying = _decay_model(pm) is not None      # BACKLOG 151
        pm["halflife"].enabled = decaying
        pm["decayeps"].enabled = decaying
        try:
            from equipop.doors.decaynames import calibration_matters
            pm["calibration"].enabled = (
                decaying and calibration_matters(_decay_model(pm)))
        except Exception:                            # pragma: no cover
            pm["calibration"].enabled = decaying
        bar_on = bool(_vt_rows(pm["barriertable"])
                      or _txt(pm, "barrierrasters"))
        pm["barrieragg"].enabled = bar_on
        ing = bar_on or bool(_txt(pm, "dem"))
        pm["tau"].enabled = ing
        pm["roundtrip"].enabled = ing
        pm["outfc"].enabled = _txt(pm, "outmode") == "New feature class"
        return

    def updateMessages(self, parameters):
        pm = _byname(parameters)
        idx = {p.name: i for i, p in enumerate(parameters)}
        _shared_messages(parameters, 0, 1, 2, 3, idx["outtable"],
                         idx["autoproj"])
        # BACKLOG 305, rewritten for 378 in v1.53.2. Both boxes are
        # declared optional and they are - EITHER will do, and a
        # radius-only run is a perfectly good question. What is not
        # optional is having one of them. The rule, the wording and
        # the whitespace handling now come from one place, because
        # this door had them and the other three did not.
        _k_or_r_message(pm)
        # BACKLOG 486: in the dialog, on the box itself, before Run
        for name, text in _decay_blocked(pm).items():
            pm[name].setErrorMessage(text)
        target = (_txt(pm, "outfc")
                  if _txt(pm, "outmode").startswith("New")
                  and _txt(pm, "outfc")
                  else _catalog_of(pm["layer"].value))
        nulls = _shapefile_cannot_hold_nulls(
            target, _txt(pm, "keepoutside"))          # BACKLOG 147
        if nulls:
            pm["keepoutside"].setErrorMessage(nulls)
        if not _flag(pm, "shortnames"):
            txt = _refuse_shp_overflow(target, _predict_result_fields(
                "counts", _txt(pm, "k"), _txt(pm, "r"), _txt(pm, "tau"),
                [f for f in _txt(pm, "treat").split(";") if f], [], [],
                bool(_txt(pm, "halflife")
                     and _txt(pm, "model", "no decay") != "no decay"),
                bool(_vt_rows(pm["barriertable"])
                     or _txt(pm, "barrierrasters")
                     or _txt(pm, "dem"))))
            if txt:
                pm["outmode"].setErrorMessage(
                    txt + " Or tick 'Allow shortened field names'.")
        return

    def execute(self, parameters, messages):
        pm = _byname(parameters)
        _guard_rungs(pm, messages, "counts")     # BACKLOG 138 / 146
        model = _decay_model(pm)            # BACKLOG 151
        decaying = model is not None
        blocked = _decay_blocked(pm)             # BACKLOG 486
        if blocked:
            raise arcpy.ExecuteError(" ".join(blocked.values())
                                     if len(blocked) == 1 else
                                     "\n".join(blocked.values()))
        _run_tool("counts", pm["layer"].value, messages,
                  coord_source=_txt(pm, "coordsrc") or None,
                  x_field=_txt(pm, "xfield") or None,
                  y_field=_txt(pm, "yfield") or None,
                  weight_field=_txt(pm, "pop") or None,
                  treat_fields=[f for f in _txt(pm, "treat").split(";")
                                if f],
                  k_text=_txt(pm, "k"), r_text=_txt(pm, "r"),
                  half_life=(_num(pm, "halflife", 0.0) or 0.0)
                  if decaying else 0.0,
                  decay_model=model if decaying else "negexp",
                  decay_calibration=_calibration(pm),
                  decay_eps=_num(pm, "decayeps", 1e-6) or 1e-6,
                  half_life_field=_txt(pm, "hlfield") or None,
                  half_life_from_dist=_num(pm, "hlfromdist") or None,
                  decay_bins=int(_num(pm, "hlbins", 10)),  # 116
                  seed=_num(pm, "seed"),
                  ref_mode=_mode(pm, "refmode", REF_MODES),
                  treat_mode=_mode(pm, "treatmode", TREAT_MODES),
                  # BACKLOG 462: the type boxes the rungs read, only
                  **_live_boxes(pm, "counts"),
                  barrier_rows=(_vt_rows(pm["barriertable"])
                                + [[r, None, None,
                                    _txt(pm, "rasterrole")]
                                   for r in
                                   (_txt(pm, "barrierrasters")
                                    .split(";")) if r.strip()]),
                  barrier_agg=_txt(pm, "barrieragg"),
                  extra_dem=_ref(pm["dem"].value) or None,
                  tau_text=_txt(pm, "tau"),
                  roundtrip=_flag(pm, "roundtrip"),
                  existing=_txt(pm, "existing", "Overwrite"),
                  out_mode=_txt(pm, "outmode", "Append to input"),
                  out_fc=_txt(pm, "outfc") or None,
                  out_table=_txt(pm, "outtable") or None,
                  unit=_num(pm, "unit", 100.0),   # BACKLOG 116
                  # no `or 100.0`: a zero must be refused, not
                  # replaced. _run_tool validates it.
                  self_potential=SELFPOT_VALUES[
                      _mode(pm, "selfpot", SELFPOT_MODES)],
                  # BACKLOG 99. Passed EXPLICITLY, never left
                  # to the engine default: a door that names
                  # no mode cannot be measured against an
                  # answer key pinned to one.
                  overshoot=OVERSHOOT_VALUES[
                      _mode(pm, "overshoot", OVERSHOOT_MODES)],
                  originrule=ORIGIN_VALUES[
                      _mode(pm, "originrule", ORIGIN_MODES)],
                  auto_project=_flag(pm, "autoproj"),
                  table_crs=_sr_of(pm.get("tablecrs")),   # 329
                  short_names=_flag(pm, "shortnames"))


class ValueStatistics:
    def __init__(self):
        self.label = "2. Value Statistics (numeric fields among the k nearest)"
        self.category = "B. Statistics"  # BACKLOG 517
        self.description = (
            "Selectable statistics of TREATMENT fields (income, "
            "rent, age...) among the k nearest members of the "
            "REFERENCE population around every point. "
            "Tick the measures you want - only those are calculated. "
            "COUNT FIELD: if each point stands for several (people, "
            "jobs, dwellings), k counts those and every statistic "
            "weights by them, fractions included. Output "
            "columns like Mean_<f>_k, Med_<f>_k, P90_<f>_k, plus "
            "Nv_<f>_k = how many neighbours had a usable value (the "
            "honesty column). MLD, Theil and the variance can be "
            "split BETWEEN and "
            "WITHIN the groups of a field: MLDb_ / MLDw_ / MLDsh_ "
            "(the between-group share; Varb_ / Varw_ / Varsh_ for the "
            "variance, the one to use when a value can be zero or "
            "negative), with Ng_, NgMin_ and NgN_ "
            "saying how many groups were present, the smallest, and "
            "how many people the split covers. Input: "
            "point layer (geometry) or plain table (X/Y guessed, "
            "overridable).")

    def getParameterInfo(self):
        ps = [_p("layer", "Input points (layer) or table",
                 ["GPFeatureLayer", "GPTableView"])]
        _coord_trio(ps)
        # v1.29.2: machine 1's ladder, in machine 1's words. The
        # REFERENCE side only (John's ruling) - machine 2's treatment
        # is a set of numbers, so there is nothing to choose there.
        ps += [_p("refmode", "How is the reference population "
                  "defined?", "GPString", required=False),
               _p("pop", "Count field - how many each row stands for "
                  "(empty = one each); k is measured against this",
                  "Field", required=False),
               _p("catfield", "Type field - the column holding the "
                  "kind of each object (POI type, tenure, country of "
                  "birth...)", "Field", required=False),
               _p("reftable", "Types to INCLUDE in the reference "
                  "population - one per row, picked from the type "
                  "field's own values", "GPValueTable",
                  required=False),
               _p("keepoutside", "Rows whose type is NOT included",
                  "GPString", required=False),
               _p("values", "Treatment values - the numeric fields to "
                  "measure (e.g. income, rent, age)", "Field",
                  multiValue=True),
               _p("measures", "Measures to calculate (none ticked = "
                  "mean, median, gini)", "GPString",
                  multiValue=True, required=False),
               _p("pcts", "Percentiles (plain numbers, e.g. 10 25 75 "
                  "90)", "GPString", required=False),
               # v1.55.0, BACKLOG 405
               _p("decompose", "Split MLD / Theil / variance BETWEEN "
                  "and WITHIN the groups of this field (born abroad, "
                  "parental education) - optional", "Field",
                  required=False),
               _p("mingroup", "Smallest group, in people, for the "
                  "split to be reported", "GPDouble", required=False),
               _p("k", "k values", "GPString"),
               _p("r", "Radii in metres", "GPString", required=False),
               _p("existing", "If result fields already exist",
                  "GPString", required=False),
               _p("outmode", "Output", "GPString", required=False),
               _p("outfc", "New feature class (name/path - use a "
                  "file geodatabase for unlimited field names)",
                  "DEFeatureClass", required=False,
                  direction="Output"),
               _p("outtable", "Output table (.csv) - for TABLE inputs",
                  "DEFile", required=False, direction="Output"),
               _p("unit", "Cell size in map units",
                  "GPDouble", required=False),
               _p("selfpot", "Self-potential - the distance to "
                  "what is LOCAL, inside your own cell",
                  "GPString", required=False),
               _p("overshoot", "The ring that crosses k",
                  "GPString", required=False),
               _p("originrule", "Is a place its own neighbour?",
                  "GPString", required=False),
               _p("autoproj", "Auto-project degree data to a suitable "
                  "metric CRS (layers only - the fitting UTM zone is "
                  "computed from the data; input untouched)",
                  "GPBoolean", required=False),
               _p("shortnames", "Allow shortened field names when the "
                  "target is a shapefile (10-character cap; names "
                  "stay collision-free and the mapping is printed)",
                  "GPBoolean", required=False),
               _p("seed", "Seed - used by 'sampled' and by "
                  "permutations; empty draws one and prints it",
                  "GPLong", required=False),
               _TABLECRS()]                          # BACKLOG 329
        # v1.29.2: BY NAME. This block still counted boxes off by
        # position after 1.29.0 converted the rest of machine 2, and
        # the ladder above inserts four of them - which would have
        # moved the measures list onto the percentiles box, silently.
        pm2 = _byname(ps)
        # BACKLOG 143. This list used to be written out by hand -
        # ("pop", "treat", "catfield") - and treatcatfield was simply
        # missing, so Pro was never told which layer to read its
        # fields from and left it as FREE TEXT. That is not cosmetic:
        # John changed layers and 'fclass', a field of the PREVIOUS
        # layer, survived into the run, because a free-text box is not
        # revalidated when its layer changes and a real picker is.
        # DERIVED, not listed, so a new Field box cannot be forgotten.
        for prm in ps:
            if getattr(prm, "datatype", "") == "Field":
                prm.parameterDependencies = ["layer"]
        pm2["measures"].filter.type = "ValueList"
        pm2["measures"].filter.list = _MEASURES
        pm2["measures"].value = "mean;median;gini"
        pm2["pcts"].value = "10 25 75 90"
        pm2["mingroup"].value = 30.0             # John's ruling, 405
        for nm, modes in (("refmode", REF_MODES),
                          ("keepoutside", OUTSIDE_MODES)):
            pm2[nm].filter.type = "ValueList"
            pm2[nm].filter.list = list(modes)
            pm2[nm].value = modes[0]
        pm2["reftable"].columns = [["GPString", "Type"]]
        for nm, cat in {"coordsrc": "Coordinates",
                        "xfield": "Coordinates",
                        "yfield": "Coordinates",
                        "autoproj": "Coordinates",
                        "tablecrs": "Coordinates",   # BACKLOG 329
                        "k": "Neighbourhood", "r": "Neighbourhood",
                        "unit": "Neighbourhood",
                        "selfpot": "Neighbourhood",
                        "refmode": "Reference population - who is around",
                        "pop": "Reference population - who is around",
                        "catfield": "Reference population - who is around",
                        "reftable": "Reference population - who is around",
                        "keepoutside": "Reference population - who is around",
                        "values": "Treatment values - what you measure",
                        "measures": "Treatment values - what you measure",
                        "pcts": "Treatment values - what you measure",
                        "decompose": "Treatment values - what you measure",
                        "mingroup": "Treatment values - what you measure",
                        "existing": "Output", "outmode": "Output",
                        "outfc": "Output", "outtable": "Output",
                        "shortnames": "Output",
                        "overshoot": "Neighbourhood",
            # BACKLOG 290. Also Neighbourhood, and NOT Advanced:
            # it decides who is counted.
            "originrule": "Neighbourhood",
                        "seed": "Advanced"}.items():
            if nm in pm2:
                pm2[nm].category = cat
        # v1.17: no preset value on the measures list - Pro merged the
        # default with new ticks, so unticking mean/median/gini did
        # not take effect (field finding). Empty now MEANS the
        # default trio, stated in the label.
        pm2["measures"].value = None
        pm2["existing"].filter.type = "ValueList"
        # BACKLOG 316: the SAME list as machine 1, from one place. A
        # box the two machines word differently is this project's
        # oldest failure.
        pm2["existing"].filter.list = KEEP_MODES
        pm2["existing"].value = KEEP_MODES[0]
        pm2["outmode"].filter.type = "ValueList"
        pm2["outmode"].filter.list = ["Append to input",
                                      "New feature class"]
        pm2["outmode"].value = "Append to input"
        pm2["outtable"].direction = "Output"
        pm2["unit"].value = 100.0
        pm2["selfpot"].filter.type = "ValueList"
        pm2["selfpot"].filter.list = SELFPOT_MODES
        pm2["selfpot"].value = SELFPOT_MODES[2]
        # BACKLOG 99 / 118. Proportional, as in machine 1: since
        # 1.31 value statistics are weighted, so a fraction of a
        # cell counts as that fraction of its people. (Until 1.31
        # this box defaulted to `whole` and the core refused
        # proportional here.)
        pm2["overshoot"].filter.type = "ValueList"
        pm2["overshoot"].filter.list = OVERSHOOT_MODES
        pm2["overshoot"].value = OVERSHOOT_MODES[1]
        pm2["originrule"].filter.type = "ValueList"
        pm2["originrule"].filter.list = ORIGIN_MODES
        pm2["originrule"].value = ORIGIN_MODES[0]
        return ps

    def updateParameters(self, parameters):
        # v1.29: by NAME, like machine 1 since 1.16.6. The ladder that
        # is coming inserts boxes in the MIDDLE of this list, which
        # would have shifted every index after it - silently, since a
        # wrong-but-valid box reads as a successful run.
        pm = _byname(parameters)
        _trio_update(parameters, 0, 1, 2, 3)
        _clear_stale_fields(parameters, 0, [i for i, p in
                                            enumerate(parameters)
                                            if p.name in
                                            ("pop", "values",
                                             "decompose")])
        chosen = _txt(pm, "measures").lower()
        pm["pcts"].enabled = "percentiles" in chosen
        pm["mingroup"].enabled = bool(_txt(pm, "decompose"))   # 405
        pm["outfc"].enabled = (_txt(pm, "outmode")
                               == "New feature class")
        return

    def updateMessages(self, parameters):
        pm = _byname(parameters)
        idx = {p.name: i for i, p in enumerate(parameters)}
        _shared_messages(parameters, 0, 1, 2, 3, idx["outtable"],
                         idx["autoproj"])
        # BACKLOG 378, v1.53.2. THE LINE THIS DOOR NEVER HAD. k is
        # declared Required here, which Pro satisfies with any value
        # including a single space, so a blank-looking box reached the
        # engine and answered with "give k_values and/or r_values" -
        # words naming engine arguments, from a dialog that had said
        # nothing was wrong. John, 7 October 2026.
        _k_or_r_message(pm)
        target = (_txt(pm, "outfc")
                  if _txt(pm, "outmode").startswith("New")
                  and _txt(pm, "outfc")
                  else _catalog_of(pm["layer"].value))
        wanted = []
        for mtxt in [m.strip("' ") for m in
                     _txt(pm, "measures").split(";") if m]:
            ml = mtxt.lower()
            if ml == "percentiles":
                wanted += [f"p{q}" for q in
                           _txt(pm, "pcts").replace(",", " ").split()]
            elif ml:
                wanted.append(_MEASURE_KEY.get(ml, ml))
        if not _flag(pm, "shortnames"):
            txt = _refuse_shp_overflow(target, _predict_result_fields(
                "stats", _txt(pm, "k"), _txt(pm, "r"), "", [],
                [f for f in _txt(pm, "values").split(";") if f],
                wanted or ["mean", "median", "gini"], False, False,
                decomposing=bool(_txt(pm, "decompose"))))
            if txt:
                pm["outmode"].setErrorMessage(txt + " Or tick "
                                              "'Allow shortened "
                                              "field names'.")
        return

    def execute(self, parameters, messages):
        pm = _byname(parameters)
        _guard_rungs(pm, messages, "stats")      # BACKLOG 138 / 146
        _run_tool("stats", pm["layer"].value, messages,
                  coord_source=_txt(pm, "coordsrc") or None,
                  x_field=_txt(pm, "xfield") or None,
                  y_field=_txt(pm, "yfield") or None,
                  weight_field=_txt(pm, "pop") or None,
                  ref_mode=_mode(pm, "refmode", REF_MODES),
                  # BACKLOG 462: the type boxes the rungs read, only
                  **_live_boxes(pm, "stats"),
                  value_fields=[f for f in
                                _txt(pm, "values").split(";") if f],
                  stats_list=[m.strip("' ") for m in
                              _txt(pm, "measures").split(";")
                              if m.strip("' ")],
                  pct_text=_txt(pm, "pcts"),
                  # BACKLOG 405. An empty minimum is the default, not
                  # zero: zero means "no minimum", a real choice.
                  decompose_field=_txt(pm, "decompose") or None,
                  min_group=_num(pm, "mingroup", None),
                  k_text=_txt(pm, "k"), r_text=_txt(pm, "r"),
                  existing=_txt(pm, "existing") or "Overwrite",
                  out_mode=_txt(pm, "outmode") or "Append to input",
                  out_fc=_txt(pm, "outfc") or None,
                  out_table=_txt(pm, "outtable") or None,
                  unit=_num(pm, "unit", 100.0),   # BACKLOG 116
                  # no `or 100.0`: a zero must be refused, not
                  # replaced. _run_tool validates it.
                  self_potential=SELFPOT_VALUES[
                      _mode(pm, "selfpot", SELFPOT_MODES)],
                  # BACKLOG 99. Passed EXPLICITLY, never left
                  # to the engine default: a door that names
                  # no mode cannot be measured against an
                  # answer key pinned to one.
                  overshoot=OVERSHOOT_VALUES[
                      _mode(pm, "overshoot", OVERSHOOT_MODES)],
                  originrule=ORIGIN_VALUES[
                      _mode(pm, "originrule", ORIGIN_MODES)],
                  seed=_num(pm, "seed"),
                  auto_project=_flag(pm, "autoproj"),
                  table_crs=_sr_of(pm.get("tablecrs")),   # 329
                  short_names=_flag(pm, "shortnames"))


# BACKLOG 535: every tool runs inside its running note - see _run_note.
for _tool in Toolbox().all_tools:
    _noted(_tool)
