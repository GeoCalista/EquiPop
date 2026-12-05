"""Machine 7, step 2: a day, one activity at a time (BACKLOG 534, ruling
R-65; PROPOSALS.md section 3). The engine is equipop/day.py.

The rules pinned here are John's answers of 3 December 2026 - where a
group is outside its tier-1 hours ("Home once hours end", the way there
taking no time), the timetable, no flows yet, runs as possible worlds -
and the design agreed on 22-23 November: tier 1 first, a stop between
two anchors costing the detour, the lunch break, days weighed 5:2.
"""
import math
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(
    __file__))))

from equipop import day as D  # noqa: E402

KMH = 5.0
MPM = KMH * 1000.0 / 60.0                 # metres a minute, walking


def hm(text):
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def _town(seed=1, n=50, places=8, shops=12, cap=True):
    rng = np.random.default_rng(seed)
    people = pd.DataFrame({
        "x": rng.uniform(0, 6000, n), "y": rng.uniform(0, 6000, n),
        "pop": rng.integers(5, 40, n).astype(float),
        "who": rng.choice(["worker", "retired"], n)})
    work = pd.DataFrame({
        "x": rng.uniform(0, 6000, places), "y": rng.uniform(0, 6000, places),
        "cap": (rng.integers(40, 160, places).astype(float) if cap
                else np.full(places, np.inf))})
    shop = pd.DataFrame({
        "x": rng.uniform(0, 6000, shops), "y": rng.uniform(0, 6000, shops),
        "cap": (rng.integers(15, 60, shops).astype(float) if cap
                else np.full(shops, np.inf))})
    return people, work, shop


def _worked(seed=1, runs=4, method="nearest", cap=True, **kw):
    people, work, shop = _town(seed, cap=cap)
    ch = D.start(people, population="pop", who="who", runs=runs)
    a = D.tier1(ch, work, part=D.takes_part(ch, ["worker"]),
                capacity="cap", method=method, begin=hm("08:00"), hours=8,
                break_at=hm("12:00"), break_minutes=45, seed=seed,
                half_life=1500.0, **kw)
    return people, work, shop, a


def _line(home, workplace, shops, caps=None):
    """One group of 10 at `home`, working at `workplace`, and shops."""
    people = pd.DataFrame({"x": [home[0]], "y": [home[1]], "pop": [10.0],
                           "who": ["worker"]})
    work = pd.DataFrame({"x": [workplace[0]], "y": [workplace[1]]})
    shop = pd.DataFrame({"x": [s[0] for s in shops],
                         "y": [s[1] for s in shops],
                         "cap": (caps if caps is not None
                                 else [np.inf] * len(shops))})
    ch = D.start(people, population="pop", who="who", runs=1)
    a = D.tier1(ch, work, begin=hm("08:00"), hours=8, break_at=hm("12:00"),
                break_minutes=45)
    return a.chain, shop


def _wd(chain):
    return chain[(chain.Run == 1) & (chain.Day == "weekday")]


# ------------------------------------------------------ the invariants
@pytest.mark.parametrize("method", ["nearest", "decay", "closest"])
def test_everyone_is_placed_unmet_or_out_of_time_and_no_place_overflows(
        method):
    """Point 10 of the design: everyone who leaves arrives or is told
    why not, and no destination takes more than it has, in every run
    and on every day. BROKEN WITH: the rest of a party that found less
    room than it had people dropped, not carried on."""
    people, work, shop, a = _worked(method=method)
    total = people["pop"].sum()
    for (r, d), g in a.chain.groupby(["Run", "Day"]):
        assert g.People.sum() == pytest.approx(total)
        met = g[g.T1_Stat == "met"]
        load = met.groupby(["T1_X", "T1_Y"]).People.sum()
        for (x, y), n in load.items():
            c = work[(work.x == x) & (work.y == y)].cap.iloc[0]
            assert n <= c + 1e-9
    b = D.stop(a.chain, shop, capacity="cap", method=method,
               opens=hm("16:45"), closes=hm("19:00"), stay=0.5,
               days=("weekday", "weekend"), half_life=1500.0)
    for (r, d), g in b.chain.groupby(["Run", "Day"]):
        assert g.People.sum() == pytest.approx(total)
        assert set(g.S1_Stat) <= {"met", "unmet", "no time"}
        met = g[g.S1_Stat == "met"]
        load = met.groupby(["S1_X", "S1_Y"]).People.sum()
        for (x, y), n in load.items():
            c = shop[(shop.x == x) & (shop.y == y)].cap.iloc[0]
            assert n <= c + 1e-9
    # the summaries say the same: placed + unmet + out of time = taking
    o = b.origins
    np.testing.assert_allclose(o.Sim_Placed + o.Sim_Unmet + o.Sim_NoTime,
                               o.Taking, atol=1e-9)


def test_unlimited_capacity_puts_everyone_at_their_nearest_whatever_the_seed():
    """With room for all, order cannot matter: tier 1 is every home's
    nearest place, as in tool 7, and a stop is every group's smallest
    detour - for any seed. BROKEN WITH: the queue's order leaking into
    a choice."""
    from scipy.spatial import cKDTree
    for seed in (1, 2, 3):
        people, work, shop, a = _worked(seed=5, cap=False)
        a = D.tier1(D.start(people, population="pop", runs=2), work,
                    seed=seed)
        met = a.chain[a.chain.T1_Stat == "met"]
        _, j = cKDTree(np.c_[work.x, work.y]).query(np.c_[met.x, met.y])
        np.testing.assert_allclose(met.T1_X, work.x.to_numpy()[j])
        b = D.stop(a.chain, shop, opens=hm("16:00"), closes=hm("23:00"),
                   stay=0.5, seed=seed)
        met = b.chain[b.chain.S1_Stat == "met"]
        assert set(met.S1_From) == {"tier 1"}       # the hours end at 16:00
        for _, r in met.iterrows():
            ex = (np.hypot(shop.x - r.T1_X, shop.y - r.T1_Y)
                  + np.hypot(shop.x - r.x, shop.y - r.y)
                  - math.hypot(r.x - r.T1_X, r.y - r.T1_Y))
            assert r.S1_Extra == pytest.approx(ex.min(), abs=1e-6)


def test_the_same_seed_gives_the_same_chain_and_another_seed_differs():
    _, _, shop, a1 = _worked(seed=1)
    _, _, _, a2 = _worked(seed=1)
    pd.testing.assert_frame_equal(a1.chain, a2.chain)
    b1 = D.stop(a1.chain, shop, capacity="cap", opens=hm("16:45"),
                closes=hm("19:00"), stay=0.5, seed=7)
    b2 = D.stop(a2.chain, shop, capacity="cap", opens=hm("16:45"),
                closes=hm("19:00"), stay=0.5, seed=7)
    pd.testing.assert_frame_equal(b1.chain, b2.chain)
    b3 = D.stop(a1.chain, shop, capacity="cap", opens=hm("16:45"),
                closes=hm("19:00"), stay=0.5, seed=8)
    assert not b1.chain.equals(b3.chain)


# --------------------------------------------------- the stop and time
def test_a_stop_costs_the_detour_between_its_anchors():
    """Design point 6: a stop X between two anchors costs
    |previous X| + |X next| - |previous next|. On the way home that is
    work, X, home; in the evening home, X, home."""
    chain, shop = _line((0, 0), (3000, 0), [(1500, 400)])
    b = D.stop(chain, shop, opens=hm("16:45"), closes=hm("19:00"), stay=0.5)
    r = _wd(b.chain).iloc[0]
    assert (r.S1_Stat, r.S1_From, r.S1_To) == ("met", "tier 1", "home")
    leg = math.hypot(1500, 400)
    assert r.S1_Metres == pytest.approx(2 * leg)
    assert r.S1_Extra == pytest.approx(2 * leg - 3000)
    assert r.S1_Start == hm("16:45")
    assert r.S1_End == pytest.approx(hm("16:45") + 2 * leg / MPM + 30)
    e = D.stop(chain, shop, opens=hm("19:00"), closes=hm("22:00"), stay=0.5)
    r = _wd(e.chain).iloc[0]
    assert (r.S1_From, r.S1_To) == ("home", "home")
    assert r.S1_Extra == pytest.approx(2 * math.hypot(1500, 400))


def test_the_lunch_break_keeps_a_stop_near_work():
    """Design point 6: a break of 45 minutes is a slot from work back to
    work, so with half an hour's stay only places a 15-minute round
    trip from work fit - 1,250 m at 5 km/h. BROKEN WITH: the break left
    out of the timetable (the whole day would be work)."""
    near = (3000 + 600, 0)                  # 1,200 m there and back
    far = (3000 + 700, 0)                   # 1,400 m: does not fit
    chain, shop = _line((0, 0), (3000, 0), [far, near])
    b = D.stop(chain, shop, opens=hm("12:00"), closes=hm("12:45"), stay=0.5)
    r = _wd(b.chain).iloc[0]
    assert (r.S1_Stat, r.S1_From, r.S1_To) == ("met", "tier 1", "tier 1")
    assert (r.S1_X, r.S1_Y) == near
    chain, shop = _line((0, 0), (3000, 0), [far])
    b = D.stop(chain, shop, opens=hm("12:00"), closes=hm("12:45"), stay=0.5)
    assert _wd(b.chain).iloc[0].S1_Stat == "no time"


def test_a_slot_after_the_hours_starts_at_home_the_way_home_takes_no_time():
    """John, 3 December 2026: home once the hours end, and the way home
    takes no time - so a slot opening when work ends holds the way home
    (work, X, home), and one opening later starts at home."""
    chain, shop = _line((0, 0), (3000, 0), [(1500, 0)])
    at_end = D.stop(chain, shop, opens=hm("16:45"), closes=hm("20:00"),
                    stay=0.5)
    later = D.stop(chain, shop, opens=hm("16:50"), closes=hm("20:00"),
                   stay=0.5)
    assert _wd(at_end.chain).iloc[0].S1_From == "tier 1"
    assert _wd(later.chain).iloc[0].S1_From == "home"
    # and before the hours: home, then on to work, arriving by 08:00
    morning = D.stop(chain, shop, opens=hm("07:00"), closes=hm("08:00"),
                     stay=0.25)
    r = _wd(morning.chain).iloc[0]
    assert (r.S1_From, r.S1_To) == ("home", "tier 1")
    assert r.S1_End <= hm("08:00") + 1e-9


def test_a_group_has_no_time_during_its_hours():
    """Outside the break a group at its tier-1 place has no free time;
    people with no tier-1 place are free all day."""
    people = pd.DataFrame({"x": [0.0, 0.0], "y": [0.0, 10.0],
                           "pop": [10.0, 10.0], "who": ["worker", "retired"]})
    work = pd.DataFrame({"x": [3000.0], "y": [0.0]})
    shop = pd.DataFrame({"x": [100.0], "y": [0.0]})
    ch = D.start(people, population="pop", who="who", runs=1)
    a = D.tier1(ch, work, part=D.takes_part(ch, ["worker"]),
                begin=hm("08:00"), hours=8)
    b = D.stop(a.chain, shop, opens=hm("10:00"), closes=hm("11:00"),
               stay=0.25)
    got = _wd(b.chain).set_index("Who").S1_Stat
    assert got["worker"] == "no time" and got["retired"] == "met"


def test_the_timetable_moves_a_group_and_later_stops_use_what_is_left():
    """John, 3 December 2026, "A timetable": a stop is made as early as
    its free time allows and leaves the group where its trip ends; a
    later activity uses the time left, from there. BROKEN WITH: later
    stops ignoring the earlier ones (a second stop on the way home
    would start at work again, and overlap the first in time)."""
    chain, shop = _line((0, 0), (3000, 0), [(1500, 0)])
    gym = pd.DataFrame({"x": [0.0], "y": [800.0]})
    chemist = pd.DataFrame({"x": [200.0], "y": [0.0]})
    b = D.stop(chain, shop, opens=hm("16:45"), closes=hm("19:00"), stay=0.5)
    r1 = _wd(b.chain).iloc[0]
    home_by = r1.S1_End                     # 16:45 + 36 + 30 = 17:51
    assert home_by == pytest.approx(hm("16:45") + 3000 / MPM + 30)
    c = D.stop(b.chain, chemist, opens=hm("16:45"), closes=hm("19:00"),
               stay=0.25, tier=3)
    r2 = _wd(c.chain).iloc[0]
    assert (r2.S2_Stat, r2.S2_From, r2.S2_To) == ("met", "home", "home")
    assert r2.S2_Start == pytest.approx(home_by)
    # the time left after the first stop can be too little
    tight = D.stop(b.chain, gym, opens=hm("16:45"), closes=hm("18:20"),
                   stay=0.5, tier=3)
    assert _wd(tight.chain).iloc[0].S2_Stat == "no time"
    loose = D.stop(b.chain, gym, opens=hm("16:45"), closes=hm("19:00"),
                   stay=0.5, tier=3)
    assert _wd(loose.chain).iloc[0].S2_Stat == "met"


def test_out_of_time_and_out_of_reach_or_room_are_told_apart():
    """'no time' when no place fits in the free time at all; 'unmet'
    when places fit but are full, or beyond the farthest detour."""
    chain, shop = _line((0, 0), (3000, 0), [(1500, 0)], caps=[0.0])
    full = D.stop(chain, shop, capacity="cap", opens=hm("16:45"),
                  closes=hm("19:00"), stay=0.5)
    assert _wd(full.chain).iloc[0].S1_Stat == "unmet"
    chain, shop = _line((0, 0), (3000, 0), [(1500, 900)])
    far = D.stop(chain, shop, opens=hm("16:45"), closes=hm("19:00"),
                 stay=0.5, farthest=100.0)
    assert _wd(far.chain).iloc[0].S1_Stat == "unmet"
    short = D.stop(chain, shop, opens=hm("16:45"), closes=hm("17:20"),
                   stay=0.5)
    assert _wd(short.chain).iloc[0].S1_Stat == "no time"


def test_closest_first_has_no_blocking_pair_by_the_detour():
    """'Closest first' by the detour: no group goes further out of its
    way (or is unmet) while a place that fits its time had room left,
    or took someone with a longer detour. BROKEN WITH: pairs matched in
    row order."""
    _, _, shop, a = _worked(seed=3, method="closest")
    b = D.stop(a.chain, shop, capacity="cap", method="closest",
               opens=hm("16:45"), closes=hm("19:00"), stay=0.5)
    c = b.chain
    budget = hm("19:00") - hm("16:45") - 30
    for r in c.Run.unique():
        g = c[(c.Run == r) & (c.Day == "weekday")]
        met = g[g.S1_Stat == "met"]
        load = met.groupby(["S1_X", "S1_Y"]).People.sum()
        worst = met.groupby(["S1_X", "S1_Y"]).S1_Extra.max()
        for _, p in g.iterrows():
            mine = p.S1_Extra if p.S1_Stat == "met" else np.inf
            px, py = ((p.T1_X, p.T1_Y) if p.T1_Stat == "met"
                      else (p.x, p.y))
            base = math.hypot(p.x - px, p.y - py)
            for _, s in shop.iterrows():
                trip = math.hypot(s.x - px, s.y - py) + math.hypot(
                    s.x - p.x, s.y - p.y)
                ex = trip - base
                if trip / MPM > budget + 1e-9 or ex >= mine - 1e-9:
                    continue
                key = (s.x, s.y)
                assert load.get(key, 0.0) >= s.cap - 1e-9, \
                    "a place with a smaller detour had room"
                assert worst.get(key, -1.0) <= ex + 1e-9, \
                    "a place took someone further out of their way"


def test_a_decay_draw_follows_the_detour():
    """Drawn by decay, a place one half-life further out of the way is
    chosen half as often: with two shops at extra 0 and 1,000 m and a
    half-life of 1,000 m, the shares approach 2:1."""
    people = pd.DataFrame({"x": [0.0], "y": [0.0], "pop": [3000.0]})
    shop = pd.DataFrame({"x": [0.0, 0.0], "y": [100.0, 600.0]})
    ch = D.start(people, population="pop", group_size=1, runs=1)
    b = D.stop(ch, shop, method="decay", half_life=1000.0, opens=hm("17:00"),
               closes=hm("22:00"), stay=0.5)
    g = _wd(b.chain)
    near = g[g.S1_Y == 100.0].People.sum()
    far = g[g.S1_Y == 600.0].People.sum()
    assert near / far == pytest.approx(2.0, rel=0.1)


# --------------------------------------- a run's speed (BACKLOG 540)
def test_a_runs_speed_is_only_for_those_taking_part_on_its_days():
    """BACKLOG 540, the review of 1.69.0.dev7 (F02, its example word for
    word): a speed given in one run replaced the speed of EVERY row of
    the chain - B's 20 km/h became A's, and the weekend's - so a later
    stop of A's found a place it could not reach at its own 5 km/h.
    Now a run's speed is the speed of the people taking part, on the
    run's days, and it stays theirs for their later activities (John,
    5 December 2026: "OK"); everyone else keeps their own.
    BROKEN WITH: 1.69.0.dev7 (A at 20 km/h, A's stop met)."""
    people = pd.DataFrame({"x": [0.0, 1000.0], "y": [0.0, 0.0],
                           "who": ["A", "B"], "population": [4, 6]})
    place_a = pd.DataFrame({"x": [100.0], "y": [0.0]})
    place_b = pd.DataFrame({"x": [1100.0], "y": [0.0]})
    chain = D.start(people, population="population", who="who", runs=1)
    a = D.tier1(chain, place_a, part=D.takes_part(chain, ["A"]),
                break_at=720, break_minutes=30)
    b = D.tier1(a.chain, place_b, part=D.takes_part(a.chain, ["B"]),
                speed_kmh=20.0)
    assert b.trips.People.sum() == 6.0      # old trips do not leak (536)
    untouched = b.chain.Who.eq("A") | b.chain.Day.eq("weekend")
    assert b.chain.loc[untouched, "Speed"].eq(5.0).all()
    taking = b.chain.Who.eq("B") & b.chain.Day.eq("weekday")
    assert b.chain.loc[taking, "Speed"].eq(20.0).all()
    # A's stop after work: 1,805 m in 15 minutes is out of time at 5 km/h
    # (21.7 minutes) - and was met at the 20 km/h that leaked from B
    shop_a = pd.DataFrame({"x": [100.0], "y": [900.0]})
    s1 = D.stop(b.chain, shop_a, part=D.takes_part(b.chain, ["A"]),
                opens=hm("16:30"), closes=hm("17:00"), stay=0.25)
    ra = _wd(s1.chain).set_index("Who").loc["A"]
    assert ra.S1_Stat == "no time"
    # B's speed stays B's: the same trip after B's work fits at 20 km/h
    shop_b = pd.DataFrame({"x": [1100.0], "y": [900.0]})
    s2 = D.stop(s1.chain, shop_b, part=D.takes_part(s1.chain, ["B"]),
                opens=hm("16:00"), closes=hm("16:30"), stay=0.25)
    rb = _wd(s2.chain).set_index("Who").loc["B"]
    assert rb.S2_Stat == "met"
    # a stop's own speed is the same rule: B's weekday rows, nobody else
    s3 = D.stop(s1.chain, shop_b, part=D.takes_part(s1.chain, ["B"]),
                opens=hm("16:00"), closes=hm("16:30"), stay=0.25,
                speed_kmh=30.0)
    assert s3.chain.loc[untouched, "Speed"].eq(5.0).all()
    assert s3.chain.loc[taking, "Speed"].eq(30.0).all()
    # a speed per row is read only where people take part: a 0 for those
    # who do not is not an error, and changes nothing for them
    per_row = np.where(a.chain.Who.eq("B"), 20.0, 0.0)
    c = D.tier1(a.chain, place_b, part=D.takes_part(a.chain, ["B"]),
                speed_kmh=per_row)
    assert c.chain.loc[untouched, "Speed"].eq(5.0).all()


# ---------------------------------------------------------- days, runs
def test_days_have_their_own_places_and_weigh_five_to_two():
    """Each day has its own queue and its own places; a summary over a
    week weighs a weekday 5 and a weekend day 2. BROKEN WITH: one
    capacity for the whole week."""
    people = pd.DataFrame({"x": [0.0], "y": [0.0], "pop": [10.0]})
    shop = pd.DataFrame({"x": [100.0], "y": [0.0], "cap": [10.0]})
    ch = D.start(people, population="pop", runs=1)
    b = D.stop(ch, shop, capacity="cap", opens=hm("17:00"),
               closes=hm("22:00"), stay=0.5, days=("weekday", "weekend"))
    assert set(b.chain.S1_Stat) == {"met"}            # 10 places each day
    assert b.destinations.Sim_Load.iloc[0] == pytest.approx(10.0)
    # only on a weekday: the weekend rows are not part of it
    wd = D.stop(ch, shop, capacity="cap", opens=hm("17:00"),
                closes=hm("22:00"), stay=0.5, days=("weekday",))
    assert set(wd.chain[wd.chain.Day == "weekend"].S1_Stat) == {"none"}
    # tier 1 on weekdays, a stop on both: the weekday detour counts 5/7
    chain, shop = _line((0, 0), (3000, 0), [(1500, 400)])
    both = D.stop(chain, shop, opens=hm("16:45"), closes=hm("19:00"),
                  stay=0.5, days=("weekday", "weekend"))
    wkd = 2 * math.hypot(1500, 400) - 3000            # work, X, home
    wke = 2 * math.hypot(1500, 400)                   # home, X, home
    assert both.origins.Sim_Metres.iloc[0] == pytest.approx(
        (5 * wkd + 2 * wke) / 7)


def test_a_run_continues_its_own_run():
    """John, 3 December 2026: runs are possible worlds. Run r of a stop
    starts from run r of tier 1 - its anchors are that run's places."""
    _, work, shop, a = _worked(seed=2)
    b = D.stop(a.chain, shop, capacity="cap", opens=hm("16:45"),
               closes=hm("19:00"), stay=0.5)
    met = b.chain[(b.chain.S1_Stat == "met")
                  & (b.chain.S1_From == "tier 1")]
    assert len(met) and (met.T1_Stat == "met").all()
    # every trip of run 1 from a tier-1 place starts where its row works
    trips = b.trips[b.trips.FromPlace == "tier 1"]
    assert len(trips)
    rows = b.chain[(b.chain.Run == 1)].set_index(
        ["Home", "Agent", "Part", "Day"])
    for _, t in trips.iterrows():
        r = rows.loc[(t.Home, t.Agent, t.Part, t.Day)]
        assert (t.x0, t.y0) == (r.T1_X, r.T1_Y)


def test_a_group_has_one_tier1_place_a_day():
    """Design point 3: a person is in at most one tier-1 group a day;
    overlapping groups are refused, never counted twice."""
    people, work, shop, a = _worked()
    with pytest.raises(ValueError, match="already have a tier-1 place"):
        D.tier1(a.chain, work, part=D.takes_part(a.chain, ["worker"]),
                begin=hm("09:00"), hours=6)
    # the others may still have one: the retired, say, as volunteers
    b = D.tier1(a.chain, work, part=D.takes_part(a.chain, ["retired"]),
                begin=hm("09:00"), hours=3)
    assert (b.chain[b.chain.Who == "worker"].T1_From.dropna()
            == hm("08:00")).all()


def test_tier1_after_a_stop_is_refused_for_those_who_stopped():
    """BACKLOG 536, the review of 3 December (a); John, 4 December 2026:
    "yes, refuse!". A stop at 12:00, then work from 08:00 to 16:00 over
    it, left both "met". Tier 1 comes first: an agent that has taken
    part in a stop gets no tier-1 place after it - others still may.
    BROKEN WITH: the tier-1 check looking only for an earlier tier 1."""
    people, work, shop = _town()
    ch = D.start(people, population="pop", who="who", runs=2)
    b = D.stop(ch, shop, capacity="cap", opens=hm("11:00"),
               closes=hm("13:00"), stay=0.5)
    assert (b.chain.S1_Stat == "met").any()
    with pytest.raises(ValueError, match="tier 1 comes first"):
        D.tier1(b.chain, work, capacity="cap", begin=hm("08:00"), hours=8)
    # a stop for the retired only: the workers may still go to work
    c = D.stop(ch, shop, part=D.takes_part(ch, ["retired"]),
               capacity="cap", opens=hm("11:00"), closes=hm("13:00"),
               stay=0.5)
    w = D.tier1(c.chain, work, part=D.takes_part(c.chain, ["worker"]),
                capacity="cap", begin=hm("08:00"), hours=8)
    wd = w.chain[(w.chain.Who == "worker") & (w.chain.Day == "weekday")]
    assert (wd.T1_Stat != "none").all()
    with pytest.raises(ValueError, match="taken part in a stop"):
        D.tier1(c.chain, work, part=D.takes_part(c.chain, ["retired"]),
                begin=hm("08:00"), hours=8)


def test_a_second_tier1_activity_s_trips_are_its_own():
    """BACKLOG 536, the review of 3 December (b): kind A to work, then
    kind B to school - the second run's trips held A's as well (10
    people's trips where B is 6). They are the run's own.
    BROKEN WITH: _trips taking every tier-1 place met so far."""
    people = pd.DataFrame({"x": [0.0, 900.0], "y": [0.0, 0.0],
                           "pop": [4.0, 6.0], "who": ["A", "B"]})
    places = pd.DataFrame({"x": [300.0, 1200.0], "y": [0.0, 0.0]})
    ch = D.start(people, population="pop", who="who", runs=1)
    a = D.tier1(ch, places, part=D.takes_part(ch, ["A"]),
                begin=hm("08:00"), hours=8)
    b = D.tier1(a.chain, places, part=D.takes_part(a.chain, ["B"]),
                begin=hm("09:00"), hours=6)
    assert a.trips.People.sum() == 4
    assert b.trips.People.sum() == 6
    assert set(b.trips.Home) == {2}
    assert (b.trips.Start == hm("09:00")).all()


def test_the_columns_are_named_for_every_format():
    """BACKLOG 536: the chain's and the trips' fields are names a file
    geodatabase, a shapefile and a GeoPackage all take - no SQL word
    such as GROUP or FROM (Pro renamed Group to Group_ and stopped,
    John, 4 December 2026), and at most 10 characters. John: Agent,
    FromPlace, ToPlace."""
    reserved = {"ADD", "ALTER", "AND", "BETWEEN", "BY", "COLUMN",
                "CREATE", "DELETE", "DROP", "EXISTS", "FOR", "FROM",
                "GROUP", "HAVING", "IN", "INSERT", "INTO", "IS", "LIKE",
                "NOT", "NULL", "OR", "ORDER", "SELECT", "SET", "TABLE",
                "UPDATE", "VALUES", "WHERE"}
    _, work, shop, a = _worked(runs=1)
    b = D.stop(a.chain, shop, capacity="cap", opens=hm("16:45"),
               closes=hm("19:00"), stay=0.5)
    names = list(b.chain.columns) + list(b.trips.columns)
    assert "Agent" in names and "FromPlace" in names and "ToPlace" in names
    bad = [c for c in names if c.upper() in reserved or len(c) > 10]
    assert not bad, bad


@pytest.mark.parametrize("kw, words", [
    (dict(begin=hm("20:00"), hours=6), "must end by 24:00"),
    (dict(begin=hm("08:00"), hours=4, break_at=hm("12:30"),
          break_minutes=30), "the break starts after"),
    (dict(begin=hm("08:00"), hours=0), "hours are above 0"),
])
def test_tier1_hours_that_do_not_fit_the_day_are_refused(kw, words):
    people, work, _ = _town()
    ch = D.start(people, population="pop", runs=1)
    with pytest.raises(ValueError, match=words):
        D.tier1(ch, work, **kw)


def test_flows_are_not_offered_in_a_day():
    """John, 3 December 2026: "Not yet"."""
    people, work, _ = _town()
    ch = D.start(people, population="pop", runs=1)
    with pytest.raises(ValueError, match="method is one of"):
        D.tier1(ch, work, method="flows", half_life=1000.0)


def test_a_group_named_by_a_number_is_chosen_as_typed():
    """A GIS hands a code field over as numbers (2.0); "who takes part:
    2" must still find it. BROKEN WITH: str(2.0), which is "2.0"."""
    people = pd.DataFrame({"x": [0.0, 50.0], "y": [0.0, 0.0],
                           "pop": [5.0, 5.0], "code": [1.0, 2.0]})
    ch = D.start(people, population="pop", who="code", runs=1)
    assert set(ch.Who) == {"1", "2"}
    assert D.takes_part(ch, ["2"]).sum() == 2           # two days


def test_free_time_and_where_a_group_is():
    """The two rules underneath, on their own."""
    t1 = (hm("08:00"), hm("16:45"), hm("12:00"), 45.0, 1.0, 2.0)
    assert D.free_time(hm("06:00"), hm("22:00"), t1, ()) == [
        (hm("06:00"), hm("08:00")), (hm("12:00"), hm("12:45")),
        (hm("16:45"), hm("22:00"))]
    stops = ((hm("16:45"), hm("17:40"), D.TIER1, D.HOME),)
    assert D.free_time(hm("16:45"), hm("19:00"), t1, stops) == [
        (hm("17:40"), hm("19:00"))]
    assert D.where(hm("07:59"), t1, ()) == D.HOME
    assert D.where(hm("08:00"), t1, ()) == D.TIER1
    assert D.where(hm("12:20"), t1, ()) == D.TIER1      # the break
    assert D.where(hm("16:45"), t1, ()) == D.TIER1      # the hours' end
    assert D.where(hm("16:46"), t1, ()) == D.HOME       # no way home
    assert D.where(hm("17:40"), t1, stops) == D.HOME
    early = ((hm("07:00"), hm("07:40"), D.HOME, D.TIER1),)
    assert D.where(hm("07:50"), t1, early) == D.TIER1   # at work early
