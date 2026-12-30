# Test automation architecture

- Status: Accepted. Decisions in [ADR-0006](../adr/0006-test-automation-framework.md) were accepted by owner/user, 2026-11-16, as written, no changes. Sections marked [PROPOSAL] are the design of ADR-0006; items marked [OPEN] remain undecided (section 14).
- Date: 2026-11-16
- Scope: automated tests for the user-service REST API now; browser (Playwright) tests later, on the same layers
- Requirement basis: REQ-001 (acceptance criteria AC-n, business rules BR-n); test cases in `docs/qa/test-cases/REQ-001-user-management.md`
- Contract: [openapi/user-service.yaml](openapi/user-service.yaml). The expected HTTP status codes and error codes come from this file. A test that expects a code the contract does not declare is a finding, not a silent pass.

Tags used on this page: **[PROPOSAL]** is a choice this design makes; **[OPEN]** needs a decision (listed in section 14); **[VERIFIED]** was checked by reading the source; **[NOT RUN]** depends on a run that has not happened yet.

---

## 1. Principles

1. The harness is black-box. It calls the service over HTTP and never imports service code.
2. Each test runs against the real server process (Waitress through `python -m app`).
3. Isolation comes from unique identities plus a per-worker service and database. There is no delete endpoint (BR-34), so no test removes data through the API.
4. The seed admin is read-only for every test.
5. Every test traces to a test case (`tc`) and an acceptance criterion (`ac`). Collection fails when a link is missing or wrong.
6. No `time.sleep`. Every wait has a deadline. Every HTTP call has a timeout.

## 2. Directory layout [PROPOSAL]

This layout is inside `qa/`. CLAUDE.md lists only the top-level `qa/` directory, so no change to CLAUDE.md is needed (ADR-0006, decision 7).

```
qa/
  pyproject.toml          # harness dependencies: pytest, PyYAML, ruff; pytest-playwright added with the UI
  pytest.ini              # --strict-markers, testpaths, faulthandler_timeout, marker list
  README.md               # how to run in managed and external mode
  conftest.py             # root hook: marker validation at collection, using data/case_index.py
  config/
    settings.py           # environment variables -> frozen Settings (no pytest import)
  clients/
    api.py                # ApiClient.call() -> ApiResult; never raises on non-2xx
    users.py              # create_user, get_user, update_user, set_password, get_me
    sessions.py           # login
    health.py             # health
    raw_http.py           # raw socket exchange for protocol-level cases (TC-122)
  data/
    identities.py         # run id, unique emails, placeholder names and passwords, date of birth
    factories.py          # Member creation through the API (clients only)
    expected.py           # expected statuses and error codes, each with its operationId
    case_index.py         # reads test-case and REQ-001 files for collection checks
    whitebox_db.py        # the only SQLite access (managed mode only, path guard)
  support/
    service_process.py    # ServiceProcess: start, readiness, stop, exit status, log files
    ports.py              # free loopback port
    contract.py           # OpenAPI loader for the contract tests
  pages/                  # empty until the UI exists (page objects; get_by_role, get_by_label, get_by_test_id)
  tests/
    conftest.py           # fixtures (section 3.5)
    contract/             # expected.py checked against the OpenAPI file
    api/
      health/
      sessions/
      users_create/
      users_read/
      users_update/
      password/
      me/
      routing/            # unknown path, 405, HEAD, OPTIONS, reserved "me"
      security/           # tokens, locks, secrets in responses
    process/              # TC-REQ001-102 to 111 (marker: process)
    ui/                   # later (marker: ui)
```

Generated and kept output (never committed): `test-results/` (service logs, and the SQLite file of a failed run). Both are git-ignored.

## 3. Layers

Dependency direction: tests -> fixtures -> data, clients and support -> config. `pages` is used only by UI tests. No layer imports from `tests`.

### 3.1 config
- Reads environment variables once into a frozen `Settings` object. No side effects at import.
- Provides the service directory, the service interpreter, the external base URL (if any), timeouts and the docs directory.

### 3.2 clients
- Thin HTTP wrappers. Each call returns `ApiResult(status, headers, body bytes, parsed JSON or None)`.
- Clients do not assert. A `4xx` or `5xx` is a normal result.
- Every call has a timeout (default 10 s). A transport failure (refused connection, timeout) raises a harness error, which fails the test with a clear message.
- The client sends `Authorization: Bearer <token>` only when given a token. It never puts a token in a query string or a body.

### 3.3 data
- `identities.py` builds identities for one run. The email is `qa-<run id>-<12 hex>@example.test`, where the run id is 8 hex characters created once per worker. Names are placeholders. The date of birth is 30 years before the UTC date (so the age rule passes at any time of day). The password is a placeholder that meets the policy.
- `factories.py` creates members and admins through the API and returns a `Member` record (id, email, password, token). It uses clients only.
- `expected.py` is the only place with expected statuses and error codes. Each entry names its operationId, so a reviewer can find the contract line.
- `case_index.py` parses the test-case and REQ-001 files for collection checks.
- `whitebox_db.py` is the only module that opens the service's SQLite file. It refuses any path the harness did not create (section 9).

Sketch of the expected-result record (interface only):

```python
@dataclass(frozen=True)
class Expect:
    status: int
    error_code: str | None   # from the Error.code enum, or None for success
    operation_id: str        # the OpenAPI operationId this rule comes from
```

### 3.4 support
- `service_process.py` starts and stops the service and reports its exit status (section 4). It contains no business assertions.
- `ports.py` picks a free loopback port.
- `contract.py` loads the OpenAPI file for the contract tests.

### 3.5 fixtures (tests/conftest.py) [PROPOSAL]

| Fixture | Scope | Purpose | Rule |
|---------|-------|---------|------|
| `service` | session (per worker) | Managed service: own file and port. In external mode, a handle to the given URL. | Read-only use of the service; creates no seed changes |
| `service_factory` | function | Starts a service with a given environment. For `process` tests (TC-102 to 111). | Always stopped at teardown, even on failure |
| `api` | function | `ApiClient` bound to `service` | No state |
| `seed_admin` | session | The seed account's identity and a token from login | Never used with a wrong password; never changed |
| `admin_token` | session | Token of `seed_admin`, used only to create other admins and to read | Read-only use |
| `member_factory` | function | Creates a USER through self-registration, logs in, returns a `Member` | Identity unique per call |
| `admin_member_factory` | function | Creates an ADMIN with the seed admin's token, logs in, returns a `Member` | Identity unique per call |
| `db_path` | session | Path of the managed service's SQLite file. Skips in external mode. | Only for `whitebox` tests |

## 4. Service lifecycle and readiness [PROPOSAL, verified by reading]

**Start (managed mode).**
1. The harness picks a free port: it binds `127.0.0.1:0`, reads the port and closes the socket. Another process may take the port before the service binds. This race is accepted. There is no automatic retry. A bind failure shows as an early exit with an `OSError` traceback, and the harness fails with the log tail. The developer may later log the bound port (OI-28).
2. The child environment is built from an allowlist (for example PATH) plus the harness's variables only. It is not copied from the developer's shell.
3. Variables set for every managed run:
   - `HOST=127.0.0.1`, `PORT=<free port>`, `USER_SERVICE_DB_PATH=<run dir>/user-service.sqlite3`;
   - `SEED_ADMIN_PASSWORD=<generated per run>`, with `APP_ENV` unset (so the production path is exercised, section 6);
   - `ARGON2_MEMORY_KIB=8192`, `ARGON2_TIME_COST=1`, `ARGON2_PARALLELISM=1` (speed only; the defaults are checked by the service suite, not here);
   - `HASH_WORKERS=2`, `SQLITE_BUSY_TIMEOUT_MS=5000`, `AUTH_TOKEN_TTL_SECONDS=28800` (service defaults).
4. The process runs as `<USER_SERVICE_PYTHON> -m app` with `cwd` set to `services/user-service`. Stdout and stderr go to log files in the run directory.

**Readiness.** The harness calls `GET /api/v1/health` until it gets `200`, within `QA_READY_TIMEOUT_SECONDS` (default 15). Between attempts it waits on the process handle with a short timeout, not `time.sleep`. If the process exits first, the fixture fails at once and reports the exit code and the log tail. The socket is bound only after migrations and the seed (main.py, lines 30 to 37), so a `200` means the service is ready. [VERIFIED by reading]

**Stop.** The harness sends `SIGINT`, then waits up to `QA_STOP_TIMEOUT_SECONDS` (default 10). `SIGINT` raises `KeyboardInterrupt` in `main()`, which closes the server and returns 0 (main.py, lines 44 to 50). [VERIFIED by reading; NOT RUN] If the process is still alive after the deadline, the harness kills it and reports a teardown error. `SIGTERM` is not used: the service has no handler for it, so the process ends without closing the server.

## 5. Exit codes and process behaviour

| Exit code | Source in code | Harness check |
|-----------|----------------|---------------|
| 0 | Normal stop after `SIGINT` (main.py) | Stop fixture expects 0 |
| 1 | `MigrationError` only: "Refusing to start" (main.py, lines 34 to 36). Also any unhandled exception: SQLite error during start, bind failure, SQLite older than 3.35 (main.py has no handler) | A migration test asserts the log contains "Refusing to start". Other exit-1 cases assert the traceback text, so an unrelated crash cannot pass as a migration refusal |
| 2 | `ConfigError`: invalid setting, or a missing seed password when the seed account must be created (main.py, lines 25 to 33; seed.py, lines 23 to 27) | The log names the variable. The harness asserts that no secret value appears in the log |

Other facts that process tests depend on [VERIFIED by reading]:
- `PORT=0` is accepted (config.py, line 136), but the bound port is not logged. The harness therefore chooses its own port.
- When the seed account must be created and the seed password is missing, the schema is already migrated before the refusal (factory.py, lines 25 to 34). The database file is left with the schema and no seed account.
- Waitress limits are constants in `app/server.py`, not environment settings: idle `channel_timeout` 15 s, `cleanup_interval` 5 s, request body limit 1 MiB.

## 6. Test data and isolation [PROPOSAL]

**Identities.**
- Each member has a unique email from the run id and random hex. No test reuses an email.
- Member names and passwords are placeholders. They are never real personal data.
- The date of birth is computed from the UTC date when the test runs.

**Seed admin.**
- Email `admin@gmail.com` (the seed email, fixed in code). Password generated per managed run and passed as `SEED_ADMIN_PASSWORD`. In external mode the password comes from `QA_SEED_ADMIN_PASSWORD`.
- Read-only. No test changes its role, status, password or profile.
- No test sends a wrong password to it. A lockout test uses its own member.
- Admin-only tests create an ADMIN with the seed token (BR-16) and use that account.
- A test that registers the seed email gets `409` and must not create anything.

**Cleanup.** Each worker's database file is discarded when the worker ends. A failed run keeps its files under `test-results/`. This replaces row-level cleanup, which the API cannot do (BR-34). It is a documented deviation from pytest-conventions ("creates and cleans up its own data"). [OPEN, OI-21]

**Tests that need their own service.** Any test that changes the database file, the seed configuration or the process uses `service_factory`. This includes all `process` tests and the whitebox tests that write.

**Parallel runs.** pytest-xdist is allowed. Each worker has its own service, file and port. `process` tests run serially in their own job.

## 7. Expected status codes and the contract

- The expected codes live in `qa/data/expected.py`. Each entry names its OpenAPI operationId.
- `tests/contract/` checks them against `docs/architecture/openapi/user-service.yaml`:
  - every operationId exists;
  - every expected status is declared for that operation;
  - every expected error code is in `components/schemas/Error/properties/error/properties/code/enum`.
- The contract does not declare some responses per operation. A visible list in the contract test holds these spec-level codes: `404 NOT_FOUND` for an unknown path, `405 METHOD_NOT_ALLOWED` with an `Allow` header, and the oversize-body status. The list is short and is reviewed when the spec changes.
- [VERIFIED by reading] The contract:
  - declares `NOT_FOUND` and `METHOD_NOT_ALLOWED` only in the top-level description and in the error enum, not on any path;
  - declares no 413 and no 500 on any path;
  - lists `VALUE_NOT_ALLOWED` in `ErrorDetail.code`, which the code does not use (the service README, open issue 3, says so).
- Oversize bodies: the code returns `400 VALIDATION_FAILED` for bodies over 64 KiB (web.py, lines 27, 87 to 88; README, line 165). The contract does not state the status. Waitress returns its own plain-text `413` at 1 MiB and above. The expected status is an open point (OI-23, which falls under OQ-037).
- OQ-037 (HTTP status codes) changes only `expected.py` and the spec-level list.
- OpenAPI changes need the user's approval (CLAUDE.md). The harness does not change the contract.

## 8. Markers and collection checks [PROPOSAL]

`pytest.ini` registers every marker, and `--strict-markers` is on.

| Marker | Applied to | Meaning | Checked at collection |
|--------|-----------|---------|------------------------|
| `tc("TC-REQ001-NN")` | every test | The test case it implements | The case exists in the case file and is `Automation: Yes`. The ID pattern is one constant, so NEW-4 can change it in one place |
| `ac("AC-n")` | every test (one or more) | Acceptance criteria covered | Each ID exists in REQ-001 |
| `p0`, `p1`, `p2` | every test | Priority of the case | Equal to the case's priority |
| `smoke` | P0 automated tests (21) | Pull-request gate | Requires `p0` |
| `regression` | all automated tests (70) | Full run | None |
| `api` | tests under `tests/api` (set by directory) | HTTP tests | None |
| `ui` | tests under `tests/ui` (set by directory) | Browser tests | None |
| `process` | tests that start or stop the service or assert a start-up exit code | Serial job | None |
| `whitebox` | tests that read or write the SQLite file | Managed mode only | Skips with a reason in external mode |
| `br("BR-n")` | every test (zero or more; with `ac`, or alone when the case has no acceptance criterion) | Business rules covered | Each ID exists in REQ-001 and is named in the case's Linked criteria. A test needs at least one `ac` or `br` |
| `quarantine` | a test that fails because of a named defect | Strict `xfail` | Reason must match `BUG-\d+` [OPEN, OI-26] |

A test with no `tc` fails collection. A test whose case is `Later` or `No` also fails collection, so the suite cannot hide an unautomated case.

## 9. Whitebox rules [PROPOSAL]

The whitebox layer exists for two needs: the token-expiry test (ADR-0006, decision 6) and checks that the stored token is a hash of the issued token (pytest-conventions, "Assertions"). Rules:

1. Managed mode only. The `whitebox` marker is required.
2. One module, `qa/data/whitebox_db.py`, the only SQL in the harness. Every statement is parameterised.
3. The path guard: a helper refuses any database path that the harness itself created for the current worker.
4. Expiry seam:
   - statement: `UPDATE auth_tokens SET expires_at = ? WHERE user_id = ?`;
   - value: the current UTC time minus one day, formatted `%Y-%m-%dT%H:%M:%SZ`. The service compares timestamps as text (repository.py, `expires_at > ?`). Another format, such as `+00:00`, gives a wrong comparison;
   - the helper asserts that at least one row changed;
   - the token row is kept (the service does not delete it on read);
   - the test asserts only `401 AUTHENTICATION_FAILED` on `GET /api/v1/users/me` after the change, not the lifetime value.
5. Approval needed before the first such test: [OPEN, OI-21] and a new acceptance criterion [OPEN, OI-22].

## 10. CI split [PROPOSAL, for qa-automation to write later]

Cross-reference: the full pipeline proposal (triggers, all jobs, artifacts, permissions) is [ADR-0013](../adr/0013-ci-pipeline.md), Proposed, awaiting user acceptance. This table is its input.

| Job | Trigger | Command (marker expression) | Notes |
|-----|---------|-----------------------------|-------|
| lint | every pull request | `ruff check qa`, `ruff format --check qa`, `pytest --collect-only` | Collection checks every marker and ID |
| smoke | every pull request | `pytest -m "smoke and not process"` | 21 cases, managed mode |
| regression | push to main, nightly, on demand | `pytest -m "regression and not process"` | 70 cases, including quarantine (strict `xfail`) |
| process | push to main, nightly, on demand | `pytest -m process -p no:xdist` | Serial. Start-up, exit codes, refusal |
| ui | later, when `qa/pages/` exists | `pytest -m ui` | Browsers installed only in this job |

Environments: a service environment (`pip install -e services/user-service`, runtime dependencies only) and a harness environment (`qa/`). Python 3.12 is the required interpreter for both [OPEN, OI-25]. The service's own suite runs in its own job, outside this design.

## 11. Harness configuration [PROPOSAL]

| Variable | Default | Purpose |
|----------|---------|---------|
| `USER_SERVICE_DIR` | `../services/user-service` (from `qa/`) | Service directory (`cwd` of the child process) |
| `USER_SERVICE_PYTHON` | `<USER_SERVICE_DIR>/.venv/bin/python` | Interpreter for the service |
| `USER_SERVICE_BASE_URL` | unset | External mode when set |
| `QA_SEED_ADMIN_PASSWORD` | unset | Seed password in external mode only |
| `QA_HTTP_TIMEOUT_SECONDS` | `10` | Timeout of every HTTP call |
| `QA_READY_TIMEOUT_SECONDS` | `15` | Readiness deadline |
| `QA_STOP_TIMEOUT_SECONDS` | `10` | Stop deadline before a kill |
| `QA_DOCS_DIR` | `../docs` | Case and requirement files for collection checks |
| `QA_RESULTS_DIR` | `../test-results/qa` | Logs, and the database file of a failed run |

Logs and failure output never print the seed password. Pytest's `--showlocals` is off by default and must stay off in CI.

## 12. Coverage

Counts checked against the case file [VERIFIED]:
- 125 cases: 70 `Automation: Yes` (P0 21, P1 42, P2 7), 54 `Later`, 1 `No`.
- The analysis groups the 55 non-automated cases as conflicts (42, 67, 70, 100), open business questions, design-only cases without an AC, the process harness (102 to 111), cases with no oracle or concurrency (122, 124, 125), and one manual-only case. The grouping was not re-checked case by case.
- The analysis says 44 of the 70 depend only on OQ-037. This was not checked.

Gaps:
1. **Token expiry has no AC and no test case.** AC-28 covers BLOCKED accounts only, although design 5.3 cites it for expired tokens. The case file already records the gap (line 339). Needs OI-22 and a new case.
2. **Idle connection timeout** (Waitress, 15 s) is not tested. Testing it needs a real wait of about 15 to 20 s. Left out until the owner asks for it.
3. **`GET /api/v1/health` returning 503 cannot be produced by deleting the database file.** `Database._connect` uses `sqlite3.connect`, which creates a new empty file, and `SELECT 1` then succeeds (db.py, lines 39 to 42 and 91 to 94). [VERIFIED by reading]
4. **Lock timeout (503 `SERVICE_UNAVAILABLE`).** A possible whitebox test: hold `BEGIN IMMEDIATE` on the file from another connection, set `SQLITE_BUSY_TIMEOUT_MS` to a small value, and call a write endpoint. Needs a case from the QA analyst.
5. **Oversize body status** is not fixed by the contract (section 7).
6. **Concurrency** (TC-124, TC-125) needs parallel HTTP calls. The client opens one connection per call, so threads do not share a connection. `HASH_WORKERS` (default 2) limits how many hashes run at once. Results are not measured yet.

## 13. Corrections to the qa-automation analysis [VERIFIED]

| Analysis said | Source shows |
|---------------|--------------|
| Service README says "3.15 only" | README "Requirements" says Python 3.12 or later; `pyproject.toml` says `>=3.12`. README line 142 names 3.15.2 only as the measurement interpreter. "3.15 only" is in the CLAUDE.md status line |
| NEW-3 covers the password | `load_settings()` also validates `SEED_ADMIN_FIRST_NAME`, `SEED_ADMIN_LAST_NAME` and `SEED_ADMIN_DATE_OF_BIRTH` on every start (config.py, lines 145 to 147). Design 6.1 (steps 1 and 3) and 10.1 say they are read only when the account is created |
| HOST, LOG_LEVEL and seed-profile variables missing from design 8 | Present in design 8 (revision 2, lines 476 to 482). README open issue 9 is stale |
| Phone rule drift (README issue 14) | Design 3.3 (revision 2) states the first-digit rule. README issue 14 is stale. The BR-2 and OQ-008 question is still open |
| Exit 1 means the database was refused | Only migration refusal is handled explicitly. Other failures also exit 1 (section 5) |
| No expiry test exists | A service-level test exists: `services/user-service/tests/unit/test_business_rules.py`, with the injected clock. The HTTP level has none |
| Expiry tests can use a short TTL | `AUTH_TOKEN_TTL_SECONDS` has a minimum of 1 (config.py, line 138). A short TTL still needs a real wait, which the rules forbid |

Confirmed as described: no delete route (routes.py); no rate limiting; no signal handler other than the default `SIGINT` path; token hash is SHA-256 hex (security.py, line 24); malformed IDs return 404 before the ownership check (accounts.py, lines 144 to 149); lockout threshold 3 is a constant (sessions.py, line 28); `GET /api/v1/users/me` is the only identity check other services use; the 64 KiB body limit and the 1 MiB Waitress limit; `APP_ENV` default `production` in code and README (design 8 says "no default"; see OI-29).

Other facts checked: `expiresIn` equals `AUTH_TOKEN_TTL_SECONDS` (sessions.py, line 142); the content-type check happens before authentication (routes.py, `_with_json_body`; README line 162). The design's check order (design 2.2) does not place 415 (OI-24).

Not checked: Python 3.12 and 3.13 behaviour. `python3.12` is installed at `<local path>/python3.12`, but no test run under it is recorded. Service behaviour in this section that is marked "by reading" has not been run.

## 14. Open items

| ID | Item | Owner | Blocks |
|----|------|-------|--------|
| OI-21 | **Open, not decided by the user.** Approve the whitebox seam for token expiry (section 9). Approve the rule that data is cleaned up by discarding the database (section 6). Approve the deviation from the skill's "freeze or inject time" rule for expiry | user | Expiry test; cleanup rule |
| OI-22 | **Open, not decided by the user.** Add an acceptance criterion for expiry: a valid token past its lifetime gets `401 AUTHENTICATION_FAILED` on protected endpoints. Written against the lifetime that login reports, not 8 hours (OI-8, OQ-036) | ba | Expiry case |
| OI-23 | Spec-level responses: document 404 and 405 (with `Allow`) on the paths, or in components. Decide the oversize-body status (400 in code; 413 is an option). OpenAPI change needs user approval. Falls under OQ-037 | architect, user | Spec-level list in contract test; oversize test |
| OI-24 | Order of checks for 415 (content type, before authentication in code and README) against 401 and 403, which design 2.2 does not state | architect, ba | Content-type tests |
| OI-25 | **Open, not decided by the user.** Python versions in CI: 3.12 as the required minimum, and whether 3.13, 3.14 or 3.15 are in the matrix. CLAUDE.md says 3.12+. The service was verified only on 3.15. Default used for now: CI minimum 3.12 | user | CI matrix beyond 3.12 |
| OI-26 | **Open, not decided by the user.** Quarantine: strict `xfail` (this design) or `skip` (pytest-conventions skill). Changing the skill is outside the agents' write boundaries. Default used for now: strict `xfail` | user | Quarantine marker (default in use) |
| OI-27 | Service README: remove stale open issues 9 and 14, state the seed-variable behaviour, and state the verified Python versions | developer | Documentation only |
| OI-28 | Optional: log the bound port when `PORT=0` | developer | None (harness picks its own port) |
| OI-29 | `APP_ENV` default: design 8 says "no default", code and README say `production`. Choose the documented wording | architect | None (both fail closed) |
| NEW-3 | Seed variables validated on every start (section 13). Confirm by running: an existing seed account with an invalid `SEED_ADMIN_PASSWORD` should start under the design, and exits 2 in the code. File a BUG after the run | developer (run), qa-analyst (BUG) | Seed tests for AC-21, AC-22 |
| NEW-4 | **Open, not decided by the user.** Test ID format: `TC-<ticket>-<nn>` (CLAUDE.md) or `TC-REQ001-NN` (case file). Default used for now: `TC-REQ001-NN`, as in the case file | user | `tc` pattern (default in use) |
| NEW-7 | **Open, not decided by the user.** CI seed password: GitHub Secret, or a value generated per run (ADR-0006, decision 12). Default used for now: seed password generated per run in managed mode | user | CI secret (default in use) |
| OI-30 | **Open.** Confirm that the managed child owns the port before readiness is accepted, for example with a log line naming the bound port (ADR-0006, Implementation notes, Note 1). The log line is OI-28 (developer) | qa-automation | None |
| OI-31 | **Open.** Reaper for stale service processes left by a SIGKILLed run, using `service.pid` in the run directory (ADR-0006, Implementation notes, Note 2) | qa-automation | None |

**Status at acceptance (2026-11-16).** The owner accepted ADR-0006 as written. The user has not decided OI-21, OI-22, OI-25, OI-26, NEW-4 or NEW-7. Until they do, the defaults above apply, except that OI-21 and OI-22 have no default: the expiry test (section 9, and the `whitebox` expiry case) is out of scope and is not written. The other open items are unchanged.
| OQ-037 | HTTP status code set and validation code (400 or 422) | user | Expected-codes values |
| OQ-006 | Email rule. Case-insensitive uniqueness is ASCII-only (README issue 11) | ba | Non-ASCII email tests |
| P-A, P-B, P-D, P-E | Test-plan conflicts (test plan lines 195 to 199) | ba | Cases 42, 67, 70, 100 |

## 15. Implementation notes (2026-11-16)

Two implementation notes were added to ADR-0006 on 2026-11-16, in its section "Implementation notes (2026-11-16)". They cover a known limit of the readiness probe (a foreign process on the port could answer it; the probe is not proof of ownership), and the SIGTERM-to-KeyboardInterrupt conversion with the process-group stop, including SIGKILL behaviour. Two open follow-ups are owned by qa-automation. See [ADR-0006](../adr/0006-test-automation-framework.md#implementation-notes-2026-11-16).
