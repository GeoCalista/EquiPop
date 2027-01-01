"""
server.py - EquiPop's fourth door: an MCP server on the person's own
computer (BACKLOG 522; ruling R-63).

An AI assistant (Claude, ChatGPT, Copilot, VS Code ...) connects to
this server over stdio and gets a menu of tools: what EquiPop's tools
do and how to cite them, what is in a file, and the neighbourhood
tools themselves - tool 1 (counts and shares), tool 2 (value
statistics), tool 1b (summaries by area) and, with rasterio, tool 3b
(green reach) - on files the person names, with the same boxes and
the same words as the QGIS and Pro dialogs.

R-63, WHAT LEAVES THIS COMPUTER. Everything a tool returns goes to the
assistant, and so to the AI company's servers. So a tool returns
descriptions and summaries only: column names, N, the extent, the
coordinate system, and per column the mean, the median and the 10th
and 90th percentiles - and none of those below ten values, because a
summary of so few is the rows. The full result is written to a NEW
file next to the input, and the assistant gets the file's path. No
row leaves unless the server was started with --rows, and then only
through equipop_peek, at most twenty. The server opens files only
under the folders the person allowed when starting it (--allow, the
environment EQUIPOP_MCP_ALLOW, or the bundle's setting; the home
folder when none is given, and nothing when folders are given and
none is usable - --allow with no folder after it among them), never
an archive, and nothing is overwritten or deleted.

AND THE WORDS ARE THE SERVER'S OWN (BACKLOG 568, the review of
1.71.0.dev8, C1). The engine prints for somebody at the computer, and
names single values on purpose: "goes down to -839", "the largest
ratio is 59.70". Those lines, and the text of an error, used to be
returned whole - past the floor of ten that the summaries keep. Now
every message and every stop that leaves is made in words.py: a code,
the field, what to do, and never a value. What the engine said is
written to a text file next to the result, on this computer, and the
assistant is told where it is. class _Run below holds the two apart.

    equipop mcp [--rows] [--allow FOLDER [FOLDER ...]]

The engine half is the same as every door's (stata_bridge.dispatch,
areasdoor.run, pixelsdoor.run); this file only reads the boxes.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .. import __version__
from ..doors.numbers import BadNumber, intlist, numlist
from . import files as F
from . import words as W

NAME = "equipop"
SERVER_NAME = "io.github.GeoCalista/equipop"

INSTRUCTIONS = """EquiPop measures the neighbourhood of every person \
or place: the k nearest people (an individualised neighbourhood) or a \
radius, and what they are like - counts and shares of groups, \
statistics of a value, segregation, accessibility. Start with \
equipop_tools to see what exists, equipop_help for a tool's boxes, and \
equipop_look at a file before running on it. Results are written to a \
new file next to the input; you receive its path and a summary of each \
new column, never the rows. Messages and stops are the server's own: a \
code, the field and what to do, never a value from the data. What \
EquiPop itself printed stays on the person's computer in a text file \
(messages_file, or the path a stop names): ask the person to read it \
to you when you need it. Cite with equipop_cite."""

#: Tool 2's measures, the words of the dialog -> the engine's names
MEASURES = {"mean": "mean", "median": "median", "gini": "gini",
            "sd": "sd", "variance": "var", "var": "var", "se": "se",
            "min": "min", "max": "max", "count": "count", "sum": "sum",
            "range": "range", "mld": "mld", "theil": "theil"}

# the doors' defaults, passed EXPLICITLY (BACKLOG 99)
ORIGIN_RULE = "include"
OVERSHOOT = "proportional"
SELF_POTENTIAL = 1.0

VOCAB_MCP = {
    "showtools": "every tool is listed by equipop_tools.",
    "afterswitch": "they are listed by equipop_tools.",
    "target": "file",
    "container": "a new file next to the input",
    "formatnote": "",
    "temptable": "a new file next to the input",
    "selectby": "a filter on the file",
    "selectionrule": "every row of the file is used",
}


def _words(text) -> list[str]:
    if text is None:
        return []
    if isinstance(text, (list, tuple)):
        return [str(t).strip() for t in text if str(t).strip()]
    import re
    return [t for t in re.split(r"[,;\s]+", str(text).strip()) if t]


def _columns_exist(df, names, what, path):
    for f in names:
        if f not in df.columns:
            raise W.Refusal("not_a_column",
                            f'"{f}" ({what}) is not a column of '
                            f"{Path(path).name}. Its columns: "
                            + ", ".join(map(str, df.columns)),
                            field=str(f))


def _numeric(df, names):
    import pandas as pd
    for f in names:
        df[f] = pd.to_numeric(df[f], errors="coerce")


def _cell(cell_size) -> float:
    from ..doors.rungs import check_cell_size
    try:
        return float(check_cell_size(cell_size if cell_size not in
                                     (None, "") else 100.0))
    except (BadNumber, ValueError) as bad:
        raise BadNumber(str(bad))


def _k_r(k, radius):
    from ..doors.numbers import check_k_and_r
    k_text = " ".join(_words(k))
    r_text = " ".join(_words(radius))
    check_k_and_r(k_text, r_text)
    kw = {}
    if k_text:
        kw["k_values"] = intlist(k_text)
    if r_text:
        kw["r_values"] = numlist(r_text)
    return kw, k_text, r_text


def _run_record(engine, df, path):
    from ..meta import record
    return record(engine, int(len(df)), {}, destination="",
                  source=str(path))


def _join(df, res, order, run, texts):
    """The results beside the input's own columns, keeping both when
    a name is taken (BACKLOG 529): a second run on a result file, or a
    table that already has an N_2, gets N_2b, and the message says
    so - the GIS doors' rule (fields.keep_both, BACKLOG 463) applied
    here too. Returns (out, names written, texts keyed by them). The
    message is made of column names only, so it is the server's own."""
    from ..doors.fields import keep_both, keep_both_message
    names, renamed = keep_both({c: str(c) for c in order},
                               [str(c) for c in df.columns])
    out = df.copy()
    for c in order:
        v = res[c]
        out[names[c]] = v.to_numpy() if hasattr(v, "to_numpy") else v
    line = keep_both_message(renamed)
    if line:
        run.say("kept_both", line)
    written = [names[c] for c in order]
    return out, written, {names[c]: texts.get(c, "") for c in order}


def _finish(run, df, res, order, beside, epsg, tag, kw):
    """Write the results beside the input and summarise them."""
    from ..describe import describe_all
    out, written_names, texts = _join(df, res, order, run,
                                      describe_all(order, kw))
    written = F.write_result(out, beside, tag, epsg=epsg)
    return {"written": str(written), "rows": int(len(out)),
            "new_columns": F.result_summary(out, written_names, texts,
                                            **run.floor(df)),
            **run.close(written, df, res)}


#: the optional package each tool needs beyond the engine (BACKLOG
#: 529): equipop_tools and equipop_help say runs_here from what imports
#: on THIS computer, not from a list that is true only where everything
#: is installed. The tool itself still explains when called without it.
NEEDS = {"PixelReach": ("rasterio",), "AreaSummaries": ("geopandas",)}


def _importable(name: str) -> bool:
    """Whether `name` imports here. A real import, not find_spec: a
    rasterio whose GDAL is missing is installed and still cannot run."""
    try:
        __import__(name)
    except Exception:
        return False
    return True


def _missing(tool: str) -> list[str]:
    return [n for n in NEEDS.get(tool, ()) if not _importable(n)]


def _lines(buf) -> list:
    return [l for l in buf.getvalue().splitlines() if l.strip()]


class _Run:
    """One run of a tool, and the two kinds of words in it (BACKLOG
    568).

    local : what the engine, a reader or a library printed, or said
            when it stopped. It can name single values, so it STAYS on
            this computer: close() and a stop write it to a text file
            next to the result.
    own   : what the server says itself (words.py): a code, the field,
            what to do. This is all that leaves.

        with _Run("counts", "1. Counts and Shares", points) as run:
            df, meta = F.read_points(points, ..., said=run.local)
            run.looks_at(df, people=pop, counts=treats)
            with run.engine():
                res = dispatch(...)         # printed lines -> local
            return _finish(run, ...)

    Anything raised inside engine() is the engine's; anything else
    raised inside the run that is not the server's own sentence (a
    BadNumber) is a library's. Both are written to a file and leave as
    a stop in the server's words."""

    def __init__(self, tag: str, label: str, beside):
        self.tag, self.label, self.beside = tag, label, beside
        self.local: list = []
        self.own: list = []
        self.inputs: dict = {}

    # -- what leaves
    def say(self, code: str, text: str, field: str = ""):
        self.own.append(W.message(code, text, field))

    def said_by_the_reader(self, meta: dict):
        """The projection a reader made, in the server's words: the
        sentence names a coordinate system and a file, nothing else."""
        if meta.get("projected"):
            self.say("projected",
                     f"The points were placed in {meta['projected']} for "
                     "this run, because every distance is in metres. The "
                     "input file is not changed; the result file is in "
                     "that system.")

    # -- what stays
    def looks_at(self, df, people="", counts=(), values=(), stats=()):
        """What the server may look at itself, for a yes or a no."""
        self.inputs = dict(df=df, people=people, counts=list(counts),
                           values=list(values), stats=list(stats))

    def engine(self):
        import contextlib
        import io as _io
        run = self

        @contextlib.contextmanager
        def section():
            buf = _io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    yield
            except Exception as exc:
                raise W.Stopped(exc) from None
            finally:
                run.local.extend(_lines(buf))
        return section()

    def _header(self, what: str, result=None) -> list:
        from datetime import datetime
        head = [f"EquiPop {__version__} - {self.label} - {what}",
                datetime.now().isoformat(timespec="seconds"),
                "This file stays on this computer. The lines below were "
                "NOT sent to the assistant: they can name single values "
                "from the data (ruling R-63).",
                f"Input:  {self.beside}"]
        if result:
            head.append(f"Result: {result}")
        return head + ["-" * 60]

    def floor(self, df) -> dict:
        """R-63's floor for what is BEHIND a result column."""
        i = self.inputs
        if not i:
            return {}
        people = i.get("people") or ""
        few = W.few_values(df, i.get("values") or (), people) | \
            W.few_values(df, i.get("counts") or ())
        return {"few": sorted(few),
                "nobody": bool(people) and W.few_people(df, people)}

    def close(self, written, df=None, res=None) -> dict:
        """A run that worked: the engine's lines to a file next to the
        result, and the server's own messages out."""
        path = F.keep_words(written, "messages", self.local,
                            self._header("what the engine said", written))
        i = self.inputs
        if df is not None:
            self.own.extend(W.notices(
                df, res, people=i.get("people") or "",
                counts=i.get("counts") or (), values=i.get("values") or ()))
        # from ten rows on: below that, whether a note was written is
        # a yes about a few rows' values (a group larger than its
        # population), and the message after this one says where the
        # engine's words are in any case
        if path and df is not None and len(df) >= W.MIN_VALUES and \
                W.has_notes(self.local):
            self.say("engine_notes",
                     "EquiPop wrote at least one NOTE or WARNING about "
                     f"this run. It is in {path} on this computer. Ask "
                     "the person to read it before the result is used.")
        self.say("engine_messages",
                 (f"What EquiPop printed for this run is in {path} on "
                  "this computer" if path else
                  "What EquiPop printed for this run could not be "
                  "written to a file, so it is lost")
                 + f". {W.WHY_KEPT}. Ask the person to read it to you "
                 "if a result looks wrong.")
        return {"messages": self.own,
                "messages_file": str(path) if path else None}

    def __enter__(self):
        return self

    def __exit__(self, kind, exc, tb):
        if exc is None or not isinstance(exc, Exception):
            return False
        own = isinstance(exc, BadNumber)
        if own:
            local = getattr(exc, "local", "")
        elif isinstance(exc, W.Stopped):
            local = exc.text
        else:
            local = f"{type(exc).__name__}: {exc}"
        if own and not local:
            return False                # the server's own words, whole
        path = F.keep_words(
            self.beside, f"{self.tag}_stopped",
            self.local + ["", "THE RUN STOPPED:", str(local)],
            self._header("a run that stopped"))
        where = W.where_kept(path)
        if own:
            raise W.Refusal(exc.code, f"{exc.text} {where}",
                            field=exc.field) from None
        found = W.diagnose(**self.inputs) if self.inputs else []
        raise W.stop_for(found, getattr(exc, "kind", type(exc).__name__),
                         where) from None


# ------------------------------------------------------------ server
def build_server(rows: bool = False, allow=None):
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError

    if allow is not None:
        F.set_allowed(allow)
    server = MCPServer(name=NAME, title="EquiPop", version=__version__,
                       instructions=INSTRUCTIONS,
                       website_url="https://github.com/GeoCalista/EquiPop")

    def guarded(fn):
        """A refusal is a sentence, never a traceback - and the
        SERVER'S sentence, never the engine's or a library's (BACKLOG
        568): those can quote the file. Inside a run, _Run has already
        kept such words on this computer and made the stop; whatever
        else arrives here leaves as its kind alone."""
        import functools

        @functools.wraps(fn)
        def inner(*a, **k):
            try:
                return fn(*a, **k)
            except BadNumber as bad:
                raise ToolError(W.as_text(bad)) from None
            except Exception as exc:
                raise ToolError(W.as_text(W.unforeseen(exc))) from None
        return inner

    # ------------------------------------------------- describe
    @server.tool(name="equipop_tools")
    @guarded
    def equipop_tools() -> dict[str, Any]:
        """List EquiPop's tools: number and name, group, what each does
        in one paragraph, and whether this server can run it. Call
        this first."""
        from ..doors.help import LABELS, SUMMARY, fill
        from ..doors.toolset import EXTENDED, GROUPS, STANDARD
        runs_here = {"CountsShares": "equipop_counts_and_shares",
                     "ValueStatistics": "equipop_value_statistics",
                     "AreaSummaries": "equipop_summaries_by_area",
                     "PixelReach": "equipop_green_reach"}
        tools = []
        for t in list(STANDARD) + list(EXTENDED):
            if t == "ShowTools" or t not in LABELS:
                continue
            missing = _missing(t) if t in runs_here else []
            entry = {"tool": t, "label": LABELS[t],
                     "group": GROUPS.get(t, ""),
                     "summary": fill(SUMMARY[t], VOCAB_MCP),
                     "runs_here": None if missing else runs_here.get(t),
                     "in_gis": "QGIS and ArcGIS Pro"}
            if missing:
                entry["needs"] = missing
            tools.append(entry)
        return {"version": __version__, "tools": tools,
                "rows_leave_this_computer": bool(rows),
                "opens_files_under": [str(r) for r in F.allowed()],
                **({"allow_ignored": list(F.IGNORED),
                    "allow_note": ("These --allow entries were not a "
                                   "folder's absolute path (an unexpanded "
                                   "${HOME}, say) and were ignored. With "
                                   "none left the server opens nothing - "
                                   "except the one-click install's own "
                                   "default ${HOME} alone, which is the "
                                   "home folder (BACKLOG 539). Fix the "
                                   "setting of the one-click install or "
                                   "the --allow switch.")}
                   if F.IGNORED else {}),
                "note": ("A tool with runs_here = null runs in QGIS, "
                         "ArcGIS Pro or Python today, not through this "
                         "server yet - or, when it lists `needs`, not "
                         "until that package is installed on this "
                         "computer and the server started again.")}

    @server.tool(name="equipop_help")
    @guarded
    def equipop_help(tool: str) -> dict[str, Any]:
        """A tool's help as its dialog shows it: what it does, how to
        approach it, and every box with its explanation. `tool` is a
        name from equipop_tools (such as CountsShares) or its number
        (1, 1b, 2, 3b, 7)."""
        from ..doors.help import HELP, LABELS, SUMMARY, USAGE, fill
        key = _tool_key(tool)
        boxes = BOXES.get(key, ())
        return {"tool": key, "label": LABELS[key],
                "summary": fill(SUMMARY[key], VOCAB_MCP),
                "usage": fill(USAGE.get(key, ""), VOCAB_MCP),
                "boxes": [{"box": b, "argument": ARGUMENT.get(b, b),
                           "help": fill(HELP.get(b, ""), VOCAB_MCP)}
                          for b in boxes],
                "runs_here": key in BOXES and not _missing(key),
                **({"needs": _missing(key)} if _missing(key) else {})}

    @server.tool(name="equipop_cite")
    @guarded
    def equipop_cite(tool: str = "") -> dict[str, Any]:
        """How to cite EquiPop: the software report (for every use),
        the version, and the method paper behind a tool or an aspect
        of a run (decay, friction, slope, fca, autocorrelation), as
        text and BibTeX. These are the real references; do not invent
        others."""
        from .. import cite
        key = ""
        if tool:
            try:
                key = _tool_key(tool)
            except BadNumber:
                key = tool
        return cite.for_tool(key)

    @server.tool(name="equipop_columns")
    @guarded
    def equipop_columns(columns: str) -> dict[str, Any]:
        """What EquiPop's result columns mean - Dist_500, T_old_500,
        R_old_500, Mean_inc_500, Gini_..., N, Hidden - given their
        names, space- or comma-separated."""
        from ..describe import describe_all
        names = _words(columns)
        got = describe_all(names, {})
        return {"columns": [{"name": n, "meaning": got.get(n)}
                            for n in names],
                "note": "A null meaning is a column EquiPop did not "
                        "write, or a name it cannot read."}

    # ------------------------------------------------------ look
    @server.tool(name="equipop_look")
    @guarded
    def equipop_look(path: str, layer: str = "") -> dict[str, Any]:
        """What is in a file or a folder, without its rows: layers,
        columns and their types, how many rows, the coordinate fields
        and system, the extent, and per numeric column the missing
        count, distinct values, mean, median, 10th and 90th
        percentiles. Rasters: bands, pixel size, system, extent."""
        return F.look(path, layer or None)

    if rows:
        @server.tool(name="equipop_peek")
        @guarded
        def equipop_peek(path: str, rows: int = 5, layer: str = "") -> dict[str, Any]:
            """The first rows of a file (at most 20). Available only
            because this server was started with --rows: these rows
            leave the computer."""
            return F.peek(path, rows, layer or None)

    # ------------------------------------------------------- run
    @server.tool(name="equipop_counts_and_shares")
    @guarded
    def equipop_counts_and_shares(
            points: str, k: str = "", radius: str = "",
            people: str = "", count_fields: str = "",
            x_field: str = "", y_field: str = "", layer: str = "",
            cell_size: float = 100.0, decay: str = "",
            half_life: float = 0.0, project: bool = False) -> dict[str, Any]:
        """Tool 1, Counts and Shares: for every point, the distance to
        its k nearest people (Dist_k) and, for each count field, the
        number (T_) and share (R_) of them within that neighbourhood -
        or within a radius in metres. `k`: numbers of people, such as
        "100 500 2000"; `radius`: metres, such as "500 1000"; give at
        least one. `people`: the field with people per point (empty:
        one each). `count_fields`: fields to count, such as "old
        foreign". `decay`: negexp, expnormal, expsqrt, lognormal or
        power, with `half_life` in metres. `project`: true places
        points in degrees, feet or any other unit into UTM metres for
        the run. The result goes to a new file next to the input."""
        with _Run("counts", "1. Counts and Shares", points) as run:
            df, meta = F.read_points(points, layer or None,
                                     x_field or None, y_field or None,
                                     project=project, said=run.local)
            run.said_by_the_reader(meta)
            kw, k_text, r_text = _k_r(k, radius)
            kw.update(unit_size=_cell(cell_size), treat_are_counts=True,
                      overshoot_mode=OVERSHOOT, self_rule=ORIGIN_RULE,
                      self_potential=SELF_POTENTIAL, seed=None)
            pop = (people or "").strip()
            treats = _words(count_fields)
            _columns_exist(df, ([pop] if pop else []) + treats, "a field",
                           points)
            _numeric(df, ([pop] if pop else []) + treats)
            run.looks_at(df, people=pop, counts=treats)
            if pop:
                kw["weight"] = df[pop].to_numpy(float)
            if treats:
                kw["treat"] = {t: df[t].to_numpy(float) for t in treats}
            model = (decay or "").strip().lower()
            if model:
                from ..doors.decaynames import (curve_in_plain_numbers,
                                                model_names)
                if model not in model_names():
                    raise W.Refusal(
                        "not_a_decay_model",
                        f'"{decay}" is not a decay model. They are: '
                        + ", ".join(model_names()) + ", or empty for none.")
                if not half_life or half_life <= 0:
                    raise W.Refusal("half_life",
                                    "A decay needs a half-life in metres "
                                    "above 0, such as 500.")
                kw.update(decay_model=model, half_life_m=float(half_life),
                          decay_calibration="half-life", decay_eps=1e-6)
                # made from the model and the half-life the assistant gave
                run.say("decay_curve",
                        curve_in_plain_numbers(model, half_life))
            from ..doors.fields import predict_result_fields
            from ..stata_bridge import dispatch
            names = predict_result_fields("counts", k_text, r_text, "",
                                          treats, [], [],
                                          decaying=bool(model),
                                          efforting=False)
            with run.engine():
                res = dispatch("counts", df["x"].to_numpy(float),
                               df["y"].to_numpy(float),
                               provenance=_run_record("counts", df, points),
                               **kw)
            order = [n for n in names if n in res] + \
                    [n for n in res if n not in names
                     and n not in ("x", "y")]
            return _finish(run, df, res, order, points, meta.get("crs"),
                           "counts", kw)

    @server.tool(name="equipop_value_statistics")
    @guarded
    def equipop_value_statistics(
            points: str, value_fields: str, k: str = "",
            radius: str = "", statistics: str = "mean median gini",
            people: str = "", x_field: str = "", y_field: str = "",
            layer: str = "", cell_size: float = 100.0,
            project: bool = False) -> dict[str, Any]:
        """Tool 2, Value Statistics: for every point, statistics of a
        value (income, rent, age ...) over its k nearest people or a
        radius: mean, median, gini, sd, variance, se, min, max, count,
        sum, range, mld, theil, and percentiles as p10 p90. `k` and
        `radius` as in tool 1. `people`: a field weighting each point
        by its people. The result goes to a new file next to the
        input."""
        with _Run("stats", "2. Value Statistics", points) as run:
            df, meta = F.read_points(points, layer or None,
                                     x_field or None, y_field or None,
                                     project=project, said=run.local)
            run.said_by_the_reader(meta)
            vals = _words(value_fields)
            if not vals:
                raise W.Refusal("no_value_field", "Give at least one "
                                "value field to summarise.")
            wanted = []
            for w in _words(statistics):
                lw = w.lower()
                if lw in MEASURES:
                    wanted.append(MEASURES[lw])
                elif lw.startswith("p") and lw[1:].isdigit() and \
                        0 < int(lw[1:]) < 100:
                    wanted.append(lw)
                else:
                    raise W.Refusal(
                        "not_a_statistic",
                        f'"{w}" is not a statistic. They are: '
                        + ", ".join(MEASURES) + ", and p10 ... p90 for "
                        "percentiles.")
            wanted = list(dict.fromkeys(wanted)) or ["mean", "median",
                                                     "gini"]
            kw, k_text, r_text = _k_r(k, radius)
            pop = (people or "").strip()
            _columns_exist(df, vals + ([pop] if pop else []), "a field",
                           points)
            _numeric(df, vals + ([pop] if pop else []))
            run.looks_at(df, people=pop, values=vals, stats=wanted)
            kw.update(unit_size=_cell(cell_size), overshoot_mode=OVERSHOOT,
                      self_rule=ORIGIN_RULE, self_potential=SELF_POTENTIAL,
                      seed=None,
                      values={v: df[v].to_numpy(float) for v in vals},
                      stats={v: wanted for v in vals})
            if pop:
                kw["weight"] = df[pop].to_numpy(float)
            from ..doors.fields import predict_result_fields
            from ..stata_bridge import dispatch
            names = predict_result_fields("stats", k_text, r_text, "", [],
                                          vals, wanted, decaying=False,
                                          efforting=False)
            with run.engine():
                res = dispatch("stats", df["x"].to_numpy(float),
                               df["y"].to_numpy(float),
                               provenance=_run_record("stats", df, points),
                               **kw)
            order = [n for n in names if n in res] + \
                    [n for n in res if n not in names
                     and n not in ("x", "y")]
            return _finish(run, df, res, order, points, meta.get("crs"),
                           "stats", kw)

    @server.tool(name="equipop_summaries_by_area")
    @guarded
    def equipop_summaries_by_area(
            points: str, areas: str = "", area_name_field: str = "",
            level_field: str = "", people: str = "",
            count_fields: str = "", value_fields: str = "",
            statistics: str = "mean median", hide_below: str = "",
            points_in_no_area: str = "nearest", snap_within: str = "",
            x_field: str = "", y_field: str = "", points_layer: str = "",
            areas_layer: str = "", with_points: bool = False,
            hexagons: str = "", project: bool = False) -> dict[str, Any]:
        """Tool 1b, Summaries by area: points summarised over polygons
        (wards, tracts, municipalities, counties, which may overlap).
        Per area: N people, Npts, T_ and R_ per count field, and the
        statistics of each value field per person (mean, median, min,
        max, sum, var, sd, range, gini, theil, p10 p25 p75 p90). A
        point on a border counts once, in the first area; a point in
        no area is snapped to the nearest ("nearest") or left out
        ("leave"), within `snap_within` metres if given. `level_field`
        (municipality / county) gives one area per level. `hide_below`:
        areas with fewer people keep N and hide the rest. The areas
        file must be a layer (gpkg, shp, geojson) in the points'
        coordinate system. Results go to a new file next to the areas
        file and, with `with_points`, next to the points file.
        OR HEXAGONS instead of an areas file: `hexagons` = "h3:8" for H3
        cells at resolution 8 (0 to 15; the id is the H3 index, which
        joins to any H3 layer; needs the h3 package and the points'
        coordinate system), or a width in metres across the flats for
        EquiPop's own hexagons ("107.5" has about the area of a 100 m
        square). A point counts in the one hexagon it lies in; only
        hexagons holding a point are made; the hexagons and their
        results go to a new GeoPackage next to the points file.
        POINTS IN DEGREES (or feet): H3 takes them as they are. EquiPop's
        own hexagons are measured in metres and an areas file may snap
        a point a distance, so there `project`: true places the points
        in UTM metres for this run - and the areas file with them, in
        the same zone - and the run says which zone it used."""
        from ..doors import areasdoor as D
        from ..zones import Areas
        grid = D.hex_of(hexagons)
        if grid is not None:
            if (areas or "").strip():
                raise W.Refusal("areas_or_hexagons", "Give an areas file "
                                "OR hexagons, not both.")
            if area_name_field or level_field or (snap_within or
                                                  "").strip():
                raise W.Refusal(
                    "belongs_to_an_areas_file",
                    "area_name_field, level_field and snap_within belong "
                    "to an areas file; hexagons are named by their own "
                    "ids and leave no point outside one.")
            return _hexagon_summaries(
                points, grid, people, count_fields, value_fields,
                statistics, hide_below, x_field, y_field, points_layer,
                with_points, project=bool(project))
        if not (areas or "").strip():
            raise W.Refusal("no_areas",
                            "Give the areas file, or hexagons: h3:8 for "
                            "H3 at resolution 8, or a width in metres "
                            "such as 107.5 for EquiPop's own.")
        with _Run("areas", "1b. Summaries by area", points) as run:
            df, meta = F.read_points(points, points_layer or None,
                                     x_field or None, y_field or None,
                                     project=bool(project), said=run.local)
            run.said_by_the_reader(meta)
            # BACKLOG 537: points placed in UTM metres take the areas
            # with them, into the same zone - the file is not changed
            to_crs = meta.get("crs") if meta.get("projected") else None
            rings, names, levels, a_crs = _read_areas(
                areas, areas_layer or None, area_name_field or None,
                level_field or None, to_crs=to_crs)
            if to_crs:
                run.say("areas_projected",
                        "The areas were placed in the same UTM zone as "
                        f"the points ({to_crs}) for this run; the areas "
                        "file is not changed.")
            # BACKLOG 539: the two systems compared WHOLE - by EPSG
            # number alone, a points layer in a system with no number
            # passed beside areas in EPSG:3006 unchecked
            p_crs = F._system(meta.get("crs"))
            if p_crs is not None and a_crs is not None and not \
                    p_crs.equals(a_crs, ignore_axis_order=True):
                raise W.Refusal(
                    "two_coordinate_systems",
                    f"The points are in {_system_name(p_crs)} and the "
                    f"areas in {_system_name(a_crs)}. Save the areas in "
                    "the points' system (or the points in the areas') "
                    "and run again; the QGIS and Pro tools do this for "
                    "you.")
            kw = D.parse_boxes(_words(statistics) or None, hide_below,
                               points_in_no_area, snap_within)
            pop = (people or "").strip()
            counts, values = _words(count_fields), _words(value_fields)
            _columns_exist(df, ([pop] if pop else []) + counts + values,
                           "a field", points)
            _numeric(df, ([pop] if pop else []) + counts + values)
            run.looks_at(df, people=pop, counts=counts, values=values,
                         stats=kw["stats"])
            with run.engine():
                table, pts, rep = D.run(
                    df, df["x"].to_numpy(float), df["y"].to_numpy(float),
                    Areas(rings), names=names, levels=levels,
                    people=pop or None, counts=counts, values=values,
                    want_points=bool(with_points), say=run.local.append,
                    **kw)
            texts = D.describe(counts, values, kw["stats"], levels)
            import pandas as pd
            area_table = pd.DataFrame(
                {"Area": names or [str(j + 1) for j in range(len(table))]})
            if levels is not None:
                area_table["Level"] = levels
            for c in table.columns:
                area_table[c] = table[c].to_numpy()
            out_a = F.new_path(areas, "areas", ".csv")
            area_table.to_csv(out_a, index=False)
            floor = run.floor(df)
            result = {"written_areas": str(out_a),
                      "areas": int(len(table)),
                      "area_columns": F.result_summary(
                          area_table, list(table.columns), texts, **floor),
                      "note": ("The areas' results are a table (csv) "
                               "with the area's name; join it to the "
                               "polygons on that name in a GIS, or run "
                               "tool 1b in QGIS or Pro to get the "
                               "polygons with results.")}
            if pts is not None:
                order = list(pts.columns)
                out, names, ptexts = _join(df, pts, order, run, texts)
                written = F.write_result(out, points, "areas",
                                         epsg=meta.get("crs"))
                result["written_points"] = str(written)
                result["point_columns"] = F.result_summary(
                    out, [n for c, n in zip(order, names)
                          if not str(c).startswith("Area")], ptexts,
                    **floor)
            result.update(run.close(out_a, df))
            return result

    @server.tool(name="equipop_green_reach")
    @guarded
    def equipop_green_reach(
            points: str, raster: str, hectares: str = "",
            radius: str = "", base: str = "", treatment: str = "",
            value: str = "", cell: str = "", crs: str = "",
            x_field: str = "", y_field: str = "", layer: str = "") -> dict[str, Any]:
        """Tool 3b, Pixels as mass - green reach and share: from every
        point, how far one must go to gather `hectares` of the pixels
        that count (`base`: class codes such as "10 20" or a range
        "0.4 to 1"; empty: every pixel with a value), and optionally
        the hectares and share within a `radius`. `treatment`: the
        pixels among the base to report a share of. `value`: band
        maths such as "ndvi" or "(b4 - b3) / (b4 + b3)"; empty: band 1
        as it is. `crs`: the points' coordinate system when the points
        come from a table without one, such as "EPSG:3006"; the raster
        must be in the same system unless it is in degrees. Needs
        rasterio."""
        try:
            import rasterio
        except ImportError:
            raise W.Refusal("needs_a_package",
                            "Tool 3b needs rasterio on this computer: "
                            "pip install rasterio, then start the server "
                            "again.")
        from ..doors import pixelsdoor as P
        with _Run("green", "3b. Pixels as mass", points) as run:
            df, meta = F.read_points(points, layer or None,
                                     x_field or None, y_field or None,
                                     said=run.local)
            rp = F.check_path(raster, "raster")
            with rasterio.open(rp) as src:
                r_crs = src.crs
            people_crs = meta.get("crs")
            if crs:
                from pyproj import CRS
                try:
                    people_crs = F.crs_text(
                        CRS.from_user_input(crs).to_epsg()
                        or CRS.from_user_input(crs).to_wkt())
                except Exception:
                    raise W.Refusal(
                        "not_a_coordinate_system",
                        f'"{crs}" is not a coordinate system I can read; '
                        'give one such as "EPSG:3006".') from None
            same = True
            if r_crs is not None and not r_crs.is_geographic:
                if people_crs is None:
                    raise W.Refusal(
                        "no_coordinate_system",
                        "The points come without a coordinate system. "
                        'Give it with crs="EPSG:...", the same as the '
                        f"raster ({r_crs}), so the two can be checked "
                        "against each other.")
                # BACKLOG 539: compared whole, not by EPSG number alone
                from pyproj import CRS
                same = CRS.from_user_input(r_crs.to_wkt()).equals(
                    F._system(people_crs), ignore_axis_order=True)
            metric = meta.get("unit") in ("metres", None)
            # what the assistant typed, checked as the run checks it and
            # before it: these sentences are made from the typed text
            # and the two systems alone, so they leave whole
            P.check_boxes(value, base, treatment, hectares, radius, cell,
                          layer_is_metric=metric, same_crs=same)
            with run.engine():
                res = P.run(df[["x", "y"]].copy(), raster=str(rp),
                            value=value, base=base, treatment=treatment,
                            hectares=hectares, radius=radius, cell=cell,
                            layer_is_metric=metric, same_crs=same,
                            people_crs=people_crs, say=run.local.append)
            order = [c for c in res.columns if c not in ("x", "y")]
            texts = dict(P.describe(value=value, base=base,
                                    treatment=treatment, hectares=hectares,
                                    radius=radius))
            out, names, texts = _join(df, res, order, run, texts)
            written = F.write_result(out, points, "green", epsg=people_crs)
            return {"written": str(written), "rows": int(len(out)),
                    "new_columns": F.result_summary(out, names, texts),
                    **run.close(written, df)}

    return server


# --------------------------------------------------------- helpers
#: The boxes of each tool this server runs, in the dialogs' order, and
#: the argument each box is here. equipop_help reads the dialog's help
#: text for each.
BOXES = {
    "CountsShares": ("layer", "xfield", "yfield", "pop", "treat", "k",
                     "r", "unit", "model", "halflife"),
    "ValueStatistics": ("layer", "xfield", "yfield", "values",
                        "measures", "pop", "k", "r", "unit"),
    "AreaSummaries": ("areapoints", "areas", "areaname", "arealevel",
                      "areapeople", "areacounts", "areavalues",
                      "areastats", "areahide", "areaoutside",
                      "areasnap", "out_areas", "out_points"),
    "PixelReach": ("layer", "rasters", "value", "base", "treatment",
                   "hectares", "radius", "cell"),
}
ARGUMENT = {
    "layer": "points", "xfield": "x_field", "yfield": "y_field",
    "pop": "people", "treat": "count_fields", "r": "radius",
    "unit": "cell_size", "model": "decay", "halflife": "half_life",
    "values": "value_fields", "measures": "statistics",
    "areapoints": "points", "areaname": "area_name_field",
    "arealevel": "level_field", "areapeople": "people",
    "areacounts": "count_fields", "areavalues": "value_fields",
    "areastats": "statistics", "areahide": "hide_below",
    "areaoutside": "points_in_no_area", "areasnap": "snap_within",
    "out_areas": "(written next to the areas file)",
    "out_points": "with_points",
    "rasters": "raster",
}
NUMBERS = {"1": "CountsShares", "1b": "AreaSummaries",
           "2": "ValueStatistics", "3": "ContinentalRasters",
           "3b": "PixelReach",
           # "3c" (GridLayers) is withheld from 1.70.0 (BACKLOG 548)
           "3d": "MergePoints",
           "4": "SpatialDemography",
           "5": "WorldPopCatalogue", "6": "FetchSelected",
           "7": "Assignment"}


def _tool_key(tool) -> str:
    from ..doors.help import LABELS
    t = str(tool or "").strip()
    if t in LABELS:
        return t
    if t.lower() in NUMBERS:
        return NUMBERS[t.lower()]
    low = t.lower()
    for key, label in LABELS.items():
        if low == label.lower() or low == key.lower() or \
                label.lower().startswith(low + ".") or \
                low in label.lower().split(". ", 1)[-1].lower():
            return key
    raise BadNumber(f'"{tool}" is not an EquiPop tool. Call equipop_tools '
                    "for the list.")


def _hexagon_summaries(points, grid, people, count_fields, value_fields,
                       statistics, hide_below, x_field, y_field,
                       points_layer, with_points, project=False):
    """Tool 1b over hexagons (BACKLOG 533, R-64): the hexagons as a new
    GeoPackage next to the points file - a csv of their centres when
    geopandas is not there - and the points, if asked, beside it. What
    returns to the assistant is R-63's: the path, the number of
    hexagons and a summary of each new column, never a hexagon's id or
    a row.

    BACKLOG 537 (the review of 3 December, c): H3 cells are made from
    longitude and latitude, so H3 takes points in degrees - or feet -
    as they are; EquiPop's own hexagons are measured in metres, so
    there degrees are refused as in tools 1 and 2, or placed in UTM
    metres with project=True."""
    from ..doors import areasdoor as D
    with _Run("hexagons", "1b. Summaries by area (hexagons)",
              points) as run:
        if grid.kind == "h3":
            df, meta = F.read_points(points, points_layer or None,
                                     x_field or None, y_field or None,
                                     said=run.local, any_unit=True)
            if project:
                run.say("h3_as_they_are",
                        "H3 cells are made from longitude and latitude, "
                        "so the points were read as they are; "
                        "project=true changes nothing for H3.")
        else:
            df, meta = F.read_points(
                points, points_layer or None, x_field or None,
                y_field or None, project=bool(project), said=run.local,
                hint='Or choose H3 hexagons, such as hexagons="h3:8", '
                     "which take degrees as they are.")
            run.said_by_the_reader(meta)
        kw = D.parse_boxes(_words(statistics) or None, hide_below)
        pop = (people or "").strip()
        counts, values = _words(count_fields), _words(value_fields)
        _columns_exist(df, ([pop] if pop else []) + counts + values,
                       "a field", points)
        _numeric(df, ([pop] if pop else []) + counts + values)
        run.looks_at(df, people=pop, counts=counts, values=values,
                     stats=kw["stats"])
        crs = meta.get("crs")
        if not crs and meta.get("unit") == "degrees":
            # a TABLE whose columns or values say degrees, with no
            # system of its own: longitude and latitude are WGS 84's.
            # A layer always brings its own (BACKLOG 539)
            crs = "EPSG:4326"
        with run.engine():
            table, hx, pts, _ = D.run_hexagons(
                df, df["x"].to_numpy(float), df["y"].to_numpy(float),
                grid, crs=crs, people=pop or None,
                counts=counts, values=values, stats=kw["stats"],
                min_people=kw["min_people"],
                want_points=bool(with_points), say=run.local.append)
        texts = D.describe(counts, values, kw["stats"])
        import pandas as pd
        out = pd.DataFrame({"Hexagon": hx.ids})
        for c in table.columns:
            out[c] = table[c].to_numpy()
        written = F.write_hexagons(out, hx, points, "hexagons", epsg=crs)
        floor = run.floor(df)
        result = {"written_hexagons": str(written),
                  "hexagons": int(len(hx)),
                  "grid": grid.words(),
                  "hexagon_columns": F.result_summary(
                      out, list(table.columns), texts, **floor),
                  "note": ("Each hexagon's id is in the Hexagon column: "
                           "the H3 index, which joins to any other H3 "
                           "layer, or q|r for EquiPop's own hexagons. "
                           "Open the file in a GIS to see them.")}
        if pts is not None:
            order = list(pts.columns)
            joined, names, ptexts = _join(df, pts, order, run, texts)
            wp = F.write_result(joined, points, "hexagon_points",
                                epsg=crs)
            result["written_points"] = str(wp)
            result["point_columns"] = F.result_summary(
                joined, [n for c, n in zip(order, names)
                         if c != "Hexagon"], ptexts, **floor)
        result.update(run.close(written, df))
        return result


def _read_areas(path, layer, name_field, level_field, to_crs=None):
    """A polygon layer -> (rings per area, names, levels, its system).

    to_crs : the system the points were placed in with project=true
             (BACKLOG 537) - the areas are placed there too, for this
             run only; the file is not changed. The system returned is
             the layer's whole one as pyproj holds it, or None
             (BACKLOG 539: compared whole, not by EPSG number)"""
    p = F.check_path(path, "areas file")
    try:
        import geopandas as gpd
    except ImportError:
        raise BadNumber("Reading the areas needs geopandas on this "
                        "computer: pip install geopandas")
    kw = {"layer": layer} if layer else {}
    try:
        g = gpd.read_file(p, **kw)
    except Exception as exc:
        # BACKLOG 568: a reader's own sentence can quote the file
        raise W.Refusal(
            "cannot_read",
            f"{p.name} could not be read as a layer of areas (a "
            f"{type(exc).__name__}). Ask the person to open it in a GIS "
            "and check it, and to name the layer with areas_layer if "
            "the file holds several.",
            local=f"{type(exc).__name__}: {exc}") from None
    if to_crs:
        if g.crs is None:
            raise BadNumber(
                f"{p.name} has no coordinate system, so it cannot be "
                f"placed beside the points, which project=true placed in "
                f"{to_crs}. Give the areas a coordinate system, or save "
                "the points and the areas in one system in metres and "
                "run without project.")
        g = g.to_crs(to_crs)
    for f in (name_field, level_field):
        if f and f not in g.columns:
            raise BadNumber(f'"{f}" is not a column of {p.name}. Its '
                            "columns: " + ", ".join(map(str, g.columns)))
    rings = []
    for geom in g.geometry:
        area = []
        if geom is None or geom.is_empty:
            rings.append(area)
            continue
        parts = list(geom.geoms) if geom.geom_type == "MultiPolygon" \
            else [geom]
        for poly in parts:
            if poly.geom_type != "Polygon":
                raise BadNumber(f"{p.name} holds {poly.geom_type} "
                                "geometries; the areas must be polygons.")
            area.append([(float(x), float(y)) for x, y in
                         poly.exterior.coords])
            for hole in poly.interiors:
                area.append([(float(x), float(y)) for x, y in hole.coords])
        rings.append(area)
    names = ([("" if v is None else str(v)) for v in g[name_field]]
             if name_field else None)
    levels = ([("" if v is None else str(v)) for v in g[level_field]]
              if level_field else None)
    system = None
    if g.crs is not None:
        from pyproj import CRS
        system = CRS.from_user_input(g.crs)
    return rings, names, levels, system


def _system_name(system) -> str:
    """A system as a person reads it: its EPSG number, else its name."""
    code = system.to_epsg()
    return f"EPSG:{code}" if code else f'"{system.name}" (no EPSG number)'


def parse_args(args) -> tuple[bool, list[str] | None, bool]:
    """(rows, allowed folders or None, help). `--allow` takes every
    following word that is not a switch, so the bundle's setting,
    which expands to several folders after one `--allow`, works as
    well as `--allow A --allow B` and `--allow=A`.

    None only when no folder was asked for at all; the switch with
    nothing after it is an EMPTY list - folders given, none usable -
    and the server then opens nothing (BACKLOG 544: it was read as no
    switch, and the whole home folder opened)."""
    rows = "--rows" in args or os.environ.get("EQUIPOP_MCP_ROWS") == "1"
    roots: list[str] = []
    asked = False
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--allow="):
            asked = True
            if a[len("--allow="):].strip():
                roots.append(a[len("--allow="):])
        elif a == "--allow":
            asked = True
            i += 1
            while i < len(args) and not args[i].startswith("-"):
                if args[i].strip():
                    roots.append(args[i])
                i += 1
            continue
        i += 1
    env = os.environ.get("EQUIPOP_MCP_ALLOW", "")
    if env:
        asked = True
        roots.extend(x for x in env.split(os.pathsep) if x.strip())
    return (rows, (roots if asked else None),
            ("--help" in args or "-h" in args))


def main(argv=None) -> int:
    """`equipop mcp [--rows] [--allow FOLDER ...]` and
    `python -m equipop.mcp`: the server on stdio, until the assistant
    closes it."""
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    rows, roots, help_wanted = parse_args(args)
    if help_wanted:
        print(__doc__)
        return 0
    try:
        import mcp
        del mcp
    except ImportError:
        print("The MCP server needs the mcp package: "
              "pip install \"equipop[mcp]\"", file=sys.stderr)
        return 2
    build_server(rows=rows, allow=roots).run(transport="stdio")
    return 0
