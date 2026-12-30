"""Every ac marker names an acceptance criterion or business rule that exists in REQ-004."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
REQUIREMENT = REPO_ROOT / "docs" / "requirements" / "REQ-004-bilingual-web-interface.md"
TESTS_ROOT = Path(__file__).resolve().parents[1]
MARKER_ARGUMENTS = re.compile(r"pytest\.mark\.ac\(([^)]*)\)")
IDENTIFIER = re.compile(r'"((?:AC|BR)-\d+)"')
REQUIREMENT_IDENTIFIER = re.compile(r"\b((?:AC|BR)-\d+)\b")


def test_ac_markers_name_existing_requirement_ids() -> None:
    known = set(REQUIREMENT_IDENTIFIER.findall(REQUIREMENT.read_text(encoding="utf-8")))
    used: set[str] = set()
    for path in TESTS_ROOT.rglob("test_*.py"):
        for arguments in MARKER_ARGUMENTS.findall(path.read_text(encoding="utf-8")):
            used.update(IDENTIFIER.findall(arguments))
    assert used, "no ac markers were found"
    assert used - known == set(), f"markers name unknown IDs: {sorted(used - known)}"
