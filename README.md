# Photographer Website

> **Status: work in progress.** This project is under active development. Features, content and
> design are not final, the public site is not deployed, and some pages still show placeholders.

A bilingual (English and French) website for a family and portrait photographer, with a public
gallery of packages, an About page, sign-in and registration, and a client area where a client sees
the photos of their own photo session.

The project is also a working example of a microservice backend, a server-rendered web frontend,
and an automated test framework, built with a team of AI agents.

## Languages and technologies

| Area | Language and tools |
|------|--------------------|
| Backend services | Python 3.12+, Flask, Waitress, SQLite (one database file per service) |
| Web frontend | Python (Flask, Jinja2 templates), HTML, CSS, a small amount of JavaScript |
| Data | SQL (SQLite migrations), YAML (OpenAPI 3 contracts) |
| Tests | Python, pytest, Playwright (`pytest-playwright`) |
| CI | GitHub Actions |
| Documentation | Markdown (requirements, ADRs, architecture, QA cases and reports), English only |
| Design mockup | HTML design canvas (`docs/design/photo-site/`) |

The website itself is in English by default, with a French version (`/fr/`).

## Services and ports (local development)

| Service | Port | Purpose |
|---------|------|---------|
| `services/user-service` | 8001 | Accounts, sign-in, tokens, roles |
| `services/photo-service` | 8002 | Photo upload, metadata removal, likes, selection |
| `services/catalog-booking-service` | 8003 | Packages, availability and bookings |
| `services/web` | 8004 | Public site and client area (server-rendered, no database) |

Each service owns its own SQLite database and talks to other services only through their REST
APIs (JSON over HTTP, contracts in `docs/architecture/openapi/`).

## Repository layout

```
services/        microservices (application code and their unit and API tests)
qa/              automated test framework (pytest, Playwright): API and UI tests
docs/
  requirements/  business requirements (REQ-NNN, acceptance criteria, business rules)
  adr/           architecture decision records
  architecture/  service designs and OpenAPI contracts
  qa/            test plans, test cases, bug reports and screenshots
  design/        approved design mockup of the website
.claude/         AI agent definitions, skills and hooks (see below)
.github/         CI workflow
```

## How the project is built: the agent team

The project is developed by a set of AI agents, each with its own role and write boundary, under the
direction of an orchestrator that asks the project owner for approval at each gate.

| Agent | Role | Writes to |
|-------|------|-----------|
| `ba` | Requirements, glossary, open questions | `docs/requirements/` |
| `architect` | Service boundaries, ADRs, REST contracts | `docs/adr/`, `docs/architecture/` |
| `developer` | Service implementation, SQLite, unit and API tests | `services/` |
| `code-reviewer` | Read-only review of application code | none |
| `qa-analyst` | Test plans, test cases, manual and browser checks, bug reports | `docs/qa/` |
| `qa-automation` | pytest and Playwright framework, CI pipeline | `qa/`, `.github/workflows/` |
| `qa-reviewer` | Read-only review of automated tests | none |

The standard flow for a feature: requirements, then architecture and contracts, then implementation
with tests, then code review, then QA cases, then automation, then QA review. Findings marked as
blockers or major go back to the author. Requirements, architecture decisions and contract changes
need the owner's approval before development continues. Reusable guidance for the agents lives in
`.claude/skills/`.

## How test automation works

The automated tests live in `qa/` and are written in Python with pytest.

- **Layers.** API tests call the services over HTTP. UI tests use Playwright (Chromium) against the
  running website, with page objects in `qa/pages/`.
- **Managed mode.** The test harness starts the services itself on free local ports, runs the tests
  and stops the processes. No Docker is used, locally or in CI.
- **Traceability.** Every automated test carries markers that link it to a test case (`tc`), an
  acceptance criterion (`ac`) or a business rule (`br`). A collection check fails if a case marked
  as automated has no test, or a test has no matching case.
- **Priorities and selection.** Tests are marked `p0`, `p1` or `p2`; `smoke` marks the critical
  P0 subset, and `regression` marks the full suite. The `ui` and `api` markers select the layer.
- **Reliability rules.** No `time.sleep` and no retries that hide flakiness. Each test creates and
  cleans up its own data. Selectors prefer roles and labels.
- **CI.** `.github/workflows/ci.yml` runs lint and type checks, the service tests, OpenAPI contract
  validation and the API smoke suite on every change. The UI suite is planned to run after merge
  without blocking it, until it proves stable.

Run the API tests from `qa/` with `.venv/bin/pytest -m api`, and the UI tests with `.venv/bin/pytest -m ui`
(the website must be running on `WEB_BASE_URL`, by default `http://127.0.0.1:8004`).

## Running the services locally

Each service has its own virtual environment and a README with the exact commands:

- `services/user-service/README.md`
- `services/photo-service/README.md`
- `services/catalog-booking-service/README.md`
- `services/web/README.md`

Secrets and local data (`.env` files, SQLite databases, uploaded photos, test output) are never
committed; see `.gitignore`.

## Not yet done

- Public deployment and hosting.
- Real content: contact details, statistics, the photographer's biography photo rights, and package prices.
- Time slots and online booking on the website.
- The Works gallery and client photo selection (planned for a later release).
