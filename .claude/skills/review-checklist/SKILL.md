---
name: review-checklist
description: Use when reviewing application code in services/ or automated tests in qa/ and the CI workflows, or when preparing a change for review. Gives the checklist for correctness, security, REST conformance, architecture boundaries, test quality, and CI, plus the severity scale and the report format.
---

# Review checklist

Use this checklist in code reviews (code-reviewer agent for `services/`, qa-reviewer agent for `qa/` and `.github/`). Report only findings you verified by reading the code. A finding without `file:line` and an impact is not a finding.

## Severity

| Level | Meaning | Action |
|-------|---------|--------|
| Blocker | Wrong behavior, security issue, data loss, broken architecture boundary, a test that passes when the behavior is broken | Must fix before merge |
| Major | Missing test for an important rule, error-handling gap, design deviation, flaky pattern | Should fix before merge |
| Minor | Naming, readability, small inconsistency | Fix when convenient |
| Nit | Optional suggestion | Optional |

## Correctness

- Does the code implement each linked BR and AC? Name the ones you checked.
- Edge cases: empty input, boundary values (length 5 and 10, age 18, threshold 3), null optional fields, unicode and case in email.
- Status codes match the spec, including 401 versus 403 versus 404 versus 405.
- No off-by-one, no unhandled `None`, no silent `except`.
- Concurrency: writes use a transaction; counters update atomically (`UPDATE ... RETURNING` or equivalent); no check-then-insert on unique values.
- Time-dependent rules use a clock that tests can control.

## Security

- No password, hash, or token in any response, log, or error body.
- Tokens stored only as a hash. Compared in constant time where it matters.
- Passwords hashed with the algorithm in the accepted ADR. Never with a fast hash.
- All SQL uses parameters. No string formatting of user input into SQL.
- Authorization checked after authentication and before any read or write. Ownership checked where the rule requires it.
- Input validated at the boundary: lengths, formats, allowed values.
- Secrets come from configuration or environment, never from code. Defaults that open access (for example a known admin password) must be closed unless the environment says otherwise.
- Timeouts on network calls and on incoming connections.
- No personal data in logs.

## REST conformance

- Path, method, status codes, and body shape match the OpenAPI file.
- Errors use the common body, with a code from the `Error.code` enum.
- Unknown fields handled as the spec states (ignored in this project).
- Every response that carries a token has `Cache-Control: no-store`.
- Routes for reserved paths (such as `me`) behave as the spec says.

## Architecture boundaries

- Each service reads and writes only its own SQLite file.
- No cross-service database access, no shared files between services.
- No new infrastructure (queues, caches, gRPC, GraphQL) without an accepted ADR.
- Configuration through environment variables with documented names.

## Maintainability

- Type hints on public functions. `mypy` strict passes for the app package.
- Small functions with one purpose. No dead code, no unused imports, no leftover flags.
- Dependencies pinned, and each one justified by an ADR or the design.
- Naming matches the glossary.

## Tests

- Every AC in scope has at least one test, and the test carries its `ac` marker.
- Tests assert the outcome, not just "no exception". Exact status codes and exact values.
- Tests can fail: name the change that would break each important one. If none, say so.
- No weakened or deleted tests to get green. If a test was changed, the reason is stated.
- No sleep, no retries that hide flakes, no shared state between tests.
- Negative cases exist for auth, permission, validation, and not-found.
- Test data has no real personal data.

## QA framework and CI (qa/, .github/workflows/)

- Traceability: each automated test has a `tc` marker that matches a case in `docs/qa/test-cases/`.
- Page objects hold selectors; tests hold assertions.
- Config from environment; no hard-coded hosts, ports, or secrets.
- Actions pinned to a major version or a commit SHA, not `latest`.
- Secrets from GitHub Secrets, never echoed.
- `timeout-minutes` on jobs.
- Artifacts (junit, traces, screenshots) uploaded on failure.
- Generated folders and `.env` files git-ignored.

## Report format

```markdown
# Review: <scope>

## Summary
Verdict: APPROVE | REQUEST CHANGES
One or two sentences.

## Findings
### [Blocker] <title>
- Location: `path/file.py:LINE`
- Problem: what is wrong and what it breaks.
- Suggested fix: direction, not a rewrite.

## Checks performed
- Command and real result for tests, lint, type check.
- What was read and which ACs or BRs were checked.

## Not verified
What could not be checked and why.
```

Order findings by severity. Say "no findings in this category" when a category is clean, so the reader knows it was checked.
