# -*- coding: utf-8 -*-
"""
alg_gridlayers.py - tool 3c, LAYERS ONTO THE POPULATION GRID, QGIS side
(BACKLOG 548; rulings R-66 to R-69).

The half both doors share is equipop/doors/griddoor.py, and the
arithmetic is equipop/gridmerge.py. What is QGIS's own here: reading the
grid table's points and fields, reading the layer to add - placed in the
table's coordinate system by QGIS's own transform - and WRITING INTO THE
TABLE ITSELF: the new columns on the rows it has, then the rows that are
new (R-69: the same file, not a copy).

Writing into a layer the project holds is done on QGIS's main thread
(the NoThreading flag), through the layer's own provider. Nothing is
written until everything has been worked out, and if a step of the
writing fails the columns already added are taken away again.
"""
from qgis.core import (Qgis, QgsCoordinateTransform, QgsFeature, QgsField,
                       QgsGeometry, QgsPointXY, QgsProcessingException,
                       QgsProcessingOutputVectorLayer,
                       QgsProcessingParameterEnum,
                       QgsProcessingParameterFeatureSource,
                       QgsProcessingParameterField,
                       QgsProcessingParameterString,
                       QgsProcessingParameterVectorLayer, QgsProject,
                       QgsWkbTypes)
from qgis.PyQt.QtCore import QMetaType

import numpy as np

from .base import EquipopAlgorithm, algorithm_flag


class GridLayers(EquipopAlgorithm):
    """Another layer's classes as columns of a grid table."""

    EQP_TOOL = "GridLayers"
    EQP_GROUP = "C. Rasters and pixels"

    def name(self):
        return "gridlayers"

    # WRITTEN DOWN, NOT IMPORTED (BACKLOG 218, 78); tests hold it to
    # equipop.doors.help.LABELS, and the choices below to griddoor.
    EQP_LABEL = "3c. Layers onto the population grid"

    def displayName(self):
        return self.EQP_LABEL

    HOW_LABELS = (
        "Points are counted, lines give metres, areas give the share of "
        "the cell (default)",
        "Count - the features whose midpoint lies in the cell",
        "Present - 1 where the class touches the cell, 0 elsewhere")

    def flags(self):
        """On the main thread: the tool writes into a layer the project
        holds, which only that thread may do."""
        f = super().flags()
        main = algorithm_flag("NoThreading")
        return f | main if main is not None else f

    def initAlgorithm(self, config=None):
        self.add(QgsProcessingParameterVectorLayer(
            "gridtable", "1. The grid table - tool 3's points (its k "
                         "box left empty), or a table this tool has "
                         "added to. The new columns go INTO it",
            [Qgis.ProcessingSourceType.VectorPoint]))
        self.add(QgsProcessingParameterFeatureSource(
            "gridlayer", "2. The layer to add - points, lines or "
                         "areas, in any coordinate system"))
        self.add(QgsProcessingParameterField(
            "gridclass", "3. The class field - fclass, highway, "
                         "landuse (empty = the layer whole, as one "
                         "column)",
            parentLayerParameterName="gridlayer", optional=True))
        self.add(QgsProcessingParameterString(
            "gridclasses", "4. The classes you want, separated by "
                           "commas - pharmacy, school; several under a "
                           "name of your own: food=cafe+restaurant",
            optional=True))
        self.add(QgsProcessingParameterString(
            "gridname", "5. Short name for this layer - it starts each "
                        "new column: pois gives pois_pharmacy"))
        self.add(QgsProcessingParameterEnum(
            "gridhow", "6. What a cell gets",
            options=list(self.HOW_LABELS), defaultValue=0))
        self.addOutput(QgsProcessingOutputVectorLayer(
            "OUTPUT", "The grid table, with its new columns"))

    def _boxes(self, parameters, context):
        return (self.parameterAsString(parameters, "gridclass", context),
                self.parameterAsString(parameters, "gridclasses",
                                       context),
                self.parameterAsString(parameters, "gridname", context))

    def checkParameterValues(self, parameters, context):
        """Boxes that contradict each other, refused while the dialog
        is still open."""
        from equipop.doors.griddoor import box_problem
        clash = box_problem(*self._boxes(parameters, context))
        if clash:
            return False, clash
        return super().checkParameterValues(parameters, context)

    # -----------------------------------------------------------------
    def processAlgorithm(self, parameters, context, feedback):
        from equipop.doors.griddoor import (HOW_KEYS, GridMergeError,
                                            check_found, plan, run)
        from equipop.doors.report import stage

        from .alg_areas import _crs_for_pyproj
        from .alg_pixels import same_crs
        from .base import check_versions

        ch = self.channel(feedback)
        check_versions(ch)
        layer = self.parameterAsVectorLayer(parameters, "gridtable",
                                            context)
        src = self.parameterAsSource(parameters, "gridlayer", context)
        if layer is None:
            raise QgsProcessingException("Box 1: choose the grid table.")
        if src is None:
            raise QgsProcessingException("Box 2: choose the layer to "
                                         "add.")
        if QgsWkbTypes.geometryType(layer.wkbType()) != \
                Qgis.GeometryType.Point:
            raise QgsProcessingException(
                "Box 1 takes POINTS, one per grid cell - tool 3's "
                "output with its k box left empty.")
        if layer.isEditable():
            raise QgsProcessingException(
                "The grid table is being edited in QGIS. Save or "
                "cancel the edits (the pencil button), then run again: "
                "this tool writes into the table itself.")
        class_f, classes_text, short = self._boxes(parameters, context)
        how = HOW_KEYS[int(self.parameterAsEnum(parameters, "gridhow",
                                                context) or 0)]
        prov = layer.dataProvider()
        cap = 10 if "shapefile" in str(prov.storageType()).lower() \
            else None
        try:
            pl = plan(class_f, classes_text, short,
                      layer.fields().names(), cap=cap)
        except GridMergeError as bad:
            raise QgsProcessingException(str(bad))

        with stage(ch, "reading the layer to add"):
            kind, shapes, classes, counts = self._read_layer(
                src, layer.crs(), class_f, pl, context, feedback,
                same_crs, ch)
        try:
            check_found(pl, counts, class_f)
        except GridMergeError as bad:
            raise QgsProcessingException(str(bad))
        with stage(ch, "reading the grid table"):
            fids, x, y, columns = self._read_table(layer, feedback)
        try:
            with stage(ch, "calculating"):
                res = run(pl, x, y, columns, kind, shapes, classes,
                          how=how, crs=_crs_for_pyproj(layer.crs()),
                          counts=counts,
                          layer_name=(src.sourceName() or "the layer"),
                          say=ch.info, warn=ch.warning)
        except GridMergeError as bad:
            raise QgsProcessingException(str(bad))
        if feedback.isCanceled():
            raise QgsProcessingException(
                "Cancelled before anything was written: the table is "
                "as it was.")
        with stage(ch, "writing into the table"):
            self._write(layer, prov, fids, res, ch)
        if "memory" in str(prov.storageType()).lower():
            ch.warning(
                "The grid table is a TEMPORARY layer. Its new columns "
                "are lost when QGIS closes unless you save it: "
                "right-click the layer, Export, Save Features As.")
        return {"OUTPUT": layer.id()}

    # -----------------------------------------------------------------
    @staticmethod
    def _read_layer(src, to_crs, class_f, pl, context, feedback,
                    same_crs, ch):
        """The layer's shapes in the table's coordinate system, only
        those of a class that was asked for; and how many features
        every class has, for the messages."""
        from equipop.doors.griddoor import class_text

        from .alg_continental import _geometry_parts

        t = QgsWkbTypes.geometryType(src.wkbType())
        kind = {Qgis.GeometryType.Point: "point",
                Qgis.GeometryType.Line: "line",
                Qgis.GeometryType.Polygon: "polygon"}.get(t)
        if kind is None:
            raise QgsProcessingException(
                "Box 2: that layer has no points, lines or areas to "
                "put on the grid.")
        tr = None
        if not same_crs(src.sourceCrs(), to_crs):
            ctx = (context.transformContext() if context is not None
                   else QgsProject.instance().transformContext())
            tr = QgsCoordinateTransform(src.sourceCrs(), to_crs, ctx)
            ch.info(f"The layer is in {src.sourceCrs().authid()}; it is "
                    f"placed in the table's system ({to_crs.authid()}) "
                    "by QGIS for this run. The layer itself is not "
                    "changed.")
        xs, ys, shapes, classes, counts = [], [], [], [], {}
        for f in src.getFeatures():
            if feedback.isCanceled():
                raise QgsProcessingException(
                    "Cancelled before anything was written: the table "
                    "is as it was.")
            c = ""
            if class_f:
                v = f[class_f]
                c = "" if _gone(v) else class_text(v)
                counts[c] = counts.get(c, 0) + 1
                if not pl.wants(c):
                    continue
            g = f.geometry()
            if g is None or g.isEmpty():
                if kind == "point":
                    xs.append(np.nan)
                    ys.append(np.nan)
                else:
                    shapes.append([])
                classes.append(c)
                continue
            if tr is not None:
                g = QgsGeometry(g)
                g.transform(tr)
            if kind == "point":
                p = _point_of(g)
                xs.append(p.x())
                ys.append(p.y())
            else:
                got = _geometry_parts(g)
                shapes.append(got["parts"] if got else [])
            classes.append(c)
        if kind == "point":
            shapes = (np.asarray(xs, float), np.asarray(ys, float))
        return kind, shapes, (classes if class_f else None), counts

    @staticmethod
    def _read_table(layer, feedback):
        """The table's rows: feature id, point, and every field but
        the format's own row number (a GeoPackage's fid), which is not
        the user's column and is left to the format."""
        fields = layer.fields()
        names = fields.names()
        numeric = [fields.field(k).isNumeric() for k in range(len(names))]
        own = set(layer.dataProvider().pkAttributeIndexes())
        fids, x, y = [], [], []
        cols = [[] for _ in names]
        for f in layer.getFeatures():
            if feedback.isCanceled():
                raise QgsProcessingException(
                    "Cancelled before anything was written: the table "
                    "is as it was.")
            g = f.geometry()
            if g is None or g.isEmpty():
                raise QgsProcessingException(
                    "The grid table has a row without a point, so its "
                    "cell is not known. Remove the rows without "
                    "geometry first.")
            p = _point_of(g)
            fids.append(f.id())
            x.append(p.x())
            y.append(p.y())
            for k, v in enumerate(f.attributes()):
                if k in own:
                    continue
                if numeric[k]:
                    cols[k].append(np.nan if _gone(v) else float(v))
                else:
                    cols[k].append("" if _gone(v) else str(v))
        columns = {n: (np.asarray(cols[k], float) if numeric[k]
                       else np.asarray(cols[k], object))
                   for k, n in enumerate(names) if k not in own}
        return fids, np.asarray(x, float), np.asarray(y, float), columns

    @staticmethod
    def _write(layer, prov, fids, res, ch):
        """The new columns on the table's rows, then the new rows.
        A step that fails takes the new columns away again."""
        from equipop.doors.griddoor import as_whole

        def undo(added=()):
            if added:
                prov.deleteFeatures(list(added))
            idx = [layer.fields().indexFromName(n) for n in res.names]
            idx = [k for k in idx if k >= 0]
            if idx:
                prov.deleteAttributes(idx)
            layer.updateFields()

        if not prov.addAttributes(
                [QgsField(n, QMetaType.Type.Double) for n in res.names]):
            layer.updateFields()
            undo()
            raise QgsProcessingException(
                "The grid table's format does not take new columns "
                "from QGIS. Save the table as a GeoPackage (.gpkg) and "
                "run again on that. Nothing was changed.")
        layer.updateFields()
        at = {n: layer.fields().indexFromName(n) for n in res.names}
        if min(at.values()) < 0:
            undo()
            raise QgsProcessingException(
                "The grid table's format changed the names of the new "
                "columns, so they were taken away again. Save the "
                "table as a GeoPackage (.gpkg) and run again on that.")
        if fids:
            changes = {
                fid: {at[n]: float(res.old[n][r]) for n in res.names}
                for r, fid in enumerate(fids)}
            if not prov.changeAttributeValues(changes):
                undo()
                raise QgsProcessingException(
                    "QGIS could not write the new columns' values into "
                    "the grid table, so the columns were taken away "
                    "again. Is the file open in another program, or "
                    "read-only?")
        m = len(res.new_x)
        if m:
            fields = layer.fields()
            order = fields.names()
            own = set(prov.pkAttributeIndexes())
            whole = {QMetaType.Type.Int, QMetaType.Type.LongLong,
                     QMetaType.Type.UInt, QMetaType.Type.ULongLong}
            feats = []
            for r in range(m):
                nf = QgsFeature(fields)
                nf.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(
                    float(res.new_x[r]), float(res.new_y[r]))))
                row = []
                for k, n in enumerate(order):
                    if k in own:          # the format numbers the row
                        row.append(None)
                        continue
                    v = res.rows[n][r]
                    fld = fields.field(k)
                    if not fld.isNumeric():
                        row.append(str(v) if str(v) != "" else None)
                    elif fld.type() in whole:
                        row.append(as_whole(v))
                    else:
                        row.append(float(v))
                nf.setAttributes(row)
                feats.append(nf)
            ok, added = prov.addFeatures(feats)
            if not ok:
                undo([f.id() for f in (added or [])])
                raise QgsProcessingException(
                    f"QGIS could not add the {m:,} new rows to the "
                    "grid table, so the new columns were taken away "
                    "again. Is the file open in another program, or "
                    "read-only?")
        # the provider was written to directly: tell the layer, so an
        # open attribute table and the map show what is in the file
        layer.updateExtents()
        layer.reload()
        layer.triggerRepaint()
        from equipop.doors.griddoor import written
        for line in written(res, len(fids)):
            ch.info(line)


def _gone(v):
    """A QGIS attribute that is not there: None (QGIS 4), the NULL
    object (QGIS 3), or a number that is not a number."""
    if v is None:
        return True
    if isinstance(v, str):
        return False
    try:
        from qgis.core import NULL
        if v == NULL:
            return True
    except ImportError:                   # pragma: no cover
        pass
    return isinstance(v, float) and v != v


def _point_of(g):
    """A point geometry's point; a multipoint of one point is that
    point, of several their midpoint."""
    try:
        return g.asPoint()
    except (TypeError, ValueError):
        pass
    pts = list(g.asMultiPoint())
    if len(pts) == 1:
        return pts[0]
    return g.centroid().asPoint()
