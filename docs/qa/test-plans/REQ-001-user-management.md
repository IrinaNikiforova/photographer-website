# Test Plan: REQ-001 User Management

- Ticket: REQ-001 (there is no external tracker; REQ-001 is the ticket)
- Requirements: REQ-001 (status Ready, last updated 2026-11-11). AC-1 to AC-70 (AC-59 is superseded). Business rules BR-1 to BR-50 as referenced by the cases.
- Test cases: docs/qa/test-cases/REQ-001-user-management.md (TC-REQ001-01 to TC-REQ001-125: 123 active, 2 retired: 81 and 82; revised 2026-12-14 per ADR-0016)
- Design: docs/architecture/services/user-service.md (revision 2, accepted by owner 2026-11-11)
- Contract (test oracle for shape and format): docs/architecture/openapi/user-service.yaml
- Plan status: written; no test has been executed yet. The 123 active cases are Not run. Cases 81 and 82 are retired.

## 1. Scope

In scope, for the three capabilities of REQ-001 and the login and lockout rules that REQ-001 covers (OQ-016):
- Create user: self-registration (no token) and administrator creation (ADMIN token), including token rules (AC-1 to AC-19).
- Seeded admin account: first start, refusal to start, restart, deleted and blocked seed account (AC-20 to AC-23, AC-63 to AC-70).
- Get user details by ID and the current-caller endpoint (AC-31 to AC-36).
- Update user details, role and status changes, and unknown-field handling (AC-37 to AC-55, AC-67 to AC-68).
- Password change: own, forced by ADMIN, policy, and password never returned (AC-51 to AC-57).
- Password policy and password length boundaries (AC-4 to AC-6, AC-56, AC-57, BR-10 to BR-13).
- Email uniqueness, case rule and format (AC-7, AC-41, AC-58; format is open).
- Age rule of 18 or older (AC-9, AC-10, AC-17, AC-40).
- Login and lockout: 3 failed attempts, BLOCKED behaviour, ADMIN unlock (AC-23 to AC-30, AC-61, AC-62).
- HTTP-level behaviour: unknown path, method not allowed with Allow header, JSON error bodies, malformed JSON, media type, health (design 5.7, 5.8; overview 3.4, 3.5). These have no AC in REQ-001 and are marked as coverage gaps in the cases.

## 2. Out of scope

- A user interface. None exists in the repository (no frontend). The `ui` suite is empty.
- Performance, load and capacity testing.
- Rate limiting and brute-force protection across accounts (OQ-045: no rate limit in the MVP). Lockout as denial of service (design 9.4) is noted as a risk only.
- Logout: local sign-out only (OQ-036, ADR-0016 decision 4). The service has no logout endpoint, so there is nothing to test at the service.
- Token refresh: not in the MVP (OQ-036). Token revocation: not in the MVP (BR-55 withdrawn, ADR-0016); no case tests a revocation.
- Token type and storage: architect's decision (BR-40). Token lifetime (8 hours, BR-40) has no case in this round because it needs a clock; see coverage gap in section 10.
- Password recovery and forgotten password (OQ-020 part b).
- Account deletion (BR-34, OQ-021) and listing or searching users (no capability in REQ-001).
- Audit trail (OQ-023).
- Email delivery and verification (none exists, BR-47, OQ-031).
- Business features that use accounts (requests, offers). Other services.
- Choice of the password hash algorithm (ADR-0004). Only the absence of plaintext is checked (case TC-REQ001-84).
- Penetration testing. Only the security-relevant checks listed in the cases are run.
- Maximum request body size. REQ-001 and the design define no limit, so no expected result can be written (see risk R-8).

## 3. Environments

- Service: `services/user-service` (developer-owned), run locally on the QA machine. Default bind address `127.0.0.1` and port `8001` from design section 8. Base URL placeholder: `<BASE_URL>`.
- Database: a new temporary SQLite file for each run, under the scratchpad folder, set through `USER_SERVICE_DB_PATH`. Deleted after the run. No shared, staging or production database is used.
- Environment variables: `APP_ENV` and `SEED_ADMIN_PASSWORD` are set per case in the seed area. For all other cases, `APP_ENV=development` and `SEED_ADMIN_PASSWORD` unset, so that the seeded admin is created with the documented local default `admin!1`.
- Service version: the repository has no commit history in this workspace. The version under test is not recorded. The design (section 10.1) lists revision 2 changes that the code does not implement yet (seed rules, malformed IDs, unknown fields, routing, ADR-0005 web layer). Failures in those areas are expected until the developer delivers them, and each failure must be checked against the contract.
- Tools: HTTP calls with curl or a short Python script in the scratchpad. Database checks use a read-only copy of the file. No Playwright, because there is no UI.

## 4. Test data

All values are placeholders or throwaway test values. No real personal data is used. All emails use the reserved domain `example.com`.

| Name | Value | Notes |
|------|-------|-------|
| `<RUN>` | unique suffix per run (for example a timestamp) | Keeps emails unique per run |
| `<BASE_URL>` | local service URL, for example `http://127.0.0.1:8001` | Local only |
| Seeded admin | `admin@gmail.com` | Documented in REQ-001 BR-19 |
| Seeded admin password | value of `SEED_ADMIN_PASSWORD`; `admin!1` only with `APP_ENV=development` | `admin!1` is the documented local development default (BR-19), never a production value |
| User A | `user.a.<RUN>@example.com` | Created by the test, password `Abcd1!xy` |
| User B | `user.b.<RUN>@example.com` | Created by the test, password `Abcd1!xy` |
| Valid password | `Abcd1!xy` (8 characters) | Meets BR-10 and BR-11 |
| Other valid passwords | `Wxyz5@qr`, `Zyxw9!ab` | Used for password change |
| Wrong password | `Wrong1!zz` | Used for failed-login cases |
| Adult date of birth | `1990-05-17` | At least 18 years old on 2026-11-12 |
| Boundary date of birth | `2008-11-12` (18 on 2026-11-12); `2008-11-13` (17 on 2026-11-12) | Recompute if the run date changes |
| Unknown user ID | `00000000-0000-4000-8000-000000000000` | Well-formed, not used |
| Malformed IDs | `not-a-uuid`, `ME` | Malformed (design 5.8) |
| Invalid token | `invalid-token-value-000000000000` | Not a real token |

Cleanup: each run creates its own accounts and deletes the temporary database at the end. Tests never reuse accounts from another run.

Note on "no account created": listing users is out of scope, so each case verifies it by registering the same email again with valid data and expecting 201.

## 5. Approach

- API tests (Type API, and most Negative, Permission and Boundary cases): one HTTP request per behaviour, status code and JSON body checked against the OpenAPI contract and the ACs.
- Process tests (seed area): the service is started with different environment variables; the outcome is checked with the process status, the HTTP API and a read-only copy of the database.
- Technique (test-design-techniques skill): equivalence partitions and boundary values for the password length (4, 5, 10, 11), the age (17 and 18 years), and the lockout threshold (2 and 3 failures); a decision table for login outcomes (unknown email, wrong password, correct password, ACTIVE or BLOCKED); state transitions for the account status (ACTIVE and BLOCKED, with ADMIN and USER callers); a role and permission matrix for create, read, update and password change; negative tests for missing fields, wrong types and unknown fields.
- Pending items: a case that depends on an ASSUMPTION or an open question is marked "Pending confirmation". It can be run. A Pass is then reported as provisional on the named question until the owner confirms it.
- Code-only pending (OQ-037): the HTTP status codes of the contract are the expected values. They should be kept in one place so that one change updates all cases.
- Exploratory sessions: after the P0 and P1 cases pass, one session on the lockout and the token behaviour after a block and unblock (ADR-0016 Q1, option A; OQ-014, OQ-040). Not planned for this round.
- Automation: cases with `Automation: Yes` go to qa-automation. `Later` cases need a process-control harness, a clock or a decision first. `No` is manual only (TC-REQ001-84).

## 6. Risks

| ID | Risk | Effect | Mitigation |
|----|------|--------|------------|
| R-1 | Revision 2 changes are not implemented yet (design 10.1). | Failures in malformed IDs, unknown fields, seed rules, routing and 405 or 404 behaviour. | Cases follow the contract. Failures are logged as bugs only after the developer handoff. |
| R-2 | Status codes are design defaults, not confirmed (OQ-037). About 55 cases cite it. | A change of code changes many results. | Keep the codes in one constant; re-check the pending list when OQ-037 is answered. |
| R-3 | Conflicts between AC-66 and the design for anonymous callers (P-A), and AC-50 (P-B). | Two cases cannot be run with a fixed expected result. | Cases TC-REQ001-42 and TC-REQ001-70 are Later and must be decided first. |
| R-4 | Undocumented behaviour: Cache-Control no-store (P-E). | Not in the requirement, design or contract. | Case TC-REQ001-100 is Later until the owner or BA decides. |
| R-5 | Time-dependent age cases (OQ-029 time zone). | A boundary test can flip near midnight UTC. | Run the boundary cases with the date set in the test data. Recompute if the run date changes. |
| R-6 | Seed tests change the database and need process control. | Leftover state or wrong environment can hide defects. | Temporary database per case; read-only checks; `APP_ENV` set explicitly in each case. |
| R-7 | Lockout tests block accounts. Lockout can be used as denial of service (design 9.4). | Accounts become unusable during a test. | Local temporary database only. Never run against a shared environment. |
| R-8 | No body size limit is defined. | Oversized body cannot be tested. | Logged as a coverage gap; no expected value is invented. |
| R-9 | Enumeration by registration and email change (OQ-044). | Accepted trade-off; the tests confirm the 409 that enables it. | Note only. |
| R-10 | Password change without re-authentication (OQ-033). Token revocation is not in the MVP (BR-55 withdrawn, ADR-0016). | A stolen token stays valid until its expiry after a password change or reset (accepted by owner). | Cases 81 and 82 are retired. Cases 72 and 75 assert that the token survives. |
| R-11 | No UI. The `ui` suite is empty. | No browser-level check of user-facing behaviour. | Accepted for this MVP; to be revisited when a UI exists. |

## 7. Entry criteria

- REQ-001 is Ready (true, 2026-11-11). Design revision 2 and the OpenAPI contract are accepted by the owner (true).
- A local build of `services/user-service` runs with the design configuration. Not verified yet. Required before any run.
- Conflicts P-A and P-B are decided before TC-REQ001-42 and TC-REQ001-70 are run.
- OQ-037 is confirmed, or the codes are accepted for execution as the design default (not yet confirmed).
- The test cases and this plan are reviewed by the project owner or the user (not yet requested). The BA decisions on conflicts P-A to P-L are an entry dependency for the affected cases only.

## 8. Exit criteria

Template rule: all P0 and P1 cases Pass, and no open Blocker or Critical bugs.

Refinements for this plan:
- A case blocked by an open conflict or question is recorded as Blocked. It does not count as Pass until the question is answered.
- A P0 or P1 Pass that depends on a pending item is reported as provisional on that item.
- Seed cases (102 to 111) count as executed only if the process-control run was done and its output is recorded.

## 9. Suites

Marker meanings: `smoke` = P0 cases with Automation Yes (run on every build). `p0`, `p1`, `p2` = by priority. `regression` = the full set (125) or a feature subset. `api` = Type API cases. `ui` = none (no UI exists).

All IDs are TC-REQ001-NN.

| Suite | Marker | Size | Case IDs |
|-------|--------|------|----------|
| smoke | smoke | 21 | 01, 02, 07, 09, 10, 11, 12, 27, 35, 37, 38, 48, 61, 64, 72, 75, 85, 86, 88, 89, 91 |
| p0 | p0 | 23 | 01, 02, 07, 09, 10, 11, 12, 27, 35, 37, 38, 48, 61, 64, 72, 75, 85, 86, 88, 89, 91, 102, 103 |
| p1 | p1 | 74 | 03, 04, 06, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23, 28, 29, 31, 32, 36, 39, 40, 41, 42, 43, 44, 45, 46, 47, 49, 50, 51, 53, 54, 55, 56, 57, 58, 60, 62, 63, 65, 66, 67, 68, 69, 70, 71, 74, 76, 77, 78, 79, 80, 84, 87, 90, 92, 95, 96, 97, 100, 101, 104, 105, 108, 109, 110, 111, 113, 114, 115, 120, 121, 122, 123 (81 and 82 retired) |
| p2 | p2 | 26 | 05, 08, 18, 24, 25, 26, 30, 33, 34, 52, 59, 73, 83, 93, 94, 98, 99, 106, 107, 112, 116, 117, 118, 119, 124, 125 |
| regression | regression | 123 | 01 to 125 except 81 and 82 (retired) |
| api | api | 12 | 100, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123 |
| ui | ui | 0 | none (no UI exists) |
| create-self | regression | 8 | 01, 02, 03, 04, 05, 06, 07, 08 |
| create-admin-token | regression | 10 | 09, 10, 11, 12, 13, 14, 15, 16, 17, 18 |
| password-policy | regression | 8 | 19, 20, 21, 22, 23, 24, 25, 26 |
| email | regression | 4 | 27, 28, 29, 30 |
| age | regression | 4 | 31, 32, 33, 34 |
| read | regression | 13 | 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47 |
| update | regression | 24 | 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71 |
| password-change | regression | 11 | 72, 73, 74, 75, 76, 77, 78, 79, 80, 83, 84 (81 and 82 retired) |
| login-lockout | regression | 17 | 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101 |
| seed | regression | 11 | 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112 |
| http | regression | 11 | 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123 |
| concurrency | regression | 2 | 124, 125 |

Note: suites overlap. A case belongs to one feature suite and to the markers listed. Totals: 123 active cases in feature suites (8+10+8+4+4+13+24+11+17+11+11+2). Cases 81 and 82 are retired and are not in any suite.

## 10. Coverage matrix (AC to cases)

| AC | Cases | AC | Cases |
|----|-------|----|-------|
| AC-1 | 01, 06 | AC-36 | 43 |
| AC-2 | 03 | AC-37 | 48, 49 |
| AC-3 | 04 | AC-38 | 05, 49, 54 (all Later) |
| AC-4 | 19 | AC-39 | 53 |
| AC-5 | 20 | AC-40 | 56 |
| AC-6 | 21 | AC-41 | 51 |
| AC-7 | 27 | AC-42 | 50 |
| AC-8 | 07 | AC-43 | 57 |
| AC-9 | 32 (Later) | AC-44 | 58 |
| AC-10 | 31 (Later) | AC-45 | 61 |
| AC-11 | 09 | AC-46 | 62 |
| AC-12 | 11 | AC-47 | 63 |
| AC-13 | 12 | AC-48 | 64 |
| AC-14 | 10 | AC-49 | 65 |
| AC-15 | 07 | AC-50 | 69, 70 |
| AC-16 | 13 | AC-51 | 66 |
| AC-17 | 14 | AC-52 | 77 |
| AC-18 | 15 | AC-53 | 72 |
| AC-19 | 09 | AC-54 | 75, 76 |
| AC-20 | 102 (Later) | AC-55 | 48 |
| AC-21 | 108 (Later) | AC-56 | 22, 79 |
| AC-22 | 112 | AC-57 | 23, 78 |
| AC-23 | 102 (Later) | AC-58 | 28 (Later) |
| AC-24 | 87 | AC-59 | none (superseded by AC-60) |
| AC-25 | 88 | AC-60 | 02 |
| AC-26 | 97 (Later) | AC-61 | 85 |
| AC-27 | 89 | AC-62 | 86, 96 (Later) |
| AC-28 | 90 | AC-63 | 103 (Later) |
| AC-29 | 91 | AC-64 | 102 (Later) |
| AC-30 | 92 | AC-65 | 109 (Later) |
| AC-31 | 37 | AC-66 | 41, 42 (Later), 71 |
| AC-32 | 38, 39 (Later) | AC-67 | 06, 65, 67 (Later), 68, 73 |
| AC-33 | 35, 36 (Later) | AC-68 | 115 |
| AC-34 | 40 | AC-69 | 110 (Later) |
| AC-35 | 45 | AC-70 | 111 (Later) |

AC-90 and AC-91 are WITHDRAWN (BR-55 withdrawn; ADR-0016). Their only case, 81 and 82, is retired. Cases 72 and 75 (AC-53, AC-54) now assert that a token survives a password change or reset; 90 and 91 (AC-28, AC-29) assert option A (ADR-0016 Q1). Token lifetime (BR-40, 8 hours) has no case yet: a coverage gap that needs a clock.

Result: every AC except AC-59 (superseded) and the withdrawn AC-90 and AC-91 has at least one case. ACs whose only case is Later: AC-9, AC-10, AC-20, AC-21, AC-23, AC-26, AC-38, AC-58, AC-63, AC-64, AC-65, AC-69, AC-70. Automated coverage of the seed ACs (AC-20 to AC-23, AC-63 to AC-65, AC-69, AC-70) depends on a process-control harness.

Business rules with no AC (coverage gaps, referenced by cases marked "Coverage gap"): BR-27 (date of birth change), BR-40 (partly), BR-44 (future date, format), BR-48 and BR-50 are covered by AC-66 and AC-68. BR-34 and BR-36 are out of scope. BR-42 is superseded by BR-47.

## 11. Conflicts and open items found during test design

These are not filed in `docs/requirements/open-questions.md`. The QA role does not edit requirements. The BA must decide on them and file the entries. Proposed IDs are provisional.

| Ref | Type | Item | Source | Affected cases | Owner |
|-----|------|------|--------|----------------|-------|
| P-A | Conflict | Anonymous caller with a malformed user ID. AC-66 and BR-48 say 404 for every caller. Design 2.2 step 1 and 5.3 check authentication first, so an anonymous caller gets 401. | AC-66, BR-48 versus design 2.2, 5.3 | 42 | owner, BA, architect |
| P-B | Conflict | AC-50 says a USER updating an unknown ID gets 404, but its annotation says 403 for a USER token. Design 2.1 says 403 for any well-formed ID not owned by a USER. | AC-50 versus its annotation and design 2.1 | 70 | BA |
| P-C | Wording | BR-15 refuses an anonymous ADMIN role with an "authorization error". AC-8 and AC-15 say 401. Design OI-1 chose 401. | BR-15 versus AC-8, AC-15 | 07 | BA |
| P-D | Conflict | Overview 3.2 says unknown fields "never cause a 400". Design 3.4 rule 5, 5.4 and the OpenAPI schema return 400 `NO_UPDATABLE_FIELD` when a body has only unknown fields. | overview 3.2 versus design 3.4, 5.4, OpenAPI | 67 | architect, BA |
| P-E | Gap | `Cache-Control: no-store` on login appears only in services/user-service/README.md (line 168) and the code. It is not in REQ-001, the design or the OpenAPI contract. | README, routes.py | 100 | owner, BA |
| P-F | Defect in AC | AC-44 example "ACTIVE from BLOCKED" cannot happen: a BLOCKED user has no valid token (AC-28, design 6.3). | AC-44 | 58 (uses ACTIVE to BLOCKED instead) | BA |
| P-G | Defect in AC | AC-56 example `Abcdefg1!...` is 9 characters, not 10. | AC-56 | 22 (uses `Abcdefg1!x`) | BA |
| P-H | Stale marker | AC-49 says "ignore rather than reject is an ASSUMPTION; see OQ-020". OQ-020 part (c) was answered in the twelfth round (BR-49, AC-67). | AC-49 | 65 | BA |
| P-I | Stale note | Design 6.1 asks the BA to align AC-63 with "an existing account". AC-63 already says "the seed account does not exist yet". | design 6.1 versus AC-63 | none | architect |
| P-J | Marker inconsistency | Overview 3.4 lists AC-1 and AC-12 under the 201 ASSUMPTION. AC-12 has no marker. | overview 3.4 versus AC-12 | 11 (treated as stated) | BA |
| P-K | Coverage gap | No AC for: 404 for unknown path; 405 with Allow; OPTIONS; HEAD; 415; error body format; `/users/me`; health; token in query string; invalid token; login missing fields; successful login reset of the counter (OQ-014); USER changing another user's password; token lifetime of 8 hours (BR-40; needs a clock; no revocation in the MVP, ADR-0016); email format (OQ-006); successful date-of-birth update (BR-27). | REQ-001 versus design and overview | 17, 33, 39, 44, 46, 47, 52, 55, 74, 80 to 83, 93, 95, 99, 113 to 123 | BA (add ACs or accept the design as the source) |
| P-L | Resolved (2026-12-14) | AC-53 says the old password no longer works. Design OI-3 also ended the caller's own token. Owner decision: no revocation (ADR-0016 decision 1; BR-55 withdrawn; OQ-038 resolved). The design and the OpenAPI still describe revocation until the architect applies the ADR-0016 change list. | AC-53 versus design OI-3 | 72 (rewritten), 81 (retired) | resolved; architect applies ADR-0016 |

Open questions that affect cases (existing IDs in open-questions.md, none blocks Ready):

| OQ | Status | Cases pending |
|----|--------|---------------|
| OQ-037 (HTTP status codes) | Open, owner accepted default | 55 cases, including all code-only pending |
| OQ-006 (email format and case rule) | Partially answered | 28, 29, 30, 52, 98 |
| OQ-008, OQ-009 (phone and address format) | Open | 05, 49, 54 |
| OQ-029 (age time zone and bounds) | Open | 31, 32, 33 |
| OQ-035 (login error distinction) | Answered 2026-12-11, recorded 2026-12-14: one common sign-in error | 96 (code only; no open question) |
| OQ-036 (logout, refresh, expiry) | Answered 2026-12-14: local sign-out only; no refresh; no revocation; lifetime 8 hours | No case for logout or refresh. Expiry has no case yet (coverage gap) |
| OQ-014 (counter reset rules) | Open | 93, 95 |
| OQ-040 (counter during BLOCKED) | Open | 94 |
| OQ-038 (token revocation) | Resolved 2026-12-14 by ADR-0016: no revocation | 72 and 75 rewritten; 81 and 82 retired; 90 and 91 assert option A |
| OQ-039 (ADMIN changes own role or status) | Open | 60 |
| OQ-015 (ADMIN reads BLOCKED account) | Open | 101 |
| OQ-003 (admin view includes status) | Answered with an ASSUMPTION | 36 |
| OQ-043 (space and non-ASCII special characters) | Open | 24, 25, 26 |
| OQ-025 (storage form) | Open | 84 |
| OQ-020 (admin-set initial password) | Parts a and b open | 18 |
| OQ-034 (login response fields) | Open | 85 (fields beyond the token are not asserted) |
| OQ-042 (extra endpoints) | Open | 47, 123 |
| OQ-012 (unknown email not counted) | Assumption | 97 |
| OQ-033 (password change without re-authentication) | Answered 2026-12-01: no re-authentication (risk accepted, R-10) | 72 (no current password sent); 81 retired |
| OQ-044 (enumeration trade-off) | Open | 27, 51 (409 is checked, the trade-off is not decided) |

## 12. Handoff to qa-automation

Cases with `Automation: Yes` (70). Retired: 81, 82 (Automation: No). Priority in brackets. Pending items are noted in the case file; the code-only pending (OQ-037) cases are included because the stated behaviour is clear and the codes sit in one place.

- P0 (21): 01, 02, 07, 09, 10, 11, 12, 27, 35, 37, 38, 48, 61, 64, 72, 75, 85, 86, 88, 89, 91
- P1 (42): 03, 04, 06, 13, 14, 15, 16, 19, 20, 21, 22, 23, 40, 41, 43, 45, 50, 51, 53, 55, 56, 57, 58, 62, 63, 65, 66, 68, 69, 71, 76, 77, 78, 79, 87, 90, 92, 113, 114, 115, 120, 121
- P2 (7): 08, 73, 112, 116, 117, 118, 119
- `No` (1): 84 (manual, storage inspection). Not for automation.
- `Later` (52): 05, 17, 18, 24, 25, 26, 28, 29, 30, 31, 32, 33, 34, 36, 39, 42, 44, 46, 47, 49, 52, 54, 59, 60, 67, 70, 74, 80, 83, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 122, 123, 124, 125. These need a harness, a decision, or an answer to an open item.

Status of all cases: Not run.

## 13. Document status

- Written: this plan and the 125 case IDs in `docs/qa/test-cases/REQ-001-user-management.md`.
- Revised 2026-12-14 (ADR-0016 and owner answers on OQ-035, OQ-036, OQ-038): cases 81 and 82 retired; 72, 75, 90, 91 and 96 rewritten; 86 pending list cleaned. Plan rows P-K, P-L, R-10 and the open-question table updated.
- Not done: no test execution, no bug reports (no results to report yet), no test run report in `docs/qa/reports/`.
- Next: BA decides P-A to P-L and files the open questions; developer delivers revision 2 items (design 10.1); then qa-analyst runs P0 and P1 cases against a local build.
