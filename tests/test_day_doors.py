"""Tool 7b, a day (machine 7 step 2; BACKLOG 534; ruling R-65): the
shared door half and both GIS doors give the engine's numbers, write
four layers back - and the CHAIN comes back from a GIS as it went, so
the next activity continues exactly where the last one left off."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "qgis"))

import qgis_stub                                         # noqa: E402
qgis_stub.install()

from qgis.core import QgsProcessingFeedback              # noqa: E402

from equipop import day as D                             # noqa: E402
from equipop.doors import daydoor as DD                  # noqa: E402
from equipop.doors.numbers import BadNumber              # noqa: E402

QUIET = dict(say=lambda *a: None)
X0, Y0 = 670000.0, 6580000.0


def _town(seed=31):
    rng = np.random.default_rng(seed)
    n = 40
    people = pd.DataFrame({
        "x": X0 + rng.uniform(0, 4000, n), "y": Y0 + rng.uniform(0, 4000, n),
        "pop": rng.integers(3, 30, n).astype(float),
        "kind": rng.choice(["worker", "retired"], n),
        "hrs": rng.choice([6.0, 8.0], n)})
    work = pd.DataFrame({"x": X0 + rng.uniform(0, 4000, 5),
                         "y": Y0 + rng.uniform(0, 4000, 5),
                         "jobs": rng.integers(60, 200, 5).astype(float)})
    shop = pd.DataFrame({"x": X0 + rng.uniform(0, 4000, 7),
                         "y": Y0 + rng.uniform(0, 4000, 7),
                         "room": rng.integers(15, 60, 7).astype(float)})
    return people, work, shop


WORK = dict(tier=0, who="worker", opens="08:00", hours="8",
            break_at="12:00", break_minutes="45", days=0, runs="3",
            seed="5")
SHOP = dict(tier=1, opens="16:45", closes="19:00", hours="0.5", days=2,
            seed="5")


def _engine(people, work, shop):
    """The day the doors must give, straight from the engine."""
    ch = D.start(people, population="pop", who="kind", runs=3)
    a = D.tier1(ch, work, part=D.takes_part(ch, ["worker"]),
                capacity="jobs", begin=480.0, hours=8.0, break_at=720.0,
                break_minutes=45.0, days=("weekday",), seed=5)
    b = D.stop(a.chain, shop, capacity="room", opens=1005.0,
               closes=1140.0, stay=0.5, days=("weekday", "weekend"),
               seed=5)
    return a, b


# --------------------------------------------------- the shared half
def test_the_boxes_are_read_as_people_type_them():
    s = DD.parse_boxes()
    assert (s["tier"], s["opens"], s["hours"], s["days"], s["method"]) \
        == (1, 480.0, ("number", 8.0), ("weekday",), "nearest")
    s = DD.parse_boxes(tier=DD.TIER_LABELS[1], opens="16.45",
                       closes="19:00", hours="Stay", days=DD.DAY_LABELS[2],
                       who="worker, retired", speed="Kmh")
    assert (s["tier"], s["opens"], s["closes"], s["hours"], s["days"],
            s["who"], s["speed"]) == (2, 1005.0, 1140.0, ("field", "Stay"),
                                      ("weekday", "weekend"),
                                      ["worker", "retired"],
                                      ("field", "Kmh"))
    assert DD.clock_of("8", "x") == 480.0 and \
        DD.clock_of("24:00", "x") == 1440.0
    assert DD.tier_of("3") == 3 and DD.tier_of(2) == 3
    assert DD.days_of("weekends") == ("weekend",)


@pytest.mark.parametrize("kw, says", [
    (dict(opens="8:75"), "time of day"),
    (dict(opens="25:00"), "from 00:00 to 24:00"),
    (dict(tier=1, opens="19:00", closes="16:45"), "opens .* before"),
    (dict(tier=1, opens="16:45", closes="19:00", break_at="12:00"),
     "A break is for tier 1 only"),
    (dict(break_at="12:00", break_minutes="0"), "Break minutes"),
    (dict(hours="-2"), "a number above 0"),
    (dict(method="Flows: the pressure on each destination (capacity "
                 "ignored)"), "Flows are not offered"),
    (dict(method=DD.METHOD_LABELS[1]), "half-life is needed"),
    (dict(runs="0"), "Runs is a whole number"),
])
def test_a_box_that_cannot_be_read_is_refused_with_a_sentence(kw, says):
    with pytest.raises(BadNumber, match=says):
        DD.parse_boxes(**kw)


def test_the_shared_run_is_the_engine_and_names_every_column():
    people, work, shop = _town()
    a, b = _engine(people, work, shop)
    said = []
    got = DD.run(people, work, capacity=work.jobs, people_field="pop",
                 who_field="kind", say=said.append, **WORK)
    pd.testing.assert_frame_equal(got.chain, a.chain)
    t = DD.tables(got, True)
    named = {s.split(", ", 1)[1].split(":")[0] for s in said
             if s.startswith("[day]   ") and ", " in s}
    for layer in ("people", "destinations", "trips"):
        assert set(t[layer].columns) - {"x", "y", "x0", "y0", "x1", "y1",
                                         "x2", "y2"} <= named, layer
    # and the stop from that chain, as a door hands it on
    got2 = DD.run(t["chain"], shop, capacity=shop.room, **SHOP, **QUIET)
    pd.testing.assert_frame_equal(got2.chain, b.chain)
    np.testing.assert_allclose(got2.origins.Sim_Placed, b.origins.Sim_Placed)


def test_a_chains_fields_are_read_only_where_people_take_part():
    """BACKLOG 543, the external review of 1.69.0.dev9 (F02's GIS
    half): on a chain, a Speed field holding 20 for the people taking
    part and 0 - or nothing - for everyone else was refused in both
    GIS doors ("rows of the field have no number above 0"), though 540
    gives a run's speed to those taking part only; the Hours field had
    the same check. Now a chain's fields are read only where people
    take part: there they must hold a number above 0, elsewhere they
    are not read. A NEW chain's speed still seeds every row, so there
    every row is checked. BROKEN WITH: 1.69.0.dev9 (refused)."""
    people, work, shop = _town()
    a = DD.run(people, work, capacity=work.jobs, people_field="pop",
               who_field="kind", **WORK, **QUIET)
    chain = DD.tables(a)["chain"].copy()
    taking = chain.Who.eq("worker") & chain.Day.eq("weekday")
    chain["NewSpeed"] = np.where(taking, 20.0, 0.0)
    chain.loc[chain.Who.eq("retired"), "NewSpeed"] = np.nan
    chain["Stay"] = np.where(taking, 0.5, 0.0)
    boxes = dict(SHOP, who="worker", days=0, speed="NewSpeed",
                 hours="Stay")
    got = DD.run(chain, shop, capacity=shop.room, **boxes, **QUIET)
    out = got.chain                 # agents that split have more rows
    was = out.Who.eq("worker") & out.Day.eq("weekday")
    assert out.loc[was, "Speed"].eq(20.0).all()
    assert out.loc[~was, "Speed"].eq(5.0).all()
    # inside, a speed of 0 is refused, with a sentence
    bad = chain.copy()
    bad.loc[taking[taking].index[0], "NewSpeed"] = 0.0
    with pytest.raises(BadNumber, match="speed is in km/h, above 0"):
        DD.run(bad, shop, capacity=shop.room, **boxes, **QUIET)
    # a new chain: the speed seeds every row, so every row is checked
    p = people.assign(sp=np.where(people.kind.eq("worker"), 20.0, 0.0))
    with pytest.raises(BadNumber, match="Speed: .* have no number above 0"):
        DD.run(p, work, capacity=work.jobs, people_field="pop",
               who_field="kind", **dict(WORK, speed="sp"), **QUIET)


def test_every_run_says_the_way_to_work_takes_no_time():
    """John, 3 December 2026: "we should then clearly indicate that it
    doesn't include travel-time". Every run says so, and so do the help
    and the summary. BROKEN WITH: the line said only for tier 1."""
    from equipop.doors.help import HELP, SUMMARY, USAGE
    people, work, shop = _town()
    for boxes, start, dests, cap in (
            (WORK, people, work, work.jobs), ):
        said = []
        a = DD.run(start, dests, capacity=cap, people_field="pop",
                   who_field="kind", say=said.append, **boxes)
        assert any(DD.NO_TRAVEL_TIME in s for s in said)
        said = []
        DD.run(DD.tables(a)["chain"], shop, capacity=shop.room,
               say=said.append, **SHOP)
        assert any(DD.NO_TRAVEL_TIME in s for s in said)
    assert "takes NO TIME" in HELP["opens"]
    assert "takes no time" in SUMMARY["Day"]
    assert "not counted" in USAGE["Day"]


def test_a_chain_comes_back_from_a_shapefile_as_it_went():
    """A GIS may give back an empty text as NULL and, in a shapefile in
    Pro, an empty number as 0 - a break at 00:00 of 0 minutes, a stop
    at the origin. What a row did is read from its status, so the chain
    comes back as it went. BROKEN WITH: the numbers read as they come."""
    people, work, shop = _town()
    a, b = _engine(people, work, shop)
    sent = DD.tables(b)["chain"]
    back = sent.copy()
    for c in back.columns:
        if DD.kind_of(c) == "float":
            back[c] = back[c].fillna(0.0)                # Pro, shapefile
        elif DD.kind_of(c) == "text":
            back[c] = [v if v else None for v in back[c]]   # NULL
    got = DD.read_chain(back)
    want = b.chain[[c for c in got.columns]]
    pd.testing.assert_frame_equal(got, want, check_dtype=False)
    # and a further stop from it is the same
    gym = shop.assign(room=np.inf)
    one = D.stop(got, gym, tier=3, opens=1140.0, closes=1320.0, stay=1.0)
    two = D.stop(b.chain, gym, tier=3, opens=1140.0, closes=1320.0,
                 stay=1.0)
    pd.testing.assert_frame_equal(one.chain, two.chain, check_dtype=False)


def test_hours_and_speed_may_be_fields_of_the_start_layer():
    """Part-time workers: Hours names a field, and tier 1 ends with each
    group's own hours; Speed names a field, and the chain keeps it."""
    people, work, shop = _town()
    people = people.assign(kmh=np.where(people.kind == "retired", 4.0,
                                        5.0))
    a = DD.run(people, work, capacity=work.jobs, people_field="pop",
               who_field="kind", speed="kmh",
               **dict(WORK, hours="hrs", break_at="", break_minutes=""),
               **QUIET)
    met = a.chain[a.chain.T1_Stat == "met"]
    want = 480.0 + people.hrs.to_numpy()[met.Home - 1] * 60.0
    np.testing.assert_allclose(met.T1_To, want)
    np.testing.assert_allclose(a.chain.Speed,
                               people.kmh.to_numpy()[a.chain.Home - 1])
    with pytest.raises(BadNumber, match="no field 'nope'"):
        DD.run(people, work, people_field="pop", **dict(WORK, hours="nope",
                                                       who=""), **QUIET)


def test_unprojected_layers_and_people_with_no_value_are_refused():
    people, work, _ = _town()
    with pytest.raises(BadNumber, match="metres"):
        DD.run(people, work, layer_is_metric=False, **QUIET)
    with pytest.raises(BadNumber, match="different coordinate systems"):
        DD.run(people, work, same_crs=False, **QUIET)
    with pytest.raises(BadNumber, match="an empty value is not read"):
        DD.run(people.assign(pop=people["pop"].where(people.index != 3)),
               work, people_field="pop", **QUIET)
    with pytest.raises(BadNumber, match="Who takes part"):
        DD.run(people, work, people_field="pop", who_field="kind",
               **dict(WORK, who="pilot"), **QUIET)


# ---------------------------------------------------------- QGIS door
def _qgis(start, dests, cap, **boxes):
    from equipop_qgis.alg_day import Day
    alg = Day()
    alg.initAlgorithm()
    p = {"start": qgis_stub.source_from(start),
         "dests": qgis_stub.source_from(dests), "capfield": cap,
         "out_people": "memory:p", "out_dests": "memory:d",
         "out_daytrips": "memory:t", "out_chain": "memory:c", **boxes}
    fb = QgsProcessingFeedback()
    alg.processAlgorithm(p, None, fb)
    return p, fb


def _qgis_boxes(b):
    return {"tier": b["tier"], "who": b.get("who", ""),
            "opens": b["opens"], "closes": b.get("closes", ""),
            "hours": b["hours"], "breakat": b.get("break_at", ""),
            "breakmin": b.get("break_minutes", ""), "days": b["days"],
            "dayruns": b.get("runs", ""), "runseed": b["seed"]}


def test_qgis_runs_a_day_and_the_chain_carries_it():
    """Tier 1 from the people, then a stop from the chain QGIS wrote:
    the engine's numbers, four layers, the stop's trips through three
    points. BROKEN WITH: a text column written as a number, which would
    drop every anchor of the chain."""
    people, work, shop = _town()
    a, b = _engine(people, work, shop)
    p, fb = _qgis(people, work, "jobs", peoplefield="pop", whofield="kind",
                  **_qgis_boxes(WORK))
    chain = p["_sinks"]["out_chain"].to_frame()
    assert p["_sinks"]["out_chain"].wkb == qgis_stub.Qgis.WkbType.Point
    assert len(chain) == len(a.chain)
    got = p["_sinks"]["out_people"].to_frame()
    np.testing.assert_allclose(got.Sim_Placed.astype(float),
                               a.origins.Sim_Placed)
    assert any(DD.NO_TRAVEL_TIME in m for m in fb.info)
    p2, _ = _qgis(chain, shop, "room", **_qgis_boxes(SHOP))
    got = p2["_sinks"]["out_people"].to_frame()
    np.testing.assert_allclose(got.Sim_Placed.astype(float),
                               b.origins.Sim_Placed)
    np.testing.assert_allclose(got.Sim_NoTime.astype(float),
                               b.origins.Sim_NoTime)
    d = p2["_sinks"]["out_dests"].to_frame()
    np.testing.assert_allclose(d.Sim_Load.astype(float),
                               b.destinations.Sim_Load)
    assert d.room.tolist() == shop.room.tolist()      # its own fields
    trips = p2["_sinks"]["out_daytrips"]
    assert len(trips.features) == len(b.trips)
    line = trips.features[0].geometry().asPolyline()
    t = b.trips.iloc[0]
    assert [(q.x(), q.y()) for q in line] == [(t.x0, t.y0), (t.x1, t.y1),
                                              (t.x2, t.y2)]
    back = p2["_sinks"]["out_chain"].to_frame()
    assert set(back.S1_Stat) <= {"met", "unmet", "no time", "none"}


def test_qgis_refuses_a_time_it_cannot_read_with_the_dialog_open():
    from equipop_qgis.alg_day import Day
    people, work, _ = _town()
    alg = Day()
    alg.initAlgorithm()
    ok, why = alg.checkParameterValues(
        {"start": qgis_stub.source_from(people),
         "dests": qgis_stub.source_from(work), "tier": 1,
         "opens": "17:00", "closes": "16:00"}, None)
    assert not ok and "opens" in why


# ----------------------------------------------------------- Pro door
def _pro(start, dests, cap_name):
    from test_arcgis_stub import _install_fake_arcpy, _load_pyt, _Messages
    people = start.rename(columns={"x": "SHAPE@X", "y": "SHAPE@Y"})
    people.insert(0, "OBJECTID", np.arange(1, len(start) + 1))
    places = dests.rename(columns={"x": "SHAPE@X", "y": "SHAPE@Y"})
    places.insert(0, "OBJECTID", np.arange(1, len(dests) + 1))
    state = _install_fake_arcpy(people)
    state["layers"] = {"places": places}
    state["crs_codes"] = {"people": 3006, "places": 3006}
    return _load_pyt(), state, _Messages()


def _pro_run(tool, msg, start, cap, boxes, out="memory/"):
    vals = {"start": start, "dests": "places", "capfield": cap,
            "out_people": out + "p", "out_dests": out + "d",
            "out_daytrips": out + "t", "out_chain": out + "c",
            "tier": DD.TIER_LABELS[boxes["tier"]],
            "days": DD.DAY_LABELS[boxes["days"]],
            "who": boxes.get("who", ""), "opens": boxes["opens"],
            "closes": boxes.get("closes", ""), "hours": boxes["hours"],
            "breakat": boxes.get("break_at", ""),
            "breakmin": boxes.get("break_minutes", ""),
            "dayruns": boxes.get("runs", "20"), "runseed": boxes["seed"]}
    vals.update(boxes.get("extra", {}))
    ps = tool.getParameterInfo()
    for p in ps:
        if p.name in vals:
            p.value = vals[p.name]
    tool.execute(ps, msg)
    return ps


def test_pro_runs_a_day_and_the_chain_carries_it():
    """The same day in Pro: tier 1 from the people layer, then the stop
    from the chain feature class Pro wrote. BROKEN WITH: the chain's
    whole numbers written as text, or its anchors as numbers."""
    people, work, shop = _town()
    a, b = _engine(people, work, shop)
    pyt, state, msg = _pro(people, work, "jobs")
    _pro_run(pyt.Day(), msg, "people", "jobs",
             dict(WORK, extra={"peoplefield": "pop", "whofield": "kind"}))
    assert state["geometry_types"]["memory/c"] == "POINT"
    assert state["geometry_types"]["memory/t"] == "POLYLINE"
    chain = state["created"]["memory/c"]
    assert len(chain) == len(a.chain)
    got = state["created"]["memory/p"]
    np.testing.assert_allclose(got.Sim_Placed.astype(float),
                               a.origins.Sim_Placed)
    assert any(DD.NO_TRAVEL_TIME in m for m in msg.log)
    # the stop, from the chain Pro wrote, against the shops
    state["layers"]["places"] = shop.rename(
        columns={"x": "SHAPE@X", "y": "SHAPE@Y"}).assign(
            OBJECTID=np.arange(1, len(shop) + 1))
    _pro_run(pyt.Day(), msg, "memory/c", "room", SHOP, out="memory/s")
    got = state["created"]["memory/sp"]
    np.testing.assert_allclose(got.Sim_Placed.astype(float),
                               b.origins.Sim_Placed)
    d = state["copies"]["memory/sd"]
    np.testing.assert_allclose(d.Sim_Load.astype(float),
                               b.destinations.Sim_Load)
    trips = state["created"]["memory/st"]
    assert len(trips) == len(b.trips)
    t = b.trips.iloc[0]
    assert trips["SHAPE@"].iloc[0].points == [(t.x0, t.y0), (t.x1, t.y1),
                                              (t.x2, t.y2)]


def test_pro_writes_a_day_into_a_file_geodatabase():
    """BACKLOG 536: John, 4 December 2026 - tool 7b into the project's
    geodatabase stopped at "Cannot find field 'Group'": GROUP and FROM
    are words a file geodatabase reserves, and Pro had named the fields
    Group_ and From_. With Agent, FromPlace and ToPlace both runs go
    through the geodatabase, the stop starting from the chain there,
    and no name is changed. BROKEN WITH: the old names, whose chain
    comes back as Group_ and is no chain."""
    people, work, shop = _town()
    a, b = _engine(people, work, shop)
    pyt, state, msg = _pro(people, work, "jobs")
    gdb = "C:/Data/town.gdb/"
    _pro_run(pyt.Day(), msg, "people", "jobs",
             dict(WORK, extra={"peoplefield": "pop", "whofield": "kind"}),
             out=gdb)
    trips = state["created"][gdb + "t"]
    assert {"Agent", "FromPlace", "ToPlace"} <= set(trips.columns)
    assert "Agent" in state["created"][gdb + "c"].columns
    state["layers"]["places"] = shop.rename(
        columns={"x": "SHAPE@X", "y": "SHAPE@Y"}).assign(
            OBJECTID=np.arange(1, len(shop) + 1))
    _pro_run(pyt.Day(), msg, gdb + "c", "room", SHOP, out=gdb + "s")
    got = state["created"][gdb + "sp"]
    np.testing.assert_allclose(got.Sim_Placed.astype(float),
                               b.origins.Sim_Placed)
    assert not any("reserved words" in m for m in msg.log)


def test_a_chain_of_the_try_builds_is_refused_by_name():
    """BACKLOG 536: a chain written before the agents were named -
    Group, From, To - is no chain now; it is refused with a sentence,
    not taken for a people layer."""
    people, work, shop = _town()
    a, _ = _engine(people, work, shop)
    old = a.chain.rename(columns={"Agent": "Group"})
    with pytest.raises(BadNumber, match="try build"):
        DD.is_chain(old.columns)
    assert not DD.is_chain(people.columns)


def test_pro_puts_a_box_it_cannot_read_on_that_box():
    people, work, _ = _town()
    pyt, state, msg = _pro(people, work, "jobs")
    tool = pyt.Day()
    ps = tool.getParameterInfo()
    pm = {p.name: p for p in ps}
    pm["tier"].value = DD.TIER_LABELS[1]
    pm["opens"].value = "17:00"
    pm["closes"].value = "16:00"
    tool.updateMessages(ps)
    assert pm["closes"].messages or pm["opens"].messages
    pm["closes"].value = "19:00"
    pm["breakat"].value = "12:00"
    for p in ps:
        p.messages = []
    tool.updateMessages(ps)
    assert pm["breakat"].messages and \
        "break" in pm["breakat"].messages[0][1].lower()


def test_both_doors_offer_the_same_choices_and_boxes():
    """QGIS writes its choices down (its dialog is built before the
    package is known to be there); they must be the shared ones. Both
    doors have the same boxes, and every box has its help."""
    from equipop_qgis.alg_day import Day
    from equipop.doors.help import HELP, LABELS
    assert Day.TIER_LABELS == DD.TIER_LABELS
    assert Day.DAY_LABELS == DD.DAY_LABELS
    assert Day.METHOD_LABELS == DD.METHOD_LABELS
    alg = Day()
    alg.initAlgorithm()
    q = {p.name() for p in alg.parameterDefinitions()}
    from test_arcgis_stub import _install_fake_arcpy, _load_pyt
    _install_fake_arcpy(pd.DataFrame({"OBJECTID": [1]}))
    pro = {p.name for p in _load_pyt().Day().getParameterInfo()}
    assert q == pro
    assert not [n for n in q if n not in HELP]
    assert Day.EQP_LABEL == LABELS["Day"]
