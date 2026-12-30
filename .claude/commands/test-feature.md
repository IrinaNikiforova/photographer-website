---
description: Run only the QA part (test plan, test cases, automation, QA review) for an existing feature
argument-hint: <REQ-NNN>
---

# /test-feature

Run the QA part of the flow for this requirement: $ARGUMENTS

Use this command when the feature is already implemented or is being implemented, and you want the tests written and reviewed. Do not change requirements, designs, or application code. Those belong to `/feature`.

You are the orchestrator. Do not write test plans, cases, or automation yourself. Delegate to the owning subagent, check its handoff report (skill `handoff-contracts`), and decide the next step.

## Before starting

1. Check that the argument is an existing `REQ-NNN` with status Ready, Approved or Implemented in `docs/requirements/README.md`. If it is Draft, or has blocking open questions, stop and report them.
2. Read `docs/requirements/REQ-NNN-*.md`, `docs/architecture/openapi/` for the matching service, and any existing files under `docs/qa/` for this requirement.
3. Tell the user, in one short message, which steps you will run.

## Steps

| # | Agent | Input | Output |
|---|-------|-------|--------|
| 1 | `qa-analyst` | REQ, OpenAPI, design | `docs/qa/test-plans/REQ-NNN-*.md` and `docs/qa/test-cases/REQ-NNN-*.md`. If they exist, update them: add missing AC coverage, keep existing IDs, do not renumber. |
| 2 | `qa-analyst` | the service under test | Execution of P0 and P1 cases that are not automated yet, using the local service on a temporary database. Results written to `docs/qa/reports/`. Bugs filed as `BUG-NNN` in `docs/qa/bugs/`. |
| 3 | `qa-automation` | cases marked `Automation: Yes` | Tests in `qa/tests/` with `tc` markers, page objects or clients if needed. Ruff and collection output. |
| 4 | `qa-automation` | the framework | Run the new tests against the service. Report the real pass and fail counts. |
| 5 | `qa-reviewer` | the qa-automation changes | Review report with verdict |
| 6 | `qa-automation` | findings with Blocker or Major severity | Fixes and re-run results. Only if step 5 requested changes. |

Steps 5 and 6 run at most twice (see routing rules).

If step 4 shows failures:
- The product is wrong: `qa-analyst` files `BUG-NNN` for each defect with the failing test ID and evidence. Report the bugs to the user. Do not fix the product here; `developer` takes the bugs through `/feature`.
- The test is wrong: `qa-automation` fixes it and re-runs. Do not weaken or delete a test to make it pass.

## Routing rules

- A Blocker or Major finding goes back to its author (`qa-automation`). Maximum 2 fix rounds, then stop and report.
- A product bug is never fixed by a QA agent. It goes to a bug report.
- Open questions (OQ) or a conflict in the requirement or the cases: stop and ask the user. Do not let agents choose an expected result.
- A case that depends on a `Pending confirmation` item stays unautomated until the owner confirms it. Report how many such cases were skipped.

## Scope

- Cases with `Automation: Later` or `No` are not automated in this run. List them in the summary.
- Seed and process-control cases may need a harness first. If the harness does not exist, report those cases as blocked, not failed.

## End of run

Give the user a short summary:
- steps run,
- counts: cases total, executed, passed, failed, blocked, not automated,
- files produced (test plan, cases, reports, bugs, qa tests),
- bugs filed (IDs and severity),
- review verdict,
- questions the user must answer.

Never commit or push as part of this command. Ask the user first.
