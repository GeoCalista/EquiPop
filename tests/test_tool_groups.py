"""
test_tool_groups.py - each tool sits in the same group in both GIS.

BACKLOG 517. John, 25 November 2026: arrange the tools in groups by
what they are for, in Pro and in QGIS alike - tool 0 at the top, then
Neighbourhoods, Statistics, Rasters and pixels, Demography, Finding
and fetching data, Simulation. equipop.doors.toolset.GROUPS is the
table; both doors write the words down (QGIS asks while it builds the
toolbox), so these tests are what keeps them the same.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from equipop.doors import toolset

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "qgis"))

GROUP_NAMES = {"", "A. Neighbourhoods", "B. Statistics",
               "C. Rasters and pixels", "D. Demography",
               "E. Finding and fetching data", "F. Simulation"}


def _qgis_algorithms():
    import qgis_stub
    qgis_stub.install()
    from equipop_qgis.provider import EquipopProvider
    prov = EquipopProvider()
    prov.loadAlgorithms()
    return {a.EQP_TOOL: a for a in prov.algorithms()}


def _pro_tools():
    import test_arcgis_continental as AC
    pyt = AC._pyt()
    return {c.__name__: c() for c in pyt.Toolbox().all_tools}


def test_the_table_covers_every_tool_and_only_john_s_groups():
    """BROKEN WITH: a new tool added to EXTENDED but not to GROUPS."""
    every = (set(toolset.STANDARD) | set(toolset.EXTENDED)
             | set(toolset.WITHHELD))
    assert set(toolset.GROUPS) == every
    assert not set(toolset.WITHHELD) & (set(toolset.STANDARD)
                                        | set(toolset.EXTENDED))
    assert set(toolset.GROUPS.values()) == GROUP_NAMES
    assert toolset.GROUPS["ShowTools"] == ""


def test_qgis_puts_each_tool_in_its_group():
    """BROKEN WITH: tool 3b's EQP_GROUP set to "Rasters" (a typo makes
    a seventh group with one tool in it)."""
    algs = _qgis_algorithms()
    assert set(algs) == set(toolset.GROUPS) - set(toolset.WITHHELD)
    for tool, alg in algs.items():
        want = toolset.GROUPS[tool]
        assert alg.group() == want, tool
        assert alg.groupId() == toolset.group_id(want), tool


def test_qgis_group_ids_are_plain_and_one_per_group():
    """QGIS keys a group by its id: two spellings of one id would make
    two folders, and one id for two names would merge them."""
    algs = _qgis_algorithms()
    seen = {}
    for alg in algs.values():
        gid = alg.groupId()
        assert gid == "" or (gid.isalnum() and gid.islower()), gid
        assert seen.setdefault(gid, alg.group()) == alg.group(), gid


def test_tool_0_is_at_the_top_in_both_doors():
    """BROKEN WITH: tool 0 given self.category = "Settings"."""
    assert _qgis_algorithms()["ShowTools"].group() == ""
    assert getattr(_pro_tools()["ShowTools"], "category", "") == ""


def test_pro_puts_each_tool_in_its_toolset():
    """BROKEN WITH: Assignment's category left out (tool 7 would sit
    at the top beside tool 0)."""
    tools = _pro_tools()
    assert set(tools) == (set(toolset.GROUPS) - {"SpatialDataFetch"}
                          - set(toolset.WITHHELD))
    for name, tool in tools.items():
        assert getattr(tool, "category", "") == toolset.GROUPS[name], name


def test_pro_toolsets_are_one_level():
    """Pro nests toolsets on a backslash; QGIS cannot nest at all, so
    neither door does."""
    for tool in _pro_tools().values():
        assert "\\" not in getattr(tool, "category", "")


@pytest.mark.parametrize("name, gid", [
    ("C. Rasters and pixels", "crastersandpixels"),
    ("E. Finding and fetching data", "efindingandfetchingdata"),
    ("", ""),
])
def test_group_id(name, gid):
    assert toolset.group_id(name) == gid


def test_the_letters_put_the_groups_in_john_s_order():
    """BACKLOG 520: both programs sort groups by name; the letters make
    that order A. Neighbourhoods, B. Statistics, ... F. Simulation.
    BROKEN WITH: the letters left off - Demography would come first."""
    named = sorted(set(toolset.GROUPS.values()) - {""})
    assert [g.split(". ", 1)[1] for g in named] == [
        "Neighbourhoods", "Statistics", "Rasters and pixels",
        "Demography", "Finding and fetching data", "Simulation"]


def test_a_withheld_tool_is_in_neither_toolbox_but_still_built():
    """John, 9 December 2026, of tool 3c (BACKLOG 548): "leave the 3c
    out for now". Neither door registers a WITHHELD tool, so neither
    toolbox lists it whatever tool 0 says; its class stays, so its
    own tests still run, and bringing it back is one line per door.

    BROKEN WITH: GridLayers() put back in the QGIS provider; and with
    GridLayers put back in the Pro toolbox's all_tools."""
    import importlib
    assert toolset.WITHHELD == ("GridLayers",)
    assert not set(toolset.WITHHELD) & set(_qgis_algorithms())
    assert not set(toolset.WITHHELD) & set(_pro_tools())
    import test_arcgis_continental as AC
    pyt = AC._pyt()
    for name in toolset.WITHHELD:
        assert hasattr(pyt, name), name
    assert importlib.import_module("equipop_qgis.alg_gridlayers").GridLayers
