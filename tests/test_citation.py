"""CITATION.cff must be valid CFF, not merely valid YAML.

BACKLOG 233. John edited this file in the GitHub browser - which is
the right way to add a paper and needs no tools - and the result
parsed as YAML while being INVALID CFF in two ways:

  type: presentation   is not in the CFF 1.2.0 enum at all
  conference: "..."    conference is an ENTITY, like location, and
                       cannot be a bare string

Neither shows up as an error anywhere. GitHub simply stops rendering
the "Cite this repository" button, and nobody notices until somebody
tries to cite the software. So the suite checks the schema, not just
the syntax.
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CFF = ROOT / "CITATION.cff"


def _text():
    return CFF.read_text(encoding="utf-8")


def test_the_file_is_there():
    assert CFF.exists(), "the citation file is how the software is cited"


def test_it_is_valid_yaml():
    yaml = pytest.importorskip("yaml")
    assert isinstance(yaml.safe_load(_text()), dict)


SCHEMA = ROOT / "tests" / "data" / "cff-1.2.0.schema.json"
# citation-file-format/citation-file-format, tag 1.2.0, schema.json,
# unchanged; source and licence in THIRD_PARTY_NOTICES.md.


def _cff_errors(data):
    """Every way `data` breaks the CFF 1.2.0 schema, one line each.

    Issue 60: this used to need cffconvert, which pins jsonschema<4 and
    is kept out of the test extra (BACKLOG 428), so the check skipped
    in every CI job. jsonschema itself comes with the test extra
    (through mcp), so the check now runs wherever the suite does.
    YAML reads an unquoted date as a date, the schema wants text: the
    data goes through JSON first, as it would leave GitHub.
    """
    import json
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    data = json.loads(json.dumps(data, default=str))
    validator = jsonschema.Draft7Validator(
        schema, format_checker=jsonschema.Draft7Validator.FORMAT_CHECKER)
    return [f"{'/'.join(map(str, e.path)) or '(top)'}: {e.message}"
            for e in validator.iter_errors(data)]


def test_it_is_valid_CFF_not_merely_valid_yaml():
    """The check that would have caught John's edit.

    BROKEN WITH: `type: presentation` on any reference."""
    yaml = pytest.importorskip("yaml")
    bad = _cff_errors(yaml.safe_load(_text()))
    assert not bad, "CITATION.cff breaks the CFF 1.2.0 schema:\n" + (
        "\n".join(bad))


def test_the_schema_check_finds_a_wrong_type_and_a_bare_conference():
    """A check that cannot fail proves nothing. Each fault of BACKLOG
    233, put back into a copy of the file, must be found."""
    yaml = pytest.importorskip("yaml")
    typed = yaml.safe_load(_text())
    typed["references"][0]["type"] = "presentation"
    assert any("presentation" in e for e in _cff_errors(typed))
    bare = yaml.safe_load(_text())
    bare["references"][0]["conference"] = "a conference as plain text"
    assert any(e.startswith("references/0/conference")
               for e in _cff_errors(bare))


def test_every_reference_type_is_in_the_schema():
    """Runs WITHOUT cffconvert, so it protects a bare install too.

    The enum is from CFF 1.2.0. 'presentation' is a natural word and
    is not in it; 'slides' and 'conference-paper' are.
    """
    yaml = pytest.importorskip("yaml")
    allowed = {
        "art", "article", "audiovisual", "bill", "blog", "book",
        "catalogue", "conference", "conference-paper", "data",
        "database", "dictionary", "edited-work", "encyclopedia",
        "film-broadcast", "generic", "government-document", "grant",
        "hearing", "historical-work", "legal-case", "legal-rule",
        "magazine-article", "manual", "map", "multimedia", "music",
        "newspaper-article", "pamphlet", "patent",
        "personal-communication", "proceedings", "report", "serial",
        "slides", "software", "software-code", "software-container",
        "software-executable", "software-virtual-machine",
        "sound-recording", "standard", "statute", "thesis",
        "unpublished", "video", "website",
    }
    d = yaml.safe_load(_text())
    bad = [(r.get("type"), r.get("title", "")[:50])
           for r in d.get("references", [])
           if r.get("type") not in allowed]
    assert not bad, f"reference types not in the CFF schema: {bad}"


def test_every_licence_is_one_the_schema_accepts():
    """Runs WITHOUT yaml or cffconvert - a regular expression - so it
    protects every install, including the release environment that
    lacked cffconvert for two releases.

    CFF 1.2.0 takes a licence only from ITS OWN snapshot of the SPDX
    list, which predates `CC-BY-3.0-IGO` - the World Population
    Prospects licence, added as `license:` in 1.60.2. The file then
    failed its schema, and test_it_is_valid_CFF_not_merely_valid_yaml,
    the check that says so, skipped wherever cffconvert was missing,
    which was everywhere the release was tested (BACKLOG 428). A
    licence the schema does not know goes in the entry's `notes`.

    BROKEN WITH: `license: CC-BY-3.0-IGO` restored on the WPP entry."""
    import re
    known = {"MIT", "Apache-2.0", "BSD-3-Clause", "CC-BY-4.0",
             "CC0-1.0", "GPL-3.0-only", "GPL-3.0-or-later"}
    found = re.findall(r"^\s*license:\s*\"?([^\s\"#]+)", _text(), re.M)
    assert found, "the software's own licence line is gone"
    bad = [lic for lic in found if lic not in known]
    assert not bad, (
        f"licence ids CFF 1.2.0 may not accept: {bad}. Put such a "
        "licence in the entry's notes, or check it with "
        "test_it_is_valid_CFF_not_merely_valid_yaml and add it to "
        "`known` here.")


def test_conference_and_institution_are_entities_not_strings():
    """CFF models an organisation as an object with a `name`."""
    yaml = pytest.importorskip("yaml")
    d = yaml.safe_load(_text())
    entries = list(d.get("references", []))
    pref = d.get("preferred-citation")
    if pref:
        entries.append(pref)
    for r in entries:
        for key in ("conference", "institution", "location", "publisher"):
            if key in r:
                assert isinstance(r[key], dict), (
                    f"{r.get('title', '?')[:40]}: {key} must be an "
                    f"object with a name, not {r[key]!r}")
                assert "name" in r[key]


def test_the_version_still_matches_the_package():
    """It is the eighth place a version lives. A browser edit is the
    easiest place to get it wrong, so say so loudly."""
    import re
    ver = re.search(r'^version\s*=\s*"([^"]+)"',
                    (ROOT / "pyproject.toml").read_text(encoding="utf-8"),
                    re.M).group(1)
    got = re.search(r"^version:\s*(\S+)", _text(), re.M)
    assert got, "CITATION.cff no longer declares a version"
    assert got.group(1) == ver, (
        f"CITATION.cff says {got.group(1)}, the package says {ver}. "
        "This line moves only when a release is cut - do not edit it "
        "by hand.")


def test_the_software_report_is_still_the_preferred_citation():
    yaml = pytest.importorskip("yaml")
    pref = yaml.safe_load(_text()).get("preferred-citation")
    assert pref and pref["year"] == 2014, (
        "the 2014 report is what people should cite for the software; "
        "it does not move with the version")
