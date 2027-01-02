"""
qgis_stub.py - a simulated PyQGIS, so the QGIS door can be tested in
CI where qgis.core cannot be pip-installed.

Built to the same doctrine as the fake arcpy in test_arcgis_stub.py,
including its limits, which are worth stating plainly:

    THE SIMULATOR PROVES LOGIC. ONLY THE FIELD PROVES BEHAVIOUR.

Everything the ArcGIS round learned the hard way was invisible to a
simulator - file locks, cached schemas, a parameter type that
crashed the host outright. The QGIS equivalents will be invisible
here too. What this DOES prove: that parameters are declared, that
coordinates are read and reprojected, that the result columns are
built and written in the right order, that refusals are raised as
the host's own exception type, and that the numbers match the
Python core. That is most of a door, and none of its behaviour.

Only the parts of PyQGIS the door actually touches are simulated.
"""
import enum
import re
import sys
import types
import uuid

import numpy as np
import pandas as pd


# --------------------------------------------------------- geometry
class QgsPointXY:
    def __init__(self, x, y):
        self._x, self._y = float(x), float(y)

    def x(self):
        return self._x

    def y(self):
        return self._y


class QgsGeometry:
    def __init__(self, pt=None):
        # A COPY CONSTRUCTOR, as in real PyQGIS: QgsGeometry(other)
        # duplicates. Without this, `QgsGeometry(g)` on a line stored
        # the geometry OBJECT as a point and left _parts empty, so
        # every reprojected line silently became an empty geometry and
        # the door reported "no usable line or polygon geometry" about
        # a layer full of them.
        if isinstance(pt, QgsGeometry):
            self._pt = pt._pt
            self._parts = [list(part) for part in pt._parts]
            self._wkb = pt._wkb
            return
        self._pt = pt
        self._parts = []
        self._wkb = 1

    @staticmethod
    def fromPointXY(pt):
        return QgsGeometry(pt)

    def asPoint(self):
        if self._pt is None:
            raise ValueError("geometry is empty")
        return self._pt

    def asMultiPoint(self):
        """v1.70.0, BACKLOG 548. A single point is NOT a multipoint,
        and real PyQGIS raises on the mismatch in both directions."""
        if getattr(self, "_multi", None) is None:
            raise TypeError("Point geometry cannot be converted to a "
                            "multipoint.")
        return list(self._multi)

    def centroid(self):
        """Real PyQGIS has this on every geometry; the simulator did
        not, so a door taking the centroid of an input feature - which
        is how a POLYGON layer joins to a point lattice - failed here
        while being correct in QGIS. Another gap of the same family as
        the discarded sink CRS.
        """
        if self._pt is None:
            raise ValueError("geometry is empty")
        return QgsGeometry(self._pt)

    def isEmpty(self):
        return self._pt is None and not self._parts

    def isEmpty(self):
        return self._pt is None and not self._parts

    def isNull(self):
        return self.isEmpty()

    def transform(self, tr):
        if self._pt is not None:
            self._pt = tr.transform(self._pt)
        if self._parts:
            self._parts = [[tr.transform(p) for p in part]
                           for part in self._parts]
        return 0

    # -- lines and polygons --------------------------------------
    def isMultipart(self):
        return len(self._parts) > 1

    def wkbType(self):
        return self._wkb

    def asPolyline(self):
        return self._parts[0] if self._parts else []

    def asMultiPolyline(self):
        return self._parts

    def asPolygon(self):
        return self._parts[:1]

    def asMultiPolygon(self):
        return [[p] for p in self._parts]

    @staticmethod
    def fromPolygonXY(rings):
        """Real PyQGIS has this; the stub did not, which is why no
        test ever built a polygon barrier - and the polygon path
        crashed the first time John pointed it at a lake (v1.29.3).
        A stub that is too SPARSE is safe but silently narrows what
        can be asked."""
        g = QgsGeometry()
        g._parts = [list(r) for r in rings]
        g._wkb = 3                       # polygon
        return g

    @staticmethod
    def fromPolylineXY(points):
        g = QgsGeometry()
        g._parts = [list(points)]
        g._wkb = 2                       # line
        return g

    @staticmethod
    def fromParts(parts, wkb=2):
        g = QgsGeometry()
        g._parts = [[QgsPointXY(x, y) for x, y in part]
                    for part in parts]
        g._wkb = wkb
        return g


# ----------------------------------------------------------- fields
class QVariant:
    Double, Int, String, Bool = 6, 2, 10, 1


class _MetaTypes:
    # The numbers are Qt's own QMetaType::Type values, so a door that
    # reads them gets what QGIS would give it.
    Double, Int, QString, Bool = 6, 2, 10, 1
    # v1.47.11: LongLong was MISSING, and a door that used it - the
    # right type for a feature count, which can exceed a 32-bit int -
    # died at import with AttributeError. TOO SPARSE IS ALSO A LIE:
    # the simulator was silently narrowing what a door is allowed to
    # ask for, and the narrowing looked like a mistake in the door.
    # Same family as the polygon barrier of 1.29.3 and the isAdvanced
    # of 1.29.1, in the other direction.
    LongLong, UInt, ULongLong = 4, 3, 5
    QDate, QDateTime, QVariantMap = 14, 16, 8


class _Null:
    """PyQGIS's NULL. str(NULL) is the four characters 'NULL'.

    THIS IS THE FIFTH TIME this simulator has been kinder than QGIS.
    An untouched matrix cell is a QVariant null, and code that strips
    it and tests for emptiness sees a four-character string instead.
    The stub returned '' and then [], so a door that handled BOTH of
    those still failed on John's machine.
    """

    def __str__(self):
        return "NULL"

    def __repr__(self):
        return "NULL"

    def __bool__(self):
        return False

    def __eq__(self, other):
        return other is self or other is None or other == ""

    def __hash__(self):
        return hash("")


NULL = _Null()


class QMetaType:
    """v1.29.3: QGIS 3.38 moved field types from QVariant::Type to
    QMetaType::Type and deprecated the old QgsField constructor."""
    Type = _MetaTypes


class QgsField:
    def __init__(self, name, type_=QVariant.Double, *a, **kw):
        self._name, self._type = str(name), type_
        self._alias = ""

    def name(self):
        return self._name

    # v1.56.0, BACKLOG 410. Real PyQGIS has had QgsField.setAlias and
    # alias() throughout QGIS 3; the door now calls them.
    def setAlias(self, text):
        self._alias = str(text)

    def alias(self):
        return self._alias

    def type(self):
        return self._type

    def isNumeric(self):
        """v1.70.0, BACKLOG 548: as real PyQGIS - whole numbers and
        decimals, not text, dates or true/false."""
        return self._type in (_MetaTypes.Double, _MetaTypes.Int,
                              _MetaTypes.LongLong, _MetaTypes.UInt,
                              _MetaTypes.ULongLong)


class QgsFields:
    def __init__(self):
        self._f = []

    def append(self, field):
        self._f.append(field)
        return True

    def names(self):
        return [f.name() for f in self._f]

    def indexFromName(self, name):
        n = self.names()
        return n.index(name) if name in n else -1

    def field(self, i):
        return self._f[i]

    def __len__(self):
        return len(self._f)

    def __iter__(self):
        return iter(self._f)


class QgsFeature:
    def __init__(self, fields=None):
        self._fields = fields or QgsFields()
        self._attrs = [None] * len(self._fields)
        self._geom = None
        self._id = 0

    def id(self):
        return self._id

    def fields(self):
        return self._fields

    def geometry(self):
        return self._geom

    def setGeometry(self, g):
        self._geom = g

    def hasGeometry(self):
        return self._geom is not None and not self._geom.isEmpty()

    def attributes(self):
        return list(self._attrs)

    def setAttributes(self, values):
        self._attrs = list(values)

    def attribute(self, name):
        i = self._fields.indexFromName(name)
        return None if i < 0 else self._attrs[i]

    def __getitem__(self, key):
        return self.attribute(key) if isinstance(key, str) \
            else self._attrs[key]


# -------------------------------------------------------------- CRS
class QgsCoordinateReferenceSystem:
    def __init__(self, ident="EPSG:3006"):
        self._id = str(ident)

    def authid(self):
        return self._id

    def toWkt(self):
        """v1.60.2: a USER: system has no code to look up, so the door
        sends its definition; a test sets _wkt to give it one."""
        return getattr(self, "_wkt", "")

    def isGeographic(self):
        return self._id in ("EPSG:4326", "EPSG:4258")

    def isValid(self):
        return bool(self._id)

    def description(self):
        return {"EPSG:3006": "SWEREF99 TM",
                "EPSG:4326": "WGS 84"}.get(self._id, self._id)

    def mapUnits(self):
        return 6 if self.isGeographic() else 0   # 6 = degrees, 0 = m

    # v1.47.11: REAL CRS OBJECTS COMPARE EQUAL when they are the same
    # CRS. The stub had no __eq__, so `src.sourceCrs() != want` was
    # True for two identical EPSG:4326 objects and every join built a
    # transform it did not need - which then destroyed line geometry,
    # because the stub's QgsGeometry had no copy constructor either.
    # Two gaps compounding: the simulator said "reproject" where QGIS
    # says "no need", and then mishandled the reprojection it had
    # invented.
    def __eq__(self, other):
        return (isinstance(other, QgsCoordinateReferenceSystem)
                and self._id == other._id)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self._id)


class QgsCoordinateTransform:
    """Not a real reprojection - it marks that one happened, so the
    door's LOGIC around reprojection can be tested. Real numbers need
    real QGIS."""

    def __init__(self, src, dst, ctx=None):
        self.src, self.dst = src, dst
        self.calls = 0

    def transform(self, pt):
        self.calls += 1
        if self.src.isGeographic() and not self.dst.isGeographic():
            # a crude but monotonic stand-in for a projection
            return QgsPointXY(pt.x() * 111320.0, pt.y() * 110540.0)
        return pt


class QgsProject:
    _instance = None

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def transformContext(self):
        return None


# --------------------------------------------------------- feedback
class QgsProcessingFeedback:
    def __init__(self):
        self.info, self.warnings, self.errors = [], [], []
        self.progress = []
        self._cancelled = False

    def pushInfo(self, text):
        self.info.append(str(text))

    def pushWarning(self, text):
        self.warnings.append(str(text))

    def reportError(self, text, fatal=False):
        self.errors.append(str(text))

    def setProgress(self, p):
        self.progress.append(p)

    def isCanceled(self):
        return self._cancelled

    def cancel(self):
        self._cancelled = True


class QgsProcessingException(Exception):
    pass


# ------------------------------------------------------ the source
class _ShapeSource:
    """A source of LINE or POLYGON features.

    v1.47.11. _Source below builds POINTS from x/y columns, which is
    all any EquiPop door had ever consumed - so when machine 3's join
    learned to cut lines and polygons at the cell boundaries, there
    was no way to hand it one. FOURTH SPARSE-STUB GAP THIS RELEASE,
    after QMetaType.LongLong, DETable and QgsWkbTypes.NoGeometry, and
    the same shape every time: the simulator quietly limits what a
    door can be TESTED with, which is worse than limiting what it can
    ask for.

    shapes : list of (parts, attributes) where parts is
        [[(x, y), ...], ...] for a line, or
        [[ring, hole, ...], ...] for a polygon.
    """

    def __init__(self, shapes, fields, kind="line", crs="EPSG:3006"):
        self._shapes = list(shapes)
        self._kind = kind
        self._crs = QgsCoordinateReferenceSystem(crs)
        self._fields = QgsFields()
        for name, is_num in fields:
            self._fields.append(QgsField(
                name, QVariant.Double if is_num else QVariant.String))

    def fields(self):
        return self._fields

    def sourceName(self):
        """v1.70.0, BACKLOG 548: every real source has one; this one
        had none, so a door that named its layer could not be run on
        lines or areas."""
        return getattr(self, "_name", "")

    def sourceCrs(self):
        return self._crs

    def wkbType(self):
        return (Qgis.WkbType.LineString if self._kind == "line"
                else Qgis.WkbType.Polygon)

    def featureCount(self):
        return len(self._shapes)

    def getFeatures(self, *a, **kw):
        # v1.67.0, BACKLOG 521: each feature its OWN id, as in QGIS.
        # Every one was 0, so a door naming areas by id named them all
        # "0" here and nowhere else.
        for i, (parts, attrs) in enumerate(self._shapes):
            g = QgsGeometry()
            if self._kind == "line":
                g._parts = [[QgsPointXY(x, y) for x, y in part]
                            for part in parts]
                g._wkb = 2
            else:
                # one part, its rings flattened the way asPolygon and
                # asMultiPolygon expect
                g._parts = [[QgsPointXY(x, y) for x, y in ring]
                            for ring in parts[0]]
                g._wkb = 3
            f = QgsFeature(self._fields)
            f._id = i
            f.setGeometry(g)
            f.setAttributes([attrs.get(fl.name())
                             for fl in self._fields])
            yield f


class _SourceLayer:
    """The LAYER a feature source was made from, as far as a record
    needs it (BACKLOG 568, 591): its source, its public source, its
    label and its provider."""

    def __init__(self, source, public, name, provider):
        self._source, self._public = source, public
        self._name, self._provider = name, provider

    def source(self):
        return self._source

    def publicSource(self, hide_password=False):
        return self._public

    def name(self):
        return self._name

    def providerType(self):
        return self._provider


class _Source:
    """What parameterAsSource hands back: features, fields, CRS."""

    def __init__(self, table: pd.DataFrame, crs="EPSG:3006",
                 geometry=True, source="", name="", public=None,
                 provider="ogr"):
        self._t = table.reset_index(drop=True)
        self._crs = QgsCoordinateReferenceSystem(crs)
        self._geometry = geometry
        # BACKLOG 348 gave this class a source() "because the real
        # class has both". IT HAS NOT (BACKLOG 591, asked of a real
        # QGIS 3.44): a QgsProcessingFeatureSource has sourceName(),
        # the label in the layers panel, and NO source() and NO
        # publicSource(). So the door read source() here and passed
        # every test, and in QGIS it recorded the label and measured
        # nothing. A stand-in kinder than QGIS certifies code that
        # cannot work; this one is as strict again:
        #   the SOURCE has its label only;
        #   the LAYER it came from - with source() and publicSource() -
        #     is reached through the parameter, parameterAsVectorLayer,
        #     as in QGIS.
        # `public` is the layer's source with its password taken out;
        # it is the source itself where nothing is given.
        self._layer = _SourceLayer(
            source, source if public is None else public, name,
            provider) if source else None
        self._name = name
        self._fields = QgsFields()
        for c in self._t.columns:
            if c in ("x", "y") and geometry:
                continue
            kind = (QVariant.Double
                    if pd.api.types.is_numeric_dtype(self._t[c])
                    else QVariant.String)
            self._fields.append(QgsField(c, kind))

    def sourceName(self):
        return self._name

    def fields(self):
        return self._fields

    def sourceCrs(self):
        return self._crs

    def wkbType(self):
        # A REAL LAYER RETURNS A Qgis.WkbType, and base.py rightly
        # passes it straight to parameterAsSink. Returning a bare int
        # here made the stub reject its own correct callers the moment
        # the sink was tightened - the simulator being wrong in the
        # opposite direction. NoGeometry is 100 in PyQGIS.
        return _WkbType(1) if self._geometry else _WkbType(100)

    def featureCount(self):
        return len(self._t)

    def getFeatures(self, *a):
        names = self._fields.names()
        for i, row in self._t.iterrows():
            f = QgsFeature(self._fields)
            f._id = int(i)
            f.setAttributes([row[c] for c in names])
            if self._geometry:
                # BACKLOG 380. A ROW WITH NO COORDINATES HAS NO
                # GEOMETRY, and real QGIS hands back an EMPTY
                # QgsGeometry for it - not a point at NaN. The stub
                # built a point from the NaNs instead, so every test
                # that thought it was exercising null geometry was
                # exercising a point whose ordinates happened to be
                # NaN, and the reader's `g.isEmpty()` branch had never
                # been run by anything. A simulator that cannot
                # produce the input cannot test the handling.
                _x, _y = row["x"], row["y"]
                if _x is None or _y is None or _x != _x or _y != _y:
                    f.setGeometry(QgsGeometry())
                else:
                    f.setGeometry(QgsGeometry.fromPointXY(
                        QgsPointXY(_x, _y)))
            yield f


class _Sink:
    """Collects what the door writes, so a test can read it back."""

    def __init__(self, fields, wkb=None, crs=None):
        # KEEP THE CRS AND THE GEOMETRY TYPE. They used to be accepted
        # and dropped, so no test could check which projection a door
        # stamped on its output - and a layer written with the wrong
        # one lands in the wrong part of the world while looking
        # perfectly healthy. John found exactly that: a Burundi result
        # rendered north of Sweden.
        self._fields = fields
        self.wkb = wkb
        self.crs = crs
        self.features = []

    #: Rows the sink will REFUSE, by index, so a test can reproduce a
    #: shapefile field limit or a full disk. Real QgsFeatureSink
    #: returns False there; the simulator always said True, which is
    #: why the discarded return value in base.py went unnoticed
    #: (BACKLOG 291).
    refuse_rows = ()

    #: BACKLOG 570. The LAST FLUSH refused: some destinations hold rows
    #: back and write them in batches (a database, a GeoPackage's
    #: transaction), so the last rows can fail after the last
    #: addFeature() has said yes. Real QgsFeatureSink.flushBuffer()
    #: returns False there, and QGIS itself does not stop the tool.
    #: True for every output, or the names of the output boxes whose
    #: sinks refuse - a tool with three outputs has three flushes.
    refuse_flush = False

    #: what lastError() says, as the real sink's does after a refusal
    _said = ""
    #: the output box this sink was made for (parameterAsSink sets it)
    _box = ""

    def addFeature(self, feature, flags=None):
        if len(self.features) in (self.refuse_rows or ()):
            self._said = "the stand-in was told to refuse this row."
            return False
        self.features.append(feature)
        return True

    def flushBuffer(self):
        r = self.refuse_flush
        if r is True or (r and self._box in r):
            self._said = "the stand-in was told to refuse the flush."
            return False
        return True

    def lastError(self):
        return self._said

    def addFeatures(self, feats, flags=None):
        for f in feats:
            self.addFeature(f)
        return True

    def to_frame(self) -> pd.DataFrame:
        names = self._fields.names()
        rows = [dict(zip(names, f.attributes())) for f in self.features]
        df = pd.DataFrame(rows, columns=names)
        # BACKLOG 380. An OUTPUT layer can hold a feature with no
        # geometry - that is what the "missing coordinates -> Null
        # results" convention writes for a row EquiPop could not
        # locate. This assumed every feature had a point as soon as
        # the FIRST one did, and died on `None.asPoint()`, so no test
        # could ever read back an output containing such a row.
        # v1.67.0, BACKLOG 521: x and y for POINTS only. Tool 1b writes
        # its areas back as polygons, and asPoint() on a polygon raises
        # - in QGIS as here - so no polygon output could be read back.
        if self.features and any(f.hasGeometry()
                                 and f.geometry()._pt is not None
                                 for f in self.features):
            def _xy(f):
                if not f.hasGeometry():
                    return (np.nan, np.nan)
                p = f.geometry().asPoint()
                return (p.x(), p.y())
            pairs = [_xy(f) for f in self.features]
            df["x"] = [a for a, _ in pairs]
            df["y"] = [b for _, b in pairs]
        return df


class QgsFeatureSink:
    FastInsert = 1


# ------------------------------------------- a layer that can be edited
class _TableProvider:
    """The data provider of FakeVectorLayer (v1.70.0, BACKLOG 548):
    tool 3c writes INTO a layer through it. Built to be stricter than
    QGIS where a door could go wrong unnoticed: a shapefile cuts a long
    field name to ten characters as OGR does; values for a field index
    the provider does not have are refused, and so is a row with the
    wrong number of attributes, or one that repeats a primary key."""

    def __init__(self, layer):
        self._l = layer

    def storageType(self):
        return self._l._storage

    def pkAttributeIndexes(self):
        return [self._l._names().index(n) for n in self._l._pk]

    def fields(self):
        return self._l._provider_fields()

    def addAttributes(self, fields):
        L = self._l
        L.calls.append("addAttributes")
        if not L.can_add_fields:
            return False
        for f in fields:
            name = f.name()
            if "shapefile" in L._storage.lower():
                name = name[:10]
            low = [n.lower() for n in L._names()]
            if name.lower() in low:
                name = name[:8] + "_1"
            L._fields.append(QgsField(name, f.type()))
            for row in L._rows:
                row["attrs"].append(None)
        return True

    def deleteAttributes(self, idxs):
        L = self._l
        L.calls.append("deleteAttributes")
        for k in sorted(set(int(i) for i in idxs), reverse=True):
            if not 0 <= k < len(L._fields):
                return False
            del L._fields[k]
            for row in L._rows:
                del row["attrs"][k]
        return True

    def changeAttributeValues(self, changes):
        L = self._l
        L.calls.append("changeAttributeValues")
        if L.refuse_values:
            return False
        by_id = {row["id"]: row for row in L._rows}
        for fid, vals in changes.items():
            if fid not in by_id:
                return False
            for k, v in vals.items():
                if not 0 <= int(k) < len(L._fields):
                    return False
                by_id[fid]["attrs"][int(k)] = v
        return True

    def addFeatures(self, feats):
        L = self._l
        L.calls.append("addFeatures")
        if L.refuse_rows:
            return False, []
        pk = self.pkAttributeIndexes()
        new = []
        for f in feats:
            attrs = f.attributes()
            g = f.geometry()
            if len(attrs) != len(L._fields) or g is None or g.isEmpty():
                return False, []
            keys = {tuple(r["attrs"][k] for k in pk)
                    for r in L._rows + new} if pk else set()
            mine = tuple(attrs[k] for k in pk)
            if pk and all(v is not None for v in mine) and mine in keys:
                return False, []          # a primary key used twice
            nid = max([r["id"] for r in L._rows + new] + [0]) + 1
            if pk and all(v is None for v in mine):
                for k in pk:
                    attrs[k] = nid        # the provider numbers it
            p = g.asPoint()
            new.append({"id": nid, "x": p.x(), "y": p.y(),
                        "attrs": list(attrs)})
            f._id = nid
        L._rows.extend(new)
        return True, list(feats)

    def deleteFeatures(self, ids):
        L = self._l
        L.calls.append("deleteFeatures")
        gone = set(ids)
        L._rows = [r for r in L._rows if r["id"] not in gone]
        return True


class FakeVectorLayer:
    """A point layer a door can write into, over a DataFrame with x, y
    and one column per field (v1.70.0, BACKLOG 548).

    fields() is the LAYER's view and, as in QGIS, it does not see what
    the provider added until updateFields() is called - a door that
    forgets the call finds index -1 here as it would there.
    """

    def __init__(self, table: pd.DataFrame, crs="EPSG:4326",
                 storage="GPKG", name="grid", pk=(), editable=False,
                 first_id=1, types=None):
        # types (BACKLOG 549): a column's field type where the
        # DataFrame cannot say it - a date, a true/false, a LongLong -
        # as {"column": QMetaType.Type.QDate}
        types = dict(types or {})
        t = table.reset_index(drop=True)
        self._crs = QgsCoordinateReferenceSystem(crs)
        self._storage, self._name = storage, name
        self._pk = tuple(pk)
        self._editable = editable
        self._fields = []
        for c in t.columns:
            if c in ("x", "y"):
                continue
            if c in types:
                kind = types[c]
            elif pd.api.types.is_integer_dtype(t[c]):
                kind = _MetaTypes.Int
            elif pd.api.types.is_numeric_dtype(t[c]):
                kind = _MetaTypes.Double
            else:
                kind = _MetaTypes.QString
            self._fields.append(QgsField(c, kind))
        names = self._names()
        self._rows = [{"id": first_id + i, "x": row["x"], "y": row["y"],
                       "attrs": [None if (v is None or v != v) else v
                                 for v in (row[c] for c in names)]}
                      for i, row in t.iterrows()]
        self._seen = list(self._fields)
        self.can_add_fields = True
        self.refuse_values = False
        self.refuse_rows = False
        self.calls = []
        self.repaints = 0
        self.reloads = 0

    def _names(self):
        return [f.name() for f in self._fields]

    def _as_fields(self, fields):
        out = QgsFields()
        for f in fields:
            out.append(f)
        return out

    def _provider_fields(self):
        return self._as_fields(self._fields)

    # -- what a door reads ----------------------------------------
    def id(self):
        return f"{self._name}_layer_id"

    def name(self):
        return self._name

    def crs(self):
        return self._crs

    def wkbType(self):
        return _WkbType(1)

    def isEditable(self):
        return self._editable

    def featureCount(self):
        return len(self._rows)

    def dataProvider(self):
        return _TableProvider(self)

    def fields(self):
        return self._as_fields(self._seen)

    def updateFields(self):
        self._seen = list(self._fields)

    def updateExtents(self):
        pass

    def reload(self):
        self.reloads += 1

    def triggerRepaint(self):
        self.repaints += 1

    def getFeatures(self, *a):
        fields = self.fields()
        n = len(fields)
        for row in self._rows:
            f = QgsFeature(fields)
            f._id = row["id"]
            f.setAttributes([NULL if v is None else v
                             for v in row["attrs"][:n]])
            x, y = row["x"], row["y"]
            if x is None or y is None or x != x or y != y:
                f.setGeometry(QgsGeometry())
            else:
                f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
            yield f

    # -- what a test reads ----------------------------------------
    def to_frame(self) -> pd.DataFrame:
        names = self._names()
        df = pd.DataFrame([r["attrs"] for r in self._rows],
                          columns=names)
        df.insert(0, "y", [r["y"] for r in self._rows])
        df.insert(0, "x", [r["x"] for r in self._rows])
        return df


# ------------------------------------------------------- parameters
class QgsProcessingParameterDefinition:
    # BACKLOG 464: no FlagAdvanced / FlagOptional here any more. The
    # plugin reads Qgis.ProcessingParameterFlag (3.36 and later, and
    # the only spelling QGIS 4 is sure to keep), so the simulator
    # offers only that - see the note on QGIS 4 at class Qgis.
    pass


class _Param:
    def __init__(self, name, description="", *a, **kw):
        self._flags = 0
        self.name_, self.description_ = name, description
        self.optional = kw.get("optional", False)
        self.defaultValue_ = kw.get("defaultValue", None)
        self.parentLayerParameterName = kw.get(
            "parentLayerParameterName", None)
        self.options = kw.get("options", None)
        self.allowMultiple = kw.get("allowMultiple", False)
        self.extra = kw

    def name(self):
        return self.name_

    def description(self):
        return self.description_

    def defaultValue(self):
        """As QgsProcessingParameterDefinition.defaultValue()."""
        return self.defaultValue_

    def setHelp(self, text):
        self.help_ = text

    def flags(self):
        return self._flags

    def setFlags(self, f):
        self._flags = f

    # NO isAdvanced() - real PyQGIS has no such method (v1.29.1).
    # This stub had one, so every test passed over a call that
    # crashes in QGIS. A stub may be STRICTER than the real thing;
    # where it is more generous it certifies code that cannot run.


class QgsProcessingParameterFeatureSource(_Param):
    pass


class QgsProcessingParameterField(_Param):
    pass                     # BACKLOG 464: Qgis.ProcessingFieldParameterDataType


class QgsProcessingParameterString(_Param):
    pass


class QgsProcessingParameterNumber(_Param):
    pass                     # BACKLOG 464: Qgis.ProcessingNumberParameterType


class QgsProcessingParameterBoolean(_Param):
    pass


class QgsProcessingParameterEnum(_Param):
    pass


class QgsProcessingParameterMatrix(_Param):
    pass


class QgsProcessingParameterVectorLayer(_Param):
    """v1.70.0, BACKLOG 548: a layer itself, not a source of features -
    what a tool takes when it writes into the layer."""


class QgsProcessingOutputVectorLayer:
    def __init__(self, name, description=""):
        self.name_, self.description_ = name, description

    def name(self):
        return self.name_


class QgsProcessingParameterFeatureSink(_Param):
    pass


class QgsProcessingParameterMultipleLayers(_Param):
    """v1.66.0, BACKLOG 510: tool 3b's rasters box."""
    pass


class QgsProcessingParameterBand(_Param):
    """v1.65.0, BACKLOG 509: tool 3b's band box."""
    pass


class QgsProcessingParameterRasterLayer(_Param):
    pass


# BACKLOG 38: the continental door asks for a FOLDER of rasters, its
# own projection, and a folder to write tiles into. These behave like
# every other parameter here - the simulator's job is to let the door
# be constructed and read, not to reproduce QGIS.
class QgsProcessingParameterFile(_Param):
    pass                     # BACKLOG 464: Qgis.ProcessingFileParameterBehavior


class QgsProcessingParameterCrs(_Param):
    pass


class QgsProcessingParameterFolderDestination(_Param):
    pass


class QgsProperty:
    """A value that a dialog hands over wrapped. Only the static kind,
    which is what an output box holds (BACKLOG 560)."""

    def __init__(self, value=None):
        self._value = value

    @staticmethod
    def fromValue(value, isActive=True):
        return QgsProperty(value)

    def staticValue(self):
        return self._value


class QgsProcessingOutputLayerDefinition:
    """What the Processing DIALOG puts in `parameters` for an output
    box: this object, not a string. Its `sink` is a QgsProperty that
    holds the path, or TEMPORARY_OUTPUT. processing.run() from a
    script passes the string itself.

    BACKLOG 560. str() of one is what PyQGIS prints (3.38, 3.44 and 4,
    read off a real QGIS in CI):

        <QgsProcessingOutputLayerDefinition {'sink':C:/x/out.gpkg,
        'createOptions': {}}>

    It holds the path and is not the path. A door that reads its
    output box with str() gets a path from a script and this from the
    dialog, and until this class existed the stand-in could only be
    handed strings. `sink` is on the instance only, as in PyQGIS.
    """

    def __init__(self, sink=None, destinationProject=None):
        self.sink = (sink if isinstance(sink, QgsProperty)
                     else QgsProperty(sink))
        self.destinationProject = destinationProject

    def __repr__(self):
        return ("<QgsProcessingOutputLayerDefinition {'sink':%s, "
                "'createOptions': {}}>" % (self.sink.staticValue(),))


def _layer_id(name):
    """The id QGIS gives a new layer: its name, an underscore and a
    fresh UUID, with every character that is not a letter, a digit or
    an underscore turned into one (QgsMapLayer::generateId)."""
    return re.sub(r"\W", "_", f"{name}_{uuid.uuid4()}")


class _WkbType(int):
    """A WKB type, distinguishable from a bare int.

    Real PyQGIS hands parameterAsSink a Qgis.WkbType enum and REFUSES
    an int - "argument 5 has unexpected type 'int'". This simulator
    used to accept anything, so both continental doors passed their
    tests while carrying a call QGIS rejects, and John found it after
    a 10.8 second continental run had already succeeded. A simulator
    that is MORE PERMISSIVE than the thing it simulates certifies the
    wrong code.
    """

    __slots__ = ()


class QgsWkbTypes:
    """Two different numberings live here, which is the trap.

    GEOMETRY types:  Point = 0, Line = 1, Polygon = 2
    WKB types:       Point = 1, LineString = 2, Polygon = 3

    parameterAsSink wants the WKB one. Passing 2 meaning "point"
    silently means POLYGON.
    """
    # BACKLOG 464: the names live on Qgis.GeometryType and Qgis.WkbType
    # now (class Qgis, below); only geometryType() stays here.
    # v1.47.11: a table with NO GEOMETRY. Real PyQGIS has had
    # NoGeometry (WKB 100, geometry type 4) all along; the simulator
    # had never needed it because every EquiPop output until machine 6
    # carried points. An inventory has nothing to put on a map, and
    # inventing a point for it would stack ninety files on the origin.
    # THIRD SPARSE-STUB GAP IN ONE RELEASE, after QMetaType.LongLong
    # and DETable - and the pattern is the same each time: the
    # simulator narrows what a door may ask for, and the narrowing
    # reads as a mistake in the door.

    @staticmethod
    def geometryType(wkb):
        # BACKLOG 464: an ENUM, as QGIS 4 returns it - not an int. A
        # door that compares it with 0, 1 or 2 fails here as it fails
        # there.
        return {1: Qgis.GeometryType.Point, 2: Qgis.GeometryType.Line,
                3: Qgis.GeometryType.Polygon,
                100: Qgis.GeometryType.Null}.get(
                    int(wkb), Qgis.GeometryType.Point)


class _Block:
    def __init__(self, arr):
        self.a = arr

    def value(self, r, c):
        return float(self.a[r][c])


class _Extent:
    def __init__(self, x0, y0, x1, y1):
        self._v = (x0, y0, x1, y1)

    def xMinimum(self):
        return self._v[0]

    def yMaximum(self):
        return self._v[3]

    def width(self):
        return self._v[2] - self._v[0]

    def height(self):
        return self._v[3] - self._v[1]


class _Provider:
    def __init__(self, arr, nodata=None):
        self.arr, self._nd = arr, nodata

    def block(self, band, extent, w, h):
        # v1.66.0, BACKLOG 510: a stack holds several bands, from 1
        if self.arr.ndim == 3:
            return _Block(self.arr[band - 1])
        return _Block(self.arr)

    def sourceNoDataValue(self, band):
        return self._nd


class FakeRasterLayer:
    """Enough of QgsRasterLayer for the friction and slope paths."""

    def __init__(self, arr, xmin=0.0, ymax=1000.0, cw=100.0,
                 ch=100.0, nodata=None, crs="EPSG:3006", source="",
                 name="raster"):
        import numpy as _np
        self.arr = _np.asarray(arr, float)
        self._p = _Provider(self.arr, nodata)
        h, w = self.arr.shape[-2:]
        self._ext = _Extent(xmin, ymax - h * ch, xmin + w * cw, ymax)
        # v1.65.0, BACKLOG 509: tool 3b compares the raster's system
        # with the people's and asks for its file. "" = not a file,
        # so the door reads it through the provider, as here.
        self._crs = QgsCoordinateReferenceSystem(crs)
        self._source = source
        self._name = name          # v1.66.0: a formula names it

    def crs(self):
        return self._crs

    def name(self):
        return self._name

    def source(self):
        return self._source

    def dataProvider(self):
        return self._p

    def extent(self):
        return self._ext

    def width(self):
        return self.arr.shape[-1]

    def height(self):
        return self.arr.shape[-2]

    def bandCount(self):
        """v1.66.0: a 2-D array is one band, a stack its first axis."""
        return self.arr.shape[0] if self.arr.ndim == 3 else 1


class QgsProcessing:
    pass                     # BACKLOG 464: Qgis.ProcessingSourceType


# ------------------------------------------------------- algorithm
class Qgis:
    """v1.62.0. Only what the doors use: the algorithm flags, with the
    values real QGIS gives them (3.36 and later).

    BACKLOG 464, v1.63.7: AS STRICT AS QGIS 4. Under QGIS 4 (Qt 6,
    PyQt6) an enum is a real enum: it is not equal to any number, and
    the old unscoped spellings (QgsProcessing.TypeVector,
    QgsWkbTypes.PointGeometry, ...FlagAdvanced) are gone from this
    simulator. So a door that compares a geometry type with 1, or
    reaches for an old name, fails HERE - not on a user's QGIS 4. Every
    name below exists in QGIS 3.36 and later; the plugin needs 3.38.
    """

    class GeometryType(enum.Enum):
        Point, Line, Polygon, Unknown, Null = 0, 1, 2, 3, 4

    class WkbType:
        # _WkbType, not enum.Enum: parameterAsSink's check (above)
        # wants a WKB type it can tell from a bare int.
        Point = _WkbType(1)
        LineString = _WkbType(2)
        Polygon = _WkbType(3)
        NoGeometry = _WkbType(100)

    class ProcessingSourceType(enum.Enum):
        MapLayer, VectorAnyGeometry, VectorPoint = -2, -1, 0
        VectorLine, VectorPolygon, Raster, File, Vector = 1, 2, 3, 4, 5

    class ProcessingNumberParameterType(enum.Enum):
        Integer, Double = 0, 1

    class ProcessingFieldParameterDataType(enum.Enum):
        Any, Numeric, String, DateTime, Binary, Boolean = -1, 0, 1, 2, 3, 4

    class ProcessingFileParameterBehavior(enum.Enum):
        File, Folder = 0, 1

    class ProcessingParameterFlag(enum.IntFlag):
        # 2 for Advanced: the value real QGIS uses (John, 3.42.1,
        # v1.29.1).
        Advanced = 1 << 1
        Hidden = 1 << 2
        Optional = 1 << 3

    class ProcessingAlgorithmFlag:
        HideFromToolbox = 1 << 1
        HideFromModeler = 1 << 2
        SupportsBatch = 1 << 3
        CanCancel = 1 << 4
        NoThreading = 1 << 6


class _Registry:
    def __init__(self):
        self.providers = {}

    def providerById(self, pid):
        return self.providers.get(pid)


class QgsApplication:
    """v1.62.0: the processing registry tool 0 refreshes. A test puts
    a provider in it with `QgsApplication.registry.providers[...]`."""
    registry = _Registry()

    @staticmethod
    def processingRegistry():
        return QgsApplication.registry


class QgsProcessingAlgorithm:
    """The base QGIS calls. The parameterAs* helpers read from the
    plain dict a test passes in, which is how QGIS works too."""

    def __init__(self):
        self._params = []

    def flags(self):
        """Real QGIS's default: batch and cancel supported."""
        return (Qgis.ProcessingAlgorithmFlag.SupportsBatch
                | Qgis.ProcessingAlgorithmFlag.CanCancel)

    def addParameter(self, p):
        self._params.append(p)
        return True

    def checkParameterValues(self, parameters, context):
        """Real QGIS calls this BEFORE Run and greys the button when
        it returns False. The simulator had no such method, so a door
        overriding it could not be tested at all - and one that calls
        super() would have died with AttributeError in the field
        while every test passed. v1.47.11."""
        return True, ""

    def parameterDefinitions(self):
        return list(self._params)

    def addOutput(self, output):
        """v1.70.0, BACKLOG 548: an output that is not a sink - tool
        3c hands back the layer it wrote into."""
        if not hasattr(self, "_outputs"):
            self._outputs = []
        self._outputs.append(output)
        return True

    def outputDefinitions(self):
        return list(getattr(self, "_outputs", []))

    def initAlgorithm(self, config=None):
        pass

    # -- readers -------------------------------------------------
    def parameterAsSource(self, parameters, name, context):
        return parameters.get(name)

    def parameterAsVectorLayer(self, parameters, name, context):
        """The layer itself (v1.70.0, BACKLOG 548). A feature SOURCE is
        not one: real QGIS gives None for what is not a vector layer,
        so a test cannot pass a source where a layer is needed."""
        v = parameters.get(name)
        if isinstance(v, FakeVectorLayer):
            return v
        # BACKLOG 591: a feature source that came from a layer - the
        # same box gives the source and the layer, as in QGIS
        return getattr(v, "_layer", None)

    def parameterAsString(self, parameters, name, context):
        v = parameters.get(name)
        return "" if v is None else str(v)

    def parameterAsDouble(self, parameters, name, context):
        v = parameters.get(name)
        return 0.0 if v in (None, "") else float(v)

    def parameterAsInt(self, parameters, name, context):
        v = parameters.get(name)
        return 0 if v in (None, "") else int(v)

    def parameterAsBool(self, parameters, name, context):
        return bool(parameters.get(name, False))

    def parameterAsFile(self, parameters, name, context):
        """BACKLOG 38. A path, handed back as the string it is."""
        v = parameters.get(name)
        return "" if v is None else str(v)

    def parameterAsCrs(self, parameters, name, context):
        """None when the box is empty, which is the common case - the
        continental door then lets suggest_projection choose."""
        v = parameters.get(name)
        if v in (None, ""):
            return None
        return v if hasattr(v, "authid") else QgsCoordinateReferenceSystem(v)

    def parameterAsStrings(self, parameters, name, context):
        """v1.29.3: the replacement for parameterAsFields, which QGIS
        deprecated in 3.40. The old name is deliberately NOT defined
        here - a stub is safe when it is STRICTER than the real
        thing, so removing it means no code can quietly go back to
        the deprecated call and still pass its tests."""
        v = parameters.get(name)
        if v in (None, ""):
            return []
        return list(v) if isinstance(v, (list, tuple)) else [str(v)]

    def parameterAsMatrix(self, parameters, name, context):
        """AN EMPTY MATRIX IS [NULL], AND str(NULL) IS 'NULL'.

        Real QGIS 3.42 returns a list holding one empty string for an
        untouched table - and None for the parameter comes back the
        same way. This returned [] instead, so a door that checked the
        cell count for evenness passed every test and refused every
        real empty table. Third time this simulator has been more
        forgiving than the thing it simulates (221 the bare int, 223
        the discarded CRS, 231 the missing reader).
        """
        v = parameters.get(name)
        if v is None or v == [] or v == [""]:
            return [NULL]
        return list(v)

    def parameterAsRasterLayer(self, parameters, name, context):
        return parameters.get(name)

    def parameterAsLayerList(self, parameters, name, context):
        """v1.66.0, BACKLOG 510: tool 3b's rasters box - a list of
        layers, as real PyQGIS returns it."""
        v = parameters.get(name)
        if v is None:
            return []
        return list(v) if isinstance(v, (list, tuple)) else [v]

    def parameterAsEnum(self, parameters, name, context):
        """The SINGULAR form. Real PyQGIS has both - parameterAsEnum
        for a single choice and parameterAsEnums for allowMultiple -
        and this simulator had only the plural, so a door using the
        ordinary single-choice reader failed here while being correct
        in QGIS. The same incompleteness as the sink's CRS.
        """
        v = parameters.get(name, 0)
        if isinstance(v, (list, tuple)):
            return int(v[0]) if v else 0
        return int(v or 0)

    def parameterAsEnums(self, parameters, name, context):
        v = parameters.get(name)
        return list(v) if isinstance(v, (list, tuple)) else (
            [] if v is None else [int(v)])

    def parameterAsSink(self, parameters, name, context, fields,
                        wkb=None, crs=None):
        # Mirror PyQGIS, which refuses a bare int here. See _WkbType.
        if wkb is not None and not isinstance(wkb, _WkbType):
            raise TypeError(
                "QgsProcessingAlgorithm.parameterAsSink(): argument 5 "
                f"has unexpected type '{type(wkb).__name__}' - pass "
                "Qgis.WkbType.Point, not a number.")
        sink = _Sink(fields, wkb, crs)
        sink._box = name
        parameters.setdefault("_sinks", {})[name] = sink
        # BACKLOG 293. The DESTINATION STRING is what a door writes a
        # provenance sidecar beside, so the stub has to hand back what
        # QGIS hands back: a real path when the user chose a file.
        #
        # BACKLOG 560 (GitHub issue 72): AND, FOR A TEMPORARY OUTPUT,
        # THE ID OF THE LAYER QGIS MADE - "Results_1f0c..." for a box
        # labelled Results, a bare name with no folder and no
        # extension. This returned "memory:<name>" from 1.50.0 on,
        # which real QGIS never hands back, so the door's test for "no
        # file to write beside" passed here on a string it would never
        # meet. In a real QGIS the record was then written into the
        # working folder, or lost where that folder cannot be written.
        # The dialog's own form of the box, an object and not a
        # string, is unwrapped as QGIS unwraps it.
        asked = parameters.get(name)
        if isinstance(asked, QgsProcessingOutputLayerDefinition):
            asked = asked.sink.staticValue()
        if isinstance(asked, str) and asked.startswith("ogr:"):
            return sink, f"memory:{name}"
        if isinstance(asked, str) and asked and not (
                asked.startswith("memory:")
                or asked.upper().startswith("TEMPORARY")):
            return sink, asked
        if isinstance(asked, str) and asked.startswith("memory:") \
                and asked[len("memory:"):]:
            return sink, _layer_id(asked[len("memory:"):])
        label = next((d.description() for d in self.parameterDefinitions()
                      if d.name() == name), "")
        return sink, _layer_id(label or name)


class QgsProcessingProvider:
    def __init__(self):
        self._algs = []
        self.refreshed = 0

    def addAlgorithm(self, alg):
        self._algs.append(alg)
        return True

    def algorithms(self):
        return list(self._algs)

    def loadAlgorithms(self):
        pass

    def refreshAlgorithms(self):
        """As QGIS: drop the algorithms and load them again."""
        self._algs = []
        self.loadAlgorithms()
        self.refreshed += 1


# ------------------------------------------------------- installer
_NAMES = [
    "NULL",        # BACKLOG 467: qgis.core exports it, and base.py reads it
    "QgsPointXY", "QgsGeometry", "QgsField", "QgsFields", "QgsFeature",
    "QgsCoordinateReferenceSystem", "QgsCoordinateTransform",
    "QgsProject", "QgsProcessingFeedback", "QgsProcessingException",
    "QgsFeatureSink", "QgsProcessing", "QgsProcessingAlgorithm",
    "QgsProcessingProvider", "QgsProcessingParameterFeatureSource",
    "QgsProcessingParameterField", "QgsProcessingParameterString",
    "QgsProcessingParameterNumber", "QgsProcessingParameterBoolean",
    "QgsProcessingParameterEnum", "QgsProcessingParameterMatrix",
    "QgsProcessingParameterFeatureSink",
    "QgsProcessingParameterVectorLayer",
    "QgsProcessingOutputVectorLayer",
    "QgsProcessingParameterDefinition",
    "QgsProcessingParameterRasterLayer", "QgsProcessingParameterBand",
    "QgsProcessingParameterMultipleLayers",
    "QgsWkbTypes",
    "QgsProcessingParameterFile", "QgsProcessingParameterCrs",
    "QgsProcessingParameterFolderDestination",
    "QgsProperty", "QgsProcessingOutputLayerDefinition",
    "Qgis", "QgsApplication",
]


def install():
    """Put the simulated qgis.core and qgis.PyQt on sys.path."""
    core = types.ModuleType("qgis.core")
    g = globals()
    for n in _NAMES:
        setattr(core, n, g[n])

    qgis = types.ModuleType("qgis")
    qgis.core = core
    pyqt = types.ModuleType("qgis.PyQt")
    qtcore = types.ModuleType("qgis.PyQt.QtCore")
    qtcore.QVariant = QVariant
    qtcore.QMetaType = QMetaType
    pyqt.QtCore = qtcore
    qgis.PyQt = pyqt

    sys.modules.update({"qgis": qgis, "qgis.core": core,
                        "qgis.PyQt": pyqt,
                        "qgis.PyQt.QtCore": qtcore})
    return core


def source_from(table: pd.DataFrame, crs="EPSG:3006", geometry=True):
    """A feature source over a DataFrame with x/y columns."""
    return _Source(table, crs=crs, geometry=geometry)


def gridby_source():
    """Gridby as a QGIS layer would present it - the conformance
    input, so the door is fed exactly what the reference was made
    from."""
    from equipop.datasets import load
    p = load("gridby")["people"].copy()
    return source_from(p[["x", "y", "count_all", "count_group"]])
