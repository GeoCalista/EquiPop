# -*- coding: utf-8 -*-
"""BACKLOG 566 (review of 1.71.0.dev8, B2): what counts as a possible
input no longer depends on the engine, or on whether a population was
named. And R-77: a declared missing code is not taken out of the
population, and the run says so when the population holds one.

What the review found, run here before anything was changed, on two
places 100 m apart:

  counts (-9, 1), NO population, k = 2: T = -8 and R = -4 at both
      places. With a population of ones the same data was refused.
  counts (-9, 1), population (10, 20), k = 15: refused by the radial
      engine; the friction engine gave T = (-8.75, 0.75).
  flags (2, 0), the same population: refused by the radial engine;
      friction gave R = 1.333.
  population (10, -1), k = 5: refused by counts and by value
      statistics; friction gave N = (5, 5).
  counts (5, 1), no population: refused by counts; friction gave
      T = 6 in N = 2.
  population (999, 10), missing 999, k = 100: N = 100. The code was
      declared, the population still counted as 999, and nothing said
      so.

What is tested:

  THE SAME REFUSAL IN EVERY ENGINE that counts people: the radial
      engine, friction and slope. The same sentence, word for word.
  WITH AND WITHOUT A POPULATION: what is impossible with a population
      of ones is impossible with none.
  THE DECLARED CODES ARE TAKEN OUT FIRST, and only then is anything
      judged: a declared -9 is "not known", not a negative count.
  WHAT IS LEGITIMATE STILL RUNS, everywhere: a ratio above one (R-13),
      a missing population (nobody, and still an origin), a value with
      a sign.
  R-77: the population is not blanked by a missing code, the run says
      so once, in every door, and the two sentences that used to send
      people to missing() for the population now say what works.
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
from equipop.cells import (BLANK_THE_POPULATION, build_cells,
                           note_codes_in_population)
from equipop.doors import help as door_help
from equipop.stata_bridge import (dispatch, knn_to_rows,
                                  validate_treatment, validate_weight)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stata_sim as SS                                       # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# two places, 100 m apart
X = np.array([5000.0, 5100.0])
Y = np.array([4000.0, 4000.0])

COUNTING = ["counts", "friction", "slope"]      # engines that count
RAN_HERE = ["counts", "friction"]               # slope wants a terrain
NOTE = "declared as a missing code"


def _run(engine, **kw):
    """(result, what was said). The engine's voice is its stdout."""
    heard = io.StringIO()
    with contextlib.redirect_stdout(heard):
        out = dispatch(engine, X, Y, unit_size=100.0, **kw)
    return out, heard.getvalue()


def _refusal(engine, **kw):
    with pytest.raises(ValueError) as stop:
        _run(engine, **kw)
    return str(stop.value)


# what cannot be true, as (label, arguments, words of the refusal)
IMPOSSIBLE = [
    ("a negative count, with a population",
     dict(treat={"g": np.array([-9.0, 1.0])},
          weight=np.array([10.0, 20.0]), treat_are_counts=True,
          k_values=[15]),
     "a number of people cannot be negative"),
    ("a negative count, with no population",
     dict(treat={"g": np.array([-9.0, 1.0])}, treat_are_counts=True,
          k_values=[2]),
     "a number of people cannot be negative"),
    ("a flag outside 0 to 1",
     dict(treat={"g": np.array([2.0, 0.0])},
          weight=np.array([10.0, 20.0]), treat_are_counts=False,
          k_values=[15]),
     "holds 0 or 1"),
    ("a negative population",
     dict(weight=np.array([10.0, -1.0]), k_values=[5]),
     "cannot be grown against a negative one"),
    ("counts of people with no population",
     dict(treat={"g": np.array([5.0, 1.0])}, treat_are_counts=True,
          k_values=[2]),
     "no population was given"),
]


# ------------------------------------------- the same in every engine
@pytest.mark.parametrize("engine", COUNTING)
@pytest.mark.parametrize("label, kw, words",
                         IMPOSSIBLE, ids=[c[0] for c in IMPOSSIBLE])
def test_what_cannot_be_true_is_refused_by_every_engine(engine, label,
                                                        kw, words):
    """BROKEN WITH: the two checks taken out of dispatch's effort
    branch (friction and slope then run all five), or the negative
    check put back below the 'no population' branch (the second case
    then runs in every engine)."""
    said = _refusal(engine, **dict(kw))
    assert words in said, f"{engine}, {label}: {said[:200]}"


@pytest.mark.parametrize("label, kw, words",
                         IMPOSSIBLE, ids=[c[0] for c in IMPOSSIBLE])
def test_the_refusal_is_the_same_sentence_in_every_engine(label, kw,
                                                          words):
    """One rule, one voice. Two engines that refuse the same thing in
    different words are two rules waiting to drift apart."""
    said = {_refusal(engine, **dict(kw)) for engine in COUNTING}
    assert len(said) == 1, f"{label}: {len(said)} different sentences"


def test_the_reviews_first_case_by_its_numbers():
    """Counts (-9, 1), no population, k = 2 gave T = -8 and R = -4 at
    both places and no word. Minus eight people of two."""
    for engine in COUNTING:
        said = _refusal(engine, treat={"g": np.array([-9.0, 1.0])},
                        treat_are_counts=True, k_values=[2])
        assert "'g' goes down to -9" in said
        # and both ways on from here are named (BACKLOG 351)
        assert "missing(-9)" in said and "VALUE variable" in said


def test_the_check_itself_no_longer_asks_whether_a_population_came():
    """The function, without an engine around it. BROKEN WITH: the
    early return for 'no population' standing above the negative
    check, as it did."""
    for weight in (None, np.ones(2), np.array([10.0, 20.0])):
        with pytest.raises(ValueError, match="cannot be negative"):
            validate_treatment({"g": np.array([-9.0, 1.0])}, weight,
                               True, say=lambda *_: None)
    # and what was allowed without a population still is: values
    # between 0 and 1 are the same sum under both readings
    validate_treatment({"g": np.array([0.5, 1.0])}, None, True)
    validate_treatment({"g": np.array([0.0, 1.0])}, None, False)


# ---------------------------------- with and without a population
@pytest.mark.parametrize("engine", RAN_HERE)
def test_a_population_of_ones_and_no_population_are_the_same_run(engine):
    """No population means every row is one person. So a run with none
    and a run with a column of ones are the same run - in what they
    give, and (the tests above) in what they refuse."""
    kw = dict(treat={"g": np.array([1.0, 0.0])}, treat_are_counts=True,
              k_values=[2])
    none, _ = _run(engine, **kw)
    ones, _ = _run(engine, weight=np.ones(2), **kw)
    for col in ("N_2", "T_g_2", "R_g_2"):
        assert np.allclose(none[col], ones[col]), col
    # by hand: two people, one of them in the group
    assert none["N_2"].tolist() == [2.0, 2.0]
    assert none["T_g_2"].tolist() == [1.0, 1.0]
    assert none["R_g_2"].tolist() == [0.5, 0.5]


# ------------------------------------- the codes come out first
@pytest.mark.parametrize("engine", RAN_HERE)
def test_a_declared_code_is_not_judged_as_a_number(engine):
    """Counts (-9, 1) with -9 DECLARED: the first place's group is not
    known, which is not the same as minus nine people. It runs.

    By hand, populations (10, 20), k = 15, proportional:
      place 1 takes its own 10 and 5 of the other's 20. Its own group
        is unknown, so T = 5/20 x 1 = 0.25, over the 5 people whose
        group is known: R = 0.05.
      place 2 takes 15 of its own 20: T = 15/20 x 1 = 0.75, R = 0.05.
    """
    out, _ = _run(engine, treat={"g": np.array([-9.0, 1.0])},
                  weight=np.array([10.0, 20.0]), treat_are_counts=True,
                  k_values=[15], missing_codes=[-9])
    assert out["N_15"].tolist() == [15.0, 15.0]
    assert np.allclose(out["T_g_15"], [0.25, 0.75])
    assert np.allclose(out["R_g_15"], [0.05, 0.05])


@pytest.mark.parametrize("engine", RAN_HERE)
def test_a_declared_code_with_no_population(engine):
    """The same with no population, k = 2: one person of unknown group
    and one in it. T = 1 at both places, over the ONE person whose
    group is known: R = 1 (R-10 - the share divides by the observed)."""
    out, _ = _run(engine, treat={"g": np.array([-9.0, 1.0])},
                  treat_are_counts=True, k_values=[2],
                  missing_codes=[-9])
    assert out["N_2"].tolist() == [2.0, 2.0]
    assert np.allclose(out["T_g_2"], [1.0, 1.0])
    assert np.allclose(out["R_g_2"], [1.0, 1.0])


# --------------------------------- what is legitimate still runs
@pytest.mark.parametrize("engine", RAN_HERE)
def test_a_ratio_above_one_still_runs_and_is_said(engine):
    """R-13, John: "we should be able to have ratios on the basis of
    say 77/66 and not only 55/66". Economically active PERSONS per
    HOUSEHOLD passes one as soon as a household holds two workers.

    By hand, households (66, 60), active (77, 30), k = 66:
      place 1 holds 66 itself: T = 77, R = 77/66.
      place 2 takes its 60 and 6 of the other's 66:
        T = 30 + 6/66 x 77 = 37, R = 37/66.
    """
    out, said = _run(engine, treat={"g": np.array([77.0, 30.0])},
                     weight=np.array([66.0, 60.0]),
                     treat_are_counts=True, k_values=[66])
    assert np.allclose(out["T_g_66"], [77.0, 37.0])
    assert np.allclose(out["R_g_66"], [77.0 / 66.0, 37.0 / 66.0])
    assert said.count("exceeds the reference population") == 1, \
        "the note that a group is larger than its population is the " \
        "radial engine's since BACKLOG 328, and now every engine's"


@pytest.mark.parametrize("engine", RAN_HERE)
def test_a_missing_population_is_nobody_and_still_an_origin(engine):
    """John's rule since 1.22.2, and the reason R-77 can tell people
    to blank a coded population: the row holds nobody, is nobody's
    neighbour, and still gets its own results.

    By hand, populations (missing, 20), group (missing, 2), k = 15:
    each place takes 15 of the second place's 20, so N = 15,
    T = 15/20 x 2 = 1.5 and R = 0.1 - at BOTH places."""
    out, _ = _run(engine, treat={"g": np.array([np.nan, 2.0])},
                  weight=np.array([np.nan, 20.0]),
                  treat_are_counts=True, k_values=[15])
    assert out["N_15"].tolist() == [15.0, 15.0]
    assert np.allclose(out["T_g_15"], [1.5, 1.5])
    assert np.allclose(out["R_g_15"], [0.1, 0.1])


def test_a_value_may_have_a_sign():
    """A change is a MEASUREMENT (BACKLOG 351): value statistics takes
    it, weighted by the people. Populations (10, 30), change
    (-50, 20), k = 40: the mean is (-500 + 600) / 40 = 2.5 at both."""
    out, _ = _run("stats", weight=np.array([10.0, 30.0]),
                  k_values=[40], values={"chg": np.array([-50.0, 20.0])},
                  stats={"chg": ["mean"]})
    assert np.allclose(out["Mean_chg_40"], [2.5, 2.5])


# ==================================================== R-77, decision A
@pytest.mark.parametrize("engine", RAN_HERE)
def test_a_declared_code_is_not_taken_out_of_the_population(engine):
    """R-77. Populations (999, 10), missing 999 declared: the first
    place still holds 999 people, and every number is what it is with
    no code declared at all.

    BROKEN WITH: the codes applied to `weight` as they are to the
    groups - the first place then holds nobody, and N_100 falls from
    100 to the 10 people left."""
    kw = dict(treat={"g": np.array([1.0, 1.0])},
              weight=np.array([999.0, 10.0]), treat_are_counts=True,
              k_values=[100])
    coded, _ = _run(engine, missing_codes=[999], **kw)
    plain, _ = _run(engine, **kw)
    for col in ("N_100", "T_g_100", "R_g_100"):
        assert np.allclose(coded[col], plain[col]), col
    assert coded["N_100"].tolist() == [100.0, 100.0]


def test_the_case_the_decision_was_made_for():
    """A group that uses 1 for "not known", and households of one
    person. If the code reached the population every household of one
    would be emptied. Three places, one person each, k = 3: all three
    people are there."""
    heard = io.StringIO()
    with contextlib.redirect_stdout(heard):
        out = dispatch("counts", np.array([5000.0, 5100.0, 5200.0]),
                       np.full(3, 4000.0), unit_size=100.0,
                       treat={"g": np.array([1.0, 0.0, 0.0])},
                       weight=np.ones(3), treat_are_counts=True,
                       k_values=[3], missing_codes=[1])
    assert out["N_3"].tolist() == [3.0, 3.0, 3.0]
    # the group's 1 WAS a code: nobody is known to be in the group
    assert out["T_g_3"].tolist() == [0.0, 0.0, 0.0]
    assert heard.getvalue().count(NOTE) == 1


@pytest.mark.parametrize("engine", ["counts", "stats", "friction"])
def test_the_run_says_so_when_the_population_holds_a_declared_code(engine):
    """R-77's other half: nothing is changed, and it is SAID - once,
    with the number, how many rows, and what to do if it was meant.

    BROKEN WITH: the call in dispatch removed (silence), or codes also
    handed on to knn_to_rows (said twice by the counts engine)."""
    kw = dict(weight=np.array([999.0, 10.0]), k_values=[5],
              missing_codes=[999, -9])
    if engine == "stats":
        kw.update(values={"v": np.array([1.0, 2.0])},
                  stats={"v": ["mean"]})
    else:
        kw.update(treat={"g": np.array([1.0, 1.0])},
                  treat_are_counts=True)
    _, said = _run(engine, **kw)
    assert said.count(NOTE) == 1, f"{engine}: said {said.count(NOTE)} times"
    line = [ln for ln in said.splitlines() if NOTE in ln][0]
    assert "999 at 1 row(s)" in line
    assert "never out of the population" in line
    assert "before the run" in line
    assert "replace pop = . if pop == 999" in line          # Stata
    assert "d$pop[d$pop == 999] <- NA" in line              # R
    assert "still get their own results" in line


@pytest.mark.parametrize("weight, codes", [
    (np.array([998.0, 10.0]), [999]),       # the code is not there
    (np.array([0.0, 10.0]), [0]),           # 0 people is nobody already
    (np.array([999.0, 10.0]), None),        # nothing declared
    (None, [999]),                          # no population at all
])
def test_no_note_when_there_is_nothing_to_say(weight, codes):
    kw = dict(treat={"g": np.array([0.0, 1.0])}, treat_are_counts=True,
              k_values=[1], missing_codes=codes)
    if weight is not None:
        kw["weight"] = weight
    _, said = _run("counts", **kw)
    assert NOTE not in said


def test_the_note_counts_rows_and_lists_every_code():
    said = []
    n = note_codes_in_population(
        np.array([999.0, 999.0, 1.0, 5.0, np.nan]), [1, 999, -9, 0],
        say=said.append)
    assert n == 3
    assert len(said) == 1
    assert "1 at 1 row(s), 999 at 2 row(s)" in said[0]
    # the line to copy is filled in with a code that is THERE
    assert BLANK_THE_POPULATION.format(code="1") in said[0]


def test_the_stata_command_s_own_way_in_says_it_once():
    """-equipop- calls knn_to_rows itself and hands it the codes; the
    other doors go through dispatch, which does not. Either way: once.
    """
    said = []
    with contextlib.redirect_stdout(io.StringIO()):
        out = knn_to_rows(X, Y, [100], treat={"g": np.array([1.0, 1.0])},
                          weight=np.array([999.0, 10.0]),
                          unit_size=100.0, treat_are_counts=True,
                          missing_codes=[999], say=said.append)
    assert out["N_100"].tolist() == [100.0, 100.0]
    assert sum(NOTE in s for s in said) == 1


def test_the_r_door_hands_the_note_to_r():
    d = pd.DataFrame({"X": X, "Y": Y, "pop": [999.0, 10.0],
                      "g": [1.0, 1.0]})
    ans = RB.counts(d, x="X", y="Y", pop="pop", treat="g", k=[100],
                    missing=[999])
    assert ans["ok"], ans.get("refusal")
    assert ans["columns"]["N_100"].tolist() == [100.0, 100.0]
    assert sum(NOTE in m for m in ans["messages"]) == 1


def test_the_stata_command_shows_the_note_and_keeps_the_population():
    df = pd.DataFrame({"X_local": X, "Y_local": Y,
                       "pop": [999.0, 10.0], "g": [1.0, 1.0],
                       "__touse": 1.0})
    ns, st = SS.start(df)
    SS.run_block(SS.blocks(os.path.join(SS.STATA, "equipop.ado"))[0], ns)
    with contextlib.redirect_stdout(io.StringIO()) as heard:
        ns["_equipop_machine1"](
            x="X_local", y="Y_local", treat="g", k="100", r="",
            unit=100.0, weight="pop", selfpot=1.0, touse="__touse",
            prefix="", project="", epsg=0, treatmode="", missing="999",
            decay="", halflife=0.0, halflifevar="", bins=10,
            overshoot="", originrule="", calibration="",
            unit_was_set=1, replace="")
    shown = "\n".join(st.out) + heard.getvalue()
    assert shown.count(NOTE) == 1, shown[-600:]
    assert st.df["N_100"].tolist() == [100.0, 100.0]


def test_the_stata_effort_command_refuses_what_equipop_refuses():
    """The review: "a population of (10, -1) gives N = 9 on the effort
    path (equipop_run.ado)". It now stops as -equipop- does: Stata's
    error 198, the sentence, and no variable made."""
    df = pd.DataFrame({"X_local": X, "Y_local": Y, "pop": [10.0, -1.0],
                       "__touse": 1.0})
    ns, st = SS.start(df)
    SS.run_block(SS.blocks(os.path.join(SS.STATA,
                                        "equipop_run.ado"))[0], ns)
    with contextlib.redirect_stdout(io.StringIO()):
        with pytest.raises(SS.StataError) as stop:
            ns["_equipop_run"](engine="friction", xv="X_local",
                               yv="Y_local", ks="5", wv="pop",
                               touse="__touse", given="k weight")
    assert "198" in str(stop.value)
    assert any("cannot be grown against a negative one" in e
               for e in st.err), st.err
    assert list(st.df.columns) == list(df.columns), \
        "a variable was created by a run that stopped"


def test_the_python_door_says_it_and_keeps_the_population():
    """build_cells takes the codes too, and has always applied them to
    groups and values only."""
    df = pd.DataFrame({"e": X, "n": Y, "pop": [999.0, 10.0],
                       "g": [1.0, 999.0]})
    heard = io.StringIO()
    with contextlib.redirect_stdout(heard):
        cd = build_cells(df, "e", "n", unit_size=100.0,
                         binary_vars=["g"], weights="pop",
                         missing_codes=[999])
    assert heard.getvalue().count(NOTE) == 1
    assert sorted(np.asarray(cd.n, float).tolist()) == [10.0, 999.0]


# --------------------------------------------------- the two sentences
def test_a_negative_population_is_no_longer_sent_to_missing():
    """The refusal said "declare it with missing(-9) and those rows
    hold nobody". They did not: a missing code has never reached the
    population, so a user who did as told got the same refusal again.
    It names what works, with the line to type."""
    with pytest.raises(ValueError) as stop:
        validate_weight(np.array([-9.0, 10.0]))
    said = str(stop.value)
    assert "Declare it with" not in said
    assert "before the run" in said
    assert "replace pop = . if pop == -9" in said
    assert "d$pop[d$pop == -9] <- NA" in said
    assert "Declaring a missing code does not do this" in said
    # the second cause and its route are untouched (BACKLOG 351)
    assert "A CHANGE" in said and "values()" in said


def test_declaring_the_code_gets_the_sentence_that_says_it_does_not_help():
    """Populations (-9, 10) WITH missing(-9) declared - the user who
    followed the old advice. Refused, in every engine, by the sentence
    that says a code is not taken out of the population."""
    for engine in COUNTING:
        said = _refusal(engine, weight=np.array([-9.0, 10.0]),
                        k_values=[5], missing_codes=[-9])
        assert "never out of the population" in said, engine


def test_the_python_door_s_sentence_says_the_same():
    df = pd.DataFrame({"e": X, "n": Y, "pop": [-9.0, 10.0]})
    with pytest.raises(ValueError) as stop:
        build_cells(df, "e", "n", unit_size=100.0, weights="pop",
                    missing_codes=[-9])
    said = str(stop.value)
    assert "declare it as a missing code" not in said
    assert "before the run" in said
    assert "NOT applied to the population" in said


# ------------------------------------------------------ written down
def test_the_help_says_which_columns_a_code_is_taken_out_of():
    """One text, read by every door's help (doors/help.py)."""
    text = door_help.HELP["missingcodes"]
    assert "never out of the population" in text
    assert "before the run" in text


def test_the_stata_help_file_was_made_again():
    """tools/make_sthlp.py writes the help file from that text. A text
    changed and a help file not regenerated is the commonest way for
    the two to part."""
    sthlp = open(os.path.join(ROOT, "stata", "equipop.sthlp"),
                 encoding="utf-8").read()
    assert "never out of the population" in " ".join(sthlp.split())


def test_the_r_help_says_it():
    for name in (os.path.join("r", "R", "equipop.R"),
                 os.path.join("r", "man", "equipop.Rd")):
        text = " ".join(open(os.path.join(ROOT, name),
                             encoding="utf-8").read().split())
        assert "never out of" in text, name
