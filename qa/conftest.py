"""Collection-time checks for the whole harness (ADR-0006, decisions 8 and 9).

Every collected test must link to an automated test case (tc), to at least one acceptance criterion (ac) or business
rule (br) that the case links to, and to its priority (p0, p1 or p2). The expected codes in data/expected.py must match
the OpenAPI contract (docs/architecture/openapi/user-service.yaml).
A failed check stops the run before any test starts, so `pytest --collect-only` is a complete lint for links.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pytest

from config.settings import load_settings
from data import expected
from data.case_index import TC_ID_PATTERN, UNAUTOMATED_ALLOWLIST, CaseIndex, UiCriteria
from support.contract import expectation_problems, load_contract

TESTS_DIR: Path = Path(__file__).resolve().parent / "tests"
_PRIORITIES: tuple[str, ...] = ("p0", "p1", "p2")
_TRACEABILITY_STATUS: pytest.StashKey[str] = pytest.StashKey()


def _add_directory_markers(items: list[pytest.Item]) -> None:
    """Set the api and ui markers by directory. Regression covers the API tests only: UI tests need Chromium and run in
    their own job (ADR-0015 D5), so they are not part of qa-regression."""
    for item in items:
        try:
            top = Path(str(item.path)).resolve().relative_to(TESTS_DIR).parts[0]
        except (ValueError, IndexError):
            continue
        if top == "api":
            item.add_marker(pytest.mark.api)
            item.add_marker(pytest.mark.regression)
        elif top == "ui":
            item.add_marker(pytest.mark.ui)


def _ui_item_problems(item: pytest.Item, criteria: UiCriteria) -> list[str]:
    """A UI test without a tc marker links to REQ-004 acceptance criteria (ac) and/or a known defect (bug).
    REQ-004 has no test case file yet, so the case checks do not apply to these tests."""
    problems: list[str] = []
    ac_values = [str(marker.args[0]) for marker in item.iter_markers("ac") if marker.args]
    bug_values = [str(marker.args[0]) for marker in item.iter_markers("bug") if marker.args]
    if not ac_values and not bug_values:
        problems.append(f"{item.nodeid}: a UI test without tc needs an ac (REQ-004) or a bug marker")
    for ac in ac_values:
        if ac not in criteria.acs:
            problems.append(f"{item.nodeid}: ac {ac} is not an acceptance criterion of REQ-004")
    for bug in bug_values:
        if bug not in criteria.bugs:
            problems.append(f"{item.nodeid}: bug {bug} has no file under docs/qa/bugs/")
    present = [name for name in _PRIORITIES if item.get_closest_marker(name) is not None]
    if len(present) != 1:
        problems.append(f"{item.nodeid}: must have exactly one of p0, p1, p2")
    if item.get_closest_marker("smoke") is not None and "p0" not in present:
        problems.append(f"{item.nodeid}: smoke requires p0")
    return problems


def _item_problems(item: pytest.Item, index: CaseIndex, criteria: UiCriteria) -> list[str]:
    problems: list[str] = []
    tc_markers = list(item.iter_markers("tc"))
    if not tc_markers and item.get_closest_marker("ui") is not None:
        return _ui_item_problems(item, criteria)
    if len(tc_markers) != 1 or not tc_markers[0].args:
        return [f"{item.nodeid}: must have exactly one tc marker"]
    case_id = str(tc_markers[0].args[0])
    if TC_ID_PATTERN.fullmatch(case_id) is None:
        problems.append(f"{item.nodeid}: tc {case_id!r} does not match TC-REQ001-NN or TC-REQ001-NNN")
    case = index.cases.get(case_id)
    if case is None:
        problems.append(f"{item.nodeid}: tc {case_id} is not in the test-case file")
        return problems
    if case.automation != "Yes":
        problems.append(f"{item.nodeid}: tc {case_id} is Automation: {case.automation}, not Yes")

    ac_values = [str(marker.args[0]) for marker in item.iter_markers("ac") if marker.args]
    br_values = [str(marker.args[0]) for marker in item.iter_markers("br") if marker.args]
    if not ac_values and not br_values:
        problems.append(f"{item.nodeid}: must have at least one ac or br marker")
    for ac in ac_values:
        if ac not in index.acs:
            problems.append(f"{item.nodeid}: ac {ac} is not in REQ-001")
        elif ac not in case.linked_acs:
            problems.append(f"{item.nodeid}: ac {ac} is not linked to {case_id} in the test-case file")
    for br in br_values:
        if br not in index.brs:
            problems.append(f"{item.nodeid}: br {br} is not a business rule (BR-n) in REQ-001")
        elif br not in case.linked_brs:
            problems.append(f"{item.nodeid}: br {br} is not linked to {case_id} in the test-case file")

    present = [name for name in _PRIORITIES if item.get_closest_marker(name) is not None]
    if len(present) != 1:
        problems.append(f"{item.nodeid}: must have exactly one of p0, p1, p2")
    elif present[0].upper() != case.priority:
        problems.append(f"{item.nodeid}: marker {present[0]} does not match {case_id} priority {case.priority}")
    if item.get_closest_marker("smoke") is not None and "p0" not in present:
        problems.append(f"{item.nodeid}: smoke requires p0")
    return problems


def _runs_full_suite(config: pytest.Config) -> bool:
    """True when every path argument is the tests directory or one of its parents (no subset, no --ignore)."""
    if config.getoption("ignore") or config.getoption("deselect"):
        return False
    base = Path(str(config.invocation_params.dir))
    for arg in config.args:
        target = (base / str(arg).split("::", 1)[0]).resolve()
        # Full suite: the tests directory itself, or a parent of it (for example qa/ or the repository root).
        if target != TESTS_DIR and target not in TESTS_DIR.parents:
            return False
    return True


def _traceability_problems(index: CaseIndex, covered: set[str]) -> list[str]:
    """Reverse traceability: every Automation: Yes case has a test, or an allowlist entry with a reason."""
    automated = {case_id for case_id, case in index.cases.items() if case.automation == "Yes"}
    problems = [
        f"{case_id} is Automation: Yes but has no test; add a test or an UNAUTOMATED_ALLOWLIST entry with a reason"
        for case_id in sorted(automated - covered - UNAUTOMATED_ALLOWLIST.keys())
    ]
    for case_id, reason in sorted(UNAUTOMATED_ALLOWLIST.items()):
        if not reason.strip():
            problems.append(f"allowlist entry {case_id} has no reason")
        if case_id not in automated:
            problems.append(f"allowlist entry {case_id} is not Automation: Yes in the case file; remove it")
        elif case_id in covered:
            problems.append(f"allowlist entry {case_id} is covered by a test now; remove it")
    return problems


def pytest_collection_modifyitems(session: pytest.Session, config: pytest.Config, items: list[pytest.Item]) -> None:
    _add_directory_markers(items)
    if not items:
        return
    settings = load_settings()
    index = CaseIndex.load(settings.docs_dir)
    criteria = UiCriteria.load(settings.docs_dir)
    problems: list[str] = []
    functions_by_case: dict[str, set[str]] = defaultdict(set)
    for item in items:
        problems += _item_problems(item, index, criteria)
        tc_markers = list(item.iter_markers("tc"))
        if tc_markers and tc_markers[0].args:
            functions_by_case[str(tc_markers[0].args[0])].add(item.nodeid.split("[", 1)[0])
    for case_id, functions in sorted(functions_by_case.items()):
        if len(functions) > 1:
            problems.append(f"tc {case_id} is implemented by more than one test function: {sorted(functions)}")

    covered = set(functions_by_case)
    if _runs_full_suite(config):
        automated = [case_id for case_id, case in index.cases.items() if case.automation == "Yes"]
        problems += _traceability_problems(index, covered)
        config.stash[_TRACEABILITY_STATUS] = (
            f"reverse traceability: {len(automated)} automated cases, "
            f"{len([case_id for case_id in automated if case_id in covered])} with a test, "
            f"{len(UNAUTOMATED_ALLOWLIST)} allowlisted"
        )
    else:
        config.stash[_TRACEABILITY_STATUS] = "reverse traceability: skipped (partial collection; full suite only)"

    contract = load_contract()
    problems += expectation_problems(
        contract,
        [value for value in vars(expected).values() if isinstance(value, expected.Expect)],
    )
    if problems:
        listing = "\n  ".join(problems)
        raise pytest.UsageError(f"qa collection checks failed ({len(problems)}):\n  {listing}")


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter, config: pytest.Config) -> None:
    """Show the traceability status and every allowlisted case with its reason, so the allowlist is never silent."""
    status = config.stash.get(_TRACEABILITY_STATUS, None)
    if status is None:
        return
    terminalreporter.write_sep("-", "qa traceability")
    terminalreporter.write_line(status)
    by_reason: dict[str, list[str]] = defaultdict(list)
    for case_id, reason in sorted(UNAUTOMATED_ALLOWLIST.items()):
        by_reason[reason].append(case_id)
    for reason, case_ids in by_reason.items():
        terminalreporter.write_line(f"allowlisted, not automated ({len(case_ids)}), reason: {reason}")
        terminalreporter.write_line(f"  {', '.join(case_ids)}")
