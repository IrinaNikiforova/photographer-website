---
description: Run the full feature flow (BA, architect, developer, code review, QA, QA review) for one feature, with user gates
argument-hint: <REQ-NNN or feature name, plus a short description>
---

# /feature

Run the standard flow from CLAUDE.md for the feature: $ARGUMENTS

You are the orchestrator. Do not write requirements, designs, code, tests or docs yourself. Delegate each step to the owning subagent, check its handoff report (skill `handoff-contracts`), and decide the next step.

## Before starting

1. Parse the argument. If it names an existing `REQ-NNN`, start from the step that matches the feature's current state. If it names a new feature, start at step 1.
2. Read `CLAUDE.md`, `docs/requirements/README.md`, and `docs/adr/` to see what already exists. Do not duplicate existing requirements, ADRs, or services.
3. Tell the user, in one short message, which steps you will run and which gates will stop the run.

## Steps

Run in order. Skip a step only when its output already exists and is accepted. Say which steps you skipped and why.

| # | Agent | Input | Output | Gate after |
|---|-------|-------|--------|-----------|
| 1 | `ba` | feature description, existing REQ files | `docs/requirements/REQ-NNN-*.md` with BR and AC IDs, README index updated | **Yes**: user confirms requirements |
| 2 | `architect` | Ready REQ, ADRs, existing architecture | ADR (if a decision is needed), `docs/architecture/services/<name>.md`, OpenAPI file | **Yes**: user accepts ADRs and contract |
| 3 | `developer` | accepted design and OpenAPI | `services/<name>/` code, unit and API tests, README; test and lint output | No |
| 4 | `code-reviewer` | the developer's changes | review report with verdict | No |
| 5 | `developer` | review findings with Blocker or Major severity | fixes and re-run results | No, only if step 4 requested changes |
| 6 | `qa-analyst` | Ready REQ, OpenAPI, design | `docs/qa/test-plans/`, `docs/qa/test-cases/` with `Automation` marks | No |
| 7 | `qa-automation` | cases marked `Automation: Yes` | `qa/` tests, CI workflow changes, lint and collection output | No |
| 8 | `qa-reviewer` | the qa-automation changes | review report with verdict | No |
| 9 | `qa-automation` | findings with Blocker or Major severity | fixes and re-run results | No, only if step 8 requested changes |

Steps 4 to 5 and 8 to 9 run at most twice each (see routing rules).

## Routing rules

- A Blocker or Major finding goes back to its author (`developer` for `services/`, `qa-automation` for `qa/`). Maximum 2 fix rounds per review. After that, stop and report to the user.
- A failing automated test: if the product is wrong, `qa-analyst` files a BUG-NNN and it goes to `developer`. If the test is wrong, it goes to `qa-automation`.
- Open questions (OQ) or a conflict between a skill and an ADR: stop and ask the user. Do not let agents guess.
- Any change to an accepted ADR or the OpenAPI contract needs user approval before `developer` starts.
- An agent that reports a finding outside its write boundary gives it to the orchestrator, who routes it to the owner.

## User gates

Stop and wait for the user at each gate in the table. At a gate, show:
- the files produced (paths),
- the open questions and conflicts, numbered, with a recommended option where one exists,
- the next step if the user agrees.

Never commit or push as part of this command. Ask the user first, after step 9 or after any stop.

## End of run

Give the user a short summary:
- steps run and steps skipped,
- files produced,
- open findings and their status,
- bugs filed,
- the questions the user must answer next.
