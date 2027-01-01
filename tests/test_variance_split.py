# -*- coding: utf-8 -*-
"""BACKLOG 588, R-80: the variance as a third index in the between and
within split - the one for a value that can be zero or NEGATIVE.

HOW IT CAME ABOUT. In the discussion of 587 John raised income with
debt in it, and asked (1 January 2027): "for log values - should we
offer safe logs ... or do you suggest we just warn that negative
values doesn't work in those cases? No need to ask me - go with your
best solution - and if yes - let us make safe logs optional." The
engine already refuses (R-20). A safe log was measured and not
adopted: three incomes of 167, 176 and 189 and one person at -50
gave an "MLD" of 5.34 in SEK, 1.90 in thousand SEK and 0.004 in
million SEK. Asked then what the best solution would be, the answer
was the variance, and John: "please proceed".

WHAT IS TESTED.

  BY HAND, on four and on six people, with a debt among them.
  THE IDENTITY: between + within is the variance over the people,
      against a direct calculation that shares no code with the
      split - fractional people, a radius, three overshoot modes,
      neighbourhoods where a group is absent.
  THE SHARE IS ETA SQUARED, by another route: the R-squared of a
      regression on the group.
  WHAT NO LOGARITHM CAN OFFER: the share does not move when the unit
      changes or a constant is added - and the safe log's does.
  THE SAME SHARE AS half the squared coefficient of variation.
  THE RULES OF THE SPLIT apply unchanged: the minimum group size, one
      group only, nobody, no variance at all, rows with no group.
  NOTHING ELSE MOVES: MLD and Theil columns are what they were, and a
      run that did not ask for the variance gets no new column.
  THE THREE REFUSALS name what works.
"""
from __future__ import annotations

import contextlib
import io

import numpy as np
import pytest

from equipop import decompose as D
from equipop.describe import describe
from equipop.doors.fields import predict_result_fields
from equipop.stata_bridge import dispatch
from equipop.stats import (SIGNED_VALUES, check_gini_input,
                           check_mld_input, check_theil_input)


def _quiet(fn, *a, **kw):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        res = fn(*a, **kw)
    return res, out.getvalue()


def _one_place(values, groups, stats=("var",), **kw):
    """Everybody in one cell, k = everybody: one neighbourhood."""
    n = len(values)
    kw.setdefault("min_group", 0)
    return _quiet(dispatch, "stats", np.full(n, 50.0), np.full(n, 50.0),
                  unit_size=100, k_values=[n],
                  values={"v": np.asarray(values, float)},
                  stats={"v": list(stats)},
                  decompose_by={"g": np.asarray(groups, dtype=object)},
                  **kw)


# ============================================================ by hand
def test_four_people_one_of_them_in_debt():
    """A = (-1, 3), B = (4, 4). Mean 2.5; A's is 1, B's is 4.

      total   = (3.5^2 + 0.5^2 + 1.5^2 + 1.5^2) / 4 = 17/4 = 4.25
      between = 1/2 (1 - 2.5)^2 + 1/2 (4 - 2.5)^2   = 2.25
      within  = 1/2 x 4 + 1/2 x 0                   = 2.0
      share   = 2.25 / 4.25

    BROKEN WITH: (mu_g - mu) unsquared in the between term (it sums
    to zero); the within part unweighted by the group's share."""
    res, said = _one_place([-1.0, 3.0, 4.0, 4.0], ["A", "A", "B", "B"])
    assert res["Varb_v_4"][0] == pytest.approx(2.25, rel=1e-12)
    assert res["Varw_v_4"][0] == pytest.approx(2.0, rel=1e-12)
    assert res["Varsh_v_4"][0] == pytest.approx(2.25 / 4.25, rel=1e-12)
    assert res["Ng_v_4"][0] == 2 and res["NgMin_v_4"][0] == 2
    assert res["NgN_v_4"][0] == 4
    # the statistic divides by N - 1: 17/3, and 3/4 of it is b + w
    assert res["Var_v_4"][0] == pytest.approx(17 / 3, rel=1e-12)
    assert "the variance reported where" in said


def test_six_people_by_numpy():
    """The case the build was first tried on: 167, 176, 10 in group a;
    189, -50, 40 in group b. Every part computed here with numpy's own
    var(), which divides by N."""
    v = np.array([167.0, 176.0, 189.0, -50.0, 10.0, 40.0])
    g = np.array(["a", "a", "b", "b", "a", "b"], dtype=object)
    a, b = v[g == "a"], v[g == "b"]
    between = (3 * (a.mean() - v.mean()) ** 2
               + 3 * (b.mean() - v.mean()) ** 2) / 6
    within = (3 * a.var() + 3 * b.var()) / 6
    assert between + within == pytest.approx(v.var(), rel=1e-14)
    res, _ = _one_place(v, g)
    assert res["Varb_v_6"][0] == pytest.approx(between, rel=1e-12)
    assert res["Varw_v_6"][0] == pytest.approx(within, rel=1e-12)
    assert res["Varb_v_6"][0] == pytest.approx(841.0, rel=1e-12)


def test_everybody_in_debt_is_still_a_variance():
    """Where the safe log gave NEGATIVE inequality (-0.81 for two
    people at -10 and -200): a variance is a mean of squares."""
    res, _ = _one_place([-10.0, -200.0, -30.0, -400.0],
                        ["a", "a", "b", "b"])
    assert res["Varb_v_4"][0] > 0 and res["Varw_v_4"][0] > 0
    assert 0 < res["Varsh_v_4"][0] < 1
    v = np.array([-10.0, -200.0, -30.0, -400.0])
    assert res["Varb_v_4"][0] + res["Varw_v_4"][0] == \
        pytest.approx(v.var(), rel=1e-12)


# ========================================================= the identity
@pytest.fixture(scope="module")
def town():
    """1,200 rows of fractional people, three clustered groups (so
    some neighbourhoods lack one), and a net income that is negative
    for about one in six."""
    rng = np.random.default_rng(588)
    n = 1200
    x = rng.uniform(0, 4000, n)
    y = rng.uniform(0, 4000, n)
    g = np.where(x < 1300, "a", np.where(rng.random(n) < 0.4, "b", "c"))
    net = rng.normal(100, 120, n) + np.select(
        [g == "a", g == "b"], [-60.0, 40.0], 0.0)
    w = rng.uniform(0.3, 2.5, n)
    assert 0.1 < np.mean(net < 0) < 0.3
    return x, y, g.astype(object), net, w


@pytest.mark.parametrize("mode", ["proportional", "whole", "sampled"])
def test_between_plus_within_is_the_variance_over_the_people(town, mode):
    """THE identity, through two routes that share no code. The
    statistic Var_ comes from the engine's sorted values, with N - 1
    under it; between + within comes from each group's sums. So
    b + w must be (N - 1) / N of Var_, in every neighbourhood that
    holds two groups - fractional people, two k and a radius, every
    overshoot mode.

    BROKEN WITH: the crossing ring's share not applied to the sums
    (only `proportional` sees it); an absent group counted as present;
    the split not multiplied back by s squared; V summed as z instead
    of z squared."""
    x, y, g, net, w = town
    res, _ = _quiet(dispatch, "stats", x, y, unit_size=100, weight=w,
                    k_values=[100, 500], r_values=[400],
                    values={"net": net}, stats={"net": ["var"]},
                    decompose_by={"g": g}, min_group=0,
                    overshoot_mode=mode, seed=7)
    checked = 0
    for suf in ("100", "500", "r400"):
        two = np.asarray(res[f"Ng_net_{suf}"], float) >= 2
        n = np.asarray(res[f"Nv_net_{suf}"], float)
        var = np.asarray(res[f"Var_net_{suf}"], float)
        bw = (np.asarray(res[f"Varb_net_{suf}"], float)
              + np.asarray(res[f"Varw_net_{suf}"], float))
        assert np.isfinite(bw[two]).all()
        np.testing.assert_allclose(bw[two], (var * (n - 1) / n)[two],
                                   rtol=1e-10)
        assert np.isnan(bw[~two]).all()
        sh = np.asarray(res[f"Varsh_net_{suf}"], float)[two]
        assert ((sh >= 0) & (sh <= 1)).all()
        checked += int(two.sum())
    assert checked > 2000
    # some neighbourhoods really do lack a group, or the ~two branch
    # above tested nothing
    assert (np.asarray(res["Ng_net_100"], float) < 2).any()


def test_the_share_is_eta_squared():
    """By a third route: regress the value on the group (its fitted
    value is the group's mean) - the R-squared is the share. Weighted
    people."""
    rng = np.random.default_rng(1)
    n = 300
    g = rng.integers(0, 3, n)
    v = rng.normal(0, 50, n) + np.array([-40.0, 0.0, 70.0])[g]
    w = rng.uniform(0.5, 3.0, n)
    res, _ = _quiet(dispatch, "stats", np.full(n, 50.0), np.full(n, 50.0),
                    unit_size=100, weight=w, k_values=[int(w.sum()) + 5],
                    values={"v": v}, stats={"v": ["var"]},
                    decompose_by={"g": g}, min_group=0)
    mean = np.average(v, weights=w)
    fitted = np.array([np.average(v[g == j], weights=w[g == j])
                       for j in range(3)])[g]
    r2 = (np.sum(w * (fitted - mean) ** 2)
          / np.sum(w * (v - mean) ** 2))
    k = [c for c in res if c.startswith("Varsh_v_")][0]
    assert res[k][0] == pytest.approx(r2, rel=1e-11)


# ===================================== what no logarithm can offer
SHIFTS = [("as it is", 1.0, 0.0), ("in öre", 100.0, 0.0),
          ("in millions", 1e-6, 0.0), ("in billions", 1e-9, 0.0),
          ("100 added", 1.0, 100.0),
          ("a million added", 1.0, 1e6), ("both", 1000.0, -5e5)]


@pytest.mark.parametrize("label, times, plus", SHIFTS,
                         ids=[s[0] for s in SHIFTS])
def test_the_share_does_not_move_with_the_unit_or_the_zero(label, times,
                                                           plus):
    """The reason for the whole entry. v -> a v + c leaves the share
    where it was, to nine digits, and the two parts are multiplied
    by a squared.

    BROKEN WITH: the flat-neighbourhood test asked in the field's own
    units (in billions the variance is below 1e-12, so the share comes
    out empty); the rescaling constants taken out (see the test of a
    huge mean below)."""
    v = np.array([167.0, 176.0, 189.0, -50.0, 10.0, 40.0, 75.0, 130.0])
    g = ["a", "a", "b", "b", "a", "b", "a", "b"]
    base, _ = _one_place(v, g)
    moved, _ = _one_place(v * times + plus, g)
    assert moved["Varsh_v_8"][0] == pytest.approx(base["Varsh_v_8"][0],
                                                  rel=1e-9)
    for part in ("Varb_v_8", "Varw_v_8"):
        assert moved[part][0] == pytest.approx(
            base[part][0] * times ** 2, rel=1e-9), part


def test_and_the_safe_log_s_does():
    """What was asked about and not adopted, kept as a measurement:
    the MLD formula with sign(y) ln(1 + |y|) in place of ln(y), on
    three incomes and one person at -50. The unit is the answer."""
    def safe(v):
        v = np.asarray(v, float)
        f = lambda t: np.sign(t) * np.log1p(np.abs(t))      # noqa: E731
        return float(np.mean(f(v.mean()) - f(v)))
    v = np.array([167.0, 176.0, 189.0, -50.0])
    got = [safe(v * 1000), safe(v), safe(v / 1000)]
    assert [round(x, 4) for x in got] == [5.341, 1.8961, 0.0036]
    assert safe([-10.0, -200.0]) == pytest.approx(-0.8128, abs=5e-5)


def test_the_same_share_as_half_the_squared_coefficient_of_variation():
    """GE(2) = Var / (2 mu^2), and its textbook split is
       between = 1/2 sum s_g ((mu_g/mu)^2 - 1),
       within  = sum s_g (mu_g/mu)^2 GE2_g.
    The factor 1 / (2 mu^2) is in both parts, so the share is the
    variance's - which is why that index was not built beside it."""
    rng = np.random.default_rng(3)
    v = rng.lognormal(3, 0.7, 90)
    g = rng.integers(0, 3, 90)
    mu = v.mean()
    b = 0.5 * sum(np.mean(g == j) * ((v[g == j].mean() / mu) ** 2 - 1)
                  for j in range(3))
    w = sum(np.mean(g == j) * (v[g == j].mean() / mu) ** 2
            * v[g == j].var() / (2 * v[g == j].mean() ** 2)
            for j in range(3))
    assert b + w == pytest.approx(v.var() / (2 * mu ** 2), rel=1e-12)
    res, _ = _one_place(v, g)
    assert res["Varsh_v_90"][0] == pytest.approx(b / (b + w), rel=1e-11)


def test_it_holds_where_the_mean_is_huge_and_the_spread_small():
    """Incomes near a hundred million with a spread of a few hundred:
    V/W - mu^2 on the raw values is the difference of two numbers of
    1e16 that agree to eleven digits. On z it is not.

    BROKEN WITH: the sums built from the raw values - the split is
    then wrong in the third digit or worse."""
    rng = np.random.default_rng(9)
    v = 1e8 + rng.normal(0, 300, 400)
    g = rng.integers(0, 2, 400)
    v[g == 1] += 150.0
    between = sum(np.mean(g == j) * (v[g == j].mean() - v.mean()) ** 2
                  for j in (0, 1))
    res, _ = _one_place(v, g)
    assert res["Varb_v_400"][0] == pytest.approx(between, rel=1e-8)
    assert res["Varb_v_400"][0] + res["Varw_v_400"][0] == \
        pytest.approx(v.var(), rel=1e-8)


# ======================================= the rules of the split apply
def test_the_minimum_group_size_empties_it_and_the_default_is_thirty():
    """R-20's other half. 40 people in one group and 20 in the other:
    empty at the default, reported at a minimum of 20."""
    rng = np.random.default_rng(5)
    v = rng.normal(0, 10, 60)
    g = np.array([0] * 40 + [1] * 20)
    dflt, said = _one_place(v, g, min_group=None)
    assert np.isnan(dflt["Varb_v_60"][0]) and np.isnan(dflt["Varw_v_60"][0])
    assert np.isnan(dflt["Varsh_v_60"][0])
    assert dflt["Ng_v_60"][0] == 2 and dflt["NgMin_v_60"][0] == 20
    assert "a group below 30 people" in said
    at20, _ = _one_place(v, g, min_group=20)
    assert np.isfinite(at20["Varsh_v_60"][0])


def test_one_group_present_is_absent_not_zero():
    x = np.array([0.0, 0.0, 0.0, 0.0, 3000.0, 3000.0, 3000.0, 3000.0])
    v = np.array([1.0, -2.0, 3.0, 5.0, 4.0, -4.0, 6.0, 9.0])
    g = np.array(["a", "a", "a", "a", "b", "b", "b", "b"], dtype=object)
    res, _ = _quiet(dispatch, "stats", x + 50, np.full(8, 50.0),
                    unit_size=100, k_values=[4], values={"v": v},
                    stats={"v": ["var"]}, decompose_by={"g": g},
                    min_group=0)
    assert (np.asarray(res["Ng_v_4"]) == 1).all()
    for c in ("Varb_v_4", "Varw_v_4", "Varsh_v_4"):
        assert np.isnan(np.asarray(res[c], float)).all(), c
    # the statistic itself is there: it needs no group
    assert np.isfinite(np.asarray(res["Var_v_4"], float)).all()


@pytest.mark.parametrize("value", [7.0, -7.0, 0.0, 1e9])
def test_no_variance_at_all_is_zero_with_an_empty_share(value):
    """Everybody the same: between and within are 0, and 0/0 is not a
    share - the rule MLD has had since 1.57, asked here of z, so it
    does not depend on the unit."""
    res, _ = _one_place([value] * 6, ["a", "a", "a", "b", "b", "b"])
    assert res["Varb_v_6"][0] == 0.0 and res["Varw_v_6"][0] == 0.0
    assert np.isnan(res["Varsh_v_6"][0])


@pytest.mark.parametrize("unit", [1.0, 1e-9, 1e9])
def test_equal_within_the_neighbourhood_but_not_in_the_field(unit):
    """The same rule where it bites: two far places, each all of one
    value, so the FIELD has a spread and each neighbourhood has none
    - whatever unit the field is in, because the question is asked of
    z. (And 0.1 is not a number a computer holds exactly, so the sums
    do carry rounding.)"""
    x = np.array([0.0] * 4 + [5000.0] * 4) + 50
    v = np.array([0.1] * 4 + [-0.3] * 4) * unit
    g = np.array(["a", "b"] * 4, dtype=object)
    res, _ = _quiet(dispatch, "stats", x, np.full(8, 50.0),
                    unit_size=100, k_values=[4], values={"v": v},
                    stats={"v": ["var"]}, decompose_by={"g": g},
                    min_group=0)
    assert (np.asarray(res["Varb_v_4"]) == 0).all()
    assert (np.asarray(res["Varw_v_4"]) == 0).all()
    assert np.isnan(np.asarray(res["Varsh_v_4"], float)).all()


def test_rows_without_a_group_are_left_out_of_the_split_only():
    """NgN_ below Nv_, and b + w is the variance of the people the
    split covers."""
    v = np.array([-1.0, 3.0, 4.0, 4.0, 50.0])
    g = np.array(["A", "A", "B", "B", None], dtype=object)
    res, said = _one_place(v, g)
    assert res["Nv_v_5"][0] == 5 and res["NgN_v_5"][0] == 4
    assert res["Varb_v_5"][0] == pytest.approx(2.25, rel=1e-12)
    assert res["Varw_v_5"][0] == pytest.approx(2.0, rel=1e-12)
    assert res["Var_v_5"][0] == pytest.approx(v.var(ddof=1), rel=1e-12)
    assert "have a value of 'v' but no 'g'" in said


# ================================================ nothing else moves
def test_mld_and_theil_are_what_they_were(town):
    """The same run with and without the variance asked for: every
    column the first had is in the second, to the last bit."""
    x, y, g, net, w = town
    inc = np.abs(net) + 1.0
    kw = dict(unit_size=100, weight=w, k_values=[100, 500],
              values={"inc": inc}, decompose_by={"g": g}, min_group=0)
    before, _ = _quiet(dispatch, "stats", x, y,
                       stats={"inc": ["mld", "theil"]}, **kw)
    after, _ = _quiet(dispatch, "stats", x, y,
                      stats={"inc": ["mld", "theil", "var"]}, **kw)
    for c in before:
        assert np.array_equal(np.asarray(before[c], float),
                              np.asarray(after[c], float),
                              equal_nan=True), c
    new = sorted(set(after) - set(before))
    assert new == sorted(
        [f"Var_inc_{k}" for k in (100, 500)]
        + [f"Var{p}_inc_{k}" for p in "b w sh".split() for k in (100, 500)])
    assert not [c for c in before if c.startswith("Var")]


def test_the_columns_are_predicted_before_the_run():
    """The doors list a run's columns before reading the data, from
    the function the engine names them with."""
    rng = np.random.default_rng(2)
    n = 60
    want = ["mean", "var", "mld"]
    res, _ = _quiet(dispatch, "stats", rng.uniform(0, 500, n),
                    rng.uniform(0, 500, n), unit_size=100,
                    k_values=[20], r_values=[300.5],
                    values={"inc": rng.lognormal(3, 0.4, n)},
                    stats={"inc": want},
                    decompose_by={"g": rng.integers(0, 2, n)})
    pred = predict_result_fields("stats", "20", "300.5", "", [], ["inc"],
                                 want, False, False, decomposing=True)
    assert set(res) == set(pred)
    assert {"Varb_inc_20", "Varw_inc_20", "Varsh_inc_r300_5"} <= set(pred)
    # and in the order: the two older indices first
    names = D.column_names(["inc"], ["20"], want)
    assert names.index("MLDb_inc_20") < names.index("Varb_inc_20")


def test_the_variance_alone_is_enough_for_a_split():
    """A grouping field with only the variance ticked was refused:
    "a decomposition needs MLD or Theil"."""
    res, _ = _one_place([-1.0, 3.0, 4.0, 4.0], ["A", "A", "B", "B"],
                        stats=("var",))
    assert "Varsh_v_4" in res and "MLDsh_v_4" not in res
    with pytest.raises(ValueError,
                       match="needs MLD, Theil or the variance"):
        _one_place([-1.0, 3.0, 4.0, 4.0], ["A", "A", "B", "B"],
                   stats=("mean", "sd"))


def test_each_field_is_split_by_what_was_asked_of_it():
    """407's rule, with three indices: the field with debt gets the
    variance and is NOT held to MLD's domain because its neighbour
    asked for MLD."""
    n = 6
    res, _ = _quiet(dispatch, "stats", np.full(n, 50.0), np.full(n, 50.0),
                    unit_size=100, k_values=[n],
                    values={"net": np.array([-5.0, 3, 4, 4, 9, -1]),
                            "inc": np.array([1.0, 3, 4, 4, 9, 2])},
                    stats={"net": ["var"], "inc": ["mld"]},
                    decompose_by={"g": np.array([0, 0, 0, 1, 1, 1])},
                    min_group=0)
    assert "Varsh_net_6" in res and "MLDsh_inc_6" in res
    assert "MLDsh_net_6" not in res and "Varsh_inc_6" not in res


def test_the_columns_say_what_they_are():
    ctx = dict(fields=["net"], split_by="cob", min_group=30.0)
    b = describe("Varb_net_400", **ctx)
    assert "BETWEEN the groups of cob" in b and "N - 1" in b
    assert "WITHIN the groups of cob" in describe("Varw_net_400", **ctx)
    sh = describe("Varsh_net_r500", **ctx)
    assert "eta squared" in sh and "0 to 1" in sh
    # emptied by the minimum group rule, and said so like the others
    assert "30" in sh


# ================================== the three refusals name what works
@pytest.mark.parametrize("check, values", [
    (check_mld_input, [5.0, 0.0, 3.0]),
    (check_mld_input, [5.0, -2.0, 3.0]),
    (check_theil_input, [5.0, -2.0, 3.0]),
    (check_gini_input, [5.0, -2.0, 3.0]),
], ids=["MLD, a zero", "MLD, a debt", "Theil, a debt", "Gini, a debt"])
def test_a_refusal_names_what_does_work(check, values):
    """Each ended at "use a non-negative variable" - for a net income
    no way on at all. BROKEN WITH: SIGNED_VALUES left off any one."""
    with pytest.raises(ValueError) as stop:
        check(np.array(values), "'net'")
    said = str(stop.value)
    assert SIGNED_VALUES.strip() in said
    assert "the variance can be split between and within groups" in said


def test_the_refusal_reaches_the_user_through_the_engine():
    """Asked for MLD on a field with a debt, through the way in every
    door uses."""
    with pytest.raises(ValueError) as stop:
        _one_place([-1.0, 3.0, 4.0, 4.0], ["A", "A", "B", "B"],
                   stats=("mld",))
    assert "MLD (mean log deviation) is not defined" in str(stop.value)
    assert "the variance" in str(stop.value)
