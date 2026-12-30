# Photographer Website MVP

## Language

- The user writes prompts in Russian.
- All documentation, code comments, commit messages, and generated files (requirements, ADRs, design docs, READMEs, test cases, bug reports, CI configuration) must be written in English.
- Replies to the user follow the user's language (Russian).

## Project overview

Backend for the Photographer Website MVP, built as microservices.

- **Language:** Python 3.12+
- **Architecture:** microservices. Each service owns its data and has its **own SQLite database file**. No service reads or writes another service's database.
- **APIs:** **REST over HTTP with JSON** for all client-facing and inter-service APIs (see [docs/adr/0001-rest-api-style.md](docs/adr/0001-rest-api-style.md)). Each service publishes an OpenAPI 3 spec in `docs/architecture/openapi/<service>.yaml`; the spec is the contract.
- **Testing:** Python, pytest, Playwright (`pytest-playwright`), GitHub Actions. Automation lives in `qa/`. CI is one workflow, `.github/workflows/ci.yml` (ADR-0013). No Docker, locally or in CI: the harness starts the service process itself (managed mode, ADR-0006, decision 3).

## Repository layout

```
.claude/agents/        # subagent definitions (see "Agents" below)
.claude/skills/        # reusable skills the agents read (see "Skills" below)
.claude/hooks/         # guard scripts used by agent hooks (agent_guard.py)
docs/
  requirements/        # REQ-NNN files, glossary, open questions (owner: BA)
  adr/                 # ADR-NNNN decision records (owner: architect)
  architecture/        # overview, service designs, OpenAPI specs (owner: architect)
  qa/                  # test plans, test cases, reports, bugs (owner: QA analyst)
services/<name>/       # microservice code (owner: developer), created as services are defined
qa/                    # automated test framework (owner: QA automation)
.github/workflows/     # CI pipeline, ci.yml (owner: QA automation; ADR-0013)
```

## Agents and workflow

Use the project subagents for their roles. Each agent has its own tool access and write boundaries.

| Agent | Role | Writes to |
|-------|------|-----------|
| `ba` | Requirements, glossary, open questions | `docs/requirements/`, `docs/README.md` |
| `architect` | Service boundaries, ADRs, REST contracts | `docs/adr/`, `docs/architecture/` |
| `developer` | Service implementation, SQLite, tests | `services/` |
| `code-reviewer` | Read-only review of application code | none |
| `qa-analyst` | Test plans, test cases, manual and exploratory testing, bug reports | `docs/qa/` |
| `qa-automation` | pytest and Playwright framework, CI pipeline | `qa/`, `.github/workflows/` |
| `qa-reviewer` | Read-only review of automated tests | none |

Standard flow for a feature:

1. `ba` documents requirements with acceptance criteria (REQ-NNN, AC-N).
2. `architect` records decisions (ADR) and service contracts (OpenAPI).
3. `developer` implements the service with unit and API tests.
4. `code-reviewer` reviews application code; `developer` fixes findings.
5. `qa-analyst` writes test cases and plan from the requirements, tests the ticket, and files bugs.
6. `qa-automation` automates the cases marked `Automation: Yes`.
7. `qa-reviewer` reviews the tests; `qa-automation` fixes findings.

Agents do not edit files outside their write boundaries. If a fix belongs to another role, the agent reports it in its handoff report and the orchestrator routes it.

## Orchestration

The main session is the orchestrator. It does not write requirements, code, tests, or docs itself. It delegates every task to the subagent that owns it and checks the result.

For each step:

1. Start the owning subagent with a clear task, the input files, and the expected output file.
2. Read the agent's handoff report (see the `handoff-contracts` skill) and check that the output file exists and is complete.
3. Decide the next step: continue the flow, return the work to the owner with the findings, or stop and ask the user.

Routing rules:

- Review findings with severity Blocker or Major go back to the author (`developer` or `qa-automation`). Maximum 2 fix rounds per review; after that, stop and report to the user.
- A failing automated test is analysed first: product bug → `qa-analyst` files BUG-NNN and the orchestrator routes it to `developer`; test bug → `qa-automation`.
- Open questions (OQ) or a conflict between a skill and an ADR → stop and ask the user. Do not let agents guess.
- Changes to an accepted ADR or the OpenAPI contract need user approval before `developer` starts.

User gates (stop and wait for approval):

- after `ba` (requirements are the base for everything else),
- after `architect` (contract changes are expensive to undo),
- before any commit or push.

At the end of a run, give the user a short summary: steps run, files produced, open findings, bugs filed.

## Skills

Reusable guidance lives in `.claude/skills/<name>/SKILL.md`. Agents read the skills they need with the Read tool at the start of their work, and follow them.

| Skill | Purpose | Used by |
|-------|---------|---------|
| `handoff-contracts` | Required content of every handoff report, and how to receive one | all agents |
| `requirements-format` | REQ files, BR/AC/OQ IDs, markers, statuses | ba, qa-analyst |
| `api-conventions` | REST rules, status codes, error body, headers, reserved paths | architect, developer, code-reviewer |
| `test-design-techniques` | Choosing test inputs: partitions, boundaries, decision tables, state, roles | qa-analyst, qa-automation |
| `pytest-conventions` | Test layout, markers, fixtures, waiting rules, Playwright use | developer, qa-automation, qa-reviewer |
| `review-checklist` | Review severity, checklist, report format | code-reviewer, qa-reviewer |

When a skill and an accepted ADR or an owner decision disagree, the ADR or the owner decision wins, and the agent reports the conflict.

## Conventions

### Python

- Type-annotate public functions.
- Use parameterized SQL only.
- Keep write transactions short (SQLite is single-writer).
- Log with the standard `logging` module. Never log secrets or personal data.
- Configuration comes from environment variables with local-development defaults.
- Lint and format with `ruff`. Type-check with `mypy` where configured.

### REST

- Plural resource nouns in URIs (`/api/v1/users/{id}`); no verbs in paths.
- Standard HTTP methods and status codes.
- JSON bodies only, with one error format shared by all services.
- Explicit timeouts on outbound calls between services.
- Changes to endpoints update the OpenAPI spec in the same change.

### Documentation IDs

- Requirements: `REQ-NNN`, acceptance criteria `AC-N`, business rules `BR-N`. IDs are never reused.
- ADRs: `ADR-NNNN` with sequential numbers. Accepted ADRs are not edited; superseded ones are replaced by a new ADR.
- Test cases: `TC-<ticket>-<nn>`, linked to REQ/AC and to test markers in code.
- Bugs: `BUG-NNN`.

### Testing

- Tests are traceable: each automated test carries a `tc` marker that matches a test case ID.
- No `time.sleep` and no retries that hide flakiness.
- Tests create and clean up their own data.
- Playwright selectors prefer `get_by_role`, `get_by_label`, `get_by_test_id`.
- Never weaken or delete a test to make it pass; explain the reason instead.
- CI runs without Docker. Merge-blocking jobs are listed in ADR-0013 (D3, D12); regression and process run after merge.

## Git and security

- Commit or push only when the user asks.
- If on the default branch, create a branch before committing.
- Never commit secrets, `.env` files, `test-results/`, or `playwright-report/`.
- Use placeholders for credentials and personal data in all documents and tests.
- Attribution lines for commits and PRs are provided by the session instructions.

## Status

- **Requirements:** REQ-001 user management is Ready (no blocking questions). Assumptions and non-blocking open questions remain; see `docs/requirements/open-questions.md`.
- **Architecture:** ADR-0001 to ADR-0013 are Accepted. ADR-0013 (CI pipeline) was accepted by the user on 2026-12-10 with the recommended options. The user-service design and OpenAPI contract are accepted by the owner.
- **Service:** `services/user-service/` is implemented (Flask on Waitress). Local run: 606 tests pass, ruff, format and mypy clean, on Python 3.15 only (3.12 and 3.13 not verified). `requires-python >=3.12`. Not committed. Contract 1.5.3, migrations 0001 to 0003.
- **QA docs:** test plan and 125 test cases for REQ-001 are written in `docs/qa/`. Open decisions block some cases: P-A, P-B, P-D in the test plan and OQ-037 (HTTP status codes).
- **QA automation:** the `qa/` framework exists (API tests, collection checks; see `qa/README.md`). It has not run in CI yet.
- **Skills:** six skills are written in `.claude/skills/`.
- **CI:** `.github/workflows/ci.yml` is being written by qa-automation per ADR-0013. Not committed. The user must set the five merge-blocking jobs as required checks in GitHub (ADR-0013, OI-37).
