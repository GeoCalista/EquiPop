# -*- coding: utf-8 -*-
"""BACKLOG 587: the accessibility engine checks its demand and its
supply. It checked nothing about either.

Found 31 December 2026 while building 566, and run here before
anything was changed. Three places 100 m apart, reach r = 500 (so
every place reaches every facility, with a weight of 1), 2SFCA:

  one facility of 30 at the middle place -
    demand (10, 10, 10):        A = 1.0 at each: 30 for 30 people;
    demand (10, -9, 10):        A = 2.7273: 30 shared by "11 people";
    demand (10, missing, 10):   A = 0 at ALL THREE, through Python;
    demand (0, 0, 0):           "index -1 is out of bounds".
  two facilities, demand (10, 10, 10) -
    supply (30, 30):            A = 2.0 at each;
    supply (30, -9):            A = 0.7, and R = -0.3 at the second.

THE DEMAND is this engine's population: R-01 has it refused by every
machine. THE SUPPLY was John's to decide, and before deciding he
asked when a negative one would be needed (1 January 2027). The
answer is in the last tests here: access is LINEAR in supply, so the
legitimate use - a change in supply - is two runs and a subtraction,
exactly. The refusal says so.
"""
from __future__ import annotations

import contextlib
import io
import os
import sys

import numpy as np
import pandas as pd
import pytest

from equipop.decay import Decay
from equipop.fca import (fca, fca_propensity, fca_segments,
                         refuse_negative_mass)
from equipop.stata_bridge import dispatch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stata_sim as SS                                       # noqa: E402

FAR = dict(reach="r", r=500.0)          # everybody reaches everything


def _places(people):
    return pd.DataFrame({"x": [0.0, 100.0, 200.0][:len(people)],
                         "y": 0.0, "people": people})


def _facilities(beds):
    return pd.DataFrame({"x": [100.0, 300.0][:len(beds)], "y": 0.0,
                         "beds": beds})


def _fca(people, beds, **kw):
    heard = io.StringIO()
    with contextlib.redirect_stdout(heard):
        d, s = fca(_places(people), _facilities(beds), "people", "beds",
                   **{**FAR, **kw})
    return d, s, heard.getvalue()


def _refusal(people, beds, **kw):
    with pytest.raises(ValueError) as stop:
        _fca(people, beds, **kw)
    return str(stop.value)


# ============================================================ by hand
def test_the_arithmetic_this_file_stands_on():
    """30 beds for 30 people is 1 each; 60 for 30 is 2 each."""
    d, s, _ = _fca([10.0, 10.0, 10.0], [30.0])
    assert d["A"].tolist() == [1.0, 1.0, 1.0]
    assert s["R"].tolist() == [1.0]
    d, _, _ = _fca([10.0, 10.0, 10.0], [30.0, 30.0])
    assert d["A"].tolist() == [2.0, 2.0, 2.0]


# ========================================================= the demand
def test_a_negative_demand_is_refused():
    """BROKEN WITH: the check taken out of fca() - the run goes
    through, and 30 beds are shared by "11 people": A = 2.7273."""
    said = _refusal([10.0, -9.0, 10.0], [30.0])
    assert "the demand field 'people' goes down to -9 at 1 row(s)" in said
    assert "it cannot be negative" in said
    # both things it usually is, and the way on from each
    assert "NO DATA" in said and "Set those rows to missing" in said
    assert "A CHANGE" in said and "subtract the two results" in said


# ========================================================= the supply
def test_a_negative_supply_is_refused():
    """John, 1 January 2027: "please go ahead and refuse a negative
    supply in 587 as well". BROKEN WITH: the check taken out - A = 0.7
    at each place, and the second facility's ratio is -0.3."""
    said = _refusal([10.0, 10.0, 10.0], [30.0, -9.0])
    assert "the supply field 'beds' goes down to -9 at 1 row(s)" in said
    assert "it cannot be negative" in said
    assert "NO DATA" in said and "Take those rows out" in said
    assert "A CHANGE in supply" in said
    assert "the difference is exactly the access gained or lost" in said


MODES = [
    ("2sfca", {}),
    ("3sfca", dict(method="3sfca")),
    ("balanced", dict(balance=50)),
    ("k of supply", dict(reach="k", k=20.0, k_side="supply", r=None)),
    ("k of demand", dict(reach="k", k=20.0, k_side="demand", r=None)),
    ("k on both sides", dict(reach="k", k=20.0, k_side="both", r=None)),
    ("decay", dict(reach="decay", r=None,
                   decay=Decay(model="negexp", half_life_m=200.0))),
]


@pytest.mark.parametrize("label, kw", MODES, ids=[m[0] for m in MODES])
def test_every_mode_refuses_both(label, kw):
    """The check stands before the modes part ways. The balanced
    version and k-of-supply are where a negative supply does not even
    have the arithmetic on its side: run here with supply (30, -9),
    balanced gave C = (1, 0) and k of supply gave A = (1, 1, 0.1)."""
    assert "the demand field" in _refusal([10.0, -9.0, 10.0], [30.0], **kw)
    assert "the supply field" in _refusal([10.0, 10.0, 10.0],
                                          [30.0, -9.0], **kw)


def test_the_run_of_several_segments_refuses_them():
    demand = _places([10.0, 10.0, 10.0]).assign(other=[5.0, -1.0, 5.0])
    supply = _facilities([30.0, 30.0]).assign(jobs=[4.0, -2.0])
    segs = [{"name": "a", "demand_col": "people", "supply_col": "beds"},
            {"name": "b", "demand_col": "other", "supply_col": "beds"}]
    with contextlib.redirect_stdout(io.StringIO()):
        with pytest.raises(ValueError, match="the demand field 'other'"):
            fca_segments(demand, supply, segs, **FAR)
        segs[1] = {"name": "b", "demand_col": "people",
                   "supply_col": "jobs"}
        with pytest.raises(ValueError, match="the supply field 'jobs'"):
            fca_segments(demand, supply, segs, **FAR)


def test_the_propensity_run_refuses_them():
    """fca_propensity has arithmetic of its own and does not pass
    through fca(). Group mode and cell mode."""
    M = pd.DataFrame([[0.8, 0.2], [0.1, 0.9]], index=["low", "oth"],
                     columns=["clow", "coth"])
    supply = pd.DataFrame({"x": [100.0, 0.0], "y": [0.0, 100.0],
                           "lowjob": [6.0, 0.0], "othjob": [0.0, 12.0]})
    demand = pd.DataFrame({"x": [0.0], "y": [0.0], "low": [10.0],
                           "oth": [20.0]})
    cols = ({"low": "low", "oth": "oth"},
            {"clow": "lowjob", "coth": "othjob"})
    with contextlib.redirect_stdout(io.StringIO()):
        fca_propensity(demand, supply, M, *cols, reach="r", r=150.0)
        with pytest.raises(ValueError, match="the demand field 'oth'"):
            fca_propensity(demand.assign(oth=[-20.0]), supply, M, *cols,
                           reach="r", r=150.0)
        with pytest.raises(ValueError, match="the supply field 'othjob'"):
            fca_propensity(demand, supply.assign(othjob=[0.0, -12.0]),
                           M, *cols, reach="r", r=150.0)
        # cell mode: the total of searchers is the demand
        cell = demand.assign(total=[-30.0], p_low=[0.5], p_oth=[0.5])
        with pytest.raises(ValueError, match="the demand field 'total'"):
            fca_propensity(cell, supply, None,
                           {"clow": "p_low", "coth": "p_oth"}, cols[1],
                           reach="r", r=150.0, cell_propensity=True,
                           demand_total="total")


# ============================================ through the other doors
def _supply_file(tmp_path, beds):
    path = tmp_path / "supply.csv"
    pd.DataFrame({"sx": [100.0, 300.0][:len(beds)], "sy": 0.0,
                  "beds": beds}).to_csv(path, index=False)
    return str(path)


def _dispatch(x, demand, path):
    heard = io.StringIO()
    with contextlib.redirect_stdout(heard):
        return dispatch("fca", np.asarray(x, float),
                        np.zeros(len(x)), unit_size=100.0,
                        demand_arr=np.asarray(demand, float),
                        supply_file=path, supply_x="sx", supply_y="sy",
                        supply_col="beds", reach="r", r_fca=500.0)


def test_the_shared_way_in_looks_at_the_rows_not_at_the_cells(tmp_path):
    """Two rows IN ONE CELL, of 10 and -9, are a cell of 1 - and fca()
    would see nothing wrong with a cell of 1. So the rows are looked
    at before they are summed.

    BROKEN WITH: the check taken out of dispatch - this runs, as 30
    beds for the 11 "people" of the two cells: A = 2.7273."""
    path = _supply_file(tmp_path, [30.0])
    with pytest.raises(ValueError) as stop:
        _dispatch([10.0, 20.0, 110.0], [10.0, -9.0, 10.0], path)
    assert "the demand field goes down to -9 at 1 row(s)" in str(stop.value)
    # and the supply file is asked the same
    with pytest.raises(ValueError, match="the supply field 'beds'"):
        _dispatch([0.0, 100.0, 200.0], [10.0, 10.0, 10.0],
                  _supply_file(tmp_path, [30.0, -9.0]))


@pytest.mark.parametrize("people, beds, words", [
    ([10.0, -9.0, 10.0], [30.0], "the demand field goes down to -9"),
    ([10.0, 10.0, 10.0], [30.0, -9.0],
     "the supply field 'beds' goes down to -9"),
], ids=["demand", "supply"])
def test_stata_shows_the_sentence_and_makes_no_variable(people, beds,
                                                        words, tmp_path):
    df = pd.DataFrame({"X_local": [0.0, 100.0, 200.0], "Y_local": 0.0,
                       "people": people})
    ns, st = SS.start(df)
    SS.run_block(SS.blocks(os.path.join(SS.STATA,
                                        "equipop_run.ado"))[0], ns)
    with contextlib.redirect_stdout(io.StringIO()):
        with pytest.raises(SS.StataError) as stop:
            ns["_equipop_run"](engine="fca", xv="X_local", yv="Y_local",
                               demv="people",
                               supf=_supply_file(tmp_path, beds),
                               supx="sx", supy="sy", supcol="beds",
                               reach="r", rfca=500.0)
    assert "198" in str(stop.value)
    assert any(words in e for e in st.err), st.err
    assert list(st.df.columns) == list(df.columns), \
        "a variable was created by a run that stopped"


# ================================================== a missing demand
def test_a_missing_demand_holds_nobody():
    """One missing value made the sum it entered missing; every
    facility within its reach then "reached no demand", got R = 0, and
    gave A = 0 to everybody it serves.

    By hand: the two places that have people are 20, so 30 beds are
    1.5 each. The row with no demand holds nobody and gets no result
    of its own.

    BROKEN WITH: the missing value left as it came - A = 0 at all
    three places."""
    d, s, said = _fca([10.0, np.nan, 10.0], [30.0])
    a = d["A"].to_numpy()
    assert a[0] == 1.5 and a[2] == 1.5 and np.isnan(a[1])
    assert np.isnan(d["J"].to_numpy()[1])
    assert s["R"].tolist() == [1.5]
    assert said.count("1 demand row(s) have no demand given") == 1
    # the same as a run without that row
    two = pd.DataFrame({"x": [0.0, 200.0], "y": 0.0,
                        "people": [10.0, 10.0]})
    with contextlib.redirect_stdout(io.StringIO()):
        d2, _ = fca(two, _facilities([30.0]), "people", "beds", **FAR)
    assert d2["A"].tolist() == [1.5, 1.5]
    # nothing is said when nothing is missing
    assert "no demand given" not in _fca([10.0, 10.0, 10.0], [30.0])[2]


@pytest.mark.parametrize("label, kw", MODES[:3], ids=[m[0] for m in MODES[:3]])
def test_a_missing_demand_in_the_other_methods(label, kw):
    d, _, _ = _fca([10.0, np.nan, 10.0], [30.0], **kw)
    a = d["A"].to_numpy()
    assert np.isnan(a[1])
    assert np.allclose(a[[0, 2]], 1.5), a


def test_python_and_stata_agree_about_a_missing_demand(tmp_path):
    """The shared way in has always left such rows out before it calls
    fca(). Python now gives what it gives."""
    out = _dispatch([0.0, 100.0, 200.0], [10.0, np.nan, 10.0],
                    _supply_file(tmp_path, [30.0]))
    a = np.asarray(out["A"], float)
    assert a[0] == 1.5 and a[2] == 1.5 and np.isnan(a[1])
    d, _, _ = _fca([10.0, np.nan, 10.0], [30.0])
    assert np.array_equal(d["A"].to_numpy(), a, equal_nan=True)


@pytest.mark.parametrize("people", [[0.0, 0.0, 0.0],
                                    [np.nan, np.nan, np.nan],
                                    [0.0, np.nan, 0.0]],
                         ids=["zero", "missing", "both"])
def test_no_demand_at_all_is_a_sentence(people):
    """It ended in "index -1 is out of bounds for axis 0 with size 0".
    """
    said = _refusal(people, [30.0])
    assert "zero or missing in every row" in said
    assert "nobody to share the supply among" in said


# ====================================== what is legitimate still runs
def test_a_place_with_nobody_still_has_its_access():
    """Zero is a number of people. The place holds nobody, and what
    can be reached from it is what can be reached: 30 for 20."""
    d, _, said = _fca([10.0, 0.0, 10.0], [30.0])
    assert d["A"].tolist() == [1.5, 1.5, 1.5]
    assert "no demand given" not in said


def test_a_facility_of_nothing_is_allowed():
    d, s, _ = _fca([10.0, 10.0, 10.0], [30.0, 0.0])
    assert d["A"].tolist() == [1.0, 1.0, 1.0]
    assert s["R"].tolist() == [1.0, 0.0]


def test_only_a_negative_number_is_refused():
    for values in ([0.0, 0.5, 3.0], [np.nan, 2.0], [], [np.nan]):
        refuse_negative_mass(values, "a test", "demand")
        refuse_negative_mass(values, "a test", "supply")
    with pytest.raises(ValueError, match="at 2 row"):
        refuse_negative_mass([-1.0, 4.0, -0.5, np.nan], "a test",
                             "supply")


# ================================ why the refusal costs one subtraction
def test_a_change_in_supply_is_two_runs_and_a_subtraction_by_hand():
    """The second facility closes: supply (30, 30) becomes (30, 0).
    Access falls from 2.0 to 1.0 at each place. The change is -1.0:
    the 30 beds lost, over the 30 people who shared them."""
    before, _, _ = _fca([10.0, 10.0, 10.0], [30.0, 30.0])
    after, _, _ = _fca([10.0, 10.0, 10.0], [30.0, 0.0])
    assert (after["A"] - before["A"]).tolist() == [-1.0, -1.0, -1.0]


@pytest.mark.parametrize("method", ["2sfca", "3sfca"])
def test_access_is_linear_in_supply(method):
    """What the sentence promises - "with the same demand in both
    runs, the difference is exactly the access gained or lost" - and
    why refusing a negative supply takes nothing away: A(S2) - A(S1)
    is what a run on the change S2 - S1 would have given, closures and
    openings together. Forty places, fifteen facilities, a decay."""
    rng = np.random.default_rng(587)
    demand = pd.DataFrame({"x": rng.uniform(0, 2000, 40),
                           "y": rng.uniform(0, 2000, 40),
                           "people": rng.uniform(1, 50, 40)})
    base = pd.DataFrame({"x": rng.uniform(0, 2000, 15),
                         "y": rng.uniform(0, 2000, 15)})
    s1 = rng.uniform(0, 30, 15)
    s2 = rng.uniform(0, 30, 15)          # some rise, some fall
    assert ((s2 - s1) < 0).any() and ((s2 - s1) > 0).any()
    dec = Decay(model="negexp", half_life_m=500.0)

    def access(supply):
        with contextlib.redirect_stdout(io.StringIO()):
            d, _ = fca(demand, base.assign(beds=supply), "people",
                       "beds", decay=dec, method=method)
        return d["A"].to_numpy()

    a1, a2, both = access(s1), access(s2), access(s1 + s2)
    assert np.allclose(both, a1 + a2, rtol=1e-12, atol=1e-12)
    # so the access of the risen part minus that of the fallen part
    # is the difference of the two years
    up = np.clip(s2 - s1, 0, None)
    down = np.clip(s1 - s2, 0, None)
    assert np.allclose(access(up) - access(down), a2 - a1,
                       rtol=1e-10, atol=1e-12)
