"""BACKLOG 555, R-76 - a typed group that is 0 in every row, and why.

John, 9 December 2026, while 553 was being checked on Gridby's merged
layer (people and workplaces in one): two settings give a typed group
that is 0 in every row, and until now nothing in the messages said so,
in Pro or in QGIS.

  1. "outside": the reference population is 'only selected types,
     with a count field' and lists the people's type only. A typed
     group is counted inside the reference population (BACKLOG 468),
     so a group of places, outside it, counts nothing.
  2. "count": the group is counted in the count field (553's default)
     and its rows hold 0 people there - the case of 8 December.

Asked whether 1.70.0 should stop, warn, or leave it, he chose "Run, but
warn": the zeros are written, and a warning says why and what to choose
instead. A group that matches NO row is a different case, refused since
BACKLOG 467, and is not touched here.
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
from equipop_qgis.alg_counts import CountsAndShares  # noqa: E402
from test_arcgis_stub import (_install_fake_arcpy, _load_pyt,  # noqa: E402
                              _Messages)
from equipop import categorical as cat  # noqa: E402
from equipop.doors import rungs  # noqa: E402

K = 50


def _merged(seed=555):
    """300 people rows typed 'people' and 60 places, in one layer -
    what tool 3d writes from a population layer and a layer of places."""
    rng = np.random.default_rng(seed)
    n_people, n_places = 300, 60
    kind = rng.choice(["shop", "school"], n_places)
    return pd.DataFrame({
        "x": np.r_[rng.uniform(0, 3000, n_people),
                   rng.uniform(0, 3000, n_places)],
        "y": np.r_[rng.uniform(0, 3000, n_people),
                   rng.uniform(0, 3000, n_places)],
        "Population": np.r_[rng.integers(1, 10, n_people).astype(float),
                            np.zeros(n_places)],
        "fclass": np.r_[np.array(["people"] * n_people, dtype=object),
                        kind],
    })


N_SHOPS = int((_merged()["fclass"] == "shop").sum())
OUTSIDE = rungs.typed_group_zero("shops", N_SHOPS, "outside")
NO_COUNT = rungs.typed_group_zero("shops", N_SHOPS, "count", "Population")


# ----------------------------------------------------------- engine
@pytest.mark.parametrize("spec,rest", [
    ({"shops": ["shop"]}, None),
    ({"shops": ["'shop'", "school"]}, None),
    ({"shops": ["shop"]}, "other"),
    ("shops=shop school; nothing=cafe", None),
])
def test_members_are_the_rows_categories_to_binary_counts(spec, rest):
    t = _merged()
    mask = (t["fclass"] != "school").to_numpy()
    _, treats = cat.categories_to_binary(
        t["fclass"].to_numpy(), spec, pop_mask=mask, rest_group=rest,
        rest_in_population=None)
    got = cat.group_members(t["fclass"].to_numpy(), spec, rest_group=rest)
    assert set(got) == set(treats)
    for g in treats:
        assert np.array_equal((got[g] & mask).astype(float), treats[g]), g


def test_members_of_a_column_of_numbers_match_1_and_1_0():
    col = np.array([1.0, 2.0, 1.0, np.nan])
    got = cat.group_members(col, {"one": ["1"], "two": ["2.0"]})
    assert got["one"].tolist() == [True, False, True, False]
    assert got["two"].tolist() == [False, True, False, False]


def test_the_causes():
    rows = np.array([True, True, False, False])
    zero = {"g": np.zeros(4)}
    m = {"g": rows}
    assert cat.zero_group_causes(zero, m, pop_mask=~rows) == [
        ("g", 2, "outside")]
    assert cat.zero_group_causes(zero, m, pop_mask=np.ones(4, bool),
                                 counts=np.zeros(4)) == [("g", 2, "count")]
    # some rows outside, the rest 0: counted as the rows inside
    assert cat.zero_group_causes(
        zero, m, pop_mask=np.array([True, False, True, True]),
        counts=np.zeros(4)) == [("g", 1, "count")]
    # not 0 everywhere: nothing to say
    assert cat.zero_group_causes({"g": np.r_[1.0, 0, 0, 0]}, m) == []
    # no row at all: refused elsewhere (BACKLOG 467), not said here
    assert cat.zero_group_causes(zero, {"g": np.zeros(4, bool)}) == []


def test_the_words_name_the_way_out_in_both_doors_terms():
    assert "'a field holds the count'" in OUTSIDE
    assert "'Types to INCLUDE in the reference population'" in OUTSIDE
    assert rungs.TYPED_COUNT[1] in NO_COUNT
    assert "'Count each typed group as'" in NO_COUNT
    assert "its one row holds" in rungs.typed_group_zero(
        "g", 1, "count", "Population")


# ------------------------------------------------------------- QGIS
def _qgis(t, **params):
    alg = CountsAndShares()
    alg.initAlgorithm()
    p = {"layer": qgis_stub._Source(t, "EPSG:32633"), "unit": 100.0,
         "outfc": "memory:out", "k": str(K), "treatmode": 2,
         "treatcatfield": "fclass", "treattable": ["shop", "shops"],
         "pop": "Population"}
    p.update(params)
    fb = QgsProcessingFeedback()
    alg.processAlgorithm(p, None, fb)
    return p["_sinks"]["outfc"].to_frame(), fb


PEOPLE_ONLY = dict(refmode=2, catfield="fclass", reftable=["people"])
BOTH = dict(refmode=2, catfield="fclass", reftable=["people", "shop"])


def test_qgis_places_outside_the_reference_run_and_are_said():
    got, fb = _qgis(_merged(), typecount=1, **PEOPLE_ONLY)
    assert (got[f"T_shops_{K}"] == 0).all()        # the run goes on
    assert OUTSIDE in fb.warnings


def test_qgis_places_counted_in_the_count_field_run_and_are_said():
    got, fb = _qgis(_merged(), refmode=1)
    assert (got[f"T_shops_{K}"] == 0).all()
    assert NO_COUNT in fb.warnings
    assert OUTSIDE not in fb.warnings


@pytest.mark.parametrize("ref", [dict(refmode=1), BOTH])
def test_qgis_says_nothing_when_the_places_are_counted(ref):
    got, fb = _qgis(_merged(), typecount=1, **ref)
    assert got[f"T_shops_{K}"].sum() > 0
    assert not [w for w in fb.warnings if "is 0 in every row" in w]


# -------------------------------------------------------------- Pro
def _pro(t, **kw):
    tab = t.rename(columns={"x": "SHAPE@X", "y": "SHAPE@Y"}).copy()
    tab.insert(0, "OBJECTID", np.arange(1, len(t) + 1))
    state = _install_fake_arcpy(tab)
    pyt = _load_pyt()
    msg = _Messages()
    pyt._run_tool("counts", "people", msg, k_text=str(K),
                  weight_field="Population", treat_mode=2,
                  treat_cat_field="fclass", treat_rows=[["shop", "shops"]],
                  **kw)
    return state["table"], msg


PRO_PEOPLE_ONLY = dict(ref_mode=2, cat_field="fclass",
                       ref_rows=[["people"]])
PRO_BOTH = dict(ref_mode=2, cat_field="fclass",
                ref_rows=[["people"], ["shop"]])


def test_pro_places_outside_the_reference_run_and_are_said():
    got, msg = _pro(_merged(), typed_as_rows=True, **PRO_PEOPLE_ONLY)
    assert (got[f"T_shops_{K}"].to_numpy(float) == 0).all()
    assert OUTSIDE in msg.log


def test_pro_places_counted_in_the_count_field_run_and_are_said():
    got, msg = _pro(_merged(), ref_mode=1)
    assert (got[f"T_shops_{K}"].to_numpy(float) == 0).all()
    assert NO_COUNT in msg.log
    assert OUTSIDE not in msg.log


@pytest.mark.parametrize("ref", [dict(ref_mode=1), PRO_BOTH])
def test_pro_says_nothing_when_the_places_are_counted(ref):
    got, msg = _pro(_merged(), typed_as_rows=True, **ref)
    assert got[f"T_shops_{K}"].to_numpy(float).sum() > 0
    assert not [m for m in msg.log if "is 0 in every row" in str(m)]


def test_the_two_doors_say_the_same():
    _, fb = _qgis(_merged(), typecount=1, **PEOPLE_ONLY)
    _, msg = _pro(_merged(), typed_as_rows=True, **PRO_PEOPLE_ONLY)
    said_q = [w for w in fb.warnings if "is 0 in every row" in w]
    said_p = [m for m in msg.log if "is 0 in every row" in str(m)]
    assert said_q == said_p == [OUTSIDE]
