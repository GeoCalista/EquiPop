"""
files.py - the MCP server's reading and writing (BACKLOG 522, R-63).

Everything that touches the person's disk is here, under three rules:

  * LOOK WITHOUT ROWS. A file or folder is described - layers,
    columns, how many rows, the coordinate system, the extent, and per
    numeric column how many are missing, how many distinct values, the
    mean, the median and the 10th and 90th percentiles. No row and no
    single value of a person leaves this module unless the server was
    started with --rows (and then only through peek(), a handful).
  * NEW FILES ONLY. A result is written next to its input under a new
    name; a name that exists gets a number. Nothing is overwritten,
    nothing is deleted.
  * NAMED FILES ONLY. The server opens the file or folder it is given
    and nothing beside it.
  * THE SERVER'S OWN WORDS ONLY (BACKLOG 568). What a reader or the
    engine printed, and what it said when it stopped, can name single
    values. Those words are written to a text file next to the result
    (keep_words) and never returned; what is returned is made in
    words.py.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

from .words import Refusal

TABLE = (".csv", ".tsv", ".txt", ".xlsx", ".xls", ".parquet", ".sav",
         ".dta", ".dbf")
VECTOR = (".gpkg", ".shp", ".geojson", ".fgb", ".json")
RASTER = (".tif", ".tiff", ".vrt", ".img", ".asc")
ARCHIVE = (".zip", ".7z", ".rar", ".tar", ".gz", ".tgz")

PEEK_MAX = 20
#: R-63 (amended 528): below this many values a summary IS the rows,
#: so no statistics and no extent are returned
MIN_ROWS = 10

_ALLOWED: list[Path] | None = None
#: what --allow carried that could not be a folder (BACKLOG 531):
#: equipop_tools reports it, since the server cannot speak at start
IGNORED: list[str] = []


def set_allowed(roots) -> list[Path]:
    """The folders this server may open (R-63, 528). None: the home
    folder. Set once, from --allow, the environment or the bundle's
    own setting - never from a tool call.

    An entry that is not a folder's absolute path is ignored, not
    resolved against the server's working directory: John's Claude
    Desktop handed the bundle's default `${HOME}` over unexpanded, and
    the server then "allowed" .../Claude Extensions/.../${HOME} and
    refused every file on the computer (BACKLOG 531). Ignored entries
    are kept in IGNORED.

    WITH NONE LEFT, NOTHING (BACKLOG 539, the review of 1.69.0.dev7):
    the home folder is R-63's answer when NO folder is given - an
    unusable list fell back to it too, which is wider than anything
    asked for. The one exception is the one-click install's own
    untouched default, an unexpanded ${HOME} alone, which IS the home
    folder."""
    global _ALLOWED
    IGNORED.clear()
    if roots is None:
        _ALLOWED = None
        return allowed()
    keep, given = [], []
    if not any(str(r).strip() for r in roots):
        # BACKLOG 544: the switch with no folder after it is folders
        # given and none usable - nothing - not "none given"
        _ALLOWED = []
        return allowed()
    for r in roots:
        text = str(r).strip()
        if not text:
            continue
        given.append(text)
        if "${" in text or not Path(os.path.expanduser(text)).is_absolute():
            IGNORED.append(text)
            continue
        keep.append(Path(os.path.expanduser(text)).resolve())
    if keep:
        _ALLOWED = keep
    elif all(t == "${HOME}" for t in given):
        _ALLOWED = None                 # the install's untouched default
    else:
        _ALLOWED = []                   # given, and none usable
    return allowed()


def allowed() -> list[Path]:
    """The folders this server may open: [] when it was given folders
    and none of them was usable (BACKLOG 539)."""
    if _ALLOWED is None:
        return [Path.home().resolve()]
    return list(_ALLOWED)


def _inside(p: Path, roots) -> bool:
    return any(p == r or r in p.parents for r in roots)


def _say_into(bag: list):
    def say(*a, **k):
        bag.append(" ".join(str(x) for x in a))
    return say


def check_path(path, what="file") -> Path:
    """An absolute, existing path, or a sentence."""
    if path is None or not str(path).strip():
        raise Refusal("no_path", f"Give the {what} - its full path on "
                      "this computer.")
    p = Path(os.path.expanduser(str(path).strip().strip('"')))
    if not p.exists():
        raise Refusal("no_such_file",
                      f"There is no {what} at {p}. Check the path; "
                      "the server opens only the file it is given.")
    p = p.resolve()
    roots = allowed()
    if not roots:
        raise Refusal(
            "no_folder_allowed",
            "This server opens no folder: "
            + ("the folders it was started with - " + ", ".join(IGNORED)
               + " - are not a folder's full path"
               if IGNORED else
               "it was started with --allow and no folder after it - "
               "or every folder was removed from the one-click "
               "install's settings")
            + ", so nothing can be opened (R-63). Set the folders in "
            "the one-click install's settings to a folder's full path, "
            "or start the server with equipop mcp --allow FOLDER, and "
            "start it again.")
    if not _inside(p, roots):
        raise Refusal(
            "outside_allowed_folders",
            f"{p} is outside the folders this server may open: "
            + ", ".join(str(r) for r in roots)
            + ". The person at the keyboard chooses those folders when "
            "the server starts (equipop mcp --allow FOLDER, or the "
            "setting of the one-click install); a tool call cannot "
            "widen them (R-63).")
    return p


def kind_of(p: Path) -> str:
    if p.is_dir():
        return "folder"
    ext = p.suffix.lower()
    if ext in RASTER:
        return "raster"
    if ext in VECTOR:
        return "vector"
    if ext in TABLE:
        return "table"
    if ext in ARCHIVE:
        return "archive"
    return "other"


ARCHIVE_SENTENCE = ("Archives are not opened by the server: unpacking "
                    "one writes files next to it, and a look must change "
                    "nothing (R-63). Unzip it yourself and name the layer "
                    "or table inside.")


# ------------------------------------------------------------- look
def _column_summary(s: pd.Series) -> dict:
    """A column as it may leave: its name and type and how many values
    are missing, at any size; and from ten values on, how many distinct
    values it has and - if it holds numbers - the mean, the median and
    the 10th and 90th percentiles.

    BACKLOG 568: the distinct count has the floor too. Of two rows,
    "distinct: 1" says the two people have the same income; it is a
    statistic of the values like the others."""
    out = {"name": str(s.name), "type": str(s.dtype),
           "missing": int(s.isna().sum())}
    few = (f"fewer than {MIN_ROWS} values: no statistics, a summary of "
           "so few would be the rows (R-63)")
    if pd.api.types.is_numeric_dtype(s) and not \
            pd.api.types.is_bool_dtype(s):
        v = pd.to_numeric(s, errors="coerce").to_numpy(float)
        ok = np.isfinite(v)
        if int(ok.sum()) >= MIN_ROWS:
            out["distinct"] = int(len(np.unique(v[ok])))
            out["mean"] = float(np.mean(v[ok]))
            out["median"] = float(np.median(v[ok]))
            out["p10"] = float(np.percentile(v[ok], 10))
            out["p90"] = float(np.percentile(v[ok], 90))
        else:
            out["note"] = few
    elif int(s.notna().sum()) >= MIN_ROWS:
        out["distinct"] = int(s.nunique(dropna=True))
    else:
        out["note"] = few
    return out


def _frame_summary(df: pd.DataFrame, context: str) -> dict:
    from ..io import guess_xy_fields
    fx, fy, degrees = guess_xy_fields(list(df.columns), context)
    out = {"rows": int(len(df)),
           "columns": [_column_summary(df[c]) for c in df.columns]}
    if fx and fy:
        x = pd.to_numeric(df[fx], errors="coerce")
        y = pd.to_numeric(df[fy], errors="coerce")
        out["x_field"], out["y_field"] = str(fx), str(fy)
        out["looks_like_degrees"] = bool(degrees)
        both = x.notna() & y.notna()
        if int(both.sum()) >= MIN_ROWS:
            out["extent"] = [float(x.min()), float(y.min()),
                             float(x.max()), float(y.max())]
        elif both.any():
            out["extent"] = None
            out["extent_note"] = (f"fewer than {MIN_ROWS} points: no "
                                  "extent, it would be their coordinates "
                                  "(R-63)")
    else:
        out["x_field"] = out["y_field"] = None
        out["note"] = ("No coordinate pair was recognised among the "
                       "columns; name the x and y fields when running a "
                       "tool.")
    return out


def look(path, layer: str | None = None) -> dict:
    """Describe a file or a folder without returning any row."""
    p = check_path(path, "file or folder")
    kind = kind_of(p)
    out = {"path": str(p), "kind": kind}
    said: list = []
    if kind == "folder":
        files = []
        for q in sorted(p.iterdir()):
            try:
                size = q.stat().st_size if q.is_file() else None
            except OSError:
                size = None
            files.append({"name": q.name, "kind": kind_of(q),
                          "bytes": size})
        out["files"] = files
        try:
            from ..doors.inventory import inventory
            inv = inventory(str(p), say=_say_into(said), deep=False,
                            write=False)
            out["inventory"] = {k: v for k, v in inv.items()
                                if k in ("files", "lattices", "warnings")}
            # BACKLOG 568: the floor of ten holds here too. A layer of
            # three points was refused its extent when looked at by
            # name and given it - "bounds", the three points' corners -
            # when its FOLDER was looked at.
            for f in out["inventory"].get("files") or []:
                n = f.get("features")
                if f.get("kind") == "vector" and f.get("bounds") is not \
                        None and n is not None and int(n) < MIN_ROWS:
                    f["bounds"] = None
                    f["bounds_note"] = (f"fewer than {MIN_ROWS} features: "
                                        "no extent (R-63)")
        except Exception as exc:            # pragma: no cover
            # the reason can quote a file, so only its kind is said
            out["note"] = ("The folder's GIS files were not read (a "
                           f"{type(exc).__name__}); look at them one by "
                           "one.")
        return out
    if kind == "raster":
        try:
            import rasterio
        except ImportError:
            out["note"] = ("rasterio is not installed, so the raster "
                           "was not opened: pip install rasterio")
            return out
        with rasterio.open(p) as src:
            out.update({
                "bands": int(src.count),
                "width": int(src.width), "height": int(src.height),
                "pixel": [float(src.transform.a),
                          float(-src.transform.e)],
                "crs": str(src.crs) if src.crs else None,
                "geographic": bool(src.crs.is_geographic)
                if src.crs else None,
                "extent": [float(v) for v in src.bounds],
                "nodata": [None if v is None else float(v)
                           for v in src.nodatavals],
                "dtype": str(src.dtypes[0])})
        return out
    if kind == "vector":
        try:
            import pyogrio
            layers = [str(l[0]) for l in pyogrio.list_layers(str(p))]
        except Exception:
            layers = []
        if layers:
            out["layers"] = layers
            if layer and layer not in layers:
                raise Refusal("not_a_layer",
                              f'"{layer}" is not a layer of {p.name}; '
                              "its layers are: " + ", ".join(layers))
            use = layer or layers[0]
            info = pyogrio.read_info(str(p), layer=use)
            out["layer"] = use
            out["crs"] = str(info.get("crs")) if info.get("crs") else None
            out["geometry"] = info.get("geometry_type")
            out["rows"] = int(info.get("features") or 0)
            raw = info.get("fields")
            out["columns"] = [] if raw is None else [str(x) for x in raw]
            if info.get("total_bounds") is not None:
                if out["rows"] >= MIN_ROWS:
                    out["extent"] = [float(v) for v in info["total_bounds"]]
                else:
                    out["extent"] = None
                    out["extent_note"] = (f"fewer than {MIN_ROWS} "
                                          "features: no extent (R-63)")
            if len(layers) > 1 and not layer:
                out["note"] = (f"{p.name} holds {len(layers)} layers; "
                               f'"{use}" is described. Name another '
                               "with layer=.")
            return out
    if kind in ("table", "vector"):
        df, meta = read_points(p, layer=layer, need_xy=False, said=said)
        out.update(_frame_summary(df, p.name))
        out.update(meta)
        # BACKLOG 568: what the reader printed is not returned - and a
        # look writes nothing, so it is not kept either
        return out
    if kind == "archive":
        out["note"] = ARCHIVE_SENTENCE
        return out
    out["note"] = ("Not a file EquiPop reads. Tables: csv, tsv, xlsx, "
                   "parquet, dta, sav, dbf. Layers: gpkg, shp, geojson, "
                   "fgb. Rasters: tif, vrt, img, asc.")
    return out


# ------------------------------------------------------------- read
def read_points(path, layer: str | None = None, x_field: str | None = None,
                y_field: str | None = None, need_xy: bool = True,
                project: bool = False, said: list | None = None,
                any_unit: bool = False, hint: str = ""):
    """A table of points -> (DataFrame with x and y, meta).

    meta: crs_epsg (a layer's), crs (the layer's whole system as
    pyproj reads it - "EPSG:3006", or the WKT of a system with no EPSG
    number), unit ("metres", "degrees" or None), x_field, y_field, and
    `projected` when degrees were projected to UTM metres because
    project=True (the Stata door's rule: never silently).

    A LAYER'S OWN SYSTEM DECIDES (BACKLOG 539): whether it is in
    degrees, its unit, and where its points are; only a table with no
    system is judged by its column names and values.

    any_unit : read degrees, feet or any unit as they are and say which
               in meta["unit"] - for a tool that needs no metres, as
               H3 hexagons do (BACKLOG 537); nothing is refused or
               projected then
    hint     : a sentence added to the refusal of degrees or another
               unit - the tool's own other way, such as H3
    """
    from ..io import read_table
    p = check_path(path, "points file")
    if p.is_dir():
        raise Refusal("is_a_folder",
                      f"{p} is a folder; give the points FILE in it.")
    if kind_of(p) == "archive":
        raise Refusal("archive", f"{p.name}: " + ARCHIVE_SENTENCE)
    bag = said if said is not None else []
    import contextlib
    import io as _io
    kw = {}
    if layer:
        kw["layer"] = layer
    buf = _io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            df = read_table(str(p), **kw)
    except ImportError as exc:
        # names a package to install, nothing from the file
        raise Refusal("needs_a_package", str(exc))
    except Exception as exc:
        # BACKLOG 568: a reader's own sentence quotes the file ("could
        # not convert string to float: ..."), so it does not leave
        raise Refusal(
            "cannot_read",
            f"{p.name} could not be read as a table or a layer (a "
            f"{type(exc).__name__}). Ask the person to open it in a "
            "spreadsheet or a GIS and check it, or to save it again as "
            "csv or GeoPackage.",
            local=f"{type(exc).__name__}: {exc}")
    finally:
        # what the reader printed stays on this computer
        bag.extend(l for l in buf.getvalue().splitlines() if l.strip())
    meta = {"crs_epsg": df.attrs.get("crs_epsg")}
    wkt = df.attrs.get("crs_wkt")
    meta["crs"] = (f"EPSG:{int(meta['crs_epsg'])}" if meta["crs_epsg"]
                   else (wkt or None))
    if not need_xy:
        return df, meta
    if x_field or y_field:
        if not (x_field and y_field):
            raise Refusal("x_and_y", "Give both the x field and the y "
                          "field, or neither.")
        for f in (x_field, y_field):
            if f not in df.columns:
                raise Refusal(
                    "not_a_column",
                    f'"{f}" is not a column of {p.name}. Its columns: '
                    + ", ".join(map(str, df.columns)), field=str(f))
        df = df.rename(columns={x_field: "x", y_field: "y"})
        degrees_named = False
    else:
        from ..io import guess_xy_fields
        fx, fy, degrees_named = guess_xy_fields(list(df.columns), p.name)
        if not (fx and fy):
            raise Refusal(
                "no_coordinate_fields",
                f"No coordinate pair was recognised in {p.name}; name "
                "the x field and the y field. Its columns: "
                + ", ".join(map(str, df.columns)))
        if (fx, fy) != ("x", "y"):
            df = df.rename(columns={fx: "x", fy: "y"})
        x_field, y_field = fx, fy
    df["x"] = pd.to_numeric(df["x"], errors="coerce")
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    meta.update({"x_field": str(x_field), "y_field": str(y_field)})
    # degrees: a layer's system says so; a table's names or values
    geographic = False
    epsg = meta["crs_epsg"]
    system = _system(meta["crs"])
    label = (f"EPSG:{int(epsg)}" if epsg
             else (system.name if system is not None else "its system"))
    if system is not None:
        geographic = bool(system.is_geographic)
    elif epsg:                          # pragma: no cover
        geographic = False
    elif degrees_named:
        geographic = True
    else:
        from ..utm import looks_like_degrees
        ok = df["x"].notna() & df["y"].notna()
        geographic = bool(ok.any() and looks_like_degrees(
            df.loc[ok, "x"].to_numpy(float), df.loc[ok, "y"].to_numpy(float)))
    more = f" {hint.strip()}" if hint and hint.strip() else ""
    if geographic and any_unit:
        meta["unit"] = "degrees"
        return df, meta
    if geographic:
        if not project:
            raise Refusal(
                "degrees",
                f"The coordinates of {p.name} are in DEGREES (longitude "
                "and latitude). Distances in degrees are not distances. "
                "Either give a file saved in metres, or run again with "
                "project=true to place the points in UTM metres for this "
                "run - the run then says which zone it used." + more)
        from ..stata_bridge import project_for_stata
        ok = df["x"].notna() & df["y"].notna()
        lon = df.loc[ok, "x"].to_numpy(float)
        lat = df.loc[ok, "y"].to_numpy(float)
        datum = ""
        if system is not None and system.to_epsg() != 4326:
            # BACKLOG 539 (F03): degrees in another datum - RT 90's,
            # ED50's - are moved to WGS 84 first, by their own system,
            # as an areas file is; read as WGS 84 they landed some
            # 80-200 m away near Stockholm
            from pyproj import Transformer
            lon, lat = Transformer.from_crs(
                system, 4326, always_xy=True).transform(lon, lat)
            datum = f"{p.name} was in {system.name} ({label}); "
        e, n, code, sentence = project_for_stata(lon, lat)
        df.loc[ok, "x"], df.loc[ok, "y"] = e, n
        sentence = datum + sentence
        # the server says this itself, from meta["projected"]: the
        # sentence names a coordinate system and the file, no value
        meta.update({"crs_epsg": int(code), "crs": f"EPSG:{int(code)}",
                     "unit": "metres", "projected": sentence})
    else:
        meta["unit"] = ("metres" if system is not None or epsg
                        or not degrees_named else None)
        if system is not None:
            try:
                name = system.axis_info[0].unit_name
                meta["unit"] = "metres" if name.startswith("met") else name
            except Exception:           # pragma: no cover
                pass
        if meta["unit"] not in ("metres", None):
            # BACKLOG 527: a projected system in feet (or any other
            # unit) is read as if it were metres by every distance
            # tool - k is unharmed, a radius and a cell size are not.
            # Same rule as degrees: refused, or projected on request.
            unit = meta["unit"]
            if any_unit:
                return df, meta
            if not project:
                raise Refusal(
                    "not_metres",
                    f"The coordinates of {p.name} are in {unit.upper()} "
                    f"({label}), not metres, and every distance "
                    "EquiPop takes - a radius, a cell size, a half-life "
                    "- is in metres. Either give a file saved in metres, "
                    "or run again with project=true to place the points "
                    "in UTM metres for this run - the run then says "
                    "which zone it used." + more)
            from pyproj import Transformer
            from ..stata_bridge import project_for_stata
            ok = df["x"].notna() & df["y"].notna()
            to_deg = Transformer.from_crs(system, 4326, always_xy=True)
            lon, lat = to_deg.transform(df.loc[ok, "x"].to_numpy(float),
                                        df.loc[ok, "y"].to_numpy(float))
            e, n, code, sentence = project_for_stata(lon, lat)
            df.loc[ok, "x"], df.loc[ok, "y"] = e, n
            sentence = (f"{p.name} was in {unit} ({label}); "
                        + sentence)
            meta.update({"crs_epsg": int(code), "crs": f"EPSG:{int(code)}",
                         "unit": "metres", "projected": sentence})
    return df, meta


def _system(text):
    """A layer's system as pyproj reads it, or None: "EPSG:3006" or a
    WKT text (BACKLOG 539)."""
    if not text:
        return None
    try:
        from pyproj import CRS
        return CRS.from_user_input(text)
    except Exception:                   # pragma: no cover
        return None


def crs_text(crs) -> str | None:
    """What a writer gives geopandas: an EPSG number as "EPSG:n", a
    system text (EPSG or WKT) as it is, nothing as None."""
    if crs is None or (isinstance(crs, str) and not crs.strip()):
        return None
    if isinstance(crs, (int, float)) or str(crs).strip().isdigit():
        return f"EPSG:{int(crs)}"
    return str(crs)


# ------------------------------------------------------------ write
def new_path(beside, tag: str, ext: str) -> Path:
    """A path next to `beside` that does not exist yet:
    name_tag.ext, name_tag_2.ext, name_tag_3.ext ..."""
    beside = Path(beside)
    stem = f"{beside.stem}_{tag}"
    cand = beside.with_name(stem + ext)
    n = 1
    while cand.exists():
        n += 1
        cand = beside.with_name(f"{stem}_{n}{ext}")
    return cand


def write_result(df: pd.DataFrame, beside, tag: str, epsg=None,
                 geometry: str = "points") -> Path:
    """The result next to its input, never over anything: a .gpkg
    when the input was a layer and geopandas is there, else a .csv."""
    beside = Path(beside)
    ext = ".csv"
    if beside.suffix.lower() in VECTOR and geometry == "points":
        try:
            import geopandas  # noqa: F401
            ext = ".gpkg"
        except ImportError:
            ext = ".csv"
    out = new_path(beside, tag, ext)
    if ext == ".gpkg":
        import geopandas as gpd
        g = gpd.GeoDataFrame(
            df, geometry=gpd.points_from_xy(df["x"], df["y"]),
            crs=crs_text(epsg))
        g.to_file(out, driver="GPKG")
    else:
        df.to_csv(out, index=False)
    return out


def write_hexagons(df: pd.DataFrame, hexagons, beside, tag,
                   epsg=None) -> Path:
    """Tool 1b's hexagons next to `beside`, never over anything
    (BACKLOG 533): a GeoPackage of polygons when geopandas is there,
    else a csv with each hexagon's centre as x and y."""
    try:
        import geopandas as gpd
        from shapely.geometry import Polygon
    except ImportError:
        out = new_path(beside, tag, ".csv")
        table = df.copy()
        table["x"] = hexagons.centres[:, 0]
        table["y"] = hexagons.centres[:, 1]
        table.to_csv(out, index=False)
        return out
    out = new_path(beside, tag, ".gpkg")
    g = gpd.GeoDataFrame(
        df.reset_index(drop=True),
        geometry=[Polygon(r) for r in hexagons.rings],
        crs=crs_text(epsg))
    g.to_file(out, layer=tag, driver="GPKG")
    return out


def keep_words(beside, tag: str, lines, header=()) -> Path | None:
    """What the engine said, kept ON THIS COMPUTER (BACKLOG 568): a
    new text file next to `beside`, never over anything. Returns its
    path, or None where it could not be written - never an error of
    its own, and never outside the folders the server may open."""
    try:
        beside = Path(beside).resolve()
        if not _inside(beside, allowed()):
            return None
        out = new_path(beside, tag, ".txt")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            for line in list(header) + [""] + [str(l) for l in lines]:
                f.write(line + "\n")
        return out
    except Exception:
        return None


def _made_from(column: str, field: str) -> bool:
    """Whether a result column is made from this field: every result
    name is PREFIX_field_suffix or PREFIX_field (tool 1b)."""
    rest = str(column).partition("_")[2]
    return bool(rest) and (rest == field or rest.startswith(field + "_"))


def result_summary(df: pd.DataFrame, new_columns, texts: dict,
                   few=(), nobody: bool = False) -> list:
    """Each new column: what it means and its summary - never a row.

    few    : fields with fewer than ten numbers behind them (BACKLOG
             568; words.few_values). A column made from one gets no
             statistics however many rows it has: fifty neighbourhood
             means of one person's income are that income fifty times.
    nobody : fewer than ten rows hold anybody, so every result column
             is about those few.
    """
    out = []
    for c in new_columns:
        if c not in df.columns:
            continue
        d = _column_summary(df[c])
        behind = [f for f in few if _made_from(c, f)]
        if nobody or behind:
            for k in ("distinct", "mean", "median", "p10", "p90"):
                d.pop(k, None)
            d["note"] = (
                (f"fewer than {MIN_ROWS} rows hold anybody" if nobody else
                 f"fewer than {MIN_ROWS} values of {behind[0]} are "
                 "behind this column")
                + ": no statistics, a summary of so few would be the "
                "rows (R-63)")
        d["meaning"] = texts.get(c, "")
        out.append(d)
    return out


def peek(path, rows: int = 5, layer: str | None = None) -> dict:
    """The first rows of a file - ONLY when the server allows rows."""
    rows = max(1, min(int(rows), PEEK_MAX))
    df, meta = read_points(path, layer=layer, need_xy=False)
    head = df.head(rows)
    return {"rows_shown": int(len(head)), "of": int(len(df)),
            "columns": [str(c) for c in df.columns],
            "rows": head.astype(object).where(head.notna(), None)
            .values.tolist()}
