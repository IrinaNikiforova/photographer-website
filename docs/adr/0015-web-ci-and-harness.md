# ADR-0015: CI and test harness changes for the web frontend

- Status: Accepted (owner decisions, 2026-12-11)
- Date: 2026-12-11
- Related requirements: none directly. CI and the harness are delivery decisions, not product behaviour. The web tests trace to the requirements through the frontend design (REQ-001 BR-25, BR-40, BR-46, BR-62; AC-28, AC-61; REQ-002 and REQ-003 as listed in ADR-0014; REQ-004 for the bilingual site, Draft).
- Related ADRs: ADR-0014 (web frontend and browser session, Accepted 2026-12-11; decisions 1, 3, 4, 14, 15), ADR-0006 (test framework, Accepted; decisions 2, 3, 4, 8, 10), ADR-0013 (CI pipeline, Accepted 2026-12-10; D3, D11, D12), ADR-0005 (Flask on Waitress), ADR-0002 (one SQLite file per service).
- Amends by reference (owner decision 1): ADR-0013 and ADR-0006. This ADR does not replace them. Their text and status are not edited. The changed rows and items are listed in the Decision section (D4 to D7 for ADR-0013, D1 to D3 for ADR-0006). A reader of either ADR must also read this ADR.
- Design: `docs/architecture/frontend.md`, section 9 (testing approach) and section 13 (owner decisions and open items).
- Open items closed by this ADR: OI-43 (CI and harness change for `web`), OI-44 (runner for `web` unit tests, closed by D4), OI-66 (health route of `web` for the readiness probe, owner decision 10).

## Context

ADR-0014 places a new component, `services/web/`, between the browser and the three REST APIs. It has no SQLite file and serves HTML. Its tests were not yet in CI. ADR-0014 decision 15 and `frontend.md` section 9 said that the CI and harness changes need a separate ADR, written after the owner agrees. The owner agreed on 2026-12-11, and this ADR records the owner's answer to each item.

The state before this ADR, as recorded in the accepted ADRs:

- ADR-0013 D3 defines seven jobs. Five are merge-blocking: `service-lint`, `service-test` (both for `services/user-service`), `openapi-lint`, `qa-lint` and `qa-smoke`. `qa-regression` and `qa-process` run after merge. D11 leaves the UI (Playwright) job for later, and D12 names the five merge-blocking checks that the owner sets in branch protection (OI-37).
- ADR-0006 decision 3 starts one managed process: `user-service`. The harness picks a free loopback port and passes an explicit, minimal environment. Decision 4 says the harness uses the live server, not the Flask test client.
- The frontend design (`frontend.md`, section 9) needed three things that did not exist yet: a Python job for `services/web` (unit and contract tests with a fake upstream), managed mode for four processes (`user-service`, `photo-service`, `catalog-booking-service`, `web`), and a UI job with browsers.
- Port 8004 is the port of `web` for local development and external use (ADR-0014 decision 14: `WEB_PORT`, default `8004`). Ports 8001 to 8003 belong to the three APIs.

Constraints that shape the choices:

- No Docker, no Kubernetes, no new infrastructure (CLAUDE.md; ADR-0006 decision 3).
- Required checks must always report. A job that is skipped or renamed leaves a required check pending or missing, and that blocks merges (ADR-0013 D1 and D12).
- Each service has its own interpreter environment and its own SQLite file (ADR-0006 decision 2; ADR-0002).
- Tests create their own data and do not use time sleeps or automatic retries (CLAUDE.md).
- A managed child process must not inherit local variables that change a run (ADR-0006 decision 3).

## Decision (accepted, owner answers of 2026-12-11)

Summary of the owner's answers. Each row is developed in the sections below.

| # | Question | Owner answer | Section |
|---|----------|--------------|---------|
| 1 | Form: amend ADR-0013 and ADR-0006, or supersede them | Amend by reference. Both ADRs stay as they are | Decision, intro |
| 2 | Web Python job shape | B1: `web-lint` and `web-test`, mirroring the service jobs | D4 |
| 3 | Web jobs merge-blocking | Yes | D4, D6 |
| 4 | Managed-mode launch policy | Start by dependency: `web` starts after `user-service`, `photo-service` and `catalog-booking-service` | D1 |
| 5 | Python environment per service in managed mode | One environment per service | D1 |
| 6 | Port policy | Each process gets a free port. `WEB_PORT` 8004 is only the local and external default | D2 |
| 7 | Cookie `Secure` in browser (UI) runs | `Secure` stays on, also in UI tests. The harness does not set `WEB_COOKIE_SECURE=false` | D3 |
| 8 | UI job timing | C1: `ui-regression`, after merge, non-blocking | D5 |
| 9 | Promotion from post-merge to blocking | 14 green days without a quarantined UI test | D5 |
| 10 | Readiness check for `web` | `GET /api/v1/health`, served without authentication (OI-66 closed) | D1, D2 |

### D1. Managed mode for four processes (ADR-0006 decision 3, amended; owner decisions 4, 5 and 10)

The harness gets a generic managed-service launcher with one entry per service. Each entry has: the interpreter variable (`<SERVICE>_PYTHON`, default `services/<name>/.venv/bin/python`), the working directory `services/<name>`, the run-directory SQLite path (where the service has one), a free loopback port, the readiness path `GET /api/v1/health`, and an explicit environment allowlist.

- **Start by dependency (owner decision 4, option A1).** A fixture starts the services in its dependency set. Tests that need only `user-service` start one process, as today. A test of `web` starts `user-service`, `photo-service` and `catalog-booking-service`, and then `web`. `web` starts after all three, because it needs all three URLs. Each process has its own stop, its own log and its own process group (ADR-0006 note 2).
- **One Python environment per service (owner decision 5).** Each process runs in its own interpreter environment (`services/<name>/.venv`). A job creates four environments when it needs `web`. No shared runtime environment is used, so a service cannot import another service's module by mistake.
- **Readiness (owner decision 10).** The readiness probe for `web` is `GET /api/v1/health`, as for the other services. The route is served without authentication and does not call an upstream service (`overview.md`, health endpoint in section 3.1; `frontend.md` section 6).
- Option A2 (start all four for every worker) and option A3 (fixed ports 8001 to 8004 in managed mode) are rejected. A2 makes every user-only test pay for three extra processes. A3 collides with parallel workers and with a developer's local services, and it weakens the port-ownership check in ADR-0006 note 1.

Per-worker cost: each worker that uses the `web` dependency set runs four processes. Process start time and memory were not measured. qa-automation records the real durations before the timeouts in D7 are accepted (OI-67).

### D2. Ports (ADR-0006 decision 3, amended; owner decision 6)

- In managed mode, the harness chooses a free loopback port for each process and passes it explicitly (`WEB_PORT=<free port>`, and the upstream URLs of the same run). The harness never relies on a default port in managed mode.
- `8004` is the default for local development and for external mode (ADR-0014 decision 14). CI in managed mode never uses 8004, so parallel workers do not collide.
- External mode gets `WEB_BASE_URL` and the three upstream URLs only when a test needs an external `web`. No CI job in this ADR needs them. They are deferred until a job needs them.

### D3. Environment of the managed `web` process (ADR-0006 decision 3, amended; owner decision 7)

- `WEB_SECRET_KEY` is generated per run by the harness, as the seed password is (ADR-0013 D9 option 2). No CI secret. No default value is used (ADR-0014 decision 14).
- `WEB_COOKIE_SECURE` stays at its default, `true`, in every harness run, including the UI (browser) runs. The harness does not set it to `false`. This is the owner's answer. It is stricter than the earlier recommendation (option W1), which set `false` for UI runs. The owner's answer means the production default is tested in the browser too. The consequence is recorded under "Not verified" (a browser must store a `Secure` cookie on the managed origin).
- The upstream URLs (`WEB_USER_SERVICE_BASE_URL` and the two others) point at the managed processes of the same run. `WEB_` variables from the developer's shell are not inherited (the allowlist, ADR-0006 decision 3).
- The seed admin password is needed by the harness only for the `user-service` process, and only as ADR-0013 D9 decides.

### D4. Python jobs for `services/web` (ADR-0013 D3, amended by reference; owner decisions 2 and 3)

Two new jobs, mirroring the existing pattern of ADR-0013 D3 (option B1).

| Job | Commands (in `services/web`) | Triggers | Merge-blocking | Timeout (min) |
|-----|------------------------------|----------|:--:|:--:|
| `web-lint` | `ruff check .`; `ruff format --check .`; `mypy app` | pull_request, push to main, nightly, workflow_dispatch | yes | 10 |
| `web-test` | `pytest` with JUnit output (unit tests and contract tests with a fake upstream; no live service) | pull_request, push to main, nightly, workflow_dispatch | yes | 15 |

- Environment: `services/web/.venv`, `pip install -e ".[dev]"`, Python 3.12 (ADR-0013 D8 option A). Caching as ADR-0013 D6.
- The contract tests read the OpenAPI files in `docs/architecture/openapi/`. They do not start the APIs.
- The two jobs are merge-blocking (owner decision 3). They are added in the same change that creates `services/web/`. A required check that never runs leaves the merge blocked. The owner adds the check names to branch protection only after each job has reported once on `main`.
- Rejected alternatives (unchanged from the proposal): B2, one job `web-check` (acceptable, not chosen); B3, a matrix in the existing jobs (renames the required checks); B4, a non-blocking web job (no protection).

### D5. UI job (Playwright, ADR-0013 D11; owner decisions 8 and 9)

The UI job installs Chromium only in that job (ADR-0013 D11). It runs the `ui` marker, starts the four managed processes (D1 to D3), and needs no database access from the test code.

- **Option C1, chosen (owner decision 8).** The job is named `ui-regression`. It runs after merge, on push to main, nightly and on demand, and it is non-blocking. Timeout 40 minutes, to be measured.
- **Promotion to blocking (owner decision 9).** A later ADR moves the UI job to pre-merge blocking when the UI job has been green for 14 green days, with no quarantined UI test. The counting rule is not yet defined (OI-69).
- Option C2 (a pre-merge `ui-smoke` job now) and option C3 (the full UI suite before merge) are not chosen for the first delivery.
- Browser binaries: not cached in the first version (ADR-0013 D6 leaves this to the UI job). Caching is a follow-up after the install time is measured (OI-67).
- Dependency: the UI job cannot run before D1 to D3 exist and before the first `ui` case exists in `qa/pages/`. ADR-0006 decision 10 says the same.

### D6. Effect on the merge-blocking list (ADR-0013 D12, amended by reference)

Merge-blocking checks after this ADR (7):

| Check | Source |
|-------|--------|
| `service-lint` | ADR-0013 D3 |
| `service-test` | ADR-0013 D3 |
| `openapi-lint` | ADR-0013 D3 |
| `qa-lint` | ADR-0013 D3 |
| `qa-smoke` | ADR-0013 D3 |
| `web-lint` | D4 of this ADR |
| `web-test` | D4 of this ADR |

- `ui-regression` is not merge-blocking (D5). `qa-regression` and `qa-process` stay post-merge.
- `qa-smoke` keeps its name and its merge-blocking status. Its runtime rises when a web smoke case exists, because D1 starts up to four processes. The change is in the harness code, not in the job list.
- If the owner later accepts an OpenAPI file for `web` (OI-54), the file is added to the explicit list in ADR-0013 D5. No new job.
- Each name in the list is a branch-protection entry (OI-37). A rename after the check is required blocks merges until branch protection is updated. The owner sets the seven checks as required on `main`.

### D7. Job table additions (extends ADR-0013 D3; applies once the workflow is changed)

These rows extend ADR-0013 D3. ADR-0013 itself is not edited.

| Job | pull_request | push to main | nightly | workflow_dispatch | Merge-blocking | Timeout (min) |
|-----|:--:|:--:|:--:|:--:|:--:|:--:|
| `web-lint` | yes | yes | yes | yes | yes | 10 |
| `web-test` | yes | yes | yes | yes | yes | 15 |
| `ui-regression` | no | yes | yes | yes | no (post-merge) | 40 |

qa-automation writes these rows in `.github/workflows/ci.yml`. Nothing in this ADR changes the workflow file, `qa/` or any service.

## Alternatives considered

Each alternative is listed with its main trade-off. The chosen option per item is in the Decision section.

- **Form.** Amend by reference (chosen): the two accepted ADRs stay unchanged and this ADR lists every change. Supersede ADR-0013 and ADR-0006: more rewriting than the change needs.
- **Harness scope.** Lazy start by dependency (chosen): the smallest cost for user-only tests. Start-all (A2): simple but slow for every test. Fixed ports (A3): collides, and weakens the port-ownership check.
- **Environments.** One environment per service (chosen): four installs per `web` job, a few seconds each. One shared runtime environment: fewer installs, but a service can import another service's module by mistake.
- **Web job shape.** Two jobs (chosen): clearest feedback, matches ADR-0013. One job `web-check`: one required check, less clear failure. Matrix: renames the required checks. Non-blocking: no protection.
- **UI timing.** Post-merge `ui-regression` (chosen): no browser install on pull requests, no UI flakiness blocks a merge, but a UI break reaches `main` first. Pre-merge smoke plus post-merge regression: protection, with the install cost on each pull request. Full pre-merge: too slow.
- **Cookie `Secure` in UI runs.** Always on (chosen): tests the production default in the browser. Off for UI runs only: a browser needs no `Secure` support on the loopback origin, but the browser path then differs from production.

## Consequences

Positive:
- The web code gets the same automatic checks as the APIs (lint, type check, unit and contract tests) before merge.
- Managed mode can test the whole first-delivery path (browser to `web` to the three APIs) with real processes, in the same harness.
- No Docker, no new CI platform, no secret for the default path. Fork pull requests keep working for the managed-mode jobs.
- The production cookie default (`Secure`) is tested in the browser as well.

Negative:
- Two more required checks (seven in total), and a longer `qa-smoke` run when web smoke cases exist.
- Managed mode starts up to four processes per worker, each in its own environment. Start cost, memory and the foreign-responder risk (ADR-0006 note 1) grow.
- UI breaks reach `main` before they are seen (`ui-regression` is post-merge).
- UI tests depend on a browser that stores a `Secure` cookie on the managed origin. If it does not, the UI job cannot log in and the design must change (see "Not verified").

Follow-up work:
- Architect: confirm `GET /api/v1/health` for `web` in `overview.md` (the health endpoint is still marked ASSUMPTION) with the overview revision (OI-41). The design section 6 already lists the route.
- Developer: add `services/web/` with `pyproject.toml`, the README commands and the unit and contract tests (`frontend.md` section 9). The developer does not change `.github/workflows/`.
- QA automation: extend the harness launcher (D1 to D3), add the `web-lint`, `web-test` and `ui-regression` jobs (D7) and record the measured durations and the pinned versions (OI-67). Changes to `qa/` and `.github/workflows/` are made only in the change that adds the jobs.
- QA automation: verify with Chromium that a `Secure` cookie set by `web` on the managed loopback origin is stored and sent back, before the first UI test is merged.
- User: set `web-lint` and `web-test` as required checks in branch protection, after each has reported once on `main` (OI-37).

## Open items

| ID | Item | Owner | Blocks |
|----|------|-------|--------|
| OI-54 | OpenAPI file for `web` (affects the `openapi-lint` list only if a file is written) | user | Nothing in this ADR |
| OI-67 | Measured durations and pinned versions for the new jobs (D7), and the Chromium install time (caching, and the promotion work) | qa-automation | Timeouts in D7; caching |
| OI-69 | Counting rule for promotion (D5, decision 9): "14 green days" needs a definition: consecutive calendar days, one green `ui-regression` run per day, and whether a red run resets the count | user | Promotion of `ui-regression` to blocking |

Closed by this ADR: OI-43 (D4 to D7), OI-44 (D4), OI-66 (decision 10).

## Not verified

- No CI run was made. The job names, the timeouts and the durations are proposals, not measurements.
- The Python 3.12 interpreter for `services/web` was not run. `services/web/` does not exist yet.
- The number of processes and their start time under managed mode were not measured.
- The Chromium install time on `ubuntu-24.04` was not measured.
- Cookie `Secure` on the loopback origin: the earlier rationale (a browser does not store a `Secure` cookie over plain `http://127.0.0.1`) was not checked in this environment. Current browsers are believed to treat loopback origins as secure, but this must be verified with the harness's Chromium before the UI job depends on it (qa-automation, follow-up above). If it fails, the owner must decide again on D3.
- Branch protection on GitHub was not inspected. The owner's current settings for OI-37 are unknown.
