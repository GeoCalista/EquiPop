"""
words.py - what the MCP server says in its own words (BACKLOG 568;
ruling R-63 as amended there).

WHY THE SERVER HAS WORDS OF ITS OWN. Everything a tool returns goes to
the assistant, and so to the AI company's servers. R-63 keeps rows and
the statistics of fewer than ten values out of the SUMMARIES. But the
server also passed on two other things, whole: every line the engine
printed, and the text of every error. Both are written for somebody
sitting at the computer, and they name single values on purpose -
"goes down to -839", "by up to 587 - the largest ratio is 59.70",
"1 of 3 origins". The review of 1.71.0.dev8 (its C1) showed one row's
values leaving that way with the summary withheld.

THE RULE, in one sentence: a message or a stop that leaves this
computer is made HERE, from four things only -

    what the assistant itself typed (k, a radius, a field's name);
    the names of columns and files, and how many rows there are;
    the coordinate system;
    a yes or a no that the server found out by looking itself
      ("this field holds a value below zero") - never the value, and
      never how many. And only about a field with at least TEN numbers
      in it: a yes about one row's value is that row. Below ten, two
      files with the same columns and the same blanks get the same
      answer, to the letter, whatever their values are.

What the engine printed, and what it or a reader or a library said
when it stopped, is written to a text file next to the result and
stays on this computer. The assistant is told where that file is, so
it can ask the person to read it.

Each message is three things, as the review proposed: a CODE, the
FIELD it is about (when it is about one), and WHAT IT MEANS AND WHAT
TO DO, in a sentence.
"""
from __future__ import annotations

import numpy as np

from ..doors.numbers import BadNumber

#: said with every text that is kept back, so the assistant can explain
WHY_KEPT = ("Those words can name single values from the file - an "
            "extreme, a count of a few rows - so they are not sent to "
            "you (R-63)")

#: below this many values a summary is the rows (R-63; files.MIN_ROWS)
MIN_VALUES = 10


class Refusal(BadNumber):
    """A stop in the server's own words: the only error text that
    leaves. `local` is text that must NOT leave - a reader's or a
    library's own sentence - and goes to the file on this computer
    when the stop happens inside a run."""

    def __init__(self, code: str, text: str, field: str = "",
                 local: str = ""):
        super().__init__(text)
        self.code, self.text, self.field = code, text, field
        self.local = local


class Stopped(Exception):
    """Something the ENGINE raised: its text stays on this computer."""

    def __init__(self, exc: BaseException):
        super().__init__(type(exc).__name__)
        self.kind = type(exc).__name__
        self.text = f"{self.kind}: {exc}"


def message(code: str, text: str, field: str = "") -> dict:
    """One message as it leaves: a code, the field, what to do."""
    out = {"code": code}
    if field:
        out["field"] = field
    out["message"] = text
    return out


def as_text(bad: BaseException) -> str:
    """A stop as the assistant reads it: "[code] sentence". A plain
    BadNumber is a sentence about what the assistant typed (a k that
    is not a number): the doors write those from the typed text alone."""
    code = getattr(bad, "code", "") or "check_the_call"
    return f"[{code}] {bad}"


def unforeseen(exc: BaseException, what: str = "this call") -> Refusal:
    """Anything that is not the server's own sentence: its text does
    not leave, and outside a run there is no file to keep it in."""
    return Refusal(
        "stopped",
        f"EquiPop's server stopped on {what} (a {type(exc).__name__}). "
        f"The words that came with it can quote the file, so they are "
        f"not sent to you (R-63), and outside a run they are not kept. "
        f"Ask the person to open the file in a GIS or a spreadsheet and "
        f"check it, or to run the same thing in QGIS, ArcGIS Pro or "
        f"Python, where the full message is shown.")


# ------------------------------------------------- looking, yes or no
def _numbers(df, field):
    import pandas as pd
    return pd.to_numeric(df[field], errors="coerce").to_numpy(float)


def _any(mask) -> bool:
    return bool(np.asarray(mask, dtype=bool).any())


def _enough(df, *fields) -> bool:
    """Whether a yes or a no about these fields' VALUES may be said:
    each has at least ten numbers (R-63's floor). A blank is not a
    value: what is said about blanks needs no floor, since the count
    of missing values is said at any size."""
    return all(f in df.columns and
               int(np.isfinite(_numbers(df, f)).sum()) >= MIN_VALUES
               for f in fields if f)


def diagnose(df=None, people: str = "", counts=(), values=(),
             stats=()) -> list:
    """What the server can say ITSELF about inputs the engine stopped
    on: [(code, field, sentence)]. Only a yes or a no is found out -
    never the value, never how many rows - and only about a field
    with at least ten numbers in it. It runs AFTER the engine has
    stopped, to explain; whether a run stops is the engine's to decide,
    so the server never refuses a run the other doors would make."""
    found = []
    if df is None:
        return found
    if "x" in df.columns and "y" in df.columns:
        both = np.isfinite(_numbers(df, "x")) & np.isfinite(_numbers(df, "y"))
        if len(df) and not _any(both):
            found.append((
                "no_usable_coordinates", "",
                "No row has both coordinates as numbers, so there is "
                "nobody to measure. Check the x field and the y field "
                "with equipop_look."))
    if people and _enough(df, people):
        if _any(_numbers(df, people) < 0):
            found.append((
                "negative_people", people,
                f"The people field '{people}' holds at least one value "
                "below zero, and a number of people cannot be negative. "
                "If that value is a no-data code (-9, -9999), the rows "
                "must be set to missing in the file before the run; "
                "they then hold nobody and still get their own results. "
                "If the field is a change, such as net migration, give "
                "it to equipop_value_statistics as a value field and "
                "keep a headcount as the people field."))
    for f in counts or ():
        if _enough(df, f) and _any(_numbers(df, f) < 0):
            found.append((
                "negative_count", f,
                f"The count field '{f}' holds at least one value below "
                "zero, and a number of people cannot be negative. If "
                "that value is a no-data code, the rows must be set to "
                "missing in the file before the run. If the field is a "
                "change, give it to equipop_value_statistics as a value "
                "field: it then gets a mean, a median and a standard "
                "deviation over each neighbourhood."))
    wanted = {str(s).lower() for s in (stats or ())}
    for f in values or ():
        if not _enough(df, f):
            continue
        v = _numbers(df, f)
        below = _any(v < 0)
        zero = _any(v == 0)
        hit = [s for s in ("gini", "theil") if s in wanted and below]
        if "mld" in wanted and (below or zero):
            hit.append("mld")
        if hit:
            found.append((
                "statistic_not_defined", f,
                f"{', '.join(hit)} cannot be computed for '{f}': the "
                "Gini and Theil need values of zero or more, and MLD "
                "needs values above zero, and this field holds at least "
                "one value outside that. Leave that statistic out. The "
                "mean, the median, the standard deviation and the "
                "variance are defined for a value of any sign."))
    return found


def stop_for(found: list, kind: str, where: str) -> Refusal:
    """The stop that leaves when the engine (or a reader, or a library)
    stopped a run: what the server found itself, if anything, and where
    on this computer the full words are."""
    if found:
        code, field, _ = found[0]
        said = " ".join(t for _, _, t in found)
        return Refusal(
            code,
            "The run stopped. Looking at the inputs itself, the server "
            f"found this. {said} {where}",
            field=field)
    return Refusal(
        "run_stopped",
        f"EquiPop stopped this run (a {kind}) and said why in its own "
        f"words. {where} Ask the person to open that file and tell you "
        "what it says, or run equipop_look on the input to check its "
        "columns. (About a field with fewer than ten numbers in it the "
        "server says nothing itself: a yes about so few is the rows.)")


def where_kept(path) -> str:
    """The sentence that says where the words that did not leave are."""
    if path:
        return (f"What was said word for word, with any numbers, is in "
                f"{path} on this computer. {WHY_KEPT}.")
    return (f"What was said word for word could not be written to a "
            f"file next to the input, so it is lost. {WHY_KEPT}.")


# ------------------------------------------------ what a run may say
def few_values(df, fields, people: str = "") -> set:
    """The fields with fewer than ten numbers behind them (R-63: a
    summary of so few is the rows). A result column made from such a
    field gets no statistics, however many rows the table has - 50
    neighbourhood means of one person's income are that income 50
    times. A row counts when it has coordinates, a number in the
    field and, with a people field, somebody in it."""
    use = np.ones(len(df), dtype=bool)
    if "x" in df.columns and "y" in df.columns:
        use &= np.isfinite(_numbers(df, "x")) & np.isfinite(_numbers(df, "y"))
    if people and people in df.columns:
        use &= np.nan_to_num(_numbers(df, people), nan=0.0) > 0
    out = set()
    for f in fields or ():
        if f in df.columns and \
                int((use & np.isfinite(_numbers(df, f))).sum()) < MIN_VALUES:
            out.add(f)
    return out


def few_people(df, people: str = "") -> bool:
    """Fewer than ten rows hold somebody: every result is about them."""
    use = np.ones(len(df), dtype=bool)
    if "x" in df.columns and "y" in df.columns:
        use &= np.isfinite(_numbers(df, "x")) & np.isfinite(_numbers(df, "y"))
    if people and people in df.columns:
        use &= np.nan_to_num(_numbers(df, people), nan=0.0) > 0
    return int(use.sum()) < MIN_VALUES


def notices(df, res=None, people: str = "", counts=(), values=()) -> list:
    """What the server found out itself about a run that worked: each a
    yes, with no number in it. The engine says more, and with numbers;
    that is in the file on this computer."""
    out = []
    if "x" in df.columns and "y" in df.columns:
        both = np.isfinite(_numbers(df, "x")) & np.isfinite(_numbers(df, "y"))
        if _any(~both):
            out.append(message(
                "rows_without_coordinates",
                "At least one row has no usable coordinates. Such a row "
                "is not measured and is nobody's neighbour; its results "
                "are empty."))
    if people and people in df.columns and \
            _any(~np.isfinite(_numbers(df, people))):
        out.append(message(
            "rows_without_people",
            f"At least one row has no number in the people field "
            f"'{people}'. Such a row holds nobody, is nobody's "
            "neighbour, and still gets its own results.", people))
    for f in values or ():
        if f in df.columns and _any(~np.isfinite(_numbers(df, f))):
            out.append(message(
                "rows_without_value",
                f"At least one row has no number in '{f}'. Such a row "
                f"counts towards k and not towards the statistics of "
                f"'{f}'.", f))
    for f in counts or ():
        if res is None:
            break
        if not _enough(df, f, people):
            continue                    # a yes about a few rows' values
        ratio = False
        for c in res:
            if str(c).startswith(f"R_{f}_"):
                r = np.asarray(res[c], dtype=float)
                ratio = ratio or _any(r[np.isfinite(r)] > 1.0)
        if ratio:
            out.append(message(
                "ratio_above_one",
                f"R_ of '{f}' is above 1 in at least one place: more of "
                f"'{f}' than people. That is right when the two count "
                "different units (jobs per resident, persons per "
                "household), and R_ is then a ratio, not a share. If "
                "they count the same thing, the count field and the "
                "people field are probably the wrong way round.", f))
    return out


def has_notes(lines) -> bool:
    """Whether the engine's lines hold a NOTE or a WARNING."""
    return any(("NOTE" in l) or ("WARNING" in l) or ("note:" in l)
               for l in lines)
