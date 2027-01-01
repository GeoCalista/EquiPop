# -*- coding: utf-8 -*-
"""BACKLOG 563: the R door, first slice - counts and shares.

The R package in r/ moves a data frame in and the answer out; what it
DECIDES is in equipop/r_bridge.py, and that is what is tested here, on
every machine, with no R. (The R half is tested in R, by the `R door`
job of the automatic tests: r/tests/testthat.)

Four questions:

  THE SAME NUMBERS AS STATA?  The R function is the Stata command
      `equipop` under another roof - same arguments, same defaults,
      same columns. So the Stata command is run through its stand-in
      and counts() on the same data, and every column is compared.
  THE SAME ARGUMENTS?  Every option of the Stata command is either an
      argument of the R door or is named in NOT_YET, and R refuses it
      by name. A new Stata option fails here until somebody decides
      what R does with it.
  DO THE TWO HALVES FIT?  The R files are read as text: the function's
      arguments are the Python half's, and both state one contract.
  ARE REFUSALS SENTENCES?  In the R door's words, returned and never
      raised, and decided before anything is computed.
"""
from __future__ import annotations

import contextlib
import inspect
import io
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from equipop import r_bridge as RB

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stata_sim as SS                                       # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATA = SS.STATA
R_DIR = os.path.join(ROOT, "r")


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def _stata(df, **kw):
    """`equipop` as the ado calls its Python; the dataset afterwards."""
    ns, st = SS.start(df.assign(__touse=1.0))
    SS.run_block(SS.blocks(os.path.join(STATA, "equipop.ado"))[0], ns)
    args = dict(x="X_local", y="Y_local", treat="", k="", r="",
                unit=100.0, weight="", selfpot=1.0, touse="__touse",
                prefix="", project="", epsg=0, treatmode="", missing="",
                decay="", halflife=0.0, halflifevar="", bins=10,
                overshoot="", originrule="", calibration="",
                unit_was_set=0, replace="")
    args.update(kw)
    with contextlib.redirect_stdout(io.StringIO()):
        ns["_equipop_machine1"](**args)
    assert not st.err, st.err
    return st.df


def _same(got, want, name):
    a = np.asarray(got, float)
    b = np.asarray(want, float)
    assert a.shape == b.shape, name
    assert np.array_equal(np.isnan(a), np.isnan(b)), \
        f"{name}: missing in different rows"
    # one engine, one route into it: the numbers are the same numbers,
    # not merely close ones
    assert np.allclose(a, b, rtol=1e-12, atol=0, equal_nan=True), \
        f"{name}: R and Stata disagree, by up to " \
        f"{np.nanmax(np.abs(a - b)):g}"


@pytest.fixture(scope="module")
def people():
    return SS.load_test_data().astype(float)


# ---------------------------------------------- the same numbers as Stata
def test_individuals_k_and_radius_give_the_stata_commands_numbers(people):
    """One row a person, two groups, two k and a radius."""
    want = _stata(people, treat="LowEdu HighEdu", k="25 100", r="500")
    ans = RB.counts(people, x="X_local", y="Y_local",
                    treat=["LowEdu", "HighEdu"], k=[25, 100], r=[500],
                    existing=list(people.columns))
    assert ans["ok"], ans.get("refusal")
    new = ans["columns"]
    # the same columns in the same order: by kind, as Stata lists them
    assert list(new.columns) == [c for c in want.columns
                                 if c not in people.columns
                                 and c != "__touse"]
    assert list(new.columns)[:5] == ["N_25", "N_100", "N_r500",
                                     "Dist_25", "Dist_100"]
    assert len(new.columns) == 17
    for name in new.columns:
        _same(new[name], want[name], name)


def test_weighted_rows_and_flags_give_the_stata_commands_numbers(people):
    """Each row stands for ValCount people; the group is a 0/1 marker."""
    want = _stata(people, treat="HighEdu", k="500", weight="ValCount",
                  treatmode="flags")
    ans = RB.counts(people, x="X_local", y="Y_local", treat="HighEdu",
                    k=500, pop="ValCount", treatmode="flags")
    assert ans["ok"], ans.get("refusal")
    for name in ("N_500", "Dist_500", "T_HighEdu_500", "R_HighEdu_500"):
        _same(ans["columns"][name], want[name], name)


def test_declared_missing_codes_give_the_stata_commands_numbers(people):
    """A code for 'not known' still counts as a person and gets its
    own answers; it contributes nothing of its own (BACKLOG 168)."""
    coded = people.copy()
    coded.loc[coded.index % 7 == 0, "HighEdu"] = -99.0
    want = _stata(coded, treat="HighEdu", k="50", missing="-99")
    ans = RB.counts(coded, x="X_local", y="Y_local", treat="HighEdu",
                    k=[50], missing=[-99])
    assert ans["ok"], ans.get("refusal")
    assert any("matched a declared missing code" in m
               for m in ans["messages"])
    for name in ans["columns"].columns:
        _same(ans["columns"][name], want[name], name)


def test_degrees_projected_give_the_stata_commands_numbers():
    rng = np.random.default_rng(563)
    towns = pd.DataFrame({
        "X_local": -2.60 + rng.random(400) * 0.08,     # Bristol
        "Y_local": 51.43 + rng.random(400) * 0.05,
        "pop": rng.integers(1, 60, 400).astype(float)})
    want = _stata(towns, k="200", weight="pop", project="project")
    ans = RB.counts(towns, x="X_local", y="Y_local", pop="pop", k=200,
                    project=True)
    assert ans["ok"], ans.get("refusal")
    assert ans["epsg"] == 32630 and "UTM" in ans["crs"]
    assert any(m.startswith("equipop: projected to ") for m in
               ans["messages"])
    for name in ("N_200", "Dist_200"):
        _same(ans["columns"][name], want[name], name)


# --------------------------------------------- the conformance reference
def test_the_r_door_is_judged_on_the_reference_town():
    """Gridby, the town every door is measured against. Counts and
    shares must agree on every row; the five columns of value
    statistics are NAMED as missing, so the half of the reference the
    R door does not answer yet is declared and cannot hide. When value
    statistics arrive this test asks for report["ok"]."""
    from equipop.datasets import load
    from equipop.doors import reference as R
    town = load("gridby")["people"]
    ans = RB.counts(town, x="x", y="y", pop="count_all",
                    treat="count_group", k=400, r=800)
    assert ans["ok"], ans.get("refusal")
    report = R.compare(town[["x", "y"]].join(ans["columns"]),
                       key="proportional")
    assert report["row_mismatch"] is None
    assert report["rows_compared"] == 2360
    assert report["columns_differing"] == {}, R.explain(report)
    assert sorted(report["missing_columns"]) == [
        "Gini_count_group_400", "Mean_count_group_400",
        "Med_count_group_400", "N_local", "Nv_count_group_400"]


# ------------------------------------------------- the same arguments
def _stata_options():
    """The options of `equipop`, from its syntax statement."""
    ado = _read("stata", "equipop.ado")
    start = ado.index("    syntax [fweight] [if] [in], X(varname numeric)")
    stop = ado.index("REPLACE]", start)
    text = ado[start:stop + len("REPLACE]")].split(",", 1)[1]
    names = re.findall(r"\b([A-Za-z]+)(?:\(|\b)", re.sub(
        r"\([^()]*\)", "()", text.replace("///", " ")))
    return {n.lower() for n in names if n.lower() not in ("string",)}


def _r_arguments():
    """The arguments of the R function, from its file."""
    src = _read("r", "R", "equipop.R")
    head = re.search(r"^equipop <- function\((.*?)\)\s*\{", src,
                     re.S | re.M).group(1)
    return [a.split("=")[0].strip() for a in head.replace("\n", " ")
            .split(",")]


def test_every_stata_option_is_an_r_argument_or_named_as_not_yet():
    stata = _stata_options()
    assert {"x", "y", "treat", "k", "r", "decay", "originrule",
            "replace"} <= stata, "the syntax statement was not read"
    python = set(inspect.signature(RB.counts).parameters) \
        - {"frame", "existing"}
    assert not python & set(RB.NOT_YET)
    assert stata == python | set(RB.NOT_YET), (
        "the Stata command and the R door no longer list the same "
        "options. In Stata only: "
        f"{sorted(stata - python - set(RB.NOT_YET))}; in R only: "
        f"{sorted((python | set(RB.NOT_YET)) - stata)}. An option new "
        "in Stata becomes an R argument, or goes into NOT_YET in "
        "equipop/r_bridge.py.")


def test_the_r_function_has_the_python_halfs_arguments_and_documents_them():
    r_args = _r_arguments()
    assert r_args[0] == "data" and r_args[-1] == "..."
    python = [p for p in inspect.signature(RB.counts).parameters
              if p not in ("frame", "existing")]
    assert sorted(r_args[1:-1]) == sorted(python)
    src = _read("r", "R", "equipop.R")
    documented = set()
    for line in re.findall(r"^#' @param ([\w,.]+) ", src, re.M):
        documented |= set(line.split(","))
    assert documented == set(r_args), \
        "an argument of equipop() has no @param line, or a line has no " \
        "argument"
    rd = _read("r", "man", "equipop.Rd")
    for arg in r_args[1:-1]:
        assert re.search(r"\\item\{[^}]*\b%s\b[^}]*\}" % arg, rd), (
            f"{arg} is not in r/man/equipop.Rd: run "
            "roxygen2::roxygenise('r') after changing the comments")


def test_both_halves_state_one_contract():
    stated = re.search(r"^\.eqp_contract <- (\d+)L$",
                       _read("r", "R", "zzz.R"), re.M)
    assert stated, "r/R/zzz.R no longer states its contract"
    assert int(stated.group(1)) == RB.CONTRACT


def test_the_r_package_carries_the_engines_version():
    version = re.search(r'^version\s*=\s*"([^"]+)"',
                        _read("pyproject.toml"), re.M).group(1)
    stated = re.search(r"^Version:\s*(\S+)$", _read("r", "DESCRIPTION"),
                       re.M).group(1)
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    try:
        import bump_version
    finally:
        sys.path.pop(0)
    # THROUGH THE TOOL'S OWN CONVERSION (BACKLOG 564, review of
    # 1.71.0.dev8). In a downloaded try build pyproject says
    # 1.71.0.dev8+g4220cfb and the R package 1.71.0.9008, on purpose;
    # comparing the two texts failed there and passed in a checkout.
    assert stated == bump_version.r_version(version)
    assert any(e[0] == "r/DESCRIPTION" for e in bump_version.DECLARATIONS)


def test_the_r_package_names_the_maintainer_pyproject_names():
    """R will not install a package whose DESCRIPTION names no
    maintainer with an address. John, 31 December 2026: the same one
    as pyproject.toml. One person, one address, in two files - so the
    two are compared, and a change to one fails here until the other
    follows. (The values are kept out of the message on purpose.)"""
    import tomllib
    with open(os.path.join(ROOT, "pyproject.toml"), "rb") as f:
        who = tomllib.load(f)["project"]["maintainers"][0]
    described = _read("r", "DESCRIPTION")
    person = re.search(r'person\("([^"]+)",\s*"([^"]+)",\s*role = '
                       r'c\(([^)]*)\),\s*email = "([^"]+)"\)',
                       described, re.S)
    assert person, "r/DESCRIPTION no longer names a person with an address"
    assert '"cre"' in person.group(3), "nobody has the maintainer role"
    assert f"{person.group(1)} {person.group(2)}" == who["name"]
    assert person.group(4) == who["email"], \
        "r/DESCRIPTION and pyproject.toml name different addresses"


def test_a_try_build_gets_a_version_r_can_read(tmp_path):
    """A try version (1.71.0.dev7+g3fa21c9) is not a version to R,
    which reads numbers and dots only. The R package of a try build is
    named after the release it leads to, as the try build is, with R's
    own mark for work in progress."""
    import shutil
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    try:
        import bump_version
    finally:
        sys.path.pop(0)
    assert bump_version.r_version("1.71.0") == "1.71.0"
    assert bump_version.r_version("1.71.0.dev7+g3fa21c9") == "1.71.0.9007"

    # and the tool writes that, into a copy: the checkout is not touched
    for rel in sorted({e[0] for e in bump_version.DECLARATIONS}
                      | set(bump_version.FILENAMES)):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(os.path.join(ROOT, rel), tmp_path / rel)
    shutil.copytree(os.path.join(ROOT, "tools"), tmp_path / "tools")
    done = subprocess.run(
        [sys.executable, str(tmp_path / "tools" / "bump_version.py"),
         "1.71.0.dev7+g3fa21c9", "--try"],
        capture_output=True, text=True, cwd=str(tmp_path))
    assert done.returncode == 0, done.stdout + done.stderr
    text = (tmp_path / "r" / "DESCRIPTION").read_text(encoding="utf-8")
    assert re.search(r"^Version: 1\.71\.0\.9007$", text, re.M)
    assert 'version = "1.71.0.dev7+g3fa21c9"' in \
        (tmp_path / "pyproject.toml").read_text(encoding="utf-8")


# ------------------------------------------------ refusals are sentences
FRAME = pd.DataFrame({"X": [0.0, 100.0, 200.0, 300.0],
                      "Y": [0.0, 0.0, 100.0, 100.0],
                      "pop": [10.0, 20.0, 30.0, 40.0],
                      "minority": [1.0, 5.0, 0.0, 8.0]})


@pytest.mark.parametrize("kw, words", [
    (dict(), "Give k, r or both"),
    (dict(k=[25.5]), "whole numbers above 0"),
    (dict(k=[0]), "whole numbers above 0"),
    (dict(k=["many"]), "This is not one: many"),
    (dict(k=[True]), "whole numbers above 0"),
    (dict(r=[-5]), "radius in metres"),
    (dict(r=[float("nan")]), "radius in metres"),
    (dict(k=[25], unit=0), "unit is the cell size"),
    (dict(k=[25], unit=[100, 250]), "unit is the cell size"),
    (dict(k=[25], epsg=32633), "needs project = TRUE"),
    (dict(k=[25], project=True, epsg=1.5), "epsg is the number"),
    (dict(k=[25], treatmode="shares"), 'must be "counts" or "flags"'),
    (dict(k=[25], missing=["none"]), "missing is one or more numbers"),
    (dict(k=[25], treat=["nobody"]), "Not in the data: nobody."),
    (dict(k=[25], pop="people"), "Not in the data: people."),
    (dict(k=[25], treat=[7]), "treat is one or more column names"),
    # BACKLOG 564: numbers are numbers. A text that LOOKS like one is
    # refused, not read - a door that reads text as a number is how a
    # label became a k.
    (dict(k=["25"]), "This is not one: 25"),
    (dict(k="25"), "This is not one: 25"),
    (dict(r=["200"]), "radius in metres"),
    (dict(k=[25], unit="250"), "unit is the cell size"),
    (dict(k=[25], missing=["-99"]), "This is not one: -99"),
    (dict(k=[25], project=True, epsg="32633"), "epsg is the number"),
    # ... and a number that is not finite is not a number of anything
    (dict(k=[float("inf")]), "whole numbers above 0"),
    (dict(k=[25], unit=float("nan")), "unit is the cell size"),
    (dict(k=[25], project=True, epsg=float("inf")), "epsg is the number"),
    (dict(k=[25], project=True, epsg=float("nan")), "epsg is the number"),
    (dict(k=[25], missing=[float("inf")]), "missing is one or more"),
])
def test_what_cannot_be_a_run_is_a_sentence_in_rs_words(kw, words):
    ans = RB.counts(FRAME, x="X", y="Y", **kw)
    assert ans["ok"] is False
    assert words in ans["refusal"], ans["refusal"]
    # the R door writes an argument as R does: k = 25, never k() or -k-
    assert not re.search(r"\b\w+\(\)|-\w+-", ans["refusal"]), \
        ans["refusal"]
    assert "Traceback" not in ans["refusal"]


def test_a_refused_run_has_computed_nothing(monkeypatch):
    """PREFLIGHT, the Stata command's rule since 1.38: a name that
    would be overwritten stops the run BEFORE the engine is reached."""
    from equipop import stata_bridge

    def never(*a, **k):
        raise AssertionError("the engine was reached")
    monkeypatch.setattr(stata_bridge, "dispatch", never)
    ans = RB.counts(FRAME, x="X", y="Y", pop="pop", treat="minority",
                    k=[25], r=[500],
                    existing=list(FRAME.columns) + ["N_25",
                                                    "T_minority_r500"])
    assert ans["ok"] is False
    assert "already has N_25, T_minority_r500" in ans["refusal"]
    assert "replace = TRUE" in ans["refusal"]


def test_replace_goes_through_and_says_what_it_overwrote():
    ans = RB.counts(FRAME, x="X", y="Y", pop="pop", k=[25],
                    replace=True,
                    existing=list(FRAME.columns) + ["N_25", "Dist_25"])
    assert ans["ok"] and ans["overwritten"] == ["N_25", "Dist_25"]
    fresh = RB.counts(FRAME, x="X", y="Y", pop="pop", k=[25],
                      existing=list(FRAME.columns))
    assert fresh["ok"] and fresh["overwritten"] == []


def test_an_argument_not_in_the_r_door_yet_has_a_sentence():
    for name in RB.NOT_YET:
        said = RB.not_yet(name)
        assert said.startswith(f"{name} is not in the R door yet.")
        assert "Stata" in said


# ------------------------------------- BACKLOG 564: names never cross
@pytest.mark.parametrize("name, value", [
    ("k", {"7": 15}), ("r", {"1": 200}), ("missing", {"10": 999}),
    ("treat", {"group": "minority"}), ("x", {"east": "X"}),
    ("pop", {"people": "pop"}), ("unit", {"cell": 100}),
    ("epsg", {"zone": 32633}), ("existing", {"N_25": "N_25"}),
])
def test_a_mapping_where_a_value_belongs_is_refused(name, value):
    """Review of 1.71.0.dev8, R1. reticulate hands a NAMED R vector
    over as a dict, and the readers took a dict's KEYS: k = c("7" =
    15) ran as k = 7, and missing = c("10" = 999) blanked every 10.
    The R function strips names now; this is the other half, so that
    one forgotten line in R is a sentence here and not a wrong run."""
    kw = dict(x="X", y="Y", pop="pop", k=[25])
    kw[name] = value
    ans = RB.counts(FRAME, **kw)
    assert ans["ok"] is False
    assert f"{name} arrived with names attached" in ans["refusal"]


def test_every_argument_crosses_without_its_names():
    """The R half of the same promise, read as text: every argument
    handed to the Python half goes through plain(), which strips
    names. A new argument cannot be added without it."""
    src = _read("r", "R", "equipop.R")
    assert "plain <- function(value) if (is.null(value)) NULL else " \
           "unname(value)" in src
    call = re.search(r"answer <- bridge\(\)\$counts\(\n(.*?)\)\n\n", src,
                     re.S).group(1)
    sent = dict(re.findall(r"^\s+(\w+) = (.+?),?$", call, re.M))
    python = list(inspect.signature(RB.counts).parameters)
    assert sorted(sent) == sorted(python)
    for name in python:
        if name != "frame":
            assert "plain(" in sent[name], f"{name} crosses with its names"


def test_a_radius_is_looked_for_under_the_name_it_will_be_written_as():
    """R2. The clash check asked for radii through `:g`, six
    significant digits, so r = 100.000001 was looked for as N_r100
    and refused as overwriting a column it would never have written."""
    from equipop.labels import radius_suffix
    there = list(FRAME.columns) + ["N_r100"]
    ans = RB.counts(FRAME, x="X", y="Y", pop="pop", r=[100.000001],
                    existing=there)
    assert ans["ok"], ans.get("refusal")
    assert list(ans["columns"].columns) == ["N_r100_000001"]
    # the true clash is still caught, and before the run
    no = RB.counts(FRAME, x="X", y="Y", pop="pop", r=[100.000001],
                   existing=there + ["N_r100_000001"])
    assert not no["ok"] and "already has N_r100_000001" in no["refusal"]
    for radius in (100.5, 1234567.25, 0.25):
        name = "N_" + radius_suffix(radius)
        ans = RB.counts(FRAME, x="X", y="Y", pop="pop", r=[radius])
        assert list(ans["columns"].columns) == [name]
        no = RB.counts(FRAME, x="X", y="Y", pop="pop", r=[radius],
                       existing=[name])
        assert not no["ok"] and f"already has {name}" in no["refusal"]


def test_a_projection_that_is_not_a_utm_zone_is_refused_in_words():
    """R2. project = TRUE projects to a UTM zone on WGS 84 and to
    nothing else; the help said 'a projected coordinate system'."""
    lonlat = pd.DataFrame({"X": [17.6, 17.7], "Y": [59.8, 59.9]})
    ans = RB.counts(lonlat, x="X", y="Y", k=[1], project=True, epsg=3006)
    assert ans["ok"] is False
    assert "EPSG:3006 is not a WGS84 UTM zone" in ans["refusal"]
    assert "Traceback" not in ans["refusal"]
    help_text = _read("r", "R", "equipop.R")
    assert "32601 to 32660 north" in help_text
    assert "32701 to 32760 south" in help_text


def test_a_library_that_will_not_load_is_a_sentence(tmp_path):
    """R2. With SciPy unable to load, a run ended in a Python
    traceback inside R. It is the doctor's subject, so the run says
    so and names the doctor."""
    (tmp_path / "scipy").mkdir()
    (tmp_path / "scipy" / "__init__.py").write_text(
        'raise ImportError("masked for a test")\n', encoding="utf-8")
    code = ("import pandas as pd\n"
            "from equipop import r_bridge as RB\n"
            "a = RB.counts(pd.DataFrame({'X': [0., 100.], 'Y': [0., 0.]}),"
            " x='X', y='Y', k=[1])\n"
            "print(a['ok']); print(a.get('refusal'))\n")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(tmp_path), ROOT] + ([env["PYTHONPATH"]]
                                 if env.get("PYTHONPATH") else []))
    out = subprocess.run([sys.executable, "-c", code], cwd=str(tmp_path),
                         env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-600:]
    first, rest = out.stdout.split("\n", 1)
    assert first == "False"
    assert "cannot load a library it needs" in rest
    assert "equipop_doctor()" in rest


def test_the_doctor_answers_can_machine_1_run_as_data(monkeypatch):
    """R2. The R door writes its own verdict, and drew it from the
    door contract alone: SciPy BROKEN in the report, 'The R door can
    run' on the last line. One answer now, asked for by both."""
    from equipop import doctor
    got = doctor.required_libraries()
    assert [g[0] for g in got] == list(doctor.REQUIRED)
    assert all(g[1] == "ok" for g in got), got

    real = doctor._probe
    monkeypatch.setattr(doctor, "_probe", lambda name: (
        ("BROKEN", "masked for a test", "") if name == "scipy"
        else real(name)))
    assert [(g[0], g[1]) for g in doctor.required_libraries()] == [
        ("numpy", "ok"), ("pandas", "ok"), ("scipy", "BROKEN")]
    # the printed report draws its verdict from the same answer
    assert not any("machine 1 can run" in ln for ln in doctor.report())
    # and the R doctor asks it
    asked = _read("r", "R", "doctor.R")
    assert 'import("equipop.doctor")$required_libraries()' in asked
    assert "ok <- fits && length(unloadable) == 0L" in asked


# ------------------------------------------------------ what comes back
def test_a_row_without_a_coordinate_gets_no_number_and_the_rest_theirs():
    whole = RB.counts(FRAME.drop(index=1), x="X", y="Y", pop="pop",
                      k=[25])
    holed = FRAME.copy()
    holed.loc[1, "X"] = np.nan
    ans = RB.counts(holed, x="X", y="Y", pop="pop", k=[25])
    assert ans["ok"] and len(ans["columns"]) == 4
    assert ans["columns"].loc[1].isna().all()
    for name in ("N_25", "Dist_25"):
        _same(ans["columns"][name].drop(index=1),
              whole["columns"][name], name)


def test_one_row_and_one_k_are_still_a_table_and_a_list():
    """reticulate hands R's vector of length one over as a single
    number, so both shapes must be taken."""
    one = pd.DataFrame({"X": [0.0], "Y": [0.0], "pop": [50.0]})
    for k in (25, 25.0, [25], [25.0]):
        ans = RB.counts(one, x="X", y="Y", pop="pop", k=k)
        assert ans["ok"], ans.get("refusal")
        assert list(ans["columns"]["N_25"]) == [25.0]


def test_the_run_note_states_the_rules_nobody_typed():
    """The overshoot rule and the origin rule moved every k-based
    number once (1.30, 1.47). The R door has no argument for them yet,
    so the note must say which were in force - by value, not 'default'
    (BACKLOG 99, 293)."""
    from equipop.overshoot import DEFAULT as over
    from equipop.selfrule import DEFAULT as origin
    ans = RB.counts(FRAME, x="X", y="Y", pop="pop", k=[25])
    note = "\n".join(ans["record"])
    assert f"overshoot_mode = {over}" in note
    assert f"self_rule = {origin}" in note
    assert "unit_size = 100" in note and "k_values = [25]" in note
    assert ans["engine"] in note


def test_degrees_are_warned_about_in_rs_words_and_stata_keeps_its_own():
    from equipop.stata_bridge import degrees_warning
    lonlat = pd.DataFrame({"X": [-2.60, -2.59, -2.58],
                           "Y": [51.45, 51.45, 51.46]})
    ans = RB.counts(lonlat, x="X", y="Y", k=[2])
    said = " ".join(ans["messages"])
    assert "x and y look like longitude and latitude" in said
    assert "Add project = TRUE to project to UTM first" in said
    stata = degrees_warning(lonlat["X"].to_numpy(), lonlat["Y"].to_numpy())
    assert "x() and y() look like" in stata
    assert "Add the option -project- to project" in stata


def test_the_cell_size_advice_speaks_r():
    from equipop import unitsize
    assert "r" in unitsize.RUN_ADVICE_DOORS
    town = pd.DataFrame({"X": np.repeat(np.arange(40) * 100.0, 40),
                         "Y": np.tile(np.arange(40) * 100.0, 40),
                         "pop": 3.0})
    ans = RB.counts(town, x="X", y="Y", pop="pop", k=[400])
    advice = " ".join(ans["advice"])
    assert "unit was not given" in advice
    assert "set unit yourself" in advice
    assert "unit()" not in advice
    # a size the user chose is theirs: nothing is said about coarser ones
    chosen = RB.counts(town, x="X", y="Y", pop="pop", k=[400], unit=100)
    assert "unit was not given" not in " ".join(chosen["advice"])


def test_the_bridge_loads_where_the_heavy_libraries_do_not():
    """The door must be able to SAY that numpy is broken, so importing
    its Python half may not need numpy."""
    code = ("import sys, equipop.r_bridge; "
            "print(sorted(m for m in ('numpy', 'pandas', 'scipy', "
            "'pyproj') if m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                         capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_the_source_archive_carries_the_r_door():
    """MANIFEST.in: 'the doors that pip cannot deliver' ride in the
    source archive, and so do the tests - which read r/. Without the
    line, the archive ships tests that cannot run (the gap 1.18.0
    closed for the toolbox and for Stata)."""
    lines = [ln.strip() for ln in _read("MANIFEST.in").splitlines()]
    assert "graft r" in lines


def test_the_automatic_tests_run_the_r_half():
    """The R files are tested in R, by a job of their own. Without it
    this file would be the only guard, and it cannot see R."""
    yml = _read(".github", "workflows", "tests.yml")
    assert "EQUIPOP_R_MUST_RUN" in yml, (
        "the R door job, or its rule that a skipped test is a failure, "
        "has gone from tests.yml")
    assert "EQUIPOP_R_MUST_RUN" in _read("r", "tests", "testthat",
                                         "helper-engine.R")


# ------------------------------------------------ R's own missing value
# BACKLOG 566. R's NA for a number is a NaN with a mark of its own (the
# payload 1954) and its "quiet" bit off. It crosses into Python bit for
# bit, and NumPy's nanmin and nanmax do not skip it: on the machine
# this was found on, (1, NA, 10) gave a smallest value of 10. Found by
# following R-77's own advice in a real R - d$pop[d$pop == 999] <- NA -
# which printed "RuntimeWarning: All-NaN slice encountered" into the R
# console. What NumPy does with such a value differs by processor, so
# these tests look at what the DOOR hands on, not at NumPy.
R_NA = 0x7FF00000000007A2
PLAIN_NAN = int(np.array([np.nan]).view(np.uint64)[0])


def _with_r_na(values, at):
    a = np.array(values, dtype=float)
    a.view(np.uint64)[at] = R_NA
    return a


def test_r_s_missing_value_is_made_an_ordinary_one_at_the_door():
    """BROKEN WITH: _column returning frame[name].to_numpy(float) as
    it stands, which is what the door did."""
    frame = pd.DataFrame({"pop": _with_r_na([1.0, 0.0, 10.0], 1)})
    assert int(frame["pop"].to_numpy().view(np.uint64)[1]) == R_NA, \
        "the test's own value did not reach the frame bit for bit"
    got = RB._column(frame, "pop")
    assert int(got.view(np.uint64)[1]) == PLAIN_NAN
    assert got[0] == 1.0 and np.isnan(got[1]) and got[2] == 10.0
    assert np.nanmin(got) == 1.0 and np.nanmax(got) == 10.0
    # the user's data frame is not touched
    assert int(frame["pop"].to_numpy().view(np.uint64)[1]) == R_NA


@pytest.mark.parametrize("column", ["X", "Y", "pop", "g"])
def test_nothing_behind_the_door_meets_r_s_kind(column, monkeypatch):
    """Every column the door reads, with R's NA in it: what reaches the
    engine holds the ordinary kind only."""
    import equipop.stata_bridge as SB
    seen = {}
    real = SB.dispatch

    def spy(engine, x, y, **kw):
        seen.update(X=x, Y=y, pop=kw["weight"], g=kw["treat"]["g"])
        return real(engine, x, y, **kw)

    monkeypatch.setattr(SB, "dispatch", spy)
    data = {"X": [5000.0, 5100.0, 5200.0], "Y": [4000.0] * 3,
            "pop": [10.0] * 3, "g": [1.0, 2.0, 3.0]}
    data[column] = _with_r_na(data[column], 2)
    ans = RB.counts(pd.DataFrame(data), x="X", y="Y", pop="pop",
                    treat="g", k=[15])
    assert ans["ok"], ans.get("refusal")
    assert set(seen) == {"X", "Y", "pop", "g"}
    for name, a in seen.items():
        bits = np.asarray(a, dtype=float).view(np.uint64)
        assert R_NA not in bits.tolist(), f"R's NA reached the engine in {name}"
    assert np.isnan(seen[column][2])


def test_a_population_blanked_in_r_gives_the_numbers_and_no_stray_words():
    """R-77's advice, followed: populations (NA, 10), k = 5. The first
    place holds nobody and takes its five from the second. And nothing
    is printed about an "All-NaN slice", which is what an R user saw.
    """
    import warnings
    frame = pd.DataFrame({"X": [5000.0, 5100.0], "Y": [4000.0, 4000.0],
                          "pop": _with_r_na([0.0, 10.0], 0),
                          "g": [1.0, 1.0]})
    with warnings.catch_warnings(record=True) as heard:
        warnings.simplefilter("always")
        ans = RB.counts(frame, x="X", y="Y", pop="pop", treat="g", k=[5])
    assert ans["ok"], ans.get("refusal")
    assert ans["columns"]["N_5"].tolist() == [5.0, 5.0]
    assert not [w for w in heard if "All-NaN" in str(w.message)]
