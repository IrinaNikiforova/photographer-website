# QA automation: user-service API tests

Black-box API tests for the user-service (REQ-001). The harness calls the service only over HTTP. It never imports
service code. Design: `docs/adr/0006-test-automation-framework.md` and `docs/architecture/test-automation.md`.

## Setup

The harness and the service use separate Python environments (ADR-0006, decision 2).

```sh
cd qa
/path/to/python3.12 -m venv .venv          # Python 3.12 or later
.venv/bin/python -m pip install -e ".[dev]"
```

The service needs its own environment at `services/user-service/.venv` (the default). Override it with
`USER_SERVICE_PYTHON`. API tests need no browser. Do not run `playwright install` for this step.

Secrets and settings can be set in the shell or in `qa/.env` (git-ignored). The shell wins over `.env`.

## Run

Run from `qa/`. JUnit XML is written to `../test-results/qa/junit-qa.xml`, and logs and failed-run files go to `../test-results/qa/`. Both are git-ignored.

```sh
.venv/bin/pytest                      # all automated tests (managed mode)
.venv/bin/pytest -m smoke             # P0 cases, the pull-request gate
.venv/bin/pytest tests/api/users_create
```

**Managed mode (default).** Each pytest worker starts one service process with `python -m app` in the service directory.
It gets a free loopback port, its own SQLite file, and a seed admin password generated for the run. The child gets an
allowlisted environment only, so a locally exported `APP_ENV` or `SEED_*` variable cannot change the run. The child
leads its own process group. The service is stopped with SIGINT sent to that group, and killed (SIGKILL to the group)
after `QA_STOP_TIMEOUT_SECONDS`. Its PID is written to `service.pid` in the run directory. The run directory under
`test-results/qa/` is removed only when all of these hold: the session passed, the session was not interrupted
(Ctrl-C or SIGTERM), the service exited with code 0, and it did not exit early. Otherwise it is kept.

Process cleanup, as tested:
- SIGTERM to pytest runs fixture teardown, and the service is stopped. SIGTERM is converted to `KeyboardInterrupt`
  while the service runs (`tests/conftest.py`), because Python would otherwise end without teardown. Ctrl-C is
  expected to take the same path; this was not tested.
- A failed start, a readiness timeout or an interrupt during start kills the child before the error propagates.
- SIGKILL to pytest cannot be handled in-process. The service then keeps running. Find it with the PID in
  `service.pid` (`kill <pid>`) and delete the run directory. No automatic reaper exists yet.

**External mode.** Set `USER_SERVICE_BASE_URL` to a running service and `QA_SEED_ADMIN_PASSWORD` to its seed admin
password. Tests that need a managed service are not part of this suite yet. No test changes the seed account.

| Variable | Default | Purpose |
|----------|---------|---------|
| `USER_SERVICE_DIR` | `../services/user-service` | Service directory (managed mode) |
| `USER_SERVICE_PYTHON` | `<service dir>/.venv/bin/python` | Interpreter for the service |
| `USER_SERVICE_BASE_URL` | unset | External mode when set |
| `QA_SEED_ADMIN_PASSWORD` | unset | Seed password, external mode only |
| `QA_HTTP_TIMEOUT_SECONDS` | `10` | Timeout of each HTTP call |
| `QA_READY_TIMEOUT_SECONDS` | `15` | Readiness deadline of a managed service |
| `QA_STOP_TIMEOUT_SECONDS` | `10` | Stop deadline before a kill |
| `QA_DOCS_DIR` | `../docs` | Case, requirement and contract files |
| `QA_RESULTS_DIR` | `../test-results/qa` | Logs and the database of a failed run |

## Checks

```sh
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/pytest --collect-only       # runs every link check without starting a service
```

At collection, the root `conftest.py` checks every test:

- exactly one `tc("TC-REQ001-NN")` marker, and that case exists in the test-case file with `Automation: Yes`;
- at least one `ac("AC-n")` or `br("BR-n")` marker; each `ac` is an AC in REQ-001 and each `br` is a BR in REQ-001, both linked to the case in the test-case file (the case's Linked criteria line);
- exactly one of `p0`, `p1`, `p2`, equal to the case priority; `smoke` requires `p0`;
- one test function per case.

It also checks that every expected status and error code in `data/expected.py` is declared by
`docs/architecture/openapi/user-service.yaml`. A failed check stops the run before any test starts.

Reverse traceability: on a full-suite run, every case marked `Automation: Yes` must have a test. A case without one
must be in `UNAUTOMATED_ALLOWLIST` (`data/case_index.py`) with a reason. The terminal summary prints the check result and
every allowlisted case with its reason. An allowlist entry fails the run once its case is no longer `Automation: Yes`
or a test covers it. The check runs only when the collected paths are the whole `tests/` directory, so a partial run
(for example `pytest tests/api/security`) prints "skipped".

## Layout

```
config/settings.py     environment variables and qa/.env, frozen Settings
clients/               HTTP client on Playwright APIRequestContext (never asserts), one module per resource
data/expected.py       the only expected statuses and error codes, each with its operationId
data/identities.py     run id, unique emails (example.com), placeholder names and passwords
data/factories.py      members created through the API
data/case_index.py     reads the case and requirement files for the collection checks
support/contract.py    OpenAPI loader and response checks
support/service_process.py  managed service: start, readiness, stop, logs
tests/api/             API tests by resource (one module per group of cases)
conftest.py            collection checks (root)
tests/conftest.py      fixtures: service, seed_admin_token, api, make_member
```

`pages/` (Page Objects), `tests/ui/` and browser tests come with the UI. `data/whitebox_db.py` and
`clients/raw_http.py` are placeholders with no code.

## UI tests (`tests/ui/`, marker `ui`)

Browser tests of the web site (`services/web`, REQ-004) with pytest-playwright and Chromium. Design: ADR-0015 D5.
Page objects are in `pages/`; visible texts per language are in `data/ui_text.py`.

**Preconditions (not started by the harness).** The web site and the user-service it calls must already run. The
harness does not start `web` yet (ADR-0015 D1 to D3 are not implemented).

```sh
cd services/user-service && APP_ENV=development .venv/bin/python -m app   # 127.0.0.1:8001 (its README)
cd services/web && WEB_APP_ENV=development .venv/bin/python -m app       # 127.0.0.1:8004 (its README)
cd qa && .venv/bin/python -m playwright install chromium                 # only if Chromium is missing
.venv/bin/pytest -m ui
```

| Variable | Default | Purpose |
|----------|---------|---------|
| `WEB_BASE_URL` | `http://127.0.0.1:8004` | The running web site |
| `UI_USER_SERVICE_BASE_URL` | `http://127.0.0.1:8001` | The user-service that the web site calls. UI tests create their accounts here through `POST /api/v1/users` |

Each UI test creates its own accounts with run-unique `example.com` emails. The user-service has no delete endpoint
(BR-34), so these accounts stay in the database of the service at `UI_USER_SERVICE_BASE_URL`. Point it at a
throwaway database. Never run these tests against a service whose data you need.

Traceability for UI tests: REQ-004 has no test-case file yet. A UI test therefore has no `tc` marker. It carries
`ac("AC-n")` (a REQ-004 acceptance criterion, checked at collection) and/or `bug("BUG-NNN")` (a file must exist in
`docs/qa/bugs/`), and exactly one of `p0`, `p1`, `p2`. UI tests are not part of `regression` (they need Chromium and
run in their own job).

Artifacts: a trace, a video and a screenshot of a failed UI test are kept under `../test-results/qa/ui/`.

## Add a test

1. Pick an automatable case (`Automation: Yes`) in `docs/qa/test-cases/REQ-001-user-management.md`. Use its test
   data and its ID exactly.
2. Write the test in the module for its resource. Add `tc`, one `ac` per acceptance criterion the case links to, and
   the priority. Add `smoke` for P0. The docstring names the case and the ACs.
3. Use `api` and `make_member`. Create the data the test needs. Never change the seed admin.
4. Use `expected.py` for statuses and codes, and `assert_response` for the check. Do not write status numbers in tests.
5. Run `pytest --collect-only`, then the test.

## Not in this step

- Process tests (TC-REQ001-102 to 111) and white-box tests (`process`, `whitebox` markers). They need `service_factory`.
- Token-expiry test: waits for OI-21 and OI-22.
- UI tests (`pages/`, `ui` marker).
- Cases with no acceptance criterion in REQ-001 (see the handoff report): the `ac` rule cannot be met for them.
- The CI workflow (`.github/workflows/ci.yml`, ADR-0013) is not written by this step.
