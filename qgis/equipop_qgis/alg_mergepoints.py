# -*- coding: utf-8 -*-
"""
alg_mergepoints.py - tool 3d, POINT LAYERS INTO ONE LAYER, QGIS side
(BACKLOG 549; rulings R-70 to R-74).

The half both doors share is equipop/pointmerge.py: which columns the
result has, what each is called, and what a point gets where its own
layer has nothing. What is QGIS's own here: reading the layers - each
placed in the first layer's coordinate system by QGIS's own transform
- and writing the NEW layer, a point at a time. The layers themselves
are only read.
"""
from qgis.core import (Qgis, QgsCoordinateTransform, QgsFeature, QgsField,
                       QgsFields, QgsGeometry, QgsPointXY,
                       QgsProcessingException,
                       QgsProcessingParameterFeatureSink,
                       QgsProcessingParameterMultipleLayers,
                       QgsProcessingParameterString, QgsProject,
                       QgsWkbTypes)
from qgis.PyQt.QtCore import QMetaType

from .base import EquipopAlgorithm, last_flush


def _kind_of(field):
    """What a field holds, as equipop.pointmerge names it, or None for
    a kind the merged layer does not carry (a list, a picture)."""
    t, T = field.type(), QMetaType.Type
    if t in (T.Int, T.UInt, T.LongLong, T.ULongLong, T.Bool):
        return "int"
    if t in (T.Double, getattr(T, "Float", T.Double)):
        return "num"
    if t == T.QString:
        return "text"
    if t in (T.QDate, T.QDateTime, getattr(T, "QTime", T.QDate)):
        return "date"
    return None


class MergePoints(EquipopAlgorithm):
    """Point layers into one layer."""

    EQP_TOOL = "MergePoints"
    EQP_GROUP = "C. Rasters and pixels"
    OUT = "out_merged"

    def name(self):
        return "mergepoints"

    # WRITTEN DOWN, NOT IMPORTED (BACKLOG 218, 78); tests hold it to
    # equipop.doors.help.LABELS.
    EQP_LABEL = "3d. Point layers into one layer"

    def displayName(self):
        return self.EQP_LABEL

    def initAlgorithm(self, config=None):
        self.add(QgsProcessingParameterMultipleLayers(
            "mergelayers", "1. The point layers - two or more, in any "
                           "coordinate systems. The result takes the "
                           "FIRST one's",
            Qgis.ProcessingSourceType.VectorPoint))
        self.add(QgsProcessingParameterString(
            "mergenames", "2. Short names, one per layer in the same "
                          "order, separated by commas - pop, poi "
                          "(empty = the layers' own names)",
            optional=True))
        self.add(QgsProcessingParameterFeatureSink(
            "out_merged", "The merged layer (new)"))

    # -----------------------------------------------------------------
    def processAlgorithm(self, parameters, context, feedback):
        from equipop.doors.report import stage
        from equipop.pointmerge import (SOURCE, MergeError, own_value,
                                        plan, said_about_names,
                                        said_at_the_end, short_names)

        from .alg_gridlayers import _gone
        from .alg_pixels import same_crs
        from .base import check_versions

        ch = self.channel(feedback)
        check_versions(ch)
        layers = [lyr for lyr in self.parameterAsLayerList(
            parameters, "mergelayers", context) if lyr is not None]
        if len(layers) < 2:
            raise QgsProcessingException(
                "Box 1: choose at least two point layers - the ones "
                "that are to become one.")
        for k, lyr in enumerate(layers, 1):
            if QgsWkbTypes.geometryType(lyr.wkbType()) != \
                    Qgis.GeometryType.Point:
                raise QgsProcessingException(
                    f"Box 1, layer {k} ({lyr.name()}): this tool takes "
                    "POINT layers only for now. Lines and areas are "
                    "not merged.")
            if not lyr.crs().isValid():
                raise QgsProcessingException(
                    f"Box 1, layer {k} ({lyr.name()}) has NO COORDINATE "
                    "SYSTEM, so its points cannot be placed with the "
                    "others'. Give it one first (Layer Properties, "
                    "Source), and run again.")
        try:
            shorts = short_names(
                [lyr.name() for lyr in layers],
                self.parameterAsString(parameters, "mergenames", context))
        except MergeError as bad:
            raise QgsProcessingException(str(bad))

        # every layer's own fields, without the format's row number
        own, skipped = [], []
        for k, lyr in enumerate(layers):
            pk = set(lyr.dataProvider().pkAttributeIndexes())
            fields, mine = lyr.fields(), []
            for i in range(len(fields)):
                if i in pk:
                    continue
                f = fields.field(i)
                kind = _kind_of(f)
                if kind is None:
                    skipped.append(f"{shorts[k]}'s {f.name()}")
                    continue
                mine.append((f.name(), kind, f.type()))
            own.append(mine)
        try:
            pl = plan([[(n, kind) for n, kind, _t in mine]
                       for mine in own], shorts)
        except MergeError as bad:
            raise QgsProcessingException(str(bad))
        self.refuse_long_names(parameters, pl.names(), out="out_merged")

        types = {(k, n): t for k, mine in enumerate(own)
                 for n, _kind, t in mine}
        out_fields = QgsFields()
        out_fields.append(QgsField(SOURCE, QMetaType.Type.QString))
        for c in pl.columns:
            out_fields.append(QgsField(c.name, types[(c.layer, c.field)]))
        # BACKLOG 556, the external review of 1.69.0.dev20: the merged
        # layer written where one of its layers is. R-71 - the layers
        # merged are left as they are - and a bare GeoPackage path
        # replaces the WHOLE file, every layer in it (tried in QGIS)
        from equipop.pointmerge import writes_over
        target = (self.parameterAsOutputLayer(parameters, "out_merged",
                                              context)
                  if hasattr(self, "parameterAsOutputLayer")
                  else parameters.get("out_merged"))
        for k, lyr in enumerate(layers, 1):
            source = getattr(lyr, "source", None)
            if source is not None and writes_over(target, source()):
                raise QgsProcessingException(
                    f"The merged layer would be written where layer {k} "
                    f"({lyr.name()}) is - over it, or over the whole "
                    "file that holds it. Tool 3d leaves the layers it "
                    "merges as they are: give the merged layer a new "
                    "file, or a new layer name in that GeoPackage.")
        crs = layers[0].crs()
        sink, dest = self.parameterAsSink(
            parameters, "out_merged", context, out_fields,
            Qgis.WkbType.Point, crs)
        if sink is None:
            raise QgsProcessingException(
                "No merged layer was created - choose a destination "
                "for it.")

        for k, lyr in enumerate(layers):
            where = (f"in {lyr.crs().authid()} - the result's system"
                     if k == 0 else
                     f"in {lyr.crs().authid()}"
                     + ("" if same_crs(lyr.crs(), crs) else
                        f", placed in {crs.authid()} by QGIS for this "
                        "run"))
            ch.info(f"Layer {k + 1}, '{shorts[k]}' ({lyr.name()}): "
                    f"{lyr.featureCount():,} points, {where}.")
        for line in said_about_names(pl):
            ch.info(line)
        if skipped:
            ch.warning(
                "Not carried into the result, because the field holds "
                "neither numbers, text nor dates: "
                + ", ".join(skipped) + ".")

        fills, kinds = pl.fills(), [c.kind for c in pl.columns]
        counts, left_out = [], []
        for k, lyr in enumerate(layers):
            with stage(ch, f"writing the points of '{shorts[k]}'"):
                tr = None
                if not same_crs(lyr.crs(), crs):
                    ctx = (context.transformContext()
                           if context is not None
                           else QgsProject.instance().transformContext())
                    tr = QgsCoordinateTransform(lyr.crs(), crs, ctx)
                names = lyr.fields().names()
                at = [None if p is None else names.index(p)
                      for p in pl.picks(k)]
                mark = (None if pl.carried[k] is None
                        else names.index(pl.carried[k]))
                n = gone = several = 0
                for f in lyr.getFeatures():
                    if feedback.isCanceled():
                        raise QgsProcessingException(
                            "Cancelled. The layers are as they were; "
                            "the merged layer is not complete - run "
                            "again.")
                    g = f.geometry()
                    if g is None or g.isEmpty():
                        gone += 1
                        continue
                    if tr is not None:
                        g = QgsGeometry(g)
                        g.transform(tr)
                    try:
                        p = g.asPoint()
                    except (TypeError, ValueError):
                        # a multipoint: of one point, that point
                        pts = list(g.asMultiPoint())
                        if len(pts) == 1:
                            p = pts[0]
                        else:
                            several += 1
                            p = g.centroid().asPoint()
                    attrs = f.attributes()
                    name = shorts[k]
                    if mark is not None and not _gone(attrs[mark]) \
                            and str(attrs[mark]).strip():
                        name = str(attrs[mark])
                    row = [name]
                    for i, fill, kind in zip(at, fills, kinds):
                        if i is None:
                            row.append(fill)
                        else:
                            v = attrs[i]
                            row.append(own_value(
                                None if _gone(v) else v, kind))
                    nf = QgsFeature(out_fields)
                    nf.setGeometry(QgsGeometry.fromPointXY(
                        QgsPointXY(p.x(), p.y())))
                    nf.setAttributes(row)
                    if sink.addFeature(nf) is False:
                        raise QgsProcessingException(
                            f"The merged layer refused a point of "
                            f"'{shorts[k]}' after {sum(counts) + n:,} "
                            "were written. Try a GeoPackage "
                            "destination. The layers themselves are "
                            "as they were.")
                    n += 1
                counts.append(n)
                left_out.append(gone)
                if several:
                    ch.warning(
                        f"{several:,} features of '{shorts[k]}' hold "
                        "several points each (multipoints). Each is "
                        "ONE row here, at the middle of its points. If "
                        "every point is to be a row, make single "
                        "points of the layer first (Vector, Geometry "
                        "Tools, Multipart to Singleparts) and run "
                        "again.")
        last_flush(sink, self.output_words(parameters, "out_merged"))  # 570
        for line in said_at_the_end(pl, counts, left_out,
                                    "the merged layer"):
            ch.info(line)
        return {"out_merged": dest}
