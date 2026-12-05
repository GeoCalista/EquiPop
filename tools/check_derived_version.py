#!/usr/bin/env python
"""
check_derived_version.py - do the files made from the version say it?
(BACKLOG 545)

A try build stamps its own version into the checkout (bump_version.py
--try); the Stata help files and the citation table are then made from
it again (make_sthlp.py, make_citations.py). This checks that they say
the version given - the external reviews of 1.69.0.dev7 and dev9 found
them saying the last release inside a try build.

    python tools/check_derived_version.py 1.69.0.dev9+g9f0a43e
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def stale(version: str, root: Path = ROOT) -> list[str]:
    """The derived files that do not say `version`."""
    bad = [p.name for p in sorted((root / "stata").glob("*.sthlp"))
           if f"version {version}" not in p.read_text(encoding="utf-8")]
    table = root / "equipop" / "tables" / "citations.json"
    cite = json.loads(table.read_text(encoding="utf-8"))
    if version not in json.dumps(cite):
        bad.append(table.name)
    return bad


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    bad = stale(argv[0])
    if bad:
        print("These files are made from the version, and do not say "
              f"{argv[0]}: {', '.join(bad)}. Run tools/make_sthlp.py and "
              "tools/make_citations.py after the version is stamped.",
              file=sys.stderr)
        return 1
    print(f"[derived] the Stata help files and the citation table say "
          f"{argv[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
