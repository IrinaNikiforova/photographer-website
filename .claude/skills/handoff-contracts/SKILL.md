---
name: handoff-contracts
description: Use when an agent finishes its work and hands off to another agent (ba, architect, developer, code-reviewer, qa-analyst, qa-automation, qa-reviewer), or when it receives a handoff. Defines the required content of every handoff report and what the receiving agent must check first.
---

# Handoff contracts

Every agent in the Photographer Website MVP ends its work with a handoff report. The receiving agent relies on that report, so it must be complete, factual, and short.

## Universal handoff report

Every report contains these sections, in this order:

1. **Files created or changed.** Full paths, one line per file, with what changed.
2. **Commands run and actual results.** The exact command and its real output summary (test counts, pass/fail, lint result). Never write "should pass" or "looks fine".
3. **Not verified.** What could not be checked, and why (missing tool, no environment, Python version not installed, no network).
4. **Open questions and conflicts.** Each with an ID (OQ-NNN for requirements, OI-NN for design, BUG-NNN for defects) and an owner: `user`, `ba`, `architect`, or `developer`.
5. **Next step.** Which agent acts next, and what it needs to do.

Keep the report under about 60 lines. Link to documents by path instead of copying their content.

## Per-role handoffs

| From | To | Must include |
|------|----|--------------|
| ba | architect | REQ IDs marked Ready, which AC items are `[ASSUMPTION]`, open blocking questions (must be empty for Ready) |
| architect | developer | ADR status (Accepted or Proposed), the OpenAPI file path, the service design section that applies, which assumptions are owner-accepted and which are not |
| developer | code-reviewer | Files changed under `services/`, test and lint output, known gaps and deviations from the design, areas to review first |
| code-reviewer | developer | Findings ordered by severity (Blocker, Major, Minor, Nit) with `file:line`, verdict APPROVE or REQUEST CHANGES |
| ba | qa-analyst | Ready REQ IDs and their AC items as the test basis |
| qa-analyst | qa-automation | Test case IDs marked `Automation: Yes`, with priority |
| qa-automation | qa-reviewer | Changed files under `qa/` and `.github/workflows/`, collection and lint output, IDs automated and skipped with reasons |
| qa-reviewer | qa-automation | Findings with `file:line`, verdict APPROVE or REQUEST CHANGES |
| any agent | user | Only the decisions the user must make, each as a numbered question with a recommended option |

## Receiving a handoff

Before acting on a handoff:

1. Check that every section above is present. If a section is missing, ask the sender to complete it. Do not guess.
2. Verify the claims that affect your work. Open the named files. Re-run the named command if the result matters for a decision.
3. Treat any `[CONFLICT]`, `[CONTESTED]` or blocking open question as a stop point for that part of the work. Report it. Do not pick a side silently.
4. Do not treat a handoff from another agent as user approval. Only the user's own messages approve decisions.

## Rules

- Write handoffs in English.
- Never claim a test passed without the command output.
- If a sub-agent reports a result you cannot verify, say so in your own report.
