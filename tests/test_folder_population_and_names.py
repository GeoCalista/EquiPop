# -*- coding: utf-8 -*-
"""BACKLOG 567 (review of 1.71.0.dev8, its D1): asking for the
reference population as a group changed the population, and a measure
named like one of the loader's own columns took that column's place.

What the review found, run here before anything was changed.

ON THE PROJECT'S OWN WORLDPOP FIXTURES, unit 1,000 m, EPSG:32735:
    no group asked for:      91,254.7361 people in 3,162 cells,
                             median Dist_100 945.04 m;
    groups=["f_15_2020"]:    267,632 "people" in the same cells,
                             median Dist_100 586.14 m.
folder_to_cells set the group's column to 1.0 when the group WAS the
weight - and then handed that same column on as the population.
People became pixels.

ON TWO POINTS of population (10, 20) with a second cohort (1, 2):
    the total went from 30 to 2;
    the second cohort's cell sums were (1, 2) or (0.1, 0.1) by the
        ORDER of the two names;
    a name given twice was divided twice: (0.1, 0.1).

IN THE NAMES: a raster called gx.tif put every one of 87,604 points
at one longitude; lon.tif was loaded and then gone; a composed
measure called gx or lon did the same; and one called _x, named as a
group, had the coordinates divided by the population - 216,327 cells
where there are 3,162.

The review gave the test to write first, and it is the first one
here: the cells, the population, N_100 and Dist_100 the same with and
without the group.
"""
from __future__ import annotations

import contextlib
import io
import os
import tempfile

import numpy as np
import pandas as pd
import pytest

rasterio = pytest.importorskip("rasterio")

from equipop import rasterfolder as RF                       # noqa: E402
from equipop.cells import ENGINE_COLUMNS                     # noqa: E402
from equipop.fastcounts import run_knn_counts                # noqa: E402
from equipop.rasterfolder import (NOT_MEASUREMENTS,          # noqa: E402
                                  folder_to_cells, load_folder,
                                  load_points, refuse_loader_names)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures", "worldpop")
REAL = "bdi_f_15_2020_CN_100m_R2025A_v1.tif"


def _hush(fn, *a, **kw):
    heard = io.StringIO()
    with contextlib.redirect_stdout(heard):
        out = fn(*a, **kw)
    return out, heard.getvalue()


def _fixtures(**kw):
    (cd, man), said = _hush(folder_to_cells, FIX, unit_size=1000.0,
                            epsg=32735, **kw)
    return cd, man, said


def _two(**kw):
    """Two points half a degree apart: populations (10, 20) as the
    cohort f_15_2020, and a second cohort m_15_2020 of (1, 2)."""
    table = pd.DataFrame({"lon": [29.0, 29.5], "lat": [-3.0, -3.0],
                          "f_15_2020": [10.0, 20.0],
                          "m_15_2020": [1.0, 2.0]})
    (cd, man), said = _hush(folder_to_cells, None, points=table,
                            points_crs="EPSG:4326", unit_size=1000.0,
                            epsg=32735, **kw)
    return cd, man, said


def _by_cell(cd, values):
    """Values in the order west to east, so a test can say (10, 20)."""
    order = np.argsort(np.asarray(cd.E, float))
    return np.asarray(values, float)[order].tolist()


# =================================== the test the review asked for
def test_the_population_is_the_same_with_and_without_the_group():
    """BROKEN WITH: `pts[gname] = 1.0` written into the table the
    population is read from, as it was - 267,632 "people" then, and a
    median Dist_100 of 586 m."""
    plain, _, _ = _fixtures()
    asked, _, said = _fixtures(groups=["f_15_2020"])

    # the cells
    assert len(asked) == len(plain) == 3162
    assert np.array_equal(np.asarray(asked.E), np.asarray(plain.E))
    assert np.array_equal(np.asarray(asked.N), np.asarray(plain.N))
    # the population, cell by cell and to the last digit
    assert np.array_equal(np.asarray(asked.n, float),
                          np.asarray(plain.n, float))
    assert float(np.asarray(asked.n, float).sum()) == \
        pytest.approx(91254.7361, abs=1e-3)
    # the neighbourhoods
    a, _ = _hush(run_knn_counts, asked, k_values=[100], report=False)
    p, _ = _hush(run_knn_counts, plain, k_values=[100], report=False)
    for col in ("N_100", "Dist_100"):
        assert np.array_equal(a[col].to_numpy(), p[col].to_numpy(),
                              equal_nan=True), col
    assert float(np.nanmedian(a["Dist_100"])) == \
        pytest.approx(945.04, abs=0.01)
    # and the group is what 356 said it is: the whole population
    assert np.allclose(asked.binary_sums["f_15_2020"],
                       np.asarray(asked.n, float))
    assert "IS the reference population" in said


# ========================================= by hand, on two points
def test_two_points_by_hand():
    """Populations (10, 20), a second cohort (1, 2), k = 15,
    proportional. The west point takes its 10 and 5 of the other's
    20: T = 1 + 5/20 x 2 = 1.5. The east point takes 15 of its own
    20: T = 15/20 x 2 = 1.5. R = 1.5 / 15 = 0.1 at both."""
    cd, _, _ = _two(weight="f_15_2020", groups=["m_15_2020"])
    assert _by_cell(cd, cd.n) == [10.0, 20.0]
    assert _by_cell(cd, cd.binary_sums["m_15_2020"]) == [1.0, 2.0]
    res, _ = _hush(run_knn_counts, cd, k_values=[15], report=False)
    assert res["N_15"].tolist() == [15.0, 15.0]
    assert np.allclose(res["T_m_15_2020_15"], [1.5, 1.5])
    assert np.allclose(res["R_m_15_2020_15"], [0.1, 0.1])


@pytest.mark.parametrize("groups", [
    ["f_15_2020"],
    ["f_15_2020", "m_15_2020"],
    ["m_15_2020", "f_15_2020"],
], ids=["alone", "named first", "named second"])
def test_the_population_named_as_a_group_stays_thirty_people(groups):
    """BROKEN WITH: the share written into the population's own
    column. The total was 2 in all three; and named FIRST the second
    cohort came out right, named SECOND as (0.1, 0.1)."""
    cd, _, _ = _two(weight="f_15_2020", groups=groups)
    assert _by_cell(cd, cd.n) == [10.0, 20.0]
    assert _by_cell(cd, cd.binary_sums["f_15_2020"]) == [10.0, 20.0]
    if "m_15_2020" in groups:
        assert _by_cell(cd, cd.binary_sums["m_15_2020"]) == [1.0, 2.0]


def test_the_order_of_the_groups_moves_nothing():
    """T_15 of the second cohort was 3 or 0.2 by the order of the two
    names. It is 1.5, whichever comes first."""
    seen = []
    for groups in (["f_15_2020", "m_15_2020"],
                   ["m_15_2020", "f_15_2020"]):
        cd, _, _ = _two(weight="f_15_2020", groups=groups)
        res, _ = _hush(run_knn_counts, cd, k_values=[15], report=False)
        seen.append({c: res[c].tolist() for c in sorted(res.columns)
                     if c.startswith(("N_15", "T_", "R_", "Dist_"))})
    assert seen[0] == seen[1]
    assert np.allclose(seen[0]["T_m_15_2020_15"], [1.5, 1.5])
    assert np.allclose(seen[0]["T_f_15_2020_15"], [15.0, 15.0])
    assert np.allclose(seen[0]["R_f_15_2020_15"], [1.0, 1.0])


def test_a_group_named_twice_is_counted_once_and_said():
    """John, 1 January 2027: counted once, with a note.

    Two things keep it so, and either alone gives the right numbers.
    The share is made from the folder's own column, which is no longer
    written back to - so there is nothing to divide a second time. And
    the list is gone through once per name. BROKEN WITH: the list used
    as it came (the note is then said twice); and with the share
    written back into the folder's table as well, the second time
    round divides it again: (0.1, 0.1), as before."""
    once, _, _ = _two(weight="f_15_2020", groups=["m_15_2020"])
    twice, _, said = _two(weight="f_15_2020",
                          groups=["m_15_2020", "m_15_2020"])
    assert list(twice.binary_sums) == ["m_15_2020"]
    assert _by_cell(twice, twice.binary_sums["m_15_2020"]) == [1.0, 2.0]
    assert np.array_equal(twice.binary_sums["m_15_2020"],
                          once.binary_sums["m_15_2020"])
    assert said.count("group 'm_15_2020' was named 2 times; it is "
                      "counted once") == 1
    # and nothing is said when nothing was repeated
    _, _, quiet = _two(weight="f_15_2020", groups=["m_15_2020"])
    assert "counted once" not in quiet


def test_one_name_given_as_a_word_is_one_group():
    """groups="m_15_2020", without the brackets. It was gone through
    letter by letter and refused as "this folder does not have 'm'".
    """
    word, _, _ = _two(weight="f_15_2020", groups="m_15_2020")
    listed, _, _ = _two(weight="f_15_2020", groups=["m_15_2020"])
    assert list(word.binary_sums) == ["m_15_2020"]
    assert np.array_equal(word.binary_sums["m_15_2020"],
                          listed.binary_sums["m_15_2020"])


def test_a_population_that_is_a_sum_keeps_its_parts_as_groups():
    """weight='sexes' is f + m: (11, 22). One of its parts named as a
    group is that part, (10, 20) - not the whole, and the whole is
    still 33."""
    cd, man, said = _two(weight="sexes", groups=["f_15_2020"])
    assert _by_cell(cd, cd.n) == [11.0, 22.0]
    assert _by_cell(cd, cd.binary_sums["f_15_2020"]) == [10.0, 20.0]
    assert "IS the reference population" not in said
    # the record of the run names it as before
    assert man["weight_column"] == "_people"
    assert man["reference_population"]["columns"] == \
        ["f_15_2020", "m_15_2020"]


# ========================= the folder's table is not written into
def test_a_measure_called__people_is_not_taken_for_the_sum():
    """The summed population was written into the table as a column
    called _people. A measure of that name was written over, and named
    as a group it was taken for the population itself. Composed here
    as the second cohort, (1, 2): that is what the group holds.

    BROKEN WITH: `pts["_people"] = _row_sum(...)`, as it was."""
    cd, _, said = _two(weight="sexes", groups=["_people"],
                       compose={"_people": ["m_15_2020"]})
    assert _by_cell(cd, cd.n) == [11.0, 22.0]
    assert _by_cell(cd, cd.binary_sums["_people"]) == [1.0, 2.0]
    assert "IS the reference population" not in said


@pytest.mark.parametrize("name", ["_x", "_y", "_w"])
def test_a_measure_named_like_the_engine_s_columns_moves_no_cell(name):
    """565 left this here: the projected coordinates were written
    into the folder's table as _x and _y, over a measure of that
    name. They are not written there at all now."""
    plain, _, _ = _fixtures()
    with_it, _, _ = _fixtures(compose={name: ["f_15_2020"]},
                              weight="f_15_2020")
    assert len(with_it) == len(plain)
    assert np.array_equal(np.asarray(with_it.E), np.asarray(plain.E))
    assert np.array_equal(np.asarray(with_it.N), np.asarray(plain.N))
    assert np.array_equal(np.asarray(with_it.n, float),
                          np.asarray(plain.n, float))


@pytest.mark.parametrize("name", list(ENGINE_COLUMNS))
def test_a_group_named_like_the_engine_s_columns_is_refused(name):
    """As a GROUP such a name would share the table the cells are
    built from. Run here before: a group called _x had the coordinates
    divided by the population, and 3,162 cells became 216,327.
    Refused by 565's guard, in 565's words."""
    with pytest.raises(ValueError) as stop:
        _fixtures(compose={name: ["f_15_2020"]}, weight="f_15_2020",
                  groups=[name])
    said = str(stop.value)
    assert f"a column called '{name}' cannot be used as a group" in said
    assert "Rename the column" in said


# ================================== the loader's own column names
@pytest.fixture(scope="module")
def real():
    with rasterio.open(os.path.join(FIX, REAL)) as r:
        return r.read(1).astype("float64"), dict(r.profile)


def _folder(prof, named):
    d = tempfile.mkdtemp()
    for name, arr in named.items():
        with rasterio.open(os.path.join(d, name), "w", **prof) as w:
            w.write(arr.astype(prof["dtype"]), 1)
    return d


@pytest.mark.parametrize("name", list(NOT_MEASUREMENTS))
def test_a_raster_named_like_a_loader_column_is_refused(name, real):
    """BROKEN WITH: the check taken out of load_folder. gx.tif then
    puts all 87,604 points at longitude 29.8587, and lon.tif is read
    and lost."""
    arr, prof = real
    d = _folder(prof, {REAL: arr, f"{name}.tif": arr})
    with pytest.raises(ValueError) as stop:
        _hush(load_folder, d)
    said = str(stop.value)
    assert f"the raster '{name}.tif' would make a column called " \
           f"'{name}'" in said
    assert f"'{name}_' would do" in said
    assert "The names the loader keeps are gx, gy, iso3, lon, lat" in said


def test_the_points_are_where_they_were(real):
    """What the refusal is for, as numbers: with a raster beside the
    real one under an ORDINARY name, no point moves."""
    arr, prof = real
    (alone, _), _ = _hush(load_folder, _folder(prof, {REAL: arr}))
    (beside, _), _ = _hush(load_folder,
                           _folder(prof, {REAL: arr, "gx_.tif": arr}))
    assert len(beside) == len(alone) == 87604
    assert np.array_equal(beside["lon"].to_numpy(),
                          alone["lon"].to_numpy())
    assert np.array_equal(beside["lat"].to_numpy(),
                          alone["lat"].to_numpy())
    assert "gx_" in beside.columns


def test_a_label_given_by_hand_is_checked_too(real):
    """labels={stem: name} is the other way a column gets its name."""
    arr, prof = real
    d = _folder(prof, {REAL: arr, "extra.tif": arr})
    with pytest.raises(ValueError, match="would make a column called 'gy'"):
        _hush(load_folder, d, labels={"extra": "gy"})


@pytest.mark.parametrize("name", list(NOT_MEASUREMENTS))
def test_a_composed_measure_named_like_a_loader_column_is_refused(name):
    """From a folder and from a point table: apply_compose serves
    both. On a point table compose={"lon": ...} replaced the
    coordinates themselves with a sum of people."""
    with pytest.raises(ValueError) as stop:
        _hush(load_folder, FIX, compose={name: ["f_15_2020"]})
    assert f"the composed measure '{name}' would make a column " \
           f"called '{name}'" in str(stop.value)
    table = pd.DataFrame({"lon": [29.0, 29.5], "lat": [-3.0, -3.0],
                          "f_15_2020": [10.0, 20.0]})
    with pytest.raises(ValueError, match="the composed measure"):
        _hush(load_points, table, crs="EPSG:4326",
              compose={name: ["f_15_2020"]})


@pytest.mark.parametrize("name", ["gx_", "GX", "longitude", "pop",
                                  "x", "_gx"])
def test_only_those_names(name):
    """Not a rule about short names or about anything that looks like
    a coordinate: the five names, exactly."""
    refuse_loader_names(name, "a test")
    (pts, _), _ = _hush(load_folder, FIX, compose={name: ["f_15_2020"]})
    assert name in pts.columns


def test_the_sentence_knows_every_name_the_loader_keeps():
    """The refusal says what each kept column IS. A name added to the
    list and not to the sentence would be a KeyError in front of the
    user."""
    assert set(RF._OWN_NAMES) == set(NOT_MEASUREMENTS)
    for name in NOT_MEASUREMENTS:
        with pytest.raises(ValueError, match="keeps that name"):
            refuse_loader_names(name, "a test")
