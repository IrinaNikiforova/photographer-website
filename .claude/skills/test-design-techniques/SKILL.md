---
name: test-design-techniques
description: Use when designing test cases or test plans for acceptance criteria, when choosing which inputs to test, or when reviewing whether a test set covers a rule well. Covers equivalence partitioning, boundary value analysis, decision tables, state transitions, pairwise combinations, negative and permission tests, and how to trace cases to AC IDs.
---

# Test design techniques

Use these techniques to pick test inputs from the acceptance criteria. Each test case traces to one `AC-n` (and optionally a `BR-n`). Name the technique used in the case's notes when it is not obvious.

## Principles

- Test behavior that the acceptance criteria state. Do not test implementation details.
- Each case checks one behavior. Several assertions are fine if they describe one outcome.
- A test must be able to fail. Before trusting a case, ask: what change in the code would make it fail?
- Prefer a small set of well-chosen cases over many similar ones.

## Equivalence partitioning

Split each input into classes where the system must behave the same way. Pick one value from each valid class and one from each invalid class.

Example: password length rule (5 to 10 characters).
- Valid class: 5 to 10 characters with letters, digits and special characters.
- Invalid: fewer than 5 characters; more than 10 characters; missing one of the three character types.

## Boundary value analysis

Test on and next to each boundary of a numeric or length rule.

Example: lockout threshold of 3 failed logins.
- 2 failed attempts: account stays ACTIVE.
- 3 failed attempts: account becomes BLOCKED.
- 4th attempt on a BLOCKED account: request is refused and the counter is not changed (OQ-040 for the decision).

Example: age rule (18 or older).
- Exactly 18 years old on the day of registration: accepted.
- One day short of 18: rejected.

Example: maximum length of 10: 10 characters accepted, 11 rejected.

## Decision tables

Use a table when the outcome depends on several conditions. Each row is one combination.

Example: login outcome.

| Account exists | Password correct | Account status | Expected |
|----------------|------------------|----------------|----------|
| No | any | any | 401, same body as wrong password |
| Yes | No | ACTIVE | 401, counter +1 |
| Yes | Yes | ACTIVE | 200 with token, counter reset |
| Yes | Yes | BLOCKED | 401, no token |

## State transitions

Use a state diagram for anything with states. Cover each transition and each invalid transition.

Example: account status ACTIVE and BLOCKED.
- ACTIVE to BLOCKED: after 3 failed logins, or by an ADMIN.
- BLOCKED to ACTIVE: by an ADMIN only.
- BLOCKED user tries to read their own data: refused.
- Password change revokes all tokens of that user.

## Role and permission matrix

For each operation, list the caller types and expected outcomes: anonymous, USER (own record), USER (another record), ADMIN.

Example: read user details by ID.
- Anonymous: 401.
- USER, own ID: 200.
- USER, another ID: denied.
- ADMIN, any ID: 200.
- Malformed ID: 404 for every caller (owner decision).

Test each role that the AC names. Add a negative test for each role that must be refused.

## Pairwise combinations

When several independent fields affect one outcome, cover every pair of values with a small set of cases rather than every combination. Use a pairwise tool or write the set by hand. Use this for create and update requests with many optional fields.

## Negative and error tests

For each endpoint, check at least:
- Missing required field.
- Wrong type (a number where a string is expected).
- Invalid format (email, phone, date).
- Empty body or empty update.
- Unknown fields are ignored (owner decision, OQ-020c).
- Missing or invalid token.
- Oversized body.
- Wrong method on the path (405 with an `Allow` header).

## Security-relevant cases

- Password never appears in any response.
- Token is not accepted in query strings.
- Error messages do not reveal whether an email exists beyond what the requirements accept (OQ-035, OQ-044).
- Injection attempts in text fields are stored as text, not executed (use a parameterized query in the service; the test checks the stored value).

## Tracing

- Each automated test carries the test case ID. Each test case lists its AC IDs.
- Cases marked `Automation: Yes` are the input to qa-automation.
- A requirement with no test case for one of its ACs has a coverage gap. Report it.
