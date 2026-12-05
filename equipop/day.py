"""
day.py - machine 7, step 2: a day, one activity at a time (BACKLOG 534;
ruling R-65; PROPOSALS.md section 3, "AGREED 22-23 NOVEMBER 2026").

Tool 7 sends people to ONE kind of place. Tool 7b gives them a DAY, built
one activity per run, in the order of priority:

  TIER 1, a necessity - work, school. From home, as tool 7 does: agents
      in one random queue (or the closest pairs first), each taking the
      nearest place with room or drawing by distance decay. It has hours,
      from a start time, and may have a break; it becomes the agent's
      ANCHOR for the day. T1_Stat says none (not in a tier-1 activity: at
      home all day), met, or unmet - sought a place and found every one
      within reach full, which is the shortage. An agent has at most one
      tier-1 place a day, and tier 1 comes before any stop (John, 4
      December 2026: "yes, refuse!").
  TIERS 2 AND 3, a service and recreation - a STOP inserted between two
      anchors, in a time slot. It goes from where the agent is when its
      free time in the slot begins to where it must be when it ends -
      home to home in the evening, work to home on the way home, work to
      work in the lunch break - and costs the DETOUR:
          extra metres = |previous X| + |X next| - |previous next|.
      The whole trip and the stay must fit in that free time. An agent
      takes the place with room and the smallest detour, or draws by the
      detour's decay, or the closest pairs go first. A stop that is met,
      unmet (every place that fits is full) or out of time (no place fits
      in the time there is) is said so.

THE TIMETABLE (John, 3 December 2026: "A timetable"). Each stop is made as
early as the agent's free time in its slot allows, and leaves the agent
where its trip ends; a later activity uses the free time that is left,
from there. One stop per trip between two anchors: the longest chain of
a day is home - tier-1 place - one stop - home.

WHERE AN AGENT IS (John, 3 December 2026): at its tier-1 place from the
start to the end of its hours, the break included, and at home at any
other time. THE WAY TO AND FROM THE TIER-1 PLACE TAKES NO TIME here - it
varies between days and with congestion - so a slot that starts when the
hours end holds the way home (work - stop - home), and a slot that
starts later starts at home. Travel time is counted only inside a slot.

AGENTS (John, 4 December 2026: "Agent is my favourite"). The people of
a point travel in AGENTS of a given size, 10 by default; Agent numbers
them from 1 at each point. An agent that finds room for only some of
its people splits in two: both keep the agent's number, and Part tells
them apart. Who is something else - the kind of people a point holds,
children or workers - and an activity names the kinds that take part.

DAYS. Every agent lives a weekday and a weekend day. Each activity names
the days it happens on; each day has its own queue and its own places (a
capacity is per day), and the summaries of an activity on both weigh
them 5:2, as a week.

RUNS are possible worlds (John, 3 December 2026): run r of an activity
continues run r of the activity before, with its own seed stream, so a
agent's day holds together within a run and the runs show how much the
outcome depends on chance. Flows are not offered here (John: "Not yet").

Distances are straight lines in metres, as in tool 7; minutes are metres
at each agent's speed. Every number drawn is simulated, and labelled so.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .assign import EPS, _Space, _nanmean, _nanspread, split_groups

#: the two days every agent lives
DAYS = ("weekday", "weekend")
#: a week: five weekdays and two weekend days
WEIGHT = {"weekday": 5.0, "weekend": 2.0}
#: how an agent chooses; flows are not offered in a day (John: "Not yet")
METHODS = ("nearest", "decay", "closest")
#: the two anchors
HOME, TIER1 = "home", "tier 1"
#: two times this close, in minutes, are one time
TOL = 1e-6
#: minutes in a day
DAY_END = 24 * 60.0

#: the chain's own columns, named once (shapefiles keep 10 characters);
#: x and y are the home, which a door writes as the point
BASE = ("Home", "Agent", "Part", "Run", "Day", "People", "Who", "Speed",
        "Acts")
T1 = ("T1_Stat", "T1_X", "T1_Y", "T1_From", "T1_To", "T1_BrkAt",
      "T1_BrkLen", "T1_Metres")
STOP = ("Tier", "Stat", "X", "Y", "Start", "End", "Stay", "From", "To",
        "Metres", "Extra")
#: the text columns, everything else is a number
TEXT = ("Day", "Who", "T1_Stat")


def stop_columns(k: int) -> tuple:
    """Stop k's columns: S1_Tier, S1_Stat, ..."""
    return tuple(f"S{k}_{c}" for c in STOP)


def name_of(v) -> str:
    """A Who value as text: a code read as the number 2.0 is "2", as
    typed in "who takes part"; nothing is ""."""
    if v is None:
        return ""
    if isinstance(v, (float, np.floating)):
        if v != v:
            return ""
        if float(v).is_integer():
            return str(int(v))
    return str(v).strip()


def in_order(chain: pd.DataFrame) -> pd.DataFrame:
    """The chain's columns in one order - the base, the home, tier 1,
    the stops - whatever order a GIS gave them back in; any other
    column is left out."""
    cols = list(BASE) + ["x", "y"] + list(T1)
    for k in range(1, stops_done(chain) + 1):
        cols += list(stop_columns(k))
    return chain[cols]


def stops_done(chain: pd.DataFrame) -> int:
    """How many stops the chain holds."""
    k = 0
    while f"S{k + 1}_Stat" in chain.columns:
        k += 1
    return k


def is_text(column: str) -> bool:
    """Is this chain column text (else a number)?"""
    return column in TEXT or column.endswith(("_Stat", "_From", "_To")) \
        and column not in ("T1_From", "T1_To")


@dataclass
class Activity:
    """What tier1() and stop() return. `chain` is the next activity's
    start; `origins` has one row per home point (Home, x, y), in the
    order of Home; `destinations` one row per destination, in the order
    given; `trips` the trips of run 1."""
    chain: pd.DataFrame
    origins: pd.DataFrame
    destinations: pd.DataFrame
    trips: pd.DataFrame
    tier: int
    stop: int            # the stop's number in the chain; 0 for tier 1
    days: tuple
    runs: int
    method: str


# ---------------------------------------------------------------- start
def start(people: pd.DataFrame, *, population=None, who=None,
          group_size: float = 10.0, runs: int = 20, speed_kmh=5.0,
          x: str = "x", y: str = "y") -> pd.DataFrame:
    """The chain before any activity: every point's people as AGENTS of
    `group_size` people (the last one smaller), each living a weekday
    and a weekend day in every run, at home all day.

    `population` and `who` are column names of `people`, arrays, or
    None (one person per point; no kinds of people named). `speed_kmh` is one
    speed or one per point. Home counts the points from 1, as a GIS
    table shows them; a point with no people has no agent.
    """
    n = len(people)
    hx = people[x].to_numpy(float)
    hy = people[y].to_numpy(float)
    pop = _column(people, population, np.ones(n), float)
    names = _column(people, who, np.full(n, "", object), object)
    names = np.array([name_of(v) for v in names], dtype=object)
    speed = _column(people, speed_kmh, None, float, scalar_ok=True)
    if n == 0:
        raise ValueError("there are no people points")
    if not (np.isfinite(hx).all() and np.isfinite(hy).all()):
        raise ValueError("every people point needs x and y")
    if (~np.isfinite(pop)).any() or (pop < 0).any():
        raise ValueError("people: every point needs a number of 0 or more")
    if (~np.isfinite(speed)).any() or (speed <= 0).any():
        raise ValueError("the speed is in km/h, above 0")
    if not group_size > 0:
        raise ValueError("an agent is above 0 people")
    runs = int(runs)
    if runs < 1:
        raise ValueError("at least one run")
    sizes, owner = split_groups(pop, float(group_size))
    if len(sizes) == 0:
        raise ValueError("there are no people: every point has 0")
    first = np.r_[0, np.flatnonzero(np.diff(owner)) + 1]
    count = np.arange(len(owner)) - np.repeat(first, np.diff(
        np.r_[first, len(owner)]))
    g = len(sizes)
    blocks = []
    for r in range(1, runs + 1):
        for d in DAYS:
            blocks.append(pd.DataFrame({
                "Home": owner + 1, "Agent": count + 1, "Part": 1,
                "Run": r, "Day": d, "People": sizes,
                "Who": names[owner], "Speed": speed[owner], "Acts": 0,
                "x": hx[owner], "y": hy[owner]}, index=range(g)))
    chain = pd.concat(blocks, ignore_index=True)
    chain["T1_Stat"] = "none"
    for c in T1[1:]:
        chain[c] = np.nan
    return in_order(chain)


def takes_part(chain: pd.DataFrame, values=()) -> np.ndarray:
    """Which rows take part: those whose Who is one of `values`, or all
    when there are none."""
    values = [str(v).strip() for v in values if str(v).strip()]
    if not values:
        return np.ones(len(chain), bool)
    if not chain["Who"].astype(str).str.strip().ne("").any():
        raise ValueError("no kind of people (Who) was named when the chain "
                         "started, so there is nobody to choose by "
                         "name")
    mask = chain["Who"].astype(str).str.strip().isin(values).to_numpy()
    if not mask.any():
        known = sorted(set(chain["Who"].astype(str)) - {""})
        raise ValueError("nobody is in " + ", ".join(values)
                         + "; the Who values are " + ", ".join(known[:12]))
    return mask


# --------------------------------------------------------------- tier 1
def tier1(chain: pd.DataFrame, destinations: pd.DataFrame, *,
          part=None, capacity=None, method: str = "nearest",
          half_life: float | None = None, farthest: float | None = None,
          begin: float = 480.0, hours=8.0, break_at: float | None = None,
          break_minutes: float = 0.0, days=("weekday",), seed: int = 1,
          candidates: int = 100, speed_kmh=None, x: str = "x",
          y: str = "y") -> Activity:
    """Tier 1: each taking part goes from home to a place, as in tool 7,
    for `hours` from `begin` (minutes after midnight), with a break of
    `break_minutes` at `break_at` if given. `part` says which rows take
    part (None: all); `hours` is one number or one per chain row.
    `speed_kmh` is the speed of the rows taking part, on these days,
    from now on - theirs only (one number or one per row; BACKLOG 540);
    tier 1's trip is shown in minutes but takes no time."""
    method, days = _settings(method, half_life, farthest, days)
    dx, dy, cap = _destinations(destinations, capacity, x, y)
    part = _part(chain, part, days)
    hours = _per_row_part(hours, len(chain), part, "the hours",
                          "the hours are above 0")
    chain = _speeds(chain, speed_kmh, part)
    clash = part & chain["T1_Stat"].ne("none").to_numpy()
    if clash.any():
        raise ValueError(
            f"{_people(chain, clash)} people taking part already have a "
            "tier-1 place on these days - an agent has one tier-1 place a "
            "day; run this for the others only")
    stopped = np.zeros(len(chain), bool)
    for s in range(1, stops_done(chain) + 1):
        stat = chain[f"S{s}_Stat"].fillna("none").astype(str).str.strip()
        stopped |= ~stat.isin(["none", ""]).to_numpy()
    late = part & stopped
    if late.any():
        # BACKLOG 536, the review of 3 December (a); John, 4 December
        # 2026: "yes, refuse!". A stop is placed in the day its anchors
        # make; a tier-1 place added after it would leave it inside the
        # hours, and both "met".
        raise ValueError(
            f"{_people(chain, late)} people taking part have already "
            "taken part in a stop on these days - tier 1 comes first: "
            "run every tier-1 activity before any stop, from the people "
            "layer or from the chain written before the first stop")
    if not 0 <= begin < DAY_END:
        raise ValueError("tier 1 starts between 00:00 and 24:00")
    brk = 0.0 if break_at is None else float(break_minutes)
    if not brk >= 0:
        raise ValueError("a break lasts 0 minutes or more")
    ends = begin + hours * 60.0 + brk
    if (ends[part] > DAY_END + TOL).any():
        raise ValueError("tier 1 must end by 24:00: the start, the hours "
                         "and the break take longer than the day")
    if break_at is not None:
        lasts = hours[part] * 60.0
        if not (break_at > begin + TOL
                and (break_at < begin + lasts - TOL).all()):
            raise ValueError("the break starts after tier 1 starts and "
                             "before its hours are over")
    k = int(chain["Acts"].max()) + 1
    homes, home_of, hx, hy = _homes(chain)
    space = _Space(hx, hy, dx, dy, farthest, half_life, candidates)
    rec = _Record(chain, part, days, len(homes), len(dx))
    out = []                                  # (row, j or -1, people, m)
    for r in rec.runs:
        for di, d in enumerate(days):
            rows = np.flatnonzero(part & rec.at(r, d))
            if len(rows) == 0:
                continue
            sizes = chain["People"].to_numpy(float)[rows]
            owner = home_of[rows]
            if method == "closest":
                pop = np.bincount(owner, weights=sizes,
                                  minlength=len(homes))
                (i, j, n, m), left = space.closest(pop, cap)
                g, j, n, m = _to_parties(i, j, n, m, owner, sizes)
            else:
                (g, j, n, m), left = space.queue_parties(
                    sizes, owner, cap, method,
                    np.random.default_rng([seed, r, di, k, 0]),
                    np.random.default_rng([seed, r, di, k, 1]))
            took = np.bincount(g, weights=n, minlength=len(rows))
            for a in range(len(g)):
                out.append((rows[g[a]], int(j[a]), float(n[a]),
                            float(m[a])))
            for q, row in enumerate(rows):
                rest = sizes[q] - took[q]
                if rest > EPS:
                    out.append((row, -1, float(rest), np.nan))
            rec.add(r, d, rows[g], owner[g], j, n, m,
                    m / _mpm(chain, rows[g]), left, cap)
            rec.unmet(r, d, owner, sizes - took)
    src = np.array([o[0] for o in out], np.int64)
    jj = np.array([o[1] for o in out], np.int64)
    met = jj >= 0
    at = np.maximum(jj, 0)
    none = np.full(len(src), np.nan)
    chain2, made = _merge(chain, src, {
        "People": np.array([o[2] for o in out], float),
        "T1_Stat": np.where(met, "met", "unmet").astype(object),
        "T1_X": np.where(met, dx[at], np.nan),
        "T1_Y": np.where(met, dy[at], np.nan),
        "T1_From": np.where(met, float(begin), np.nan),
        "T1_To": np.where(met, ends[src] if len(src) else none, np.nan),
        "T1_BrkAt": np.where(met & (break_at is not None),
                             np.nan if break_at is None else break_at,
                             np.nan),
        "T1_BrkLen": np.where(met & (break_at is not None), brk, np.nan),
        "T1_Metres": np.where(met, [o[3] for o in out] or none, np.nan)})
    return Activity(chain2, *rec.tables(cap),
                    _trips(chain2, 0, days, made),
                    tier=1, stop=0, days=days, runs=len(rec.runs),
                    method=method)


def _to_parties(i, j, n, m, owner, sizes):
    """"Closest first" places the people of a home, not its parties:
    hand each home's places to its parties in row order, the nearest
    place first, splitting a party where a place runs out. Returns
    (party, destination, people, metres) for each share."""
    order = np.lexsort((j, m, i))
    i, j, n, m = i[order], j[order], n[order], m[order]
    out = ([], [], [], [])
    need = np.asarray(sizes, float).copy()
    parties = {}
    for q, h in enumerate(owner):
        parties.setdefault(int(h), []).append(q)
    pos = dict.fromkeys(parties, 0)
    for a in range(len(i)):
        h, left = int(i[a]), float(n[a])
        while left > EPS and pos[h] < len(parties[h]):
            q = parties[h][pos[h]]
            take = min(need[q], left)
            if take > EPS:
                for lst, v in zip(out, (q, j[a], take, m[a])):
                    lst.append(v)
                need[q] -= take
                left -= take
            if need[q] <= EPS:
                pos[h] += 1
    return (np.asarray(out[0], np.int64), np.asarray(out[1], np.int64),
            np.asarray(out[2], float), np.asarray(out[3], float))


# ----------------------------------------------------------------- stop
def stop(chain: pd.DataFrame, destinations: pd.DataFrame, *,
         tier: int = 2, part=None, capacity=None, method: str = "nearest",
         half_life: float | None = None, farthest: float | None = None,
         opens: float = 1020.0, closes: float = 1260.0, stay=0.5,
         days=("weekday",), seed: int = 1, speed_kmh=None, x: str = "x",
         y: str = "y") -> Activity:
    """A stop of tier 2 or 3 in the slot from `opens` to `closes`
    (minutes after midnight), staying `stay` hours (one number or one per
    chain row). `farthest` is the longest detour in metres. `speed_kmh`
    is the speed of the rows taking part, on these days, from now on -
    theirs only (one number or one per row; BACKLOG 540)."""
    if tier not in (2, 3):
        raise ValueError("a stop is of tier 2 or 3")
    method, days = _settings(method, half_life, farthest, days)
    dx, dy, cap = _destinations(destinations, capacity, x, y)
    if not (0 <= opens < closes <= DAY_END):
        raise ValueError("the slot opens before it closes, both between "
                         "00:00 and 24:00")
    part = _part(chain, part, days)
    stay = _per_row_part(stay, len(chain), part, "the stay",
                         "the stay is above 0 hours") * 60.0
    chain = _speeds(chain, speed_kmh, part)
    k = stops_done(chain) + 1
    act = int(chain["Acts"].max()) + 1
    homes, home_of, _, _ = _homes(chain)
    from scipy.spatial import cKDTree
    tree = cKDTree(np.c_[dx, dy])
    far = np.inf if farthest is None else float(farthest)
    decay = (math.log(2.0) / half_life) if method == "decay" else None
    looks = _Looks(chain, k - 1, tree, dx, dy, opens, closes, far)
    rec = _Record(chain, part, days, len(homes), len(dx))
    out = []
    for r in rec.runs:
        for di, d in enumerate(days):
            rows = np.flatnonzero(part & rec.at(r, d))
            if len(rows) == 0:
                continue
            opts = [looks.options(row, stay[row]) for row in rows]
            if method == "closest":
                got, left = _closest_stops(rows, opts, chain, cap)
            else:
                got, left = _queue_stops(
                    rows, opts, chain, cap, decay,
                    np.random.default_rng([seed, r, di, act, 0]),
                    np.random.default_rng([seed, r, di, act, 1]))
            took = np.zeros(len(rows))
            for q, o, n in got:
                took[q] += n
                out.append((rows[q], opts[q], o, n))
            for q, row in enumerate(rows):
                rest = chain["People"].to_numpy(float)[row] - took[q]
                if rest > EPS:
                    out.append((row, opts[q], None, float(rest)))
            if got:
                q_ = np.array([g[0] for g in got], np.int64)
                o_ = [opts[g[0]] for g in got]
                j = np.array([oo.j[g[1]] for oo, g in zip(o_, got)])
                n = np.array([g[2] for g in got], float)
                m = np.array([oo.extra[g[1]] for oo, g in zip(o_, got)])
                mins = m / _mpm(chain, rows[q_])
                rec.add(r, d, rows[q_], home_of[rows[q_]], j, n, m, mins,
                        left, cap)
            else:
                rec.add(r, d, rows[:0], home_of[rows[:0]], [], [], [], [],
                        left, cap)
            short = np.array([chain["People"].to_numpy(float)[row]
                              for row in rows]) - took
            notime = np.array([not o.fits for o in opts])
            rec.unmet(r, d, home_of[rows], np.where(notime, 0.0, short))
            rec.notime(r, d, home_of[rows], np.where(notime, short, 0.0))
    cols = stop_columns(k)
    base = chain.copy()
    base[cols[0]] = np.nan
    base[cols[1]] = "none"
    for c in cols[2:]:
        base[c] = "" if is_text(c) else np.nan
    n_out = len(out)
    src = np.array([o[0] for o in out], np.int64)
    met = np.array([o[2] is not None for o in out], bool)
    upd = {"People": np.array([o[3] for o in out], float),
           cols[0]: np.full(n_out, float(tier)),
           cols[1]: np.array([("met" if a is not None else
                               "unmet" if o.fits else "no time")
                              for _, o, a, _ in out], dtype=object)}
    vals = {c: np.full(n_out, np.nan) for c in cols[2:7] + cols[9:]}
    frm = np.full(n_out, "", dtype=object)
    to = np.full(n_out, "", dtype=object)
    mpm = _mpm(chain, src) if n_out else np.zeros(0)
    for t, (row, o, a, _) in enumerate(out):
        if a is None:
            continue
        u = o.start[a]
        vals[cols[2]][t] = dx[o.j[a]]
        vals[cols[3]][t] = dy[o.j[a]]
        vals[cols[4]][t] = u
        vals[cols[5]][t] = u + o.chain[a] / mpm[t] + stay[row]
        vals[cols[6]][t] = stay[row]
        vals[cols[9]][t] = o.chain[a]
        vals[cols[10]][t] = o.extra[a]
        frm[t], to[t] = o.frm[a], o.to[a]
    upd.update(vals)
    upd[cols[7]], upd[cols[8]] = frm, to
    del met
    chain2, made = _merge(base, src, upd)
    return Activity(chain2, *rec.tables(cap),
                    _trips(chain2, k, days, made),
                    tier=tier, stop=k, days=days, runs=len(rec.runs),
                    method=method)


class _Options:
    """What one agent can do in a slot: each destination it can reach
    in its free time, once, by its smallest detour - sorted by detour,
    then by destination. `fits` says whether any place fits in the time
    at all, before the farthest detour is applied."""
    __slots__ = ("j", "extra", "chain", "start", "frm", "to", "fits")

    def __init__(self, j, extra, chain, start, frm, to, fits):
        self.j, self.extra, self.chain = j, extra, chain
        self.start, self.frm, self.to, self.fits = start, frm, to, fits


class _Looks:
    """Every agent's free time in the slot and the places that fit in
    it, worked out once per kind of day (the same home, anchors,
    timetable and speed give the same answer)."""

    def __init__(self, chain, done, tree, dx, dy, opens, closes, far):
        self.c = chain
        self.done = done
        self.tree, self.dx, self.dy = tree, dx, dy
        self.a, self.b, self.far = float(opens), float(closes), far
        self._days = {}
        self._balls = {}
        self.cols = {c: chain[c].to_numpy() for c in chain.columns}

    def _day(self, row):
        c = self.cols
        t1 = None
        if c["T1_Stat"][row] == "met":
            brk = float(c["T1_BrkAt"][row])
            t1 = (float(c["T1_From"][row]), float(c["T1_To"][row]),
                  brk if brk == brk else None,
                  float(c["T1_BrkLen"][row]) if brk == brk else None,
                  float(c["T1_X"][row]), float(c["T1_Y"][row]))
        stops = []
        for k in range(1, self.done + 1):
            if c[f"S{k}_Stat"][row] == "met":
                stops.append((float(c[f"S{k}_Start"][row]),
                              float(c[f"S{k}_End"][row]),
                              str(c[f"S{k}_From"][row]),
                              str(c[f"S{k}_To"][row])))
        return t1, tuple(sorted(stops))

    def options(self, row, stay):
        c = self.cols
        t1, stops = self._day(row)
        home = (float(c["x"][row]), float(c["y"][row]))
        mpm = float(c["Speed"][row]) * 1000.0 / 60.0
        key = (home, t1, stops, mpm, float(stay))
        if key not in self._days:
            self._days[key] = self._options(home, t1, stops, mpm, stay)
        return self._days[key]

    def _options(self, home, t1, stops, mpm, stay):
        best = {}
        fits = False
        for u, v in free_time(self.a, self.b, t1, stops):
            pa, na = where(u, t1, stops), where(v, t1, stops)
            p = home if pa == HOME else t1[4:6]
            q = home if na == HOME else t1[4:6]
            reach = (v - u - stay) * mpm
            base = math.hypot(q[0] - p[0], q[1] - p[1])
            if reach < base - 1e-9 * max(1.0, base):
                continue
            j, chain = self._ball(p, q, reach)
            if len(j) == 0:
                continue
            fits = True
            extra = np.maximum(chain - base, 0.0)
            keep = extra <= self.far
            for jj, ee, cc in zip(j[keep], extra[keep], chain[keep]):
                jj = int(jj)
                if jj not in best or ee < best[jj][0] - 1e-9:
                    best[jj] = (float(ee), float(cc), u, pa, na)
        js = np.array(sorted(best, key=lambda jj: (best[jj][0], jj)),
                      np.int64)
        get = [best[int(jj)] for jj in js]
        return _Options(js, np.array([g[0] for g in get], float),
                        np.array([g[1] for g in get], float),
                        np.array([g[2] for g in get], float),
                        [g[3] for g in get], [g[4] for g in get], fits)

    def _ball(self, p, q, reach):
        """The destinations X with |pX| + |Xq| <= reach, with that sum:
        inside the ellipse with foci p and q, so inside the circle about
        its centre with half of `reach` as radius."""
        key = (p, q, round(reach, 6))
        if key not in self._balls:
            cx, cy = (p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0
            j = np.asarray(self.tree.query_ball_point(
                (cx, cy), reach / 2.0 + 1e-6), np.int64)
            j.sort()
            x, y = self.dx[j], self.dy[j]
            chain = np.hypot(x - p[0], y - p[1]) + np.hypot(x - q[0],
                                                            y - q[1])
            ok = chain <= reach + 1e-9 * max(1.0, reach)
            self._balls[key] = (j[ok], chain[ok])
        return self._balls[key]


def free_time(a, b, t1, stops):
    """The free intervals of [a, b]: not at the tier-1 place's hours
    (outside its break) and not on an earlier stop's trip."""
    busy = []
    if t1 is not None:
        f, t, brk, length = t1[:4]
        if brk is not None and brk == brk:              # a break
            busy += [(f, brk), (brk + length, t)]
        else:
            busy.append((f, t))
    busy += [(s, e) for s, e, _, _ in stops]
    busy.sort()
    out, u = [], a
    for s, e in busy:
        if e <= u + TOL:
            continue
        if s >= b - TOL:
            break
        if s > u + TOL:
            out.append((u, min(s, b)))
        u = max(u, e)
        if u >= b - TOL:
            break
    if u < b - TOL:
        out.append((u, b))
    return out


def where(t, t1, stops):
    """Where an agent is at minute t: at its tier-1 place from the start
    to the end of its hours (both included), at home otherwise - unless
    a stop's trip ended later than the last of those changes, which
    leaves it where that trip ended. The way to and from the tier-1
    place takes no time (John, 3 December 2026)."""
    when, order, at = -np.inf, -1, HOME
    if t1 is not None:
        f, to = t1[0], t1[1]
        if t >= f - TOL:
            when, order, at = f, 0, TIER1
        if t > to + TOL:
            when, order, at = to, 0, HOME
    for s, e, frm, end in stops:
        if t >= e - TOL and (e, 1) > (when, order):
            when, order, at = e, 1, end
    return at


def _queue_stops(rows, opts, chain, cap, decay, rng_order, rng_choice):
    """The random queue over the agents taking part: each takes the
    place with room and the smallest detour, or draws among those with
    room by the detour's decay; an agent finding less room fills it and
    the rest go on."""
    left = cap.astype(float).copy()
    people = chain["People"].to_numpy(float)
    got = []
    for q in rng_order.permutation(len(rows)):
        o = opts[q]
        need = people[rows[q]]
        if len(o.j) == 0:
            continue
        w = (np.exp(-decay * (o.extra - o.extra.min()))
             if decay is not None else None)
        while need > EPS:
            room = left[o.j] > EPS
            if not room.any():
                break
            if w is None:
                a = int(np.argmax(room))
            else:
                ww = np.where(room, w, 0.0)
                if not ww.sum() > 0:
                    a = int(np.argmax(room))
                else:
                    c = np.cumsum(ww)
                    a = int(np.searchsorted(c, rng_choice.random() * c[-1],
                                            side="right"))
                    a = min(a, len(c) - 1)
                    if not room[a]:
                        a = int(np.argmax(room))
            take = min(need, left[o.j[a]])
            left[o.j[a]] -= take
            need -= take
            got.append((int(q), a, float(take)))
    return got, left


def _closest_stops(rows, opts, chain, cap):
    """The pairs of an agent and a place with the smallest detour first,
    over every agent taking part; ties by the agent's row, then the
    place."""
    left = cap.astype(float).copy()
    need = chain["People"].to_numpy(float)[rows].copy()
    q = np.concatenate([np.full(len(o.j), i, np.int64)
                        for i, o in enumerate(opts)] or [np.zeros(0, int)])
    a = np.concatenate([np.arange(len(o.j)) for o in opts]
                       or [np.zeros(0, int)])
    e = np.concatenate([o.extra for o in opts] or [np.zeros(0)])
    j = np.concatenate([o.j for o in opts] or [np.zeros(0, int)])
    got = []
    for p in np.lexsort((j, q, e)):
        qq, jj = int(q[p]), int(j[p])
        if need[qq] <= EPS or left[jj] <= EPS:
            continue
        take = min(need[qq], left[jj])
        need[qq] -= take
        left[jj] -= take
        got.append((qq, int(a[p]), float(take)))
    return got, left


# -------------------------------------------------------------- helpers
def _settings(method, half_life, farthest, days):
    if method not in METHODS:
        raise ValueError(f"method is one of {', '.join(METHODS)}")
    if method == "decay" and (half_life is None or not half_life > 0):
        raise ValueError('"decay" needs a half-life in metres, above 0')
    if farthest is not None and not farthest > 0:
        raise ValueError("the farthest distance is in metres, above 0")
    days = tuple(days)
    if not days or any(d not in DAYS for d in days) \
            or len(set(days)) != len(days):
        raise ValueError("the days are weekday, weekend, or both")
    return method, tuple(d for d in DAYS if d in days)


def _destinations(destinations, capacity, x, y):
    dx = destinations[x].to_numpy(float)
    dy = destinations[y].to_numpy(float)
    if len(dx) == 0:
        raise ValueError("there are no destinations")
    if not (np.isfinite(dx).all() and np.isfinite(dy).all()):
        raise ValueError("every destination needs x and y")
    cap = (np.full(len(dx), np.inf) if capacity is None
           else (destinations[capacity].to_numpy(float)
                 if isinstance(capacity, str)
                 else np.asarray(capacity, float)))
    if np.isnan(cap).any() or (cap < 0).any():
        raise ValueError("capacity: every destination needs a number of 0 "
                         "or more")
    return dx, dy, cap


def _column(frame, value, default, dtype, scalar_ok=False):
    n = len(frame)
    if value is None:
        if default is None:
            raise ValueError("a value is needed")
        return np.asarray(default, dtype)
    if isinstance(value, str):
        return frame[value].to_numpy(dtype)
    if scalar_ok and np.ndim(value) == 0:
        return np.full(n, value, dtype)
    v = np.asarray(value, dtype)
    if len(v) != n:
        raise ValueError("one value per point")
    return v


def _per_row(value, n, what):
    v = (np.full(n, float(value)) if np.ndim(value) == 0
         else np.asarray(value, float))
    if len(v) != n or (~np.isfinite(v)).any():
        raise ValueError(f"{what}: one number per agent, or one for all")
    return v


def _per_row_part(value, n, part, what, rule):
    """One number for all, or one per chain row, read only where people
    take part (BACKLOG 543): there each must be a number above 0 -
    `rule` says so - and elsewhere it is not read, so a field holding
    0, or nothing, for those who do not take part is no error."""
    v = (np.full(n, float(value)) if np.ndim(value) == 0
         else np.asarray(value, float))
    if len(v) != n:
        raise ValueError(f"{what}: one number per agent, or one for all")
    bad = part & ~(np.isfinite(v) & (v > 0))
    if bad.any():
        raise ValueError(f"{rule} for everyone taking part - "
                         f"{int(bad.sum()):,} of their rows have none")
    return v


def _part(chain, part, days):
    mask = (np.ones(len(chain), bool) if part is None
            else np.asarray(part, bool))
    if len(mask) != len(chain):
        raise ValueError("one yes or no per row of the chain")
    return mask & chain["Day"].isin(days).to_numpy() \
        & (chain["People"].to_numpy(float) > EPS)


def _people(chain, mask):
    """How many people the mask holds, counted once: in the first run,
    on the first day it touches."""
    run = chain["Run"].to_numpy() == chain["Run"].min()
    day = chain["Day"].to_numpy()
    first = next((d for d in DAYS if (mask & run & (day == d)).any()),
                 DAYS[0])
    pick = mask & run & (day == first)
    return f"{chain['People'].to_numpy(float)[pick].sum():,.0f}"


def _homes(chain):
    """(Home ids, each row's home index, the homes' x, y)."""
    homes, first, inv = np.unique(chain["Home"].to_numpy(np.int64),
                                  return_index=True, return_inverse=True)
    return (homes, inv, chain["x"].to_numpy(float)[first],
            chain["y"].to_numpy(float)[first])


def _speeds(chain, speed_kmh, part):
    """The run's speed, for the rows taking part on its days only.

    BACKLOG 540, the external review of 1.69.0.dev7 (F02): this wrote
    the speed into EVERY row of the chain, so a speed given for one
    kind of people became everyone's, on every day, and a later stop of
    someone else's found places it could not reach at its own speed.
    John, 5 December 2026 ("OK"): a run's speed is the speed of the
    people taking part, on the run's days, and it stays theirs for
    their later activities - an agent keeps its way of travel; every
    other row keeps its own."""
    if speed_kmh is None:
        return chain
    new = _per_row_part(speed_kmh, len(chain), part, "the speed",
                        "the speed is in km/h, above 0")
    chain = chain.copy()
    speed = chain["Speed"].to_numpy(float).copy()
    speed[part] = new[part]
    chain["Speed"] = speed
    return chain


def _mpm(chain, rows):
    """Metres per minute of these rows."""
    return chain["Speed"].to_numpy(float)[rows] * 1000.0 / 60.0


def _merge(chain, src, upd):
    """The chain with each touched row replaced by the rows it became -
    row src[t] became a copy with the values upd[column][t] - in the
    chain's order, the parts numbered again from 1; and which rows of it
    this activity made (BACKLOG 536: a second tier-1 activity's trips
    are its own, not every tier-1 place met so far)."""
    if len(src) == 0:
        out = chain.copy()
        took = np.zeros(len(out), bool)
    else:
        keep = np.ones(len(chain), bool)
        keep[src] = False
        old = chain[keep].copy()
        old["_at"], old["_n"] = np.flatnonzero(keep), -1
        add = chain.iloc[src].copy()
        for c, v in upd.items():
            add[c] = v
        add["_at"], add["_n"] = src, np.arange(len(src))
        out = pd.concat([old, add], ignore_index=True)
        out = out.sort_values(["_at", "_n"], kind="mergesort") \
            .reset_index(drop=True)
        took = out["_n"].to_numpy() >= 0
        out = out.drop(columns=["_at", "_n"])
    out["Part"] = out.groupby(["Run", "Day", "Home", "Agent"],
                              sort=False).cumcount() + 1
    out["Acts"] = out["Acts"].astype(np.int64) + 1
    for c in ("Home", "Agent", "Part", "Run"):
        out[c] = out[c].astype(np.int64)
    return in_order(out), took


class _Record:
    """What happened in each run and on each day, for the summaries."""

    def __init__(self, chain, part, days, n_h, n_d):
        self.days = days
        self.runs = sorted(int(r) for r in chain["Run"].unique())
        R, D = len(self.runs), len(days)
        self._run = chain["Run"].to_numpy()
        self._day = chain["Day"].to_numpy()
        self.placed = np.zeros((R, D, n_h))
        self.short = np.zeros((R, D, n_h))
        self.late = np.zeros((R, D, n_h))
        self.metres = np.zeros((R, D, n_h))
        self.mins = np.zeros((R, D, n_h))
        self.load = np.zeros((R, D, n_d))
        self.dmetres = np.zeros((R, D, n_d))
        self.full = np.zeros((R, D, n_d))
        self.homes, home_of, self.hx, self.hy = _homes(chain)
        first = (self._run == self.runs[0]) & (self._day == days[0]) & part
        self.taking = np.bincount(home_of[first], weights=chain[
            "People"].to_numpy(float)[first], minlength=n_h)

    def at(self, r, d):
        return (self._run == r) & (self._day == d)

    def _ix(self, r, d):
        return self.runs.index(r), self.days.index(d)

    def add(self, r, d, rows, homes, j, n, m, mins, left, cap):
        ri, di = self._ix(r, d)
        j = np.asarray(j, np.int64)
        n, m = np.asarray(n, float), np.asarray(m, float)
        mins = np.asarray(mins, float)
        np.add.at(self.placed[ri, di], homes, n)
        np.add.at(self.metres[ri, di], homes, n * m)
        np.add.at(self.mins[ri, di], homes, n * mins)
        np.add.at(self.load[ri, di], j, n)
        np.add.at(self.dmetres[ri, di], j, n * m)
        self.full[ri, di] = np.isfinite(cap) & (left <= EPS)

    def unmet(self, r, d, homes, n):
        ri, di = self._ix(r, d)
        np.add.at(self.short[ri, di], homes, np.maximum(n, 0.0))

    def notime(self, r, d, homes, n):
        ri, di = self._ix(r, d)
        np.add.at(self.late[ri, di], homes, np.maximum(n, 0.0))

    def tables(self, cap):
        w = np.array([WEIGHT[d] for d in self.days])
        wn = w / w.sum()

        def week(a):                    # (R, D, n) -> (R, n), as a week
            return np.tensordot(a, wn, axes=([1], [0]))

        def per_person(total, people):
            s = np.tensordot(total, w, axes=([1], [0]))
            p = np.tensordot(people, w, axes=([1], [0]))
            with np.errstate(invalid="ignore", divide="ignore"):
                return np.where(p > EPS, s / np.where(p > EPS, p, 1.0),
                                np.nan)

        o = pd.DataFrame({"Home": self.homes, "x": self.hx, "y": self.hy,
                          "Taking": self.taking})
        o["Sim_Placed"] = week(self.placed).mean(axis=0)
        o["Sim_Unmet"] = week(self.short).mean(axis=0)
        o["Sim_NoTime"] = week(self.late).mean(axis=0)
        m = per_person(self.metres, self.placed)
        o["Sim_Metres"] = _nanmean(m)
        o["Sim_Mins"] = _nanmean(per_person(self.mins, self.placed))
        o["Sim_Spread"] = _nanspread(m)
        de = pd.DataFrame(index=range(len(cap)))
        load = week(self.load)
        de["Capacity"] = np.where(np.isfinite(cap), cap, np.nan)
        de["Sim_Load"] = load.mean(axis=0)
        de["Sim_LoadSd"] = (load.std(axis=0, ddof=1) if load.shape[0] > 1
                            else 0.0)
        with np.errstate(invalid="ignore", divide="ignore"):
            de["Sim_Ratio"] = np.where(np.isfinite(cap) & (cap > 0),
                                       de["Sim_Load"] / cap, np.nan)
        de["Sim_Full"] = week(self.full).mean(axis=0)
        de["Sim_Metres"] = _nanmean(per_person(self.dmetres, self.load))
        return o, de


def _trips(chain, k, days, took=None):
    """The trips of run 1 of activity k (0: tier 1), with the points
    each passes: x0 y0 (from), x1 y1 (the place), x2 y2 (on to; a stop
    only). `took` - the rows this activity made - keeps an earlier
    tier-1 activity's places out of this one's trips."""
    first = chain["Run"].to_numpy() == chain["Run"].min()
    mask = first & chain["Day"].isin(days).to_numpy()
    if took is not None:
        mask &= np.asarray(took, bool)
    c = chain[mask]
    if k == 0:
        c = c[c["T1_Stat"] == "met"]
        t = pd.DataFrame({
            "Home": c["Home"], "Agent": c["Agent"], "Part": c["Part"],
            "Day": c["Day"], "People": c["People"], "Tier": 1,
            "FromPlace": HOME, "ToPlace": TIER1, "Start": c["T1_From"],
            "End": c["T1_To"], "Metres": c["T1_Metres"],
            "Extra": np.nan,
            "Minutes": c["T1_Metres"] / (c["Speed"] * 1000.0 / 60.0),
            "x0": c["x"], "y0": c["y"], "x1": c["T1_X"], "y1": c["T1_Y"],
            "x2": np.nan, "y2": np.nan})
        return t.reset_index(drop=True)
    s = stop_columns(k)
    c = c[c[s[1]] == "met"]
    px = np.where(c[s[7]] == HOME, c["x"], c["T1_X"])
    py = np.where(c[s[7]] == HOME, c["y"], c["T1_Y"])
    qx = np.where(c[s[8]] == HOME, c["x"], c["T1_X"])
    qy = np.where(c[s[8]] == HOME, c["y"], c["T1_Y"])
    t = pd.DataFrame({
        "Home": c["Home"], "Agent": c["Agent"], "Part": c["Part"],
        "Day": c["Day"], "People": c["People"], "Tier": c[s[0]],
        "FromPlace": c[s[7]], "ToPlace": c[s[8]], "Start": c[s[4]],
        "End": c[s[5]],
        "Metres": c[s[9]], "Extra": c[s[10]],
        "Minutes": c[s[9]] / (c["Speed"] * 1000.0 / 60.0),
        "x0": px, "y0": py, "x1": c[s[2]], "y1": c[s[3]],
        "x2": qx, "y2": qy})
    return t.reset_index(drop=True)


def clock(minutes) -> str:
    """Minutes after midnight as hh:mm (24:00 at the end of the day)."""
    if minutes is None or minutes != minutes:
        return ""
    m = int(round(float(minutes)))
    return f"{m // 60:02d}:{m % 60:02d}"
