# -*- coding: utf-8 -*-
"""
alg_areas.py - tool 1b, SUMMARIES BY AREA, QGIS side (BACKLOG 521;
rulings R-61 and R-62; hexagons BACKLOG 533, R-64).

The half both doors share is equipop/doors/areasdoor.py, and the
geometry is equipop/zones.py - or equipop/hexareas.py, when the tool
makes its own areas as hexagons. What is QGIS's own here: reading the
points (in degrees they are placed in metres, as every tool does), the
areas in the same system by QGIS's own transform, and writing the areas
- or the hexagons, as a new polygon layer - and, if asked, the points
back with their results.
"""
from qgis.core import (Qgis, QgsCoordinateTransform, QgsFeature,
                       QgsField, QgsFields, QgsGeometry, QgsPointXY,
                       QgsProcessingException, QgsProcessingParameterEnum,
                       QgsProcessingParameterFeatureSink,
                       QgsProcessingParameterFeatureSource,
                       QgsProcessingParameterField,
                       QgsProcessingParameterString, QgsProject,
                       QgsWkbTypes)
from qgis.PyQt.QtCore import QMetaType

import numpy as np

from .base import EquipopAlgorithm, last_flush


#: the layer's distance unit, as the messages say it (the 1.67.0
#: review: a 50-foot snap was reported as "50 m away")
_UNIT_SHORT = {"metres": "m", "map units": "map units", "feet": "ft",
               "US survey feet": "ft (US)", "kilometres": "km",
               "yards": "yd", "miles": "mi", "degrees": "degrees"}


class AreaSummaries(EquipopAlgorithm):
    """Points summarised over areas: wards, tracts, municipalities."""

    EQP_TOOL = "AreaSummaries"
    EQP_GROUP = "A. Neighbourhoods"
    OUT = "out_areas"

    def name(self):
        return "areasummaries"

    # WRITTEN DOWN, NOT IMPORTED (BACKLOG 218, 78); tests hold it to
    # equipop.doors.help.LABELS, and the choices below to areasdoor.
    EQP_LABEL = "1b. Summaries by area"

    def displayName(self):
        return self.EQP_LABEL

    STAT_LABELS = ("Mean", "Median", "Minimum", "Maximum", "Sum",
                   "Variance", "Standard deviation", "Range", "Gini",
                   "Theil", "10th percentile", "25th percentile",
                   "75th percentile", "90th percentile")
    OUTSIDE_LABELS = ("Snapped to the nearest area (default)",
                      "Left out, and counted in the messages")
    HEX_LABELS = (
        "No hexagons: use the areas layer (default)",
        "Own hexagons 107.5 m across - about the area of a 100 m square",
        "Own hexagons 268.6 m across - about the area of a 250 m square",
        "Own hexagons 537.3 m across - about the area of a 500 m square",
        "Own hexagons 1,074.6 m across - about the area of a 1 km square",
        "Own hexagons, the width typed in the next box",
        "H3 resolution 5 - about the area of a 16 km square",
        "H3 resolution 6 - about the area of a 6 km square",
        "H3 resolution 7 - about the area of a 2.3 km square",
        "H3 resolution 8 - about the area of an 860 m square",
        "H3 resolution 9 - about the area of a 320 m square",
        "H3 resolution 10 - about the area of a 120 m square",
        "H3 resolution 11 - about the area of a 46 m square")

    def initAlgorithm(self, config=None):
        self.add(QgsProcessingParameterFeatureSource(
            "areapoints", "1. The points - people, addresses, grid "
                          "centres, or a tool's output",
            [Qgis.ProcessingSourceType.VectorPoint]))
        self.add(QgsProcessingParameterFeatureSource(
            "areas", "2. The areas - wards, tracts, municipalities (may "
                     "overlap); or hexagons in box 3",
            [Qgis.ProcessingSourceType.VectorPolygon], optional=True))
        self.add(QgsProcessingParameterEnum(
            "areahex", "3. Or hexagons, made by the tool where the "
                       "points are", options=list(self.HEX_LABELS),
            defaultValue=0))
        self.add(QgsProcessingParameterString(
            "areahexwidth", "4. Width of own hexagons, metres across the "
                            "flats (for the typed line in box 3)",
            optional=True))
        self.add(QgsProcessingParameterField(
            "areaname", "5. The field that names each area (optional)",
            parentLayerParameterName="areas", optional=True))
        self.add(QgsProcessingParameterField(
            "arealevel", "6. Level field - which areas belong together, "
                         "when they overlap (optional)",
            parentLayerParameterName="areas", optional=True))
        self.add(QgsProcessingParameterField(
            "areapeople", "7. People per point (empty = one each)",
            parentLayerParameterName="areapoints",
            type=Qgis.ProcessingFieldParameterDataType.Numeric,
            optional=True))
        self.add(QgsProcessingParameterField(
            "areacounts", "8. Count fields to sum and share (optional)",
            parentLayerParameterName="areapoints",
            type=Qgis.ProcessingFieldParameterDataType.Numeric,
            allowMultiple=True, optional=True))
        self.add(QgsProcessingParameterField(
            "areavalues", "9. Value fields to summarise (optional)",
            parentLayerParameterName="areapoints",
            type=Qgis.ProcessingFieldParameterDataType.Numeric,
            allowMultiple=True, optional=True))
        self.add(QgsProcessingParameterEnum(
            "areastats", "10. Statistics of the value fields",
            options=list(self.STAT_LABELS), allowMultiple=True,
            defaultValue=[0, 1], optional=True))
        self.add(QgsProcessingParameterString(
            "areahide", "11. Hide areas with fewer than ... people "
                        "(empty = hide none)", optional=True))
        self.add(QgsProcessingParameterEnum(
            "areaoutside", "12. Points in no area",
            options=list(self.OUTSIDE_LABELS), defaultValue=0))
        self.add(QgsProcessingParameterString(
            "areasnap", "13. Snap only within ... metres (empty = any "
                        "distance)", optional=True))
        self.add(QgsProcessingParameterFeatureSink(
            "out_areas", "The areas - or hexagons - with their results"))
        self.add(QgsProcessingParameterFeatureSink(
            "out_points", "The points, with their area's results "
                          "(optional)", optional=True,
            createByDefault=False))

    def _boxes(self, parameters, context):
        from equipop.doors.areasdoor import OUTSIDE_KEYS, STAT_KEYS
        ticked = self.parameterAsEnums(parameters, "areastats", context)
        choice = self.parameterAsEnum(parameters, "areaoutside", context)
        return dict(stats=[STAT_KEYS[int(i)] for i in (ticked or [])],
                    min_people=self.parameterAsString(
                        parameters, "areahide", context),
                    outside=OUTSIDE_KEYS[int(choice or 0)],
                    snap_within=self.parameterAsString(
                        parameters, "areasnap", context))

    def _hexagons(self, parameters, context):
        """Boxes 3 and 4 -> an equipop.hexareas.Grid, or None."""
        from equipop.doors.areasdoor import HEX_KEYS, hex_of
        i = int(self.parameterAsEnum(parameters, "areahex", context) or 0)
        return hex_of(HEX_KEYS[i] if 0 <= i < len(HEX_KEYS) else "",
                      self.parameterAsString(parameters, "areahexwidth",
                                             context))

    @staticmethod
    def _areas_or_hexagons(parameters, grid):
        """A sentence when boxes 2 and 3 do not say one thing, else
        None: an areas layer OR hexagons (BACKLOG 533)."""
        from equipop.doors.areasdoor import areas_or_hexagons

        def given(name):
            return parameters.get(name) not in (None, "", [])
        return areas_or_hexagons(
            given("areas"), grid, given("areaname") or given("arealevel"),
            str(parameters.get("areasnap") or ""))

    def checkParameterValues(self, parameters, context):
        """The typed boxes refused while the dialog is still open."""
        from equipop.doors.areasdoor import parse_boxes
        from equipop.doors.numbers import BadNumber
        try:
            parse_boxes(**self._boxes(parameters, context))
            grid = self._hexagons(parameters, context)
        except BadNumber as bad:
            return False, str(bad)
        clash = self._areas_or_hexagons(parameters, grid)
        if clash:
            return False, clash
        return super().checkParameterValues(parameters, context)

    # -----------------------------------------------------------------
    def processAlgorithm(self, parameters, context, feedback):
        import pandas as pd
        from equipop.doors.areasdoor import (describe, parse_boxes, run,
                                             run_hexagons)
        from equipop.doors.numbers import BadNumber
        from equipop.doors.report import stage
        from equipop.zones import Areas

        from .alg_pixels import same_crs
        from .barriers import _paths_of
        from .base import _crs_unit_name, check_versions

        ch = self.channel(feedback)
        check_versions(ch)
        src_p = self.parameterAsSource(parameters, "areapoints", context)
        src_a = self.parameterAsSource(parameters, "areas", context)
        if src_p is None:
            raise QgsProcessingException("Box 1: choose the points "
                                         "layer.")
        try:
            kw = parse_boxes(**self._boxes(parameters, context))
            grid = self._hexagons(parameters, context)
        except BadNumber as bad:
            raise QgsProcessingException(str(bad))
        clash = self._areas_or_hexagons(
            dict(parameters, areas=src_a), grid)
        if clash:
            raise QgsProcessingException(clash)
        name_f = self.parameterAsString(parameters, "areaname", context)
        level_f = self.parameterAsString(parameters, "arealevel", context)
        people_f = self.parameterAsString(parameters, "areapeople",
                                          context)
        counts = list(self.parameterAsStrings(parameters, "areacounts",
                                              context) or [])
        values = list(self.parameterAsStrings(parameters, "areavalues",
                                              context) or [])
        if src_a is not None and QgsWkbTypes.geometryType(
                src_a.wkbType()) != Qgis.GeometryType.Polygon:
            raise QgsProcessingException(
                "Box 2 takes POLYGONS - the areas to summarise over.")

        with stage(ch, "reading the points"):
            po = self.read_points(src_p, feedback)
            feats_p = self._features
        work = self.working_crs
        unit = _crs_unit_name(work)
        want_points = parameters.get("out_points") not in (None, "")
        if grid is not None:
            frame = self._frame(po, people_f, counts, values)
            try:
                with stage(ch, "calculating"):
                    table, hx, pts, _ = run_hexagons(
                        frame, np.asarray(po.data["x"], float),
                        np.asarray(po.data["y"], float), grid,
                        crs=_crs_for_pyproj(work), people=people_f or None,
                        counts=counts, values=values, stats=kw["stats"],
                        min_people=kw["min_people"],
                        want_points=want_points, say=ch.info,
                        unit=_UNIT_SHORT.get(unit, unit))
            except BadNumber as bad:
                raise QgsProcessingException(str(bad))
            texts = describe(counts, values, kw["stats"])
            out = {}
            with stage(ch, "writing output"):
                out["out_areas"] = self._write_hexagons(
                    parameters, context, work, hx, table, texts, ch)
                if pts is not None:
                    out["out_points"] = self._write_points(
                        parameters, context, src_p, feats_p, pts, texts,
                        feedback)
            return out
        if unit not in ("metres", "map units") and \
                kw["snap_within"] is not None:
            raise QgsProcessingException(
                f"The points are in {unit}, and 'snap only within' is "
                "read in metres. Leave that box empty, or save the "
                "points in a system in metres.")
        with stage(ch, "reading the areas"):
            feats_a = list(src_a.getFeatures())
            tr = None
            if not same_crs(src_a.sourceCrs(), work):
                ctx = (context.transformContext() if context is not None
                       else QgsProject.instance().transformContext())
                tr = QgsCoordinateTransform(src_a.sourceCrs(), work, ctx)
                ch.info(f"The areas are in {src_a.sourceCrs().authid()}; "
                        f"they are placed in the points' system "
                        f"({work.authid()}) by QGIS for this run. The "
                        "layer itself is not changed.")
            rings = []
            for f in feats_a:
                g = f.geometry()
                if g is None or g.isEmpty():
                    rings.append([])
                    continue
                if tr is not None:
                    g = QgsGeometry(g)
                    g.transform(tr)
                rings.append([r for part in _paths_of(g) for r in part])
            # without a name field the areas are numbered 1, 2, 3 in
            # the layer's order - in Pro too; a feature id is not (a
            # shapefile counts from 0, a GeoPackage from 1)
            names = ([("" if f[name_f] is None else str(f[name_f]))
                      for f in feats_a] if name_f else None)
            levels = ([("" if f[level_f] is None else str(f[level_f]))
                       for f in feats_a] if level_f else None)
        frame = self._frame(po, people_f, counts, values)
        try:
            with stage(ch, "calculating"):
                table, pts, _ = run(
                    frame, np.asarray(po.data["x"], float),
                    np.asarray(po.data["y"], float), Areas(rings),
                    names=names, levels=levels, people=people_f or None,
                    counts=counts, values=values,
                    want_points=want_points, say=ch.info,
                    unit=_UNIT_SHORT.get(unit, unit), **kw)
        except BadNumber as bad:
            raise QgsProcessingException(str(bad))
        texts = describe(counts, values, kw["stats"], levels)
        out = {}
        with stage(ch, "writing output"):
            order = list(table.columns)
            out["out_areas"] = self.write(
                parameters, context, src_a,
                {c: table[c].to_numpy(float) for c in order}, order,
                feedback, descriptions=texts, out="out_areas",
                features=feats_a)
            if pts is not None:
                out["out_points"] = self._write_points(
                    parameters, context, src_p, feats_p, pts, texts,
                    feedback)
        return out

    @staticmethod
    def _frame(po, people_f, counts, values):
        """The points' fields as numbers, one row per point even with
        every optional field blank: a frame built from no columns has
        no rows, and 1.67.0 then said "The points layer has no points"
        (the 1.67.0 review)."""
        import pandas as pd
        frame = pd.DataFrame(index=pd.RangeIndex(len(po.data["x"])))
        for c in [people_f] + counts + values:
            if c:
                frame[c] = pd.to_numeric(pd.Series(list(po.data[c])),
                                         errors="coerce").to_numpy()
        return frame

    def _write_points(self, parameters, context, src_p, feats_p, pts,
                      texts, feedback):
        import pandas as pd
        order = list(pts.columns)
        words = [c for c in order
                 if not pd.api.types.is_numeric_dtype(pts[c])]
        return self.write(
            parameters, context, src_p,
            {c: (pts[c].to_numpy(object) if c in words
                 else pts[c].to_numpy(float)) for c in order},
            order, feedback, descriptions=texts, out="out_points",
            features=feats_p, text_columns=words)

    def _write_hexagons(self, parameters, context, crs, hx, table, texts,
                        ch):
        """The hexagons as a NEW polygon layer in the points' system
        (BACKLOG 533): Hexagon - the id, H3's index or q|r - then the
        results, row j outlined by hx.rings[j]."""
        order = list(table.columns)
        names = ["Hexagon"] + order
        self.refuse_long_names(parameters, names, out="out_areas")
        fields = QgsFields()
        for name in names:
            f = QgsField(name, QMetaType.Type.QString if name == "Hexagon"
                         else QMetaType.Type.Double)
            if texts.get(name):
                f.setAlias(texts[name])
            fields.append(f)
        sink, dest = self.parameterAsSink(
            parameters, "out_areas", context, fields,
            Qgis.WkbType.Polygon, crs)
        if sink is None:
            raise QgsProcessingException(
                "No output was created - choose a destination for the "
                "hexagons.")
        cols = {c: table[c].to_numpy(float) for c in order}
        written = 0
        for j, (hid, ring) in enumerate(zip(hx.ids, hx.rings)):
            nf = QgsFeature(fields)
            nf.setGeometry(QgsGeometry.fromPolygonXY(
                [[QgsPointXY(float(a), float(b)) for a, b in ring]]))
            nf.setAttributes([str(hid)] + [
                None if not np.isfinite(cols[c][j]) else float(cols[c][j])
                for c in order])
            if sink.addFeature(nf) is not False:
                written += 1
        if written != len(hx.ids):
            raise QgsProcessingException(
                f"The hexagon layer kept only {written:,} of "
                f"{len(hx.ids):,} hexagons. Try a GeoPackage destination.")
        last_flush(sink, self.output_words(parameters, "out_areas"))  # 570
        ch.info(f"Wrote {written:,} hexagons with their results.")
        return dest


def _crs_for_pyproj(crs):
    """The points' system as pyproj reads it: its code, or for a custom
    projection, which has no code to look up, its definition (as tool
    4's door does)."""
    if crs is None or not crs.isValid():
        return None
    code = crs.authid() or ""
    if not code or code.upper().startswith("USER:"):
        code = getattr(crs, "toWkt", lambda: "")() or code
    return code or None
