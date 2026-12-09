"""BACKLOG 553, R-75 - typed groups counted as places, in tool 1.

John, 8 December 2026, in Pro: people and OpenStreetMap's places merged
into one layer (tool 3d's kind of layer - a population column, 0 in the
place rows; the places' types in a type field, empty in the people
rows). The population as the count field, the places' types as the
groups - and every T_ came out 0. A typed group is counted in the
reference population's count field (John's rule of 1.23, so that R_ is
a share), and a place row holds 0 people.

He asked why, since the types are there: "we make this work when we are
running it on the POI alone - and since we can classify combinations,
this must be stored outside the file field - so the information should
be available?" Queued as one box, *Count each typed group as*: the count
field (as before, the default) or one per row. "Yes - please queue";
the next morning, "let us build a new version with 553".

THE ANSWER KEY is the route that already worked: a column holding 1 in
every row of the group, given as a group count field on the second
treatment rung. Counting a typed group one per row must give exactly
that, in both doors.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "qgis"))
import qgis_stub  # noqa: E402

qgis_stub.install()
from qgis.core import QgsProcessingFeedback  # noqa: E402
from equipop_qgis.alg_counts import (CountsAndShares,  # noqa: E402
                                     TYPED_COUNT_MODES)
from test_arcgis_stub import (_install_fake_arcpy, _load_pyt,  # noqa: E402
                              _Messages)
import test_arcgis_continental as AC  # noqa: E402
from equipop.doors import rungs  # noqa: E402

K = 50
GROUPS = [["shop", "shops"], ["school", "schools"]]


def _people_and_places(seed=553):
    """300 people rows and 60 places, in one layer."""
    rng = np.random.default_rng(seed)
    n_people, n_places = 300, 60
    kind = rng.choice(["shop", "school", "cafe"], n_places)
    t = pd.DataFrame({
        "x": np.r_[rng.uniform(0, 3000, n_people),
                   rng.uniform(0, 3000, n_places)],
        "y": np.r_[rng.uniform(0, 3000, n_people),
                   rng.uniform(0, 3000, n_places)],
        "Population": np.r_[rng.integers(1, 10, n_people).astype(float),
                            np.zeros(n_places)],
        "fclass": np.r_[np.array([""] * n_people, dtype=object), kind],
    })
    t["is_shop"] = (t["fclass"] == "shop").astype(float)
    t["is_school"] = (t["fclass"] == "school").astype(float)
    return t


# ------------------------------------------------------------- QGIS
def _qgis(t, **params):
    alg = CountsAndShares()
    alg.initAlgorithm()
    p = {"layer": qgis_stub._Source(t, "EPSG:32633"), "unit": 100.0,
         "outfc": "memory:out", "k": str(K)}
    p.update(params)
    fb = QgsProcessingFeedback()
    alg.processAlgorithm(p, None, fb)
    return p["_sinks"]["outfc"].to_frame(), fb


TYPED = dict(refmode=1, pop="Population", treatmode=2,
             treatcatfield="fclass",
             treattable=[c for row in GROUPS for c in row])


def test_qgis_one_per_row_gives_what_a_column_of_ones_gives():
    t = _people_and_places()
    got, fb = _qgis(t, typecount=1, **TYPED)
    key, _ = _qgis(t, refmode=1, pop="Population", treatmode=1,
                   treat=["is_shop", "is_school"])
    for group, column in (("shops", "is_shop"), ("schools", "is_school")):
        a = got[f"T_{group}_{K}"].to_numpy()
        b = key[f"T_{column}_{K}"].to_numpy()
        assert np.array_equal(a, b), group
        assert np.array_equal(got[f"R_{group}_{K}"].to_numpy(),
                              key[f"R_{column}_{K}"].to_numpy())
        assert a.sum() > 0
    assert rungs.typed_as_places("Population") in fb.info


def test_qgis_the_default_still_counts_in_the_count_field():
    """R-75's default is the rule of 1.23, unchanged: a place holds
    no people, so a typed group of places counts nothing. Pinned so
    that the default is a decision and not an accident."""
    t = _people_and_places()
    got, fb = _qgis(t, **TYPED)
    assert (got[f"T_shops_{K}"] == 0).all()
    assert (got[f"T_schools_{K}"] == 0).all()
    assert rungs.typed_as_places("Population") not in fb.info
    # and where the types DO belong to the people, the default gives
    # people of that type, which is what it is for
    t.loc[t.index[:300:3], "fclass"] = "shop"
    got, _ = _qgis(t, **TYPED)
    assert got[f"T_shops_{K}"].sum() > 0
    assert got[f"R_shops_{K}"].max() <= 1.0 + 1e-12


def test_qgis_the_box_off_its_rung_is_said_to_be_ignored():
    t = _people_and_places()
    _, fb = _qgis(t, refmode=1, pop="Population", treatmode=1,
                  treat=["is_shop"], typecount=1)
    said = rungs.ignored("Box 2e, how each typed group counts",
                         "the treatment population",
                         "one column per group, counts inside (fill 2a)")
    assert said in fb.info
    # its default is not something typed, so nothing is said
    _, fb = _qgis(t, refmode=1, pop="Population", treatmode=1,
                  treat=["is_shop"])
    assert not [m for m in fb.info if "Box 2e" in m]


def test_qgis_without_a_count_field_both_choices_are_the_same():
    t = _people_and_places()
    plain = dict(refmode=0, treatmode=2, treatcatfield="fclass",
                 treattable=TYPED["treattable"])
    a, _ = _qgis(t, **plain)
    b, _ = _qgis(t, typecount=1, **plain)
    pd.testing.assert_frame_equal(a, b)


# -------------------------------------------------------------- Pro
def _pro(t, **kw):
    """_run_tool on a fresh stand-in, as the ladder tests drive it: the
    stand-in resolves strings in a value table to layer paths, so the
    groups table cannot travel through the dialog."""
    tab = t.rename(columns={"x": "SHAPE@X", "y": "SHAPE@Y"}).copy()
    tab.insert(0, "OBJECTID", np.arange(1, len(t) + 1))
    state = _install_fake_arcpy(tab)
    pyt = _load_pyt()
    msg = _Messages()
    pyt._run_tool("counts", "people", msg, k_text=str(K), **kw)
    return state["table"], msg


PRO_TYPED = dict(weight_field="Population", ref_mode=1, treat_mode=2,
                 treat_cat_field="fclass", treat_rows=GROUPS)


def test_pro_one_per_row_gives_what_a_column_of_ones_gives():
    t = _people_and_places()
    got, msg = _pro(t, typed_as_rows=True, **PRO_TYPED)
    key, _ = _pro(t, weight_field="Population", ref_mode=1, treat_mode=1,
                  treat_fields=["is_shop", "is_school"])
    for group, column in (("shops", "is_shop"), ("schools", "is_school")):
        a = got[f"T_{group}_{K}"].to_numpy(float)
        assert np.array_equal(a, key[f"T_{column}_{K}"].to_numpy(float))
        assert np.array_equal(got[f"R_{group}_{K}"].to_numpy(float),
                              key[f"R_{column}_{K}"].to_numpy(float))
        assert a.sum() > 0
    assert rungs.typed_as_places("Population") in msg.log


def test_pro_the_default_still_counts_in_the_count_field():
    t = _people_and_places()
    got, msg = _pro(t, **PRO_TYPED)
    assert (got[f"T_shops_{K}"].to_numpy(float) == 0).all()
    assert rungs.typed_as_places("Population") not in msg.log


def test_the_two_doors_give_the_same_places():
    t = _people_and_places()
    q, _ = _qgis(t, typecount=1, **TYPED)
    p, _ = _pro(t, typed_as_rows=True, **PRO_TYPED)
    for col in (f"T_shops_{K}", f"R_shops_{K}", f"T_schools_{K}"):
        assert np.allclose(q[col].to_numpy(float), p[col].to_numpy(float),
                           rtol=0, atol=1e-9), col


# ------------------------------------------------------ Pro's dialog
def _dialog(**vals):
    pyt, tool, _ = AC._tool("CountsShares")
    ps = AC._params(tool, **vals)
    return pyt, tool, ps, {p.name: p for p in ps}


def test_pro_the_box_is_last_with_the_treatment_boxes_and_its_default():
    """On the end of the list (BACKLOG 329: a box inserted mid-list
    renumbers every box after it and rewires saved models), shown
    with the treatment boxes by its category."""
    pyt, tool, ps, pm = _dialog()
    assert ps[-1].name == "typecount"
    assert pm["typecount"].category == pm["treattable"].category
    assert list(pm["typecount"].filter.list) == list(pyt.TYPED_COUNT_MODES)
    assert pm["typecount"].value == pyt.TYPED_COUNT_MODES[0]


@pytest.mark.parametrize("rung,enabled", [(0, False), (1, False),
                                          (2, True)])
def test_pro_the_box_is_live_on_the_third_treatment_rung_only(rung, enabled):
    pyt, tool, ps, pm = _dialog()
    pm["treatmode"].value = pyt.TREAT_MODES[rung]
    pm["typecount"].value = pyt.TYPED_COUNT_MODES[1]
    tool.updateParameters(ps)
    assert pm["typecount"].enabled is enabled
    live = pyt._live_boxes(pm, "counts")
    assert live["typed_as_rows"] is enabled


def test_pro_the_run_is_handed_the_choice():
    """The hop from the dialog to _run_tool, where a box can be read
    and then dropped (BACKLOG 462 was exactly that)."""
    pyt, tool, ps, pm = _dialog(
        layer="people", refmode=None, pop="Population",
        treatcatfield="fclass", k="50")
    pm["refmode"].value = pyt.REF_MODES[1]
    pm["treatmode"].value = pyt.TREAT_MODES[2]
    pm["typecount"].value = pyt.TYPED_COUNT_MODES[1]
    seen = {}
    pyt._run_tool = lambda *a, **kw: seen.update(kw)
    tool.execute(ps, _Messages())
    assert seen["typed_as_rows"] is True
    pm["typecount"].value = pyt.TYPED_COUNT_MODES[0]
    tool.execute(ps, _Messages())
    assert seen["typed_as_rows"] is False


def test_pro_the_box_off_its_rung_is_said_to_be_ignored():
    pyt, tool, ps, pm = _dialog(pop="Population", treat="Population")
    pm["refmode"].value = pyt.REF_MODES[1]
    pm["treatmode"].value = pyt.TREAT_MODES[1]
    pm["typecount"].value = pyt.TYPED_COUNT_MODES[1]
    msg = _Messages()
    assert "typecount" in pyt._guard_rungs(pm, msg, "counts")
    pm["typecount"].value = pyt.TYPED_COUNT_MODES[0]
    msg = _Messages()
    assert "typecount" not in pyt._guard_rungs(pm, msg, "counts")


def test_the_qgis_choices_are_the_shared_wording():
    assert TYPED_COUNT_MODES == rungs.TYPED_COUNT
