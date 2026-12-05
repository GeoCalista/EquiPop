"""
daydoor.py - tool 7b, A DAY: the half both GIS doors share (machine 7,
step 2; BACKLOG 534; ruling R-65).

The engine is equipop/day.py. What is shared here: reading the boxes as
a person types them, telling a chain from a people layer, running,
saying what happened - and that the way to and from the tier-1 place
takes no time - and what each new column holds. What each door keeps
for itself: reading two point layers and writing four layers back.

One activity per run, run in the order of priority (PROPOSALS 3, point
4). The first run starts from the people; every later run starts from
the CHAIN the run before wrote, which carries each agent's day.

The boxes, as a person types them:
    Start            a point layer: the people, or the chain an earlier
                     run of 7b wrote
    People           a field of how many live at each point (people
                     layer only; empty = one each)
    Who              a field saying what kind of people each point
                     holds: children, workers... (people layer only;
                     the chain keeps it)
    Who takes part   the Who values that do this activity, separated
                     by commas (empty = everyone)
    Destinations     a point layer; a field of how many each takes
    Tier             one of TIER_LABELS
    From             hh:mm - tier 1: when it starts; a stop: when its
                     slot opens
    To               hh:mm - a stop: when its slot closes
    Hours            a number, or a field of the start layer - tier 1:
                     the hours there; a stop: how long it lasts
    Break at         hh:mm - tier 1 only; empty = no break
    Break minutes    tier 1 only
    Days             one of DAY_LABELS
    How people choose, Half-life, Farthest: as in tool 7 (no flows)
    Agent size, Runs: when the chain starts (a chain keeps its own)
    Seed             the same seed gives the same numbers
    Speed            km/h, a number or a field (empty = 5, or the
                     chain's own); on a chain, for the people taking
                     part, on the run's days, from then on (BACKLOG 540)
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .assigndoor import METHOD_LABELS as _ALL_METHODS
from .numbers import BadNumber, is_blank, to_float, to_int

#: Tier - the same words, in this order, in both doors.
TIER_LABELS = (
    "1. A necessity - work, school: the day's anchor",
    "2. A service - a stop between anchors (a shop, a chemist)",
    "3. Recreation - a stop between anchors (sports, a library)",
)
#: Days - the same words, in this order, in both doors.
DAY_LABELS = (
    "Weekdays",
    "Weekends",
    "A week - weekdays and weekends, weighed 5:2",
)
DAY_KEYS = (("weekday",), ("weekend",), ("weekday", "weekend"))
#: How people choose: tool 7's first three (John, 3 December 2026: flows
#: "Not yet").
METHOD_LABELS = _ALL_METHODS[:3]
METHOD_KEYS = ("nearest", "decay", "closest")

#: The line every run says (John, 3 December 2026: "we should then
#: clearly indicate that it doesn't include travel-time").
NO_TRAVEL_TIME = (
    "The way to and from the tier-1 place takes NO TIME here: an agent is "
    "at its tier-1 place from the start to the end of its hours and at "
    "home at any other time. Travel time counts only inside a stop's "
    "slot - a slot opening when the hours end holds the way home.")


def _choice(choice, labels, keys, what):
    if choice is None or (isinstance(choice, str) and is_blank(choice)):
        return keys[0]
    if isinstance(choice, (int, np.integer)) and 0 <= int(choice) < len(
            keys):
        return keys[int(choice)]
    t = str(choice).strip()
    if t in keys:
        return t
    for label, key in zip(labels, keys):
        if t.lower() == label.lower():
            return key
    if t.isdigit() and int(t) < len(keys):
        return keys[int(t)]
    raise BadNumber(f"{what} is one of: " + "; ".join(labels) + ".")


def tier_of(choice) -> int:
    """1, 2 or 3 from a label, a position or the number itself."""
    t = str(choice).strip() if choice is not None else ""
    if t in ("1", "2", "3") and not isinstance(choice, (int, np.integer)):
        return int(t)
    return _choice(choice, TIER_LABELS, (1, 2, 3), "The tier")


def days_of(choice) -> tuple:
    if isinstance(choice, (tuple, list)):
        return tuple(choice)
    t = str(choice).strip().lower() if choice is not None else ""
    if t in ("weekday", "weekdays"):
        return DAY_KEYS[0]
    if t in ("weekend", "weekends"):
        return DAY_KEYS[1]
    if t in ("week", "both", "a week"):
        return DAY_KEYS[2]
    return _choice(choice, DAY_LABELS, DAY_KEYS, "Days")


def method_of(choice) -> str:
    t = str(choice).strip().lower() if choice is not None else ""
    if t == "flows" or t.startswith("flows:"):
        raise BadNumber("Flows are not offered in a day: choose the random "
                        "order or closest first (John, 3 December 2026: "
                        "\"Not yet\").")
    return _choice(choice, METHOD_LABELS, METHOD_KEYS,
                   "How people choose")


_CLOCK = re.compile(r"^\s*(\d{1,2})(?:[:.h](\d{2}))?\s*$")


def clock_of(text, box, required=True):
    """'08:00', '8:30', '8', '08.30' -> minutes after midnight; None when
    blank and not required. 24:00 is the end of the day."""
    if text is None or is_blank(str(text)):
        if required:
            raise BadNumber(f"{box} is a time of day, such as 08:00.")
        return None
    m = _CLOCK.match(str(text))
    if not m:
        raise BadNumber(f"{box} is a time of day as hh:mm, such as 08:00 "
                        f"- not '{str(text).strip()}'.")
    h, mm = int(m.group(1)), int(m.group(2) or 0)
    if mm >= 60 or h > 24 or (h == 24 and mm):
        raise BadNumber(f"{box} is a time of day from 00:00 to 24:00, "
                        f"not '{str(text).strip()}'.")
    return float(h * 60 + mm)


def number_or_field(text, box, default=None, above=0.0):
    """A typed box that is a number or a field's name -> ('number', v),
    ('field', name), or ('number', default) when blank."""
    if text is None or is_blank(str(text)):
        if default is None:
            raise BadNumber(f"{box} is needed: a number, or the name of a "
                            "field of the start layer.")
        return ("number", float(default))
    try:
        v = to_float(str(text))
    except BadNumber:
        v = None
    if v is None:
        return ("field", str(text).strip())
    if not v > above:
        raise BadNumber(f"{box} is a number above {above:g}, or the name "
                        "of a field of the start layer.")
    return ("number", float(v))


def _metres(text, box, required=False):
    if is_blank(text):
        if required:
            raise BadNumber(f"{box} is needed here: a distance in metres "
                            "above 0, such as 1000.")
        return None
    v = to_float(text)
    if v is None or not v > 0:
        raise BadNumber(f"{box} is one distance in metres above 0, such "
                        "as 1000.")
    return float(v)


def parse_boxes(tier="", opens="", closes="", hours="", break_at="",
                break_minutes="", days="", method="", half_life="",
                farthest="", group_size="", runs="", seed="", speed="",
                who="") -> dict:
    """The typed boxes -> settings, or a sentence saying what is wrong.
    A field named in Hours or Speed is checked when the layer is read."""
    t = tier_of(tier)
    m = method_of(method)
    s = dict(tier=t, days=days_of(days), method=m,
             half_life=_metres(half_life, "The half-life",
                               required=m == "decay"),
             farthest=_metres(farthest, "The farthest distance"),
             who=[w.strip() for w in str(who or "").split(",")
                  if w.strip()])
    if t == 1:
        s["opens"] = (480.0 if opens is None or is_blank(str(opens))
                      else clock_of(opens, "From - when tier 1 starts -"))
        s["closes"] = None
        s["break_at"] = clock_of(break_at, "Break at", required=False)
        bm = 0.0 if is_blank(break_minutes) else to_float(break_minutes)
        if s["break_at"] is not None and (bm is None or not bm > 0):
            raise BadNumber("Break minutes is the length of the break, "
                            "above 0, such as 45.")
        s["break_minutes"] = float(bm or 0.0)
        s["hours"] = number_or_field(hours, "Hours - how long tier 1 "
                                            "lasts -", default=8.0)
    else:
        s["opens"] = clock_of(opens, "From - when the slot opens -")
        s["closes"] = clock_of(closes, "To - when the slot closes -")
        if not s["opens"] < s["closes"]:
            raise BadNumber("The slot opens (From) before it closes (To).")
        if not is_blank(break_at):
            raise BadNumber("A break is for tier 1 only: leave Break at "
                            "empty for a stop.")
        s["break_at"], s["break_minutes"] = None, 0.0
        s["hours"] = number_or_field(hours, "Hours - how long the stop "
                                            "lasts -", default=0.5)
    g = 10.0 if is_blank(group_size) else to_float(group_size)
    if g is None or not g > 0:
        raise BadNumber("The agent size is a number of people above 0, "
                        "such as 10 (1 = one person at a time).")
    n = 20 if is_blank(runs) else to_int(runs)
    if n is None or not 1 <= n <= 10_000:
        raise BadNumber("Runs is a whole number from 1 to 10,000, such "
                        "as 20.")
    sd = 1 if is_blank(seed) else to_int(seed)
    if sd is None or sd < 0:
        raise BadNumber("The seed is a whole number, 0 or more, such "
                        "as 1.")
    s.update(group_size=float(g), runs=int(n), seed=int(sd),
             speed=(None if is_blank(speed)
                    else number_or_field(speed, "The speed in km/h")))
    return s


# ------------------------------------------------------------ the chain
def is_chain(columns) -> bool:
    """Does a layer with these fields hold a chain written by 7b? A
    chain of the 1.69.0 try builds, whose agents were called Group, is
    refused by name (BACKLOG 536) rather than taken for people."""
    from ..day import BASE, T1
    have = set(columns)
    if set(BASE) <= have and set(T1) <= have:
        return True
    if ({"Group"} | (set(BASE) - {"Agent"}) | set(T1)) <= have:
        raise BadNumber(
            "This chain was written by a 1.69.0 try build, which called "
            "the agents Group. Run 7b again from the people layer.")
    return False


def read_chain(frame: pd.DataFrame) -> pd.DataFrame:
    """A chain as a GIS gives it back -> the engine's chain. A format may
    keep an empty text as NULL and an empty number as NULL or 0 (a
    shapefile in Pro), so what a row did is read from its status, never
    from a number that may be a stand-in."""
    from .. import day as D
    from ..day import BASE, DAYS, T1, is_text, stop_columns, stops_done
    c = frame.copy()
    for col in ("Home", "Agent", "Part", "Run", "Acts"):
        v = pd.to_numeric(c[col], errors="coerce")
        if v.isna().any():
            raise BadNumber(f"The chain's {col} field has empty rows: "
                            "start from the chain as 7b wrote it.")
        c[col] = v.astype(np.int64)
    for col in c.columns:
        if col in ("x", "y") or col in ("Home", "Agent", "Part", "Run",
                                         "Acts"):
            continue
        if col in BASE or col in T1 or col.startswith("S"):
            if col == "Who":
                c[col] = [D.name_of(v) for v in c[col]]
            elif is_text(col) or col == "Day":
                c[col] = ["" if v is None or (isinstance(v, float)
                                              and v != v)
                          else str(v).strip() for v in c[col]]
            elif col in ("People", "Speed") or col in T1 or \
                    re.match(r"^S\d+_", col):
                c[col] = pd.to_numeric(c[col], errors="coerce").astype(
                    float)
    bad = ~c["Day"].isin(DAYS)
    if bad.any():
        raise BadNumber("The chain's Day field holds only weekday and "
                        "weekend: start from the chain as 7b wrote it.")
    met = c["T1_Stat"].eq("met")
    for col in T1[1:]:
        c.loc[~met, col] = np.nan
    nobrk = ~(c["T1_BrkLen"] > 0)
    c.loc[nobrk, ["T1_BrkAt", "T1_BrkLen"]] = np.nan
    c.loc[c["T1_Stat"].eq(""), "T1_Stat"] = "none"
    for k in range(1, stops_done(c) + 1):
        cols = stop_columns(k)
        ok = c[cols[1]].eq("met")
        c.loc[c[cols[1]].eq(""), cols[1]] = "none"
        for col in cols[2:]:
            c.loc[~ok, col] = "" if is_text(col) else np.nan
    if (c["People"] <= 0).any() or c["People"].isna().any():
        raise BadNumber("Every row of the chain has people above 0: start "
                        "from the chain as 7b wrote it.")
    return D.in_order(c.reset_index(drop=True))


# ------------------------------------------------------------------ run
def run(start: pd.DataFrame, destinations: pd.DataFrame, *,
        capacity=None, people_field="", who_field="", tier="", opens="",
        closes="", hours="", break_at="", break_minutes="", days="",
        method="", half_life="", farthest="", group_size="", runs="",
        seed="", speed="", who="", layer_is_metric=True, same_crs=True,
        say=print):
    """Both doors' run. `start` holds x and y in metres and the start
    layer's fields; `destinations` x and y; `capacity` an array or None.
    Returns equipop.day.Activity."""
    from .. import day as D
    s = parse_boxes(tier, opens, closes, hours, break_at, break_minutes,
                    days, method, half_life, farthest, group_size, runs,
                    seed, speed, who)
    if not layer_is_metric:
        raise BadNumber(
            "The layers must be in a projected coordinate system in "
            "metres - distances are metres. Project them first (QGIS: "
            "Vector > Data Management Tools > Reproject Layer; Pro: "
            "Project).")
    if not same_crs:
        raise BadNumber(
            "The start layer and the destinations are in different "
            "coordinate systems. Project one to the other's first.")
    if len(start) == 0:
        raise BadNumber("The start layer has no points.")
    if len(destinations) == 0:
        raise BadNumber("The destinations layer has no points.")
    for frame, what in ((start, "start"), (destinations, "destinations")):
        bad = ~(np.isfinite(np.asarray(frame["x"], float))
                & np.isfinite(np.asarray(frame["y"], float)))
        if bad.any():
            raise BadNumber(f"{int(bad.sum()):,} {what} points have no "
                            "location. Remove them, or give them one.")
    d = pd.DataFrame({"x": np.asarray(destinations["x"], float),
                      "y": np.asarray(destinations["y"], float)})
    if capacity is not None:
        d["c"] = _values(capacity, "destinations",
                         "a capacity (0 for closed)")
    chained = is_chain(start.columns)
    if chained:
        chain = read_chain(start)
        for box, value in (("People", people_field), ("Who", who_field)):
            if value and value not in ("People", "Who"):
                say(f"[day] the start is a chain: the {box} box is not "
                    "read - the chain keeps each agent's own")
        say(f"[day] continuing a chain of {int(chain['Acts'].max())} "
            f"activit{'y' if chain['Acts'].max() == 1 else 'ies'}: "
            f"{chain['Run'].nunique()} runs, agents as they were")
        # BACKLOG 543: a chain's speed is read only where people take
        # part (540) - the engine checks it there; a 0, or nothing, for
        # everyone else is not an error
        speed_rows = _field_or_number(s["speed"], start, None, "Speed",
                                      check=False)
    else:
        pop = (None if not people_field
               else _values(_field(start, people_field, "People"),
                            "people", "a number of people"))
        names = (None if not who_field
                 else _field(start, who_field, "Who"))
        sp = (5.0 if s["speed"] is None
              else _field_or_number(s["speed"], start, None, "Speed"))
        try:
            chain = D.start(pd.DataFrame({"x": np.asarray(start["x"],
                                                          float),
                                          "y": np.asarray(start["y"],
                                                          float)}),
                            population=pop, who=names,
                            group_size=s["group_size"], runs=s["runs"],
                            speed_kmh=sp)
        except ValueError as e:
            raise BadNumber(str(e)) from None
        first = chain.Run.eq(1) & chain.Day.eq("weekday")
        say(f"[day] a new chain: {chain[first]['People'].sum():,.0f} "
            f"people at {len(start):,} points as agents of "
            f"{s['group_size']:g}, {s['runs']} runs, a weekday and a "
            "weekend day each")
        speed_rows = None
    try:
        part = D.takes_part(chain, s["who"])
    except ValueError as e:
        raise BadNumber(f"Who takes part: {e}.") from None
    per_row = _rows_of(start, chain, chained)
    # BACKLOG 543: hours and stays are read only where people take
    # part - the engine checks them there
    hours = _field_or_number(s["hours"], start, per_row, "Hours",
                             check=False)
    say(f"[day] {NO_TRAVEL_TIME}")
    days = s["days"]
    which = " and ".join(days) if len(days) == 1 else \
        "a week (weekdays and weekends, 5:2)"
    room = (f"with {d['c'].sum():,.0f} places a day"
            if capacity is not None else "with no limit")
    say(f"[day] {len(d):,} destinations {room}; how people choose: "
        f"{METHOD_LABELS[METHOD_KEYS.index(s['method'])]}"
        + (f"; half-life {s['half_life']:,.0f} m" if s["half_life"]
           else "")
        + (f"; at most {s['farthest']:,.0f} m"
           + (" out of the way" if s["tier"] > 1 else "")
           if s["farthest"] else ""))
    try:
        if s["tier"] == 1:
            brk = ("" if s["break_at"] is None else
                   f", a break at {D.clock(s['break_at'])} of "
                   f"{s['break_minutes']:g} minutes")
            say(f"[day] tier 1 on {which}: from {D.clock(s['opens'])} for "
                f"{_say_hours(s['hours'])}{brk}")
            a = D.tier1(chain, d, part=part,
                        capacity="c" if capacity is not None else None,
                        method=s["method"], half_life=s["half_life"],
                        farthest=s["farthest"], begin=s["opens"],
                        hours=hours, break_at=s["break_at"],
                        break_minutes=s["break_minutes"], days=days,
                        seed=s["seed"],
                        speed_kmh=(_per(speed_rows, per_row)
                                   if chained and speed_rows is not None
                                   else None))
        else:
            say(f"[day] a stop of tier {s['tier']} on {which}, in the slot "
                f"{D.clock(s['opens'])}-{D.clock(s['closes'])}, staying "
                f"{_say_hours(s['hours'])}")
            a = D.stop(chain, d, tier=s["tier"], part=part,
                       capacity="c" if capacity is not None else None,
                       method=s["method"], half_life=s["half_life"],
                       farthest=s["farthest"], opens=s["opens"],
                       closes=s["closes"], stay=hours, days=days,
                       seed=s["seed"],
                       speed_kmh=(_per(speed_rows, per_row)
                                  if chained and speed_rows is not None
                                  else None))
    except ValueError as e:
        raise BadNumber(str(e)[:1].upper() + str(e)[1:] + ".") from None
    o = a.origins
    taking = o.Taking.sum()
    placed = o.Sim_Placed.sum()
    say(f"[day] {taking:,.0f} people take part; on an average "
        f"{'day' if len(days) == 1 else 'day of the week'}, "
        f"{placed:,.1f} placed ({(placed / taking if taking else 0):.0%}),"
        f" {o.Sim_Unmet.sum():,.1f} found every place within reach full"
        + (f", {o.Sim_NoTime.sum():,.1f} had no time for any"
           if a.tier > 1 else "") + " (simulated)")
    say("[day] The new columns:")
    for layer, cols in describe(a, capacity is not None).items():
        if layer == "chain":
            say(f"[day]   the chain: the day so far, one row per agent, "
                f"run and day - start the next activity from it")
            continue
        for col, text in cols:
            say(f"[day]   {layer}, {col}: {text}")
    return a


def _say_hours(h):
    kind, v = h
    return f"the hours in the field {v}" if kind == "field" else \
        f"{v:g} hour{'s' if v != 1 else ''}"


def _field(frame, name, box):
    if name not in frame.columns:
        raise BadNumber(f"{box}: the start layer has no field '{name}'.")
    return frame[name]


def _rows_of(start, chain, chained):
    """For each chain row, its row of the start layer: itself when the
    start is the chain, its home's point otherwise."""
    if chained:
        return np.arange(len(chain))
    return chain["Home"].to_numpy(np.int64) - 1


def _field_or_number(spec, frame, rows, box, check=True):
    """A number, or a field's values - per start row, or per chain row
    when `rows` maps chain rows to start rows. `check`: every row must
    hold a number above 0 - so for a new chain's speed, which seeds
    every row; a value read only where people take part is checked by
    the engine, there (BACKLOG 543)."""
    if spec is None:
        return None
    kind, v = spec
    if kind == "number":
        return v
    vals = np.asarray(pd.to_numeric(_field(frame, v, box),
                                    errors="coerce"), float)
    if rows is not None:
        vals = vals[rows]
    if not check:
        return vals
    bad = ~np.isfinite(vals) | (vals <= 0)
    if bad.any():
        raise BadNumber(f"{box}: {int(bad.sum()):,} rows of the field {v} "
                        "have no number above 0.")
    return vals


def _per(values, rows):
    if values is None or np.ndim(values) == 0:
        return values
    return np.asarray(values, float)[rows]


def _values(v, what, needs):
    v = np.asarray(pd.to_numeric(pd.Series(v), errors="coerce"), float)
    bad = ~np.isfinite(v) | (v < 0)
    if bad.any():
        raise BadNumber(f"{int(bad.sum()):,} {what} points have no "
                        f"usable value: each needs {needs}, 0 or more "
                        "(an empty value is not read as 0).")
    return v


# ------------------------------------------------------ what is written
def describe(a, has_capacity=True) -> dict:
    """{layer: [(column, what it holds)]} - the run log's last lines,
    and each field's alias where the format keeps one."""
    from ..day import BASE, T1, stop_columns
    sim = a.method in ("nearest", "decay")
    days = ("a day" if len(a.days) == 1 else
            "a day of the week (weekdays 5, weekends 2)")
    tag = (f", on {days}, averaged over {a.runs} run"
           f"{'s' if a.runs != 1 else ''} (simulated)")
    stop = a.tier > 1
    what = ("the way out of the way - the detour in metres" if stop
            else "the trip from home in metres (it takes no time)")
    people = [
        ("Home", "the people point (its row of the people layer, "
                 "from 1)"),
        ("Taking", "people here taking part in this activity"),
        ("Sim_Placed", f"people who got a place{tag}"),
        ("Sim_Unmet", f"people who found every place within reach full"
                      f"{tag}"),
    ]
    if stop:
        people.append(("Sim_NoTime", "people with no time for any place: "
                                     f"none fitted their free time in the "
                                     f"slot{tag}"))
    people += [
        ("Sim_Metres", f"{what}, the average of those placed{tag}"),
        ("Sim_Mins", "the same in minutes at the agent's speed"
                     + ("" if stop else " - shown, not counted")),
        ("Sim_Spread", "how much Sim_Metres differs from run to run "
                       "(standard deviation; 0 when nothing is drawn)"),
    ]
    load = f"people placed here{tag}"
    dests = [
        ("Sim_Load", load),
        ("Sim_LoadSd", "how much Sim_Load differs from run to run"),
        ("Sim_Ratio", "Sim_Load over the places in the capacity field "
                      "(a day's places), 0 to 1"),
        ("Sim_Full", "the share of days in which it filled (0 to 1)"),
        ("Sim_Metres", f"{what}, the average of the people placed here"
                       f"{tag}"),
    ]
    if not has_capacity:
        dests = [c for c in dests if c[0] not in ("Sim_Ratio",
                                                  "Sim_Full")]
    trips = [
        ("Home", "the people point the agent lives at (from 1)"),
        ("Agent", "the agent of that point (from 1): people who travel "
                  "together"),
        ("Part", "the part of the agent (from 1): an agent that found "
                 "room for only some of its people split in two"),
        ("Day", "weekday or weekend"),
        ("People", "how many make this trip in run 1 - one run, not an "
                   "average" if sim else "how many make this trip"),
        ("Tier", "1, 2 or 3"),
        ("FromPlace", "where the trip starts: home or tier 1 (the "
                      "tier-1 place)"),
        ("ToPlace", "where it ends"),
        ("Start", "when it leaves, hh:mm" + ("" if stop else
                                             " - tier 1's hours begin")),
        ("End", "when it is back at an anchor, hh:mm" if stop else
                "when tier 1's hours end, hh:mm"),
        ("Metres", "the straight-line trip, " + ("anchor to place to "
                                                 "anchor" if stop else
                                                 "home to place")),
    ]
    if stop:
        trips.append(("Extra", "the detour: metres beyond going straight "
                               "between the two anchors"))
    trips.append(("Minutes", "the trip at the agent's speed"
                  + ("" if stop else " - shown, not counted")))
    chain = [(c, "") for c in BASE + T1]
    for k in range(1, a.stop + 1):
        chain += [(c, "") for c in stop_columns(k)]
    return {"people": people, "destinations": dests, "trips": trips,
            "chain": chain}


def tables(a, has_capacity=True) -> dict:
    """The four layers a door writes, with exactly the columns
    describe() names - plus x and y (people, chain) and the trips'
    points x0 y0 x1 y1 x2 y2, which a door makes the geometry of."""
    from ..day import clock
    cols = describe(a, has_capacity)
    people = a.origins[["x", "y"] + [c for c, _ in cols["people"]]]
    dests = a.destinations[[c for c, _ in cols["destinations"]]]
    t = a.trips.copy()
    t["Start"] = [clock(v) for v in t["Start"]]
    t["End"] = [clock(v) for v in t["End"]]
    trips = t[[c for c, _ in cols["trips"]]
              + ["x0", "y0", "x1", "y1", "x2", "y2"]]
    chain = a.chain[[c for c, _ in cols["chain"]] + ["x", "y"]]
    return {"people": people.reset_index(drop=True),
            "destinations": dests.reset_index(drop=True),
            "trips": trips.reset_index(drop=True),
            "chain": chain.reset_index(drop=True)}


#: integer columns of the chain and the trips; the rest are text or
#: numbers with decimals (kind_of)
INTEGER = ("Home", "Agent", "Part", "Run", "Acts", "Tier")


def kind_of(name: str) -> str:
    """'int', 'text' or 'float': how a door writes this column."""
    from ..day import is_text
    if name in INTEGER:
        return "int"
    if is_text(name) or name in ("FromPlace", "ToPlace", "Start",
                                 "End"):
        return "text"
    return "float"
