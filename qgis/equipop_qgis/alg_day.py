# -*- coding: utf-8 -*-
"""
alg_day.py - tool 7b, A DAY: necessities first, then stops in time slots,
QGIS side (machine 7, step 2; BACKLOG 534; ruling R-65).

The engine is equipop/day.py and the half both doors share is
equipop/doors/daydoor.py. What is QGIS's own here: reading two point
layers and their fields, checking they share one system in metres, and
writing four layers back - the people with this activity's results, the
destinations with their load, the trips of the first run as lines, and
the CHAIN: every agent's day so far, which the next run starts from.
"""
from qgis.core import (Qgis, QgsFeature, QgsField, QgsFields,
                       QgsGeometry, QgsPointXY, QgsProcessingException,
                       QgsProcessingParameterEnum,
                       QgsProcessingParameterFeatureSink,
                       QgsProcessingParameterFeatureSource,
                       QgsProcessingParameterField,
                       QgsProcessingParameterString)

from qgis.PyQt.QtCore import QMetaType    # QGIS 3.38+ (v1.29.3)

import numpy as np

from .base import EquipopAlgorithm, last_flush


class Day(EquipopAlgorithm):
    """A day, one activity per run, in the order of priority."""

    EQP_TOOL = "Day"
    EQP_GROUP = "F. Simulation"
    OUT = "out_people"

    def name(self):
        return "day"

    # WRITTEN DOWN, NOT IMPORTED (BACKLOG 218, 78); tests hold it to
    # equipop.doors.help.LABELS.
    EQP_LABEL = "7b. A day: necessities first, then stops in time slots"

    def displayName(self):
        return self.EQP_LABEL

    # WRITTEN DOWN, NOT IMPORTED, like the label: the dialog is built
    # before the package is known to be there. tests/test_day_doors
    # holds them to equipop.doors.daydoor.
    TIER_LABELS = (
        "1. A necessity - work, school: the day's anchor",
        "2. A service - a stop between anchors (a shop, a chemist)",
        "3. Recreation - a stop between anchors (sports, a library)",
    )
    DAY_LABELS = (
        "Weekdays",
        "Weekends",
        "A week - weekdays and weekends, weighed 5:2",
    )
    METHOD_LABELS = (
        "Random order: the nearest with room",
        "Random order: drawn by distance decay",
        "Closest first: no randomness",
    )

    def initAlgorithm(self, config=None):
        num = Qgis.ProcessingFieldParameterDataType.Numeric
        self.add(QgsProcessingParameterFeatureSource(
            "start", "1. Start: the people - or the chain an earlier run "
                     "of 7b wrote", [Qgis.ProcessingSourceType.VectorPoint]))
        self.add(QgsProcessingParameterField(
            "peoplefield", "2. How many live at each point (people layer; "
                           "empty = one each)",
            parentLayerParameterName="start", type=num, optional=True))
        self.add(QgsProcessingParameterField(
            "whofield", "3. Who: a field saying what kind of people each "
                        "point holds - children, workers... (people layer; "
                        "empty = everyone alike)",
            parentLayerParameterName="start", optional=True))
        self.add(QgsProcessingParameterString(
            "who", "4. Who takes part: the Who values that do this "
                   "activity, separated by commas - children for school, "
                   "workers for work (empty = everyone)", optional=True))
        self.add(QgsProcessingParameterFeatureSource(
            "dests", "5. The destinations - a point layer, same system",
            [Qgis.ProcessingSourceType.VectorPoint]))
        self.add(QgsProcessingParameterField(
            "capfield", "6. How many each destination takes a day (empty "
                        "= no limit)", parentLayerParameterName="dests",
            type=num, optional=True))
        self.add(QgsProcessingParameterEnum(
            "tier", "7. The activity", options=list(self.TIER_LABELS),
            defaultValue=0))
        self.add(QgsProcessingParameterString(
            "opens", "8. From, hh:mm - tier 1: when it starts; a stop: "
                     "when its slot opens", defaultValue="08:00"))
        self.add(QgsProcessingParameterString(
            "closes", "9. To, hh:mm - a stop: when its slot closes",
            optional=True))
        self.add(QgsProcessingParameterString(
            "hours", "10. Hours - tier 1: hours there; a stop: how long "
                     "it lasts (a number, or a field of layer 1)",
            optional=True))
        self.add(QgsProcessingParameterString(
            "breakat", "11. Break at, hh:mm (tier 1 only; empty = no "
                       "break)", optional=True))
        self.add(QgsProcessingParameterString(
            "breakmin", "12. Break minutes (tier 1 only)", optional=True))
        self.add(QgsProcessingParameterEnum(
            "days", "13. Days", options=list(self.DAY_LABELS),
            defaultValue=0))
        self.add(QgsProcessingParameterEnum(
            "daychoose", "14. How people choose",
            options=list(self.METHOD_LABELS), defaultValue=0))
        self.add(QgsProcessingParameterString(
            "dayhalf", "15. Half-life in metres (for distance decay)",
            optional=True))
        self.add(QgsProcessingParameterString(
            "dayfar", "16. Farthest, in metres - tier 1: the trip; a "
                        "stop: the detour (empty = no limit)",
            optional=True))
        self.add(QgsProcessingParameterString(
            "dayspeed", "17. Speed in km/h - a number, or a field of layer 1 "
                     "(empty = 5, or the chain's own)", optional=True))
        self.add(QgsProcessingParameterString(
            "dayruns", "Runs - possible worlds (when the chain starts)",
            defaultValue="20", optional=True), advanced=True)
        self.add(QgsProcessingParameterString(
            "daygroup", "Agent size - people who travel together as one "
                         "agent (when the chain starts)", defaultValue="10",
            optional=True),
            advanced=True)
        self.add(QgsProcessingParameterString(
            "runseed", "Seed - the same seed gives the same numbers",
            defaultValue="1", optional=True), advanced=True)
        self.add(QgsProcessingParameterFeatureSink(
            "out_people", "The people, with this activity's results"))
        self.add(QgsProcessingParameterFeatureSink(
            "out_dests", "The destinations, with their load"))
        self.add(QgsProcessingParameterFeatureSink(
            "out_daytrips", "The trips of the first run (lines)"))
        self.add(QgsProcessingParameterFeatureSink(
            "out_chain", "The chain - every agent's day so far: start "
                         "the next activity from it"))

    def _boxes(self, parameters, context):
        b = {n: self.parameterAsString(parameters, n, context)
             for n in ("who", "opens", "closes", "hours", "breakat",
                       "breakmin", "dayhalf", "dayfar", "dayspeed",
                       "dayruns", "daygroup", "runseed")}
        return dict(
            tier=int(self.parameterAsEnum(parameters, "tier", context)
                     or 0),
            days=int(self.parameterAsEnum(parameters, "days", context)
                     or 0),
            method=int(self.parameterAsEnum(parameters, "daychoose", context)
                       or 0),
            who=b["who"], opens=b["opens"], closes=b["closes"],
            hours=b["hours"], break_at=b["breakat"],
            break_minutes=b["breakmin"], half_life=b["dayhalf"],
            farthest=b["dayfar"], speed=b["dayspeed"], runs=b["dayruns"],
            group_size=b["daygroup"], seed=b["runseed"])

    def checkParameterValues(self, parameters, context):
        """The typed boxes refused while the dialog is still open."""
        from equipop.doors.daydoor import parse_boxes
        from equipop.doors.numbers import BadNumber
        try:
            parse_boxes(**self._boxes(parameters, context))
        except BadNumber as bad:
            return False, str(bad)
        return super().checkParameterValues(parameters, context)

    # -----------------------------------------------------------------
    def processAlgorithm(self, parameters, context, feedback):
        from equipop.doors.daydoor import describe, run, tables
        from equipop.doors.numbers import BadNumber
        from equipop.doors.report import stage

        from .alg_pixels import same_crs
        from .base import _crs_unit_name, check_versions

        ch = self.channel(feedback)
        check_versions(ch)
        src_s = self.parameterAsSource(parameters, "start", context)
        src_d = self.parameterAsSource(parameters, "dests", context)
        if src_s is None:
            raise QgsProcessingException(
                "Box 1: choose the people layer, or the chain an earlier "
                "run of 7b wrote.")
        if src_d is None:
            raise QgsProcessingException("Box 5: choose the destinations "
                                         "layer.")
        boxes = self._boxes(parameters, context)
        pf = self.parameterAsString(parameters, "peoplefield", context)
        wf = self.parameterAsString(parameters, "whofield", context)
        cf = self.parameterAsString(parameters, "capfield", context)

        import pandas as pd
        crs = src_s.sourceCrs()
        metric = (not crs.isGeographic()
                  and _crs_unit_name(crs) in ("metres", "map units"))
        same = same_crs(src_d.sourceCrs(), crs)
        if not (metric and same):
            try:
                run(pd.DataFrame({"x": [0.0], "y": [0.0]}),
                    pd.DataFrame({"x": [0.0], "y": [0.0]}),
                    layer_is_metric=metric, same_crs=same, say=ch.info,
                    **boxes)
            except BadNumber as bad:
                raise QgsProcessingException(str(bad))
        with stage(ch, "reading the start layer"):
            ps = self.read_points(src_s, feedback)
        with stage(ch, "reading the destinations"):
            pd_ = self.read_points(src_d, feedback)
            feats_d = self._features
        start = pd.DataFrame({k: v for k, v in ps.data.items()})
        cap = np.asarray(pd_.data[cf], float) if cf else None
        try:
            with stage(ch, "calculating"):
                a = run(start, pd.DataFrame({"x": pd_.data["x"],
                                             "y": pd_.data["y"]}),
                        capacity=cap, people_field=pf, who_field=wf,
                        say=ch.info, **boxes)
        except BadNumber as bad:
            raise QgsProcessingException(str(bad))
        t = tables(a, cap is not None)
        texts = describe(a, cap is not None)
        out = {}
        with stage(ch, "writing output"):
            frame = t["destinations"]
            order = list(frame.columns)
            out["out_dests"] = self.write(
                parameters, context, src_d,
                {c: frame[c].to_numpy(float) for c in order}, order,
                feedback, descriptions=dict(texts["destinations"]),
                out="out_dests", features=feats_d)
            out["out_people"] = self._write_points(
                parameters, context, "out_people", crs, t["people"],
                dict(texts["people"]), ch, "people points")
            out["out_daytrips"] = self._write_trips(
                parameters, context, crs, t["trips"], dict(texts["trips"]),
                ch)
            out["out_chain"] = self._write_points(
                parameters, context, "out_chain", crs, t["chain"],
                dict(texts["chain"]), ch, "rows of the chain")
        return out

    # -----------------------------------------------------------------
    def _fields(self, parameters, names, texts, key):
        from equipop.doors.daydoor import kind_of
        self.refuse_long_names(parameters, names, out=key)
        fields = QgsFields()
        kinds = []
        for name in names:
            kind = {"int": QMetaType.Type.LongLong,
                    "text": QMetaType.Type.QString,
                    "float": QMetaType.Type.Double}[kind_of(name)]
            f = QgsField(name, kind)
            if texts.get(name):
                f.setAlias(texts[name])
            fields.append(f)
            kinds.append(kind)
        return fields, kinds

    @staticmethod
    def _value(v, kind):
        """A value as written. An empty text is "", not NULL: QGIS 3
        can read a NULL text back as the word "NULL", and the chain is
        read back by the next run."""
        missing = v is None or (isinstance(v, float) and v != v)
        if kind == QMetaType.Type.QString:
            return "" if missing else str(v)
        if missing:
            return None
        if kind == QMetaType.Type.LongLong:
            return int(v)
        v = float(v)
        return v if np.isfinite(v) else None

    def _write_points(self, parameters, context, key, crs, frame, texts,
                      ch, what):
        """A NEW point layer: one point per row at x, y; every other
        column a field."""
        names = [c for c in frame.columns if c not in ("x", "y")]
        fields, kinds = self._fields(parameters, names, texts, key)
        sink, dest = self.parameterAsSink(
            parameters, key, context, fields, Qgis.WkbType.Point, crs)
        if sink is None:
            raise QgsProcessingException(
                f"No output was created for the {what} - choose a "
                "destination for it.")
        x = frame["x"].to_numpy(float)
        y = frame["y"].to_numpy(float)
        cols = [frame[c].to_numpy() for c in names]
        written = 0
        for i in range(len(frame)):
            nf = QgsFeature(fields)
            nf.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x[i], y[i])))
            nf.setAttributes([self._value(col[i], kind)
                              for col, kind in zip(cols, kinds)])
            if sink.addFeature(nf) is not False:
                written += 1
        if written != len(frame):
            raise QgsProcessingException(
                f"The layer of {what} kept only {written:,} of "
                f"{len(frame):,}. Try a GeoPackage destination.")
        last_flush(sink, self.output_words(parameters, key))       # 570
        ch.info(f"Wrote {written:,} {what}.")
        return dest

    def _write_trips(self, parameters, context, crs, trips, texts, ch):
        names = [c for c in trips.columns
                 if c not in ("x0", "y0", "x1", "y1", "x2", "y2")]
        fields, kinds = self._fields(parameters, names, texts, "out_daytrips")
        sink, dest = self.parameterAsSink(
            parameters, "out_daytrips", context, fields,
            Qgis.WkbType.LineString, crs)
        if sink is None:
            raise QgsProcessingException(
                "No trips layer was created - choose a destination for "
                "it.")
        pts = {c: trips[c].to_numpy(float)
               for c in ("x0", "y0", "x1", "y1", "x2", "y2")}
        cols = [trips[c].to_numpy() for c in names]
        written = 0
        for i in range(len(trips)):
            line = [QgsPointXY(pts["x0"][i], pts["y0"][i]),
                    QgsPointXY(pts["x1"][i], pts["y1"][i])]
            if np.isfinite(pts["x2"][i]):
                line.append(QgsPointXY(pts["x2"][i], pts["y2"][i]))
            nf = QgsFeature(fields)
            nf.setGeometry(QgsGeometry.fromPolylineXY(line))
            nf.setAttributes([self._value(col[i], kind)
                              for col, kind in zip(cols, kinds)])
            if sink.addFeature(nf) is not False:
                written += 1
        if written != len(trips):
            raise QgsProcessingException(
                f"The trips layer kept only {written:,} of "
                f"{len(trips):,} lines. Try a GeoPackage destination.")
        last_flush(sink, self.output_words(parameters, "out_daytrips"))
        ch.info(f"Wrote {written:,} trips (the first run) as lines.")
        return dest
