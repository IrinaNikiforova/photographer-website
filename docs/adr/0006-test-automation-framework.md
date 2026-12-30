# ADR-0006: Test automation framework for the Photographer Website backend

- Status: Accepted. Accepted by owner/user, 2026-11-16, as written, no changes.
- Date: 2026-11-16
- Related requirements: REQ-001 (AC-21, AC-22, AC-28, AC-36, AC-61, AC-63; BR-34, BR-35, BR-39, BR-40, BR-46). Test cases: `docs/qa/test-cases/REQ-001-user-management.md` (125 cases). Related decisions: ADR-0001 (REST/JSON), ADR-0002 (SQLite per service), ADR-0003 (tokens), ADR-0005 (Flask on Waitress). Companion page: `docs/architecture/test-automation.md`.

## Context

The user-service is implemented (Flask on Waitress; CLAUDE.md reports 337 passing service tests, not re-run for this ADR). The QA analyst has written 125 test cases for REQ-001. Of these, 70 are marked `Automation: Yes` (21 P0, 42 P1, 7 P2), 54 are `Later` and 1 is `No`. No automation exists yet: `qa/` and `.github/workflows/` are not created.

Constraints that shape the framework:
- The service is a separate process with its own SQLite file (ADR-0002). It is configured only by environment variables.
- There is no delete endpoint (BR-34). Tests cannot remove their own data through the API.
- The service has no clock seam outside the process. `AUTH_TOKEN_TTL_SECONDS` has a minimum of 1, so a real expiry test would need a real wait. CLAUDE.md forbids `time.sleep`, and the pytest-conventions skill asks for injected time.
- Some behaviour exists only in the running server: startup refusal and exit codes, the Waitress idle timeout and body limit, plain-text protocol errors, and the bound port.
- Browser tests come later (pytest-playwright). `qa/pages/` stays empty until a UI exists.

The qa-automation analysis was checked against the sources (config.py, seed.py, db.py, server.py, main.py, web.py, routes.py, sessions.py, repository.py, the OpenAPI file, ADR-0001 to ADR-0005, the REQ-001 file and the test-case file). Corrections that affect this ADR:
- The service README requires Python 3.12 or later (`requires-python >=3.12`, README "Requirements"). It records 3.15.2 only as the measurement interpreter. "3.15 only" is stated in the CLAUDE.md status line, not in the README.
- The seed variables are validated on every start, not only the password (see NEW-3 below). The analysis mentioned the password only.
- Design section 8 already lists `HOST`, `LOG_LEVEL` and the three seed profile variables (revision 2). README open issues 9 and 14 are out of date.
- A service-level expiry test exists (`services/user-service/tests/unit/test_business_rules.py`, `test_token_is_valid_until_eight_hours_and_then_expires`, using the injected clock). The gap is at the HTTP level only.
- Exit code 1 is raised explicitly only for a migration refusal. Other unhandled failures (SQLite errors at start, a bind failure, SQLite older than 3.35) also exit 1, with a traceback.

## Decision

1. **Black-box API harness.** The harness lives in `qa/`. It calls the service only over HTTP and never imports service code. The exception is the tests marked `whitebox`, which read or write the service's own SQLite file, and only in managed mode (decision 3).

2. **Two Python environments (answers NEW-6).** The harness has its own environment (`qa/.venv`) with pytest, the HTTP and YAML helpers, ruff and, later, pytest-playwright. The service keeps its own environment (`services/user-service/.venv`). The harness starts the service with the service's interpreter, set by `USER_SERVICE_PYTHON`. The default is `services/user-service/.venv/bin/python`. The harness never installs the service's dependencies into its own environment.

3. **Service lifecycle.** Two modes, selected by configuration.
   - Managed mode (default). The harness starts `python -m app` with `cwd` set to `services/user-service`. Each pytest worker gets one service process, its own SQLite file in a harness-owned temporary directory, and a free loopback port. The child process gets an explicit, minimal environment (an allowlist such as PATH, plus the harness's own variables). It must not inherit the developer's shell, so an `APP_ENV` or `SEED_*` variable exported locally cannot change a run.
   - External mode. `USER_SERVICE_BASE_URL` points at a running service. Tests marked `process` or `whitebox` skip with the reason "requires managed mode". No test in external mode changes data it did not create.

4. **Live server, always.** The harness uses the real process (Waitress through `python -m app`), not the Flask test client. The service's own suite keeps the in-process client for unit and API tests. Reasons: the behaviours under test (startup, exit codes, Waitress timeouts and 413, port binding) are not visible in-process, and the in-process client would need service imports.

5. **Isolation (answers NEW-1).** Accept the proposal of qa-automation: unique identities per run, plus a per-worker service process and SQLite file. The rules are:
   - Every test that needs a member creates it through `POST /api/v1/users`. The email is `qa-<run id>-<random hex>@example.test`. The domain is reserved for examples. Names and the password are placeholders. The date of birth is 30 years before the UTC date, so the age rule passes.
   - The seed admin is read-only. No test changes its role, status, password or profile. No test sends a wrong password to it, so it cannot be locked. Tests that need an ADMIN create one through the API, using the seed admin's token (BR-16). Tests that change another account's status use a member created in the same test.
   - Cleanup is done by discarding the SQLite file when the worker ends, not by deleting rows. A failed run keeps its files under `test-results/`, which is git-ignored. This is a documented deviation from the pytest-conventions rule "creates and cleans up its own data". It is forced by BR-34 and does not weaken isolation.
   - Any test whose effect cannot be confined to its own identities uses a function-scoped service (`service_factory`). This covers anything that changes the database file, the seed configuration or the process, including all `process` tests.
   - pytest-xdist is allowed. Each worker gets its own service, file and port. `process` tests run serially in their own CI job.

6. **Token expiry (answers NEW-2): conditionally accepted.** A white-box seam is acceptable only under these conditions:
   - Managed mode only, and only in tests marked `whitebox`.
   - One helper in `qa/data/whitebox_db.py`. It runs one parameterised statement, `UPDATE auth_tokens SET expires_at = ? WHERE user_id = ?`. It refuses any database path that the harness did not create. It asserts that at least one row changed.
   - The value is written in the service's storage format, `%Y-%m-%dT%H:%M:%SZ` in UTC, and it is one day before the current UTC time. The service compares timestamps as text (`expires_at > :now`, repository.py), so any other format would give a wrong result.
   - The test asserts only that the expired token gets `401 AUTHENTICATION_FAILED` on `GET /api/v1/users/me`. It does not assert the 8-hour lifetime, because OI-8 and OQ-036 are not confirmed by the owner.
   - The 8-hour boundary stays covered by the service suite with the injected clock. That test is the primary oracle for the exact boundary.

   This needs three approvals before the test is written, listed in the action items: owner approval of the seam (OI-21), a new acceptance criterion for expiry written by the BA (OI-22), and a test case from the QA analyst. The skill's rule "freeze or inject time" cannot be met by a process started from outside, so the owner must also accept the deviation from that rule for this one case (OI-21).

7. **Layout and CLAUDE.md (answers NEW-5).** Keep `qa/support/` inside `qa/`. CLAUDE.md defines the `qa/` directory only at the top level, so the sub-layout needs no change to CLAUDE.md. The companion page gives the full layout. Optionally, the user may add the sub-layout to CLAUDE.md.

8. **Markers.** Use the existing `tc`, `ac`, `p0`, `p1`, `p2`, `smoke`, `regression`, `api` and `ui` markers, plus three new ones:
   - `process`: the test starts or stops the service process itself, or asserts a start-up exit code. Run in its own serial job.
   - `whitebox`: the test reads or writes the service's SQLite file. Managed mode only.
   - `quarantine`: the test fails because of a named defect. The reason must name `BUG-NNN`. The test is marked `xfail(strict=True)`, so it runs in CI and reports an unexpected pass when the bug is fixed. This differs from the pytest-conventions skill, which says "skip". The user must decide (OI-26).

   Collection validates every `tc` against the test-case file (the case must exist and have `Automation: Yes`), every `ac` against REQ-001, and every priority marker against the case's priority. A test without `tc` fails collection. The `smoke` marker requires `p0`.

9. **Expected status codes come from the OpenAPI file.** The expected HTTP statuses and error codes are kept in one module, `qa/data/expected.py`, with each entry naming its operationId. A contract test reads `docs/architecture/openapi/user-service.yaml` and checks that each expected error code is in the `Error.code` enum, and that each per-operation status is declared for that operation. Some codes are declared only at spec level (404 for unknown paths, 405 with `Allow`, and oversize bodies). The contract test checks them against an explicit, visible list. When OQ-037 is decided, only `expected.py` and that list change.

10. **CI split.** Lint and collection on every pull request. Smoke (P0 and automated, 21 cases) on every pull request. Full regression (70 cases) on push to main, nightly and on demand. Process tests in a serial job on push to main and nightly. UI tests are added later in their own job. The CI definitions are proposals for qa-automation to write. They are not part of this ADR.

11. **Python versions (answers NEW-6, conflict flagged, not resolved).** CLAUDE.md requires Python 3.12 or later. The service was verified only on 3.15 (CLAUDE.md status line). A Python 3.12 binary is installed on the workstation used for this review (`<local path>/python3.12`), but no test run under it has been recorded. This ADR proposes that CI runs both environments on 3.12, the lowest stated version. Local development may stay on 3.15. Whether 3.13 and 3.14 are in the matrix is the user's decision (OI-25).

12. **Secrets (input to NEW-7, decision left to the owner).** In managed mode the harness generates a policy-compliant seed admin password for each run and passes it through `SEED_ADMIN_PASSWORD`. `APP_ENV` stays unset, so the production path is exercised. No CI secret is needed in managed mode. External mode needs credentials from the environment, with placeholders in the repository. Whether CI uses a GitHub Secret or the generated value is for the owner to decide.

## Alternatives considered

**A. Environments.**
- A single environment for the harness and the service (for example, `pip install -e services/user-service` into the harness venv). Simplest for a developer. Rejected: the harness would depend on service packages it must not import, and the two dependency sets would mix. A black-box harness does not need them.
- Two environments (chosen). Clear boundary, a little more setup. The harness finds the service interpreter through a variable.

**B. Service lifecycle.**
- Externally run service only. Simple and closest to a deployed system. Rejected as the only mode: the harness could not control the database, the seed, the environment or the process, so isolation (decision 5) and all process tests would be impossible.
- Managed subprocess only. Full control, but no way to test a deployed instance. Rejected as the only mode.
- Managed by default, external as an option (chosen). Both needs are covered. External mode is limited to tests that do not depend on managed state.

**C. In-process client versus live process.**
- Flask test client, in-process. Fast and no ports. Rejected for the QA harness: it cannot see Waitress behaviour, startup refusal, exit codes or the bound port, and it needs service imports. The service suite already uses it.
- Live Waitress process (chosen). Slower (one process per worker), but it tests what runs in production.

**D. Isolation.**
- Unique identities per run plus a per-worker service and file (chosen). Test order does not matter, because each test reads only its own rows and no test changes the seed. Keeps the run fast.
- A fresh service per test. Strongest isolation, and it also answers any doubt about shared state. Each start runs migrations and reads configuration. Not measured yet. Rejected as the default, kept as the fallback in decision 5 for tests that need it.
- Shared file with cleanup by SQL `DELETE`. Rejected: the API has no delete, and direct deletes would be a hidden write path in tests. It would also couple tests to the schema beyond the whitebox rules.
- A test-only reset endpoint on the service. Rejected: it adds a route that is not in the OpenAPI contract and that production would carry. It would need its own ADR.

**E. Token expiry.**
- Whitebox seam under the conditions in decision 6 (chosen, pending approval). It exercises the real check in the HTTP layer and finishes in milliseconds.
- Real wait with `AUTH_TOKEN_TTL_SECONDS=1`. Rejected: it needs a wait, which the rules forbid, and it is slow and timing-dependent.
- Service-level test only, with no black-box test. Acceptable fallback if the owner rejects the seam. The HTTP layer would then have no expiry check.
- A clock override through an environment variable in the service. Rejected: it adds a production code path for tests and would need an ADR.

**F. Quarantine.**
- Strict `xfail` with the bug ID in the reason (chosen). The test runs, and a fixed bug fails the run until the marker is removed.
- `skip` with the bug ID, as the skill says. Simpler to read, but a skipped test never runs again, so a fixed bug goes unnoticed.

**G. Layout location.**
- `qa/support/` inside `qa/` (chosen). No change to CLAUDE.md.
- A separate top-level `support/` or `harness/` directory. Adds a top-level directory that CLAUDE.md does not list, which is a larger change.

## Consequences

Positive:
- The harness can be written and reviewed without reading service code, and it tests the same process the users run.
- Process-level behaviour (exit codes, startup refusal, timeouts, bind failures) can be tested.
- Expected status codes are in one module and checked against the OpenAPI file, so drift is found by a test.
- Automatable cases can start now, except those blocked by OQ-037, P-A, P-B, P-D or P-E.

Negative:
- Two environments to install and cache in CI.
- A managed service is started for each pytest worker, so the regression run is slower than an in-process run.
- The whitebox seam couples a few tests to the storage format. The format is fixed by ADR-0003 and the schema, so the coupling is limited and documented.
- Cleanup is by discarding files, not rows. Tests that leave unique data behind are acceptable only because each run uses a new file.
- The seed admin's token is shared across the session. This is safe only while the seed rules hold (no change, no wrong password).

Follow-up work, in the action items below.

## Action items

| # | Action | Owner | Depends on |
|---|--------|-------|------------|
| 1 | Approve or reject this ADR. Approval is needed before qa-automation starts. | user | — |
| 2 | Approve the whitebox seam for token expiry, and the deviation from the "freeze or inject time" rule for this case (OI-21). | user | 1 |
| 3 | Add an acceptance criterion: a valid token past its expiry gets 401 `AUTHENTICATION_FAILED` on protected endpoints. Written in terms of the lifetime the login response reports, not 8 hours (OI-22). | ba | 2 |
| 4 | Add a test case for expiry, linked to the new AC. Mark it `Automation: Yes` only after step 2. | qa-analyst | 3 |
| 5 | Decide the supported Python set for CI (OI-25). | user | — |
| 6 | Confirm NEW-3 by running the service: start with an existing seed account and an invalid `SEED_ADMIN_PASSWORD`, and again with an invalid seed name. Expected: the design says start normally, the code exits 2. File a BUG if confirmed. | developer (run), qa-analyst (BUG) | — |
| 7 | Decide the spec-level status codes: 404 for unknown paths, 405 with `Allow`, oversize bodies (400 in code, unstated in the contract), and whether 415 comes before 401 (OI-23, OI-24). Changes to the OpenAPI file need user approval. | architect, user | — |
| 8 | Write the harness under `qa/` as described in the companion page, after step 1. | qa-automation | 1 |
| 9 | Update the service README: remove stale open issues 9 and 14, state the seed-variable behaviour, and state the Python version it is verified on (OI-27). | developer | — |
| 10 | Optional: log the bound port when `PORT=0`, so a harness can use it. Not needed while the harness picks its own port (OI-28). | developer | — |
| 11 | Decide NEW-7 (CI seed password): GitHub Secret, or a value generated per run. | user | — |
| 12 | Decide NEW-4 (test ID format), which sets the `tc` validation pattern. | user | — |

## Open points this ADR does not decide

- NEW-4 (test ID format): CLAUDE.md says `TC-<ticket>-<nn>`; the case file uses `TC-REQ001-NN`. The harness reads the format from one constant.
- NEW-7 (CI seed password): see decision 12.
- NEW-3 (candidate defect, not confirmed by a run): `config.load_settings()` validates `SEED_ADMIN_PASSWORD`, `SEED_ADMIN_FIRST_NAME`, `SEED_ADMIN_LAST_NAME` and `SEED_ADMIN_DATE_OF_BIRTH` on every start. Design 6.1 and 10.1 say they are checked only when the account is created. README line 82 documents the every-start behaviour. Tests for the design behaviour will fail until this is decided. Fixing the code is the developer's work, after a decision.
- OQ-037 (HTTP status codes): the expected-codes module is the single place to change.
- P-A, P-B, P-D, P-E (test plan conflicts): owned by the BA. Cases 42, 67, 70 and 100 wait for them.

## Status of open items at acceptance (2026-11-16)

The owner accepted this ADR as written. Acceptance does not decide the items below. Each row shows what the user has decided and what applies until a decision is made.

| ID | Status after acceptance | Applies until decided |
|----|-------------------------|-----------------------|
| OI-21 | **Open, not decided.** Whitebox expiry seam, and cleanup by discarding files | Expiry test is out of scope until OI-21 and OI-22 are both decided. No default exists for the expiry seam |
| OI-22 | **Open, not decided.** Acceptance criterion for expiry | Same as OI-21. No expiry test is written |
| OI-25 | **Open, not decided.** Python versions in CI | Default used for now: CI Python minimum 3.12 |
| OI-26 | **Open, not decided.** Quarantine as strict `xfail` or `skip` | Default used for now: strict `xfail` |
| NEW-4 | **Open, not decided.** Test ID format | Default used for now: `TC-REQ001-NN`, as in the case file |
| NEW-7 | **Open, not decided.** CI seed password | Default used for now: seed password generated per run in managed mode |
| OI-23, OI-24, OI-27, OI-28, OI-29, NEW-3, OQ-037, P-A, P-B, P-D, P-E | Open, unchanged by this acceptance | As stated in the sections above |

Action items 2, 3 and 4 remain blocked by OI-21 and OI-22. Action items 5, 11 and 12 use the defaults above until the user decides.

## Implementation notes (2026-11-16)

These notes were added after acceptance. They record behaviour of the harness design that the decisions above did not state. They do not change any decision in this ADR.

### Note 1: readiness probe and a foreign responder

The readiness probe accepts any HTTP 200 from `GET /api/v1/health` on `127.0.0.1` at the chosen port. If the child service fails to bind because another process holds that port, the foreign process could answer the probe first, and the harness would treat it as the service. This ADR accepted the port race only for the early-exit case (decision 3 and companion page, section 4), where the child fails to bind and exits. It did not accept a foreign responder.

This is a known limit. The probe is not a proof that the child owns the port.

Mitigation status:
- In place: the harness checks that the child process is still running after readiness succeeds.
- Open: confirm that the child owns the port, for example with a log line that names the bound port (OI-28). See "Open" below.

### Note 2: SIGTERM, SIGKILL and stopping the service

While a managed service runs, the harness converts SIGTERM received by pytest into `KeyboardInterrupt`, so teardown runs and stops the service. The child is started with `start_new_session=True`, and stop acts on the child's process group. This is consistent with decision 3 (stop is SIGINT to the child). This ADR did not previously state the SIGTERM conversion or the process-group behaviour.

SIGKILL to pytest cannot be handled in-process. In that case teardown does not run and the service keeps running. The run directory holds `service.pid`, so an operator can find the process. A reaper for stale PIDs is an open follow-up.

### Open

| ID | Follow-up | Owner | Notes |
|----|-----------|-------|-------|
| OI-30 | Confirm that the managed child owns the port before readiness is accepted, for example with a log line that names the bound port. | qa-automation | Note 1. The log line is OI-28, whose code change is owned by developer. |
| OI-31 | Reaper for stale service processes left by a SIGKILLed run, using `service.pid` in the run directory. | qa-automation | Note 2. |
