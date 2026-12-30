"""Reads the REQ-001 requirement and the REQ-001 test-case file for the collection checks.

The files are the source of truth for the tc and ac markers. Nothing here changes them.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

TC_ID_PATTERN: re.Pattern[str] = re.compile(r"TC-REQ001-\d{2,3}")

# Cases marked Automation: Yes that have no test yet, with the reason. The root conftest checks the whole suite
# against this list (reverse traceability), and the run prints it in the terminal summary.
# An entry fails the run when its case is no longer Automation: Yes, or when a test now covers it.
# Remove the entry in that case.
UNAUTOMATED_ALLOWLIST: Final[Mapping[str, str]] = {
    "TC-REQ001-55": "AC not in REQ-001, awaiting BA",
    "TC-REQ001-113": "AC not in REQ-001, awaiting BA",
    "TC-REQ001-114": "AC not in REQ-001, awaiting BA",
    "TC-REQ001-116": "AC not in REQ-001, awaiting BA",
    "TC-REQ001-117": "AC not in REQ-001, awaiting BA",
    "TC-REQ001-118": "AC not in REQ-001, awaiting BA",
    "TC-REQ001-119": "AC not in REQ-001, awaiting BA",
    "TC-REQ001-120": "AC not in REQ-001, awaiting BA",
    "TC-REQ001-121": "AC not in REQ-001, awaiting BA",
}
AC_ID_PATTERN: re.Pattern[str] = re.compile(r"AC-\d+")
BR_ID_PATTERN: re.Pattern[str] = re.compile(r"\bBR-\d+\b")

_CASE_HEADING: re.Pattern[str] = re.compile(r"^## (TC-REQ001-\d{2,3}):", re.MULTILINE)
_CASE_FIELD: re.Pattern[str] = re.compile(r"^- (Priority|Automation|Linked criteria): (.*)$", re.MULTILINE)
_AC_LINE: re.Pattern[str] = re.compile(r"^- (AC-\d+):", re.MULTILINE)
_BR_LINE: re.Pattern[str] = re.compile(r"^- (BR-\d+):", re.MULTILINE)


@dataclass(frozen=True)
class CaseInfo:
    """The fields of one test case that the collection checks need."""

    case_id: str
    priority: str  # "P0", "P1" or "P2"
    automation: str  # "Yes", "Later" or "No"
    linked_acs: frozenset[str]
    linked_brs: frozenset[str]


@dataclass(frozen=True)
class CaseIndex:
    cases: dict[str, CaseInfo]
    acs: frozenset[str]
    brs: frozenset[str]

    @classmethod
    def load(cls, docs_dir: Path) -> CaseIndex:
        req_path = docs_dir / "requirements" / "REQ-001-user-management.md"
        case_path = docs_dir / "qa" / "test-cases" / "REQ-001-user-management.md"
        req_text = req_path.read_text(encoding="utf-8")
        acs = frozenset(_AC_LINE.findall(req_text))
        brs = frozenset(_BR_LINE.findall(req_text))
        return cls(cases=parse_cases(case_path.read_text(encoding="utf-8")), acs=acs, brs=brs)


def parse_cases(text: str) -> dict[str, CaseInfo]:
    """Parse every case block. A block runs from its heading to the next case heading."""
    headings = list(_CASE_HEADING.finditer(text))
    cases: dict[str, CaseInfo] = {}
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        block = text[heading.start() : end]
        fields = {name: value.strip() for name, value in _CASE_FIELD.findall(block)}
        case_id = heading.group(1)
        if case_id in cases:
            raise ValueError(f"duplicate case heading {case_id}")
        cases[case_id] = CaseInfo(
            case_id=case_id,
            priority=fields.get("Priority", ""),
            automation=fields.get("Automation", ""),
            linked_acs=frozenset(AC_ID_PATTERN.findall(fields.get("Linked criteria", ""))),
            linked_brs=frozenset(BR_ID_PATTERN.findall(fields.get("Linked criteria", ""))),
        )
    return cases


_BUG_FILE_PATTERN: re.Pattern[str] = re.compile(r"(BUG-\d{3})-")


@dataclass(frozen=True)
class UiCriteria:
    """What a UI test (no tc marker) may link to: the REQ-004 acceptance criteria and the BUG files that exist."""

    acs: frozenset[str]
    bugs: frozenset[str]

    @classmethod
    def load(cls, docs_dir: Path) -> UiCriteria:
        req_files = sorted((docs_dir / "requirements").glob("REQ-004-*.md"))
        acs: set[str] = set()
        for req_path in req_files:
            acs.update(_AC_LINE.findall(req_path.read_text(encoding="utf-8")))
        bugs: set[str] = set()
        for path in (docs_dir / "qa" / "bugs").glob("BUG-*.md"):
            match = _BUG_FILE_PATTERN.match(path.name)
            if match is not None:
                bugs.add(match.group(1))
        return cls(acs=frozenset(acs), bugs=frozenset(bugs))
