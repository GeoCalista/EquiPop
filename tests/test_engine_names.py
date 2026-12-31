# -*- coding: utf-8 -*-
"""BACKLOG 565 (review of 1.71.0.dev8, B1): a column of the user's can
no longer be taken for one of the engine's own.

The bridge builds ONE table holding the coordinates as _x and _y, the
population as _w, the cells as _E and _N, each group's "known here" as
__ok__<group> - and the user's groups or values beside them, under the
names the user gave. A group called _w was the population; one called
_x was a coordinate. The run finished and the numbers looked like
numbers.

What is tested:

  THE REVIEW'S EXAMPLE, by the number it gave, and then every kept
      name through every way in: the counts engine, value statistics,
      the cell builder, the R door's Python half and the Stata command.
  THAT ONLY THOSE NAMES ARE REFUSED. A name beside a kept one - w_,
      _W, ok__g - is an ordinary name and gives the ordinary answer.
  THAT ORDER MOVES NOTHING. The same groups in another order, the same
      rows in another order: the same numbers.
  THAT TWO RESULTS CANNOT SHARE A NAME. A group's name joined to a k
      or a radius can spell the same as another group's.
"""
from __future__ import annotations

import contextlib
import io
import os
import sys

import numpy as np
import pandas as pd
import pytest

from equipop import r_bridge as RB
from equipop.cells import (ENGINE_COLUMNS, ENGINE_PREFIXES, build_cells,
                           refuse_engine_names)
from equipop.stata_bridge import dispatch, knn_to_rows

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stata_sim as SS                                       # noqa: E402

KEPT = list(ENGINE_COLUMNS) + ["__ok__g", "__ok__anything"]

# the review's two places: ten people each, 100 m apart; the group is
# all ten of the first place and nobody of the second
X = np.array([5000.0, 5100.0])
Y = np.array([4000.0, 4000.0])
POP = np.array([10.0, 10.0])
GROUP = np.array([10.0, 0.0])


def _quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def _counts(name, **more):
    return _quiet(knn_to_rows, X, Y, [15], treat={name: GROUP},
                  weight=POP, unit_size=100.0, treat_are_counts=True,
                  **more)


# ------------------------------------------------- the review's example
def test_the_plain_run_is_the_hand_calculation():
    """Each place takes its own ten and five of the other's ten."""
    out = _counts("g")
    assert out["N_15"].tolist() == [15.0, 15.0]
    assert out["T_g_15"].tolist() == [10.0, 5.0]
    np.testing.assert_allclose(out["R_g_15"], [10 / 15, 5 / 15])


@pytest.mark.parametrize("name", KEPT)
def test_a_group_named_like_an_engine_column_is_refused(name):
    """Before: _w gave N = (10, 10) and shares (1, 1); _x put both
    places in one cell, shares (0.5, 0.5); _E and _N summed cell
    coordinates as people. None of them stopped."""
    with pytest.raises(ValueError) as stop:
        _counts(name)
    said = str(stop.value)
    assert f"a column called '{name}' cannot be used as a group" in said
    assert "Rename the column" in said
    assert "_x, _y, _w, _E, _N" in said and "__ok__" in said


@pytest.mark.parametrize("name", ["w_", "_W", "_X", "x", "w", "E", "_e",
                                  "ok__g", "_ok__g", "__OK__g", "_"])
def test_a_name_beside_a_kept_one_is_an_ordinary_name(name):
    """Only the names the engine writes are refused. Everything else
    gives what `g` gives: the guard is not a rule about underscores."""
    out, plain = _counts(name), _counts("g")
    assert out["N_15"].tolist() == plain["N_15"].tolist()
    assert out[f"T_{name}_15"].tolist() == plain["T_g_15"].tolist()
    np.testing.assert_allclose(out[f"R_{name}_15"], plain["R_g_15"])


def test_two_groups_cannot_take_each_others_known_here_column():
    """__ok__<group> is where the engine keeps how many people have a
    known value for that group. A second group with that very name
    replaced it."""
    with pytest.raises(ValueError, match="__ok__g"):
        _quiet(knn_to_rows, X, Y, [15],
               treat={"g": GROUP, "__ok__g": np.array([0.0, 0.0])},
               weight=POP, treat_are_counts=True)


# ------------------------------------------------- every way in
def test_the_shared_entry_point_refuses_for_every_door():
    """dispatch() is what QGIS, Pro, the assistant's server and
    equipop_run call."""
    with pytest.raises(ValueError, match="'_w' cannot be used as a group"):
        _quiet(dispatch, "counts", X, Y, unit_size=100.0,
               treat={"_w": GROUP}, weight=POP, k_values=[15],
               treat_are_counts=True)


@pytest.mark.parametrize("name", KEPT)
def test_a_value_named_like_an_engine_column_is_refused(name):
    """Value statistics builds the same table: a value called _x was a
    coordinate, and one called _w was replaced by the population."""
    with pytest.raises(ValueError) as stop:
        _quiet(dispatch, "stats", X, Y, unit_size=100.0,
               values={name: np.array([3.0, 7.0])}, weight=POP,
               k_values=[15])
    assert f"a column called '{name}' cannot be used as a value" \
        in str(stop.value)


def test_value_statistics_still_runs_on_an_ordinary_name():
    out = _quiet(dispatch, "stats", X, Y, unit_size=100.0,
                 values={"income": np.array([3.0, 7.0])}, weight=POP,
                 k_values=[15])
    assert "Mean_income_15" in out
    # ten people at 3 and five at 7, then ten at 7 and five at 3
    np.testing.assert_allclose(out["Mean_income_15"],
                               [(10 * 3 + 5 * 7) / 15,
                                (10 * 7 + 5 * 3) / 15])


@pytest.mark.parametrize("role, kw", [
    ("a group", dict(binary_vars=["_E"])),
    ("a group", dict(binary_vars=["_N"])),
    ("a value", dict(value_vars=["_E"])),
    ("the population", dict(weights="_N")),
    ("a label", dict(label_col="_E")),
])
def test_the_cell_builder_refuses_the_two_names_it_writes(role, kw):
    """build_cells() is the Python door's way in. It writes the cell
    midpoints into its copy of the table as _E and _N."""
    df = pd.DataFrame({"X": X, "Y": Y, "_E": [1.0, 0.0],
                       "_N": [1.0, 1.0]})
    with pytest.raises(ValueError) as stop:
        _quiet(build_cells, df, "X", "Y", unit_size=100.0, **kw)
    assert f"cannot be used as {role}" in str(stop.value)
    assert "_E, _N" in str(stop.value)


def test_the_cell_builder_refuses_them_as_coordinates_too():
    df = pd.DataFrame({"_N": X, "_E": Y})        # named the wrong way round
    with pytest.raises(ValueError, match="cannot be used as a coordinate"):
        _quiet(build_cells, df, "_N", "_E", unit_size=100.0)


def test_the_cell_builder_takes_the_bridges_own_names():
    """The bridge hands its coordinates and population in as _x, _y
    and _w; those the cell builder does not write, and must take. And
    a column called _E that is NOT asked for is nobody's business."""
    df = pd.DataFrame({"_x": X, "_y": Y, "_w": POP, "v": [3.0, 7.0],
                       "_E": ["left", "alone"]})
    cd = _quiet(build_cells, df, "_x", "_y", value_vars=["v"],
                weights="_w", unit_size=100.0)
    assert sorted(cd.n.tolist()) == [10.0, 10.0]
    assert df["_E"].tolist() == ["left", "alone"]    # the caller's table


def test_the_r_door_says_it_in_one_sentence():
    d = pd.DataFrame({"X": X, "Y": Y, "pop": POP, "_w": GROUP})
    ans = RB.counts(d, x="X", y="Y", pop="pop", treat="_w", k=[15])
    assert ans["ok"] is False
    assert "a column called '_w' cannot be used as a group" in \
        ans["refusal"]
    assert "Traceback" not in ans["refusal"]
    # the population or a coordinate may be CALLED anything: the R door
    # hands those over as numbers, never under their names
    d = pd.DataFrame({"_x": X, "_y": Y, "_w": POP, "g": GROUP})
    ans = RB.counts(d, x="_x", y="_y", pop="_w", treat="g", k=[15])
    assert ans["ok"], ans.get("refusal")
    assert ans["columns"]["N_15"].tolist() == [15.0, 15.0]
    assert ans["columns"]["T_g_15"].tolist() == [10.0, 5.0]


def test_the_stata_command_stops_with_the_sentence():
    """_w is a legal Stata variable name. The command must stop with
    the sentence, as an error, and create no variable."""
    df = pd.DataFrame({"X_local": X, "Y_local": Y, "pop": POP,
                       "_w": GROUP, "__touse": 1.0})
    ns, st = SS.start(df)
    SS.run_block(SS.blocks(os.path.join(SS.STATA, "equipop.ado"))[0], ns)
    with contextlib.redirect_stdout(io.StringIO()):
        with pytest.raises(SS.StataError) as stop:      # Stata's r(198)
            ns["_equipop_machine1"](
                x="X_local", y="Y_local", treat="_w", k="15", r="",
                unit=100.0, weight="pop", selfpot=1.0, touse="__touse",
                prefix="", project="", epsg=0, treatmode="", missing="",
                decay="", halflife=0.0, halflifevar="", bins=10,
                overshoot="", originrule="", calibration="",
                unit_was_set=1, replace="")
    assert "198" in str(stop.value)
    assert any("a column called '_w' cannot be used as a group" in e
               for e in st.err), st.err
    assert list(st.df.columns) == list(df.columns), \
        "a variable was created by a run that stopped"


# ------------------------------------------------- order moves nothing
def test_the_order_of_groups_and_of_rows_moves_no_number():
    rng = np.random.default_rng(565)
    n = 300
    x = rng.integers(0, 40, n) * 100.0 + 50
    y = rng.integers(0, 40, n) * 100.0 + 50
    pop = rng.integers(1, 30, n).astype(float)
    a = np.floor(pop * rng.random(n))
    b = np.floor(pop * rng.random(n))
    first = _quiet(knn_to_rows, x, y, [50, 200], treat={"a": a, "b": b},
                   weight=pop, r_values=[300.0], treat_are_counts=True)
    other = _quiet(knn_to_rows, x, y, [50, 200], treat={"b": b, "a": a},
                   weight=pop, r_values=[300.0], treat_are_counts=True)
    assert sorted(first) == sorted(other)
    for name in first:
        np.testing.assert_array_equal(first[name], other[name])

    turn = rng.permutation(n)
    moved = _quiet(knn_to_rows, x[turn], y[turn], [50, 200],
                   treat={"a": a[turn], "b": b[turn]}, weight=pop[turn],
                   r_values=[300.0], treat_are_counts=True)
    for name in first:
        np.testing.assert_allclose(moved[name], first[name][turn],
                                   rtol=1e-12, atol=0)


# ------------------------------------------ two results under one name
def test_two_results_that_would_share_a_name_are_refused():
    """The group `a` at a radius of 1.5 m and the group `a_r1` at k = 5
    are both T_a_r1_5. One would be handed back as the other."""
    with pytest.raises(ValueError) as stop:
        _quiet(knn_to_rows, X, Y, [5],
               treat={"a": GROUP, "a_r1": np.array([0.0, 10.0])},
               weight=POP, r_values=[1.5], treat_are_counts=True)
    said = str(stop.value)
    assert "two different results would both be called" in said
    assert "_a_r1_5" in said and "Rename one of the groups" in said
    # either group alone is fine
    assert "T_a_r1_5" in _quiet(knn_to_rows, X, Y, [5], treat={"a": GROUP},
                                weight=POP, r_values=[1.5],
                                treat_are_counts=True)


# ------------------------------------------------------- the guard itself
def test_the_guard_names_the_role_and_a_way_out():
    with pytest.raises(ValueError) as stop:
        refuse_engine_names(["income", "_w"], "a value")
    said = str(stop.value)
    assert "'_w' cannot be used as a value" in said
    assert "'w_' would do" in said
    refuse_engine_names(["income", "w_", "_W"], "a value")     # passes
    refuse_engine_names(None, "a group")                       # nothing given
    assert ENGINE_COLUMNS == ("_x", "_y", "_w", "_E", "_N")
    assert ENGINE_PREFIXES == ("__ok__",)


def test_the_kept_names_are_the_ones_the_code_writes():
    """The list and the code are kept together: if the bridge or the
    cell builder starts writing another working column, this fails and
    the list gets the name."""
    import re
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "equipop", "stata_bridge.py"),
              encoding="utf-8") as f:
        bridge = f.read()
    start = bridge.index("def knn_to_rows(")
    stop = bridge.index("\ndef ", start + 10)
    body = bridge[start:stop]
    written = set(re.findall(r'(?:df|cells)\[f?"(_[A-Za-z_]+?)(?:\{v\})?"\]\s*=',
                             body))
    written |= set(re.findall(r'pd\.DataFrame\(\{"(_\w+)": x, "(_\w+)": y, '
                              r'"(_\w+)": w\}\)', body)[0])
    assert written == {"_x", "_y", "_w", "_E", "_N", "__ok__"}, written
