---
name: pytest-conventions
description: Use when writing or reviewing pytest tests in services/ or qa/ for the Photographer Website MVP. Covers project layout, naming, markers (ac, tc, smoke, regression, api, ui, p0-p2), fixtures, isolation, time and waiting rules, Playwright usage, assertions, and what counts as a flaky test.
---

# pytest conventions

These rules apply to every Python test in the project. The service test suite (`services/<name>/tests/`) and the QA framework (`qa/tests/`) follow them.

## Layout

```
tests/
  conftest.py        # shared fixtures only
  support.py         # helpers used by several tests
  unit/              # pure logic: rules, validation, security helpers
  api/               # HTTP tests against the running app (test client or live server)
```

- File names start with `test_`. Test functions start with `test_` and describe the behavior: `test_locks_account_after_three_failed_logins`.
- One behavior per test. Group related tests in one module.
- Put fixtures in the narrowest file that needs them. Only move a fixture to `conftest.py` when two or more modules use it.

## Markers

Register every marker in `pytest.ini` or `[tool.pytest.ini_options]` with `--strict-markers`, so a typo fails the run.

| Marker | Meaning |
|--------|---------|
| `ac("AC-n")` | Test verifies this acceptance criterion in the service suite. |
| `tc("TC-...")` | Test implements this QA test case (qa framework). |
| `smoke` | Fast, critical path. Runs on every pull request. |
| `regression` | Full suite. Runs on push to main and on demand. |
| `api` | Calls HTTP endpoints. |
| `ui` | Drives a browser through Playwright. |
| `p0`, `p1`, `p2` | Priority of the linked case. |

The `ac` and `tc` markers must match an ID that exists in the requirements or QA docs. A test whose marker has no matching ID is a review finding.

## Naming and docstrings

- A test docstring names the linked ACs or cases in one line when the name does not already say it.
- Do not use numbers in test names as the only meaning: `test_ac_12` is not a name. Use a behavior name and the marker.

## Fixtures

- Create test data inside the test or through a fixture that cleans up. Each test must pass alone and in any order.
- Use `tmp_path` or a per-test database file for SQLite. Never share a database file between tests.
- Session-scoped fixtures are for expensive, read-only setup only (for example, a running server). Anything that changes state is function-scoped.
- Teardown must run even when the test fails: use `yield` in fixtures.

## Assertions

- Assert the outcome the acceptance criterion states: status code, the important body fields, and the stored state.
- Compare exact values where the rule is exact: `assert response.status_code == 401`, not `assert response.ok`.
- For secrets: assert that the password, hash and token do not appear in the response. Assert that the stored token equals the hash of the issued token, not just that a value exists.
- Use `pytest.raises` with `match=` for expected exceptions.
- Do not use `assert True`, do not assert only that "no exception was raised" unless the test is explicitly about that, and do not catch exceptions to make tests pass.

## Waiting and time

- Never use `time.sleep` to wait for a condition. For servers, wait for a readiness check with a deadline. For Playwright, use `expect` with its auto-waiting.
- Freeze or inject time for rules that depend on the current date (age check, token expiry). Do not rely on the real clock in assertions.
- Every wait has a timeout. A test that can hang forever is a defect. The service suite sets `faulthandler_timeout` so a hang dumps the thread stacks.

## Playwright (qa framework)

- Use `pytest-playwright` fixtures (`page`, `api_request`).
- Selectors: `get_by_role`, `get_by_label`, `get_by_test_id`. No index-based or long CSS/XPath chains.
- Page objects in `qa/pages/` hold selectors and actions. Tests hold assertions.
- Configure traces, screenshots and videos to be kept on failure only.

## Flakiness

A test is flaky if it passes and fails without a code change. Treat it as a defect:
- Do not add retries to hide it.
- If it cannot be fixed quickly, mark it with a skip reason that names a linked bug, and file the bug.
- Common causes to check first: shared state between tests, a real clock, a fixed port, a fixed sleep, and an unclosed server or connection.

## Checks before a test is accepted

1. The test fails when the behavior it checks is broken. You can name the change that would break it.
2. It has the right marker and an ID that exists.
3. It creates and cleans up its own data.
4. It has no sleep, no retry loop, and no hard-coded secret.
5. `ruff check` and `pytest --collect-only` pass for the file.
