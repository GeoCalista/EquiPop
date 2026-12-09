# -*- coding: utf-8 -*-
"""
pointmerge.py - tool 3d, POINT LAYERS INTO ONE LAYER (BACKLOG 549;
rulings R-70 to R-74).

John, 7 December 2026: "Let us start with points only, and these may be
of different projection and type, but when you merge them they all
become one layer - in this layer - the missing fields renders a 0".

A merge, nothing counted: every point of every layer is one row of one
NEW layer, the columns are all the layers' fields together, and a
field a point's own layer does not have is 0 (a number) or empty (a
text). The layers themselves are not changed.

What is decided here, once for both GIS doors: which columns the
result has, what each is called, and what a point gets where its layer
has nothing. The doors read the layers, place the points in the first
layer's coordinate system and write the new layer. Nothing here opens
a file.
"""
import re
from dataclasses import dataclass


class MergeError(Exception):
    """Refused, with the reason in plain words."""


#: the result's own column: which layer a point came from (R-74)
SOURCE = "layer"

#: what a point gets in a column its own layer does not have (R-73):
#: 0 for a number, the empty text for a text. A date has no zero and
#: is left without a value.
FILL = {"int": 0, "num": 0.0, "text": "", "date": None}
KINDS = tuple(FILL)

_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


#: file endings a layer is sometimes called by; no other dot is one
_ENDINGS = (".shp", ".dbf", ".gpkg", ".geojson", ".json", ".csv",
            ".kml", ".gml", ".tab")


def layer_name(text):
    """A layer's own name, from what its program calls it. A path
    gives its last part, a file's ending is dropped - points.shp is
    points - and so is the 'main.' that ArcGIS puts in front of every
    table of a GeoPackage: gridby.gpkg\\main.workers is workers.

    BACKLOG 550: John's first run of this tool in Pro, on Gridby with
    the short names box empty. Everything after the first dot was
    taken for a file's ending, so main.workers and main.workplaces
    were both 'main', and the run stopped at "Two layers would have
    the same short name ('main')". Any other dot stays, for
    clean_name to make an underscore of: roads.2020."""
    s = str(text or "").replace("\\", "/").rstrip("/").split("/")[-1]
    for end in _ENDINGS:
        if s.lower().endswith(end) and len(s) > len(end):
            s = s[:-len(end)]
            break
    if s.lower().startswith("main.") and len(s) > len("main."):
        s = s[len("main."):]
    return s


def _file_and_table(text):
    """(file, table or None) of a layer's source or an output as QGIS
    writes them: `a.gpkg|layername=t`, `ogr:dbname='a.gpkg' table="t"`
    or a bare path."""
    t = str(text or "").strip()
    if t.lower().startswith("ogr:"):
        db = (re.search(r"dbname='([^']*)'", t)
              or re.search(r'dbname="([^"]*)"', t))
        tb = (re.search(r'table="([^"]*)"', t)
              or re.search(r"table='([^']*)'", t)
              or re.search(r"table=([^\s]+)", t))
        return (db.group(1) if db else ""), (tb.group(1) if tb else None)
    path, _, rest = t.partition("|")
    m = re.search(r"layername=([^|]+)", rest)
    return path, (m.group(1) if m else None)


def writes_over(dest, source) -> bool:
    """Whether writing a NEW layer to `dest` would replace the layer
    whose source is `source` - BACKLOG 556, the external review of
    1.69.0.dev20. R-71: tool 3d leaves the layers it merges as they
    are. Tried in a real QGIS: an output given as the bare path of the
    GeoPackage the layers came from REPLACED THE WHOLE FILE - Gridby's
    ten layers became one empty one. A new table in that GeoPackage is
    fine; the same table, the bare file, or a file of one layer is
    not. A destination that is no file yet cannot be an input."""
    import os
    out_file, out_table = _file_and_table(dest)
    in_file, in_table = _file_and_table(source)
    if not out_file or not in_file or not os.path.exists(out_file):
        return False

    def same(a):
        return os.path.normcase(os.path.realpath(a))
    if same(out_file) != same(in_file):
        return False
    if out_table is None:
        return True                     # the whole file is written anew
    if in_table is None:
        # a GeoPackage opened without a layer name is its first table:
        # any table it holds may be the one, so none is written over
        tables = _gpkg_tables(in_file)
        return tables is None or out_table.lower() in tables
    return out_table.lower() == in_table.lower()


def _gpkg_tables(path):
    """The tables a GeoPackage holds, in small letters - or None when
    it cannot be read as one (then it is a file of one layer)."""
    import sqlite3
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            return {str(r[0]).lower() for r in con.execute(
                "select table_name from gpkg_contents")}
        finally:
            con.close()
    except sqlite3.Error:
        return None


def clean_name(text, fallback):
    """A layer's own name as a short name: letters, digits and
    underscores, a letter first. gis_osm_pois_free_1 stays as it is;
    '2020 points (copy)' becomes L2020_points_copy."""
    s = re.sub(r"[^A-Za-z0-9_]+", "_", str(text or "")).strip("_")
    if not s:
        return fallback
    return s if s[0].isalpha() else "L" + s


def short_names(layer_names, typed=""):
    """One short name per layer, in the layers' order: the ones typed
    in the box, or else the layers' own names made fit. A short name
    is what the `layer` column says for the layer's points, and what
    goes in front of a field name that two layers share."""
    layer_names = list(layer_names)
    typed = [t.strip() for t in
             str(typed or "").replace(";", ",").split(",") if t.strip()]
    if typed:
        if len(typed) != len(layer_names):
            raise MergeError(
                f"The short names box has {len(typed)} names for "
                f"{len(layer_names)} layers. Type one per layer, in the "
                "layers' order, separated by commas - or leave the box "
                "empty, and the layers' own names are used.")
        bad = [t for t in typed if not _NAME.match(t)]
        if bad:
            raise MergeError(
                "A short name starts with a letter and holds letters, "
                "digits and underscores only. Not: "
                + ", ".join(f"'{b}'" for b in bad) + ".")
        names = typed
    else:
        names = [clean_name(layer_name(n), f"layer{k + 1}")
                 for k, n in enumerate(layer_names)]
    seen = {}
    for n in names:
        seen.setdefault(n.lower(), []).append(n)
    twice = sorted(v[0] for v in seen.values() if len(v) > 1)
    if twice:
        whose = [str(n) for n, s in zip(layer_names, names)
                 if s.lower() == twice[0].lower()]
        raise MergeError(
            "Two layers would have the same short name ("
            + ", ".join(f"'{t}'" for t in twice) + ": "
            + " and ".join(whose) + "), so their points and their "
            "fields could not be told apart in the result. Type a "
            "short name for each layer, in the layers' order: pop, "
            "poi.")
    return names


@dataclass(frozen=True)
class Column:
    """One column of the result: its name there, what it holds, and
    the layer and field it comes from."""
    name: str
    kind: str
    layer: int
    field: str


@dataclass(frozen=True)
class Plan:
    """The result's columns after `layer`, in the layers' order.

    carried[k] is the name of layer k's own `layer` text field when it
    has one - it is then an earlier result of this tool, and its
    points keep what that column says - else None.
    """
    shorts: tuple
    columns: tuple
    renamed: tuple
    carried: tuple

    def names(self):
        return [SOURCE] + [c.name for c in self.columns]

    def kinds(self):
        return ["text"] + [c.kind for c in self.columns]

    def picks(self, k):
        """For layer k: per column of the result, the layer's field to
        read, or None where the layer has nothing and the fill goes."""
        return [c.field if c.layer == k else None for c in self.columns]

    def fills(self):
        return [FILL[c.kind] for c in self.columns]


def plan(fields, shorts):
    """The result's columns.

    fields: per layer, its fields in its own order as (name, kind),
    kind one of KINDS. shorts: the layers' short names.

    A field name that only one layer has keeps its name. A name that
    two or more layers have - whatever its case - gets its layer's
    short name in front in each of them (R-74): pop_name, poi_name. So
    does a field called `layer`, which is the result's own column;
    except that a TEXT field `layer` marks an earlier result of this
    tool and is carried into the result's `layer` instead.
    """
    fields = [list(f) for f in fields]
    shorts = list(shorts)
    if len(fields) < 2:
        raise MergeError(
            "A merge needs at least two layers: choose the point "
            "layers that are to become one.")
    if len(shorts) != len(fields):
        raise MergeError("One short name per layer is needed.")
    for k, layer in enumerate(fields):
        bad = [kind for _n, kind in layer if kind not in KINDS]
        if bad:
            raise MergeError(f"Layer {k + 1} has a field of an "
                             f"unknown kind: {bad[0]}.")
        seen = {}
        for name, _kind in layer:
            seen.setdefault(name.lower(), []).append(name)
        twice = [v for v in seen.values() if len(v) > 1]
        if twice:
            raise MergeError(
                f"The layer '{shorts[k]}' has two fields whose names "
                f"differ only in their capitals ({', '.join(twice[0])}). "
                "Rename one of them in the layer first.")
    carried = []
    for layer in fields:
        mark = [n for n, kind in layer
                if n.lower() == SOURCE and kind == "text"]
        carried.append(mark[0] if mark else None)
    count = {}
    for k, layer in enumerate(fields):
        for name, _kind in layer:
            if name != carried[k]:
                count[name.lower()] = count.get(name.lower(), 0) + 1
    columns, renamed = [], {}
    for k, layer in enumerate(fields):
        for name, kind in layer:
            if name == carried[k]:
                continue
            low = name.lower()
            new = name
            if count[low] > 1 or low == SOURCE:
                new = f"{shorts[k]}_{name}"
                renamed.setdefault(low, []).append(new)
            columns.append(Column(new, kind, k, name))
    seen = {SOURCE: [f"the result's own '{SOURCE}'"]}
    for c in columns:
        seen.setdefault(c.name.lower(), []).append(
            f"{shorts[c.layer]}'s {c.field}")
    twice = {k: v for k, v in seen.items() if len(v) > 1}
    if twice:
        name, who = sorted(twice.items())[0]
        raise MergeError(
            f"Two columns of the result would be called '{name}': "
            + " and ".join(who) + ". Type other short names for the "
            "layers, or rename one of the fields in its layer first.")
    return Plan(tuple(shorts), tuple(columns),
                tuple((k, tuple(v)) for k, v in renamed.items()),
                tuple(carried))


def own_value(v, kind):
    """A value from the point's OWN layer, as it is written. `v` is
    None where the layer has no value there (a door turns its
    program's own NULL into None first).

    A text without a value is written empty, like every other empty
    text of the result. A number or a date without a value stays
    without one: a 0 there would be a number the layer never held,
    and the 0 of this tool means "this layer has no such field"."""
    if v is None or (isinstance(v, float) and v != v):
        return "" if kind == "text" else None
    if kind == "text":
        return str(v)
    if kind == "int":
        return int(v)
    if kind == "num":
        v = float(v)
        return v if v == v and abs(v) != float("inf") else None
    return v


def said_about_names(pl):
    """The sentences about names, for the run's messages."""
    out = []
    if pl.renamed:
        parts = [" and ".join(new) for _low, new in pl.renamed]
        out.append(
            "A field name that more than one layer has - or that is "
            f"the result's own '{SOURCE}' - gets its layer's short "
            "name in front, so that no column is shared by mistake: "
            + "; ".join(parts) + ".")
    kept = [pl.shorts[k] for k, c in enumerate(pl.carried) if c]
    if kept:
        out.append(
            "The layer" + ("s " if len(kept) > 1 else " ")
            + ", ".join(f"'{k}'" for k in kept)
            + (" have" if len(kept) > 1 else " has")
            + f" a '{SOURCE}' column of "
            + ("their" if len(kept) > 1 else "its")
            + " own - an earlier result of this tool - and "
            + ("their" if len(kept) > 1 else "its")
            + " points keep what it says.")
    return out


def said_at_the_end(pl, counts, left_out, where):
    """What was written, in the layers' order."""
    total = sum(counts)
    each = ", ".join(f"{n:,} from '{s}'"
                     for s, n in zip(pl.shorts, counts))
    lines = [
        f"Wrote {total:,} points with {len(pl.columns) + 1} columns to "
        f"{where}: {each}. The column '{SOURCE}' says which layer a "
        "point came from. Where a point's own layer has no such "
        "field, a number is 0 and a text is empty."]
    if any(c.kind == "date" for c in pl.columns):
        lines.append("A date has no zero: a date column is left "
                     "without a value for the other layers' points.")
    gone = [(s, n) for s, n in zip(pl.shorts, left_out) if n]
    if gone:
        lines.append(
            "LEFT OUT, because they have no point to place: "
            + ", ".join(f"{n:,} rows of '{s}'" for s, n in gone) + ".")
    return lines
