# Test Cases: REQ-001 Additions (AC-94 to AC-126)

- Requirement: docs/requirements/REQ-001-user-management.md (status Ready, last updated 2026-12-04; ACs AC-94 to AC-126 and rules BR-52 to BR-71 as they stand in that version)
- Contract (test oracle): docs/architecture/openapi/user-service.yaml (file version 1.5.3; REQ-001 BR-58 and AC-98 cite contract 1.2.2 for the lookup split, so the BA should align the version reference; the lookup is `POST /api/v1/user-lookups`)
- Decision records: ADR-0010 (duplicate e-mail), ADR-0011 (admin-only hard delete), ADR-0012 (admin exact e-mail lookup)
- Base test plan: docs/qa/test-plans/REQ-001-user-management.md (the plan covers AC-1 to AC-70 and is not updated by this file)
- Base case file: docs/qa/test-cases/REQ-001-user-management.md (125 cases, TC-REQ001-01 to TC-REQ001-125; not edited by this file)
- Case ID numbering: TC-REQ001-126 onward. The existing file ends at TC-REQ001-125, so the numbers continue and do not collide. The `REQ001` form is the existing convention (see the TC-REQ002 file header).
- Status of all cases: Not run. The service is available locally (services/user-service), but no run has been done for these cases.
- OQ-037 (HTTP status code set) is Answered (open-questions.md). The codes in these cases are the confirmed set and are not pending.

Conventions used in every case (as in the base case file):
- `<RUN>` is a unique suffix per run. Accounts use the reserved domain `example.com`. Passwords are placeholders (`<TEST_PASSWORD>`, for example `Abcd1!xy`).
- The seeded admin is `admin@gmail.com` (REQ-001 BR-19), password `<SEED_ADMIN_PASSWORD>`. `admin!1` is used only with `APP_ENV=development` and is never a production value.
- Other accounts in these cases: ADMIN A `admin.a.<RUN>@example.com` (not the seed admin), ADMIN X `admin.x.<RUN>@example.com`, USER U `user.u.<RUN>@example.com`, USER V `user.v.<RUN>@example.com`. ADMIN accounts are created by the seed admin through `POST /api/v1/users` with role ADMIN, and by the test run.
- `Admin@Gmail.com` and ` admin@gmail.com ` (leading and trailing spaces) are the case and space variants of the seed e-mail.
- Endpoints (contract): create `POST /api/v1/users`; read, update and delete `GET`, `PATCH`, `DELETE /api/v1/users/{userId}`; forced password reset `PUT /api/v1/users/{userId}/password`; login `POST /api/v1/sessions`; lookup `POST /api/v1/user-lookups`. Error body: `{"error": {"code", "message", "details", "requestId"}}`.
- "Pending confirmation" lists the open item this case depends on, using the IDs in section "Pending items" at the end of this file (P-M to P-Q) or an existing OQ.
- "Start-up" cases need the service to be started with set environment variables and a prepared database (migration 0003 state). They are Later until the process-control harness exists.

## Pending items (found while writing these cases)

- P-M: AC-110 says an ADMIN may not set the role of another ADMIN X "to USER or to ADMIN". AC-117(a) says a request that sets X's current role (ADMIN) gets 200 and no change. For an ADMIN X, "set role to ADMIN" is always the current role. The round 23 note on AC-110 says every role-ADMIN request for a non-seed caller is refused. Owner or BA decides which reading applies.
- P-N: AC-119 says the seed admin's failed-login counter is recorded in BR-35 (round 26, OQ-105). The BR-35 text in REQ-001 does not contain that note. The cases assert the status and the token only, not the counter value.
- P-O: AC-104(b) names "a login made after a self-registration that used an e-mail already in use" but does not say which password. The case tests both the registrant's password and the original password.
- P-P (observation, not a conflict): BR-54 cannot refuse a block or demotion made by the seed admin, because the seed admin is always ACTIVE and counts as one of the remaining active ADMINs. The 200 path is tested (TC-REQ001-156). The owner may want the refusal branch removed or stated.
- P-Q (observation): the 403 branch of AC-118 cannot occur, because the seed admin is always ACTIVE (BR-64, BR-67). TC-REQ001-172 covers the 401 branch only.

---

## Area A: Admin exact-e-mail lookup (BR-56 to BR-62; AC-94 to AC-103)

## TC-REQ001-126: An ADMIN finds an account by its exact e-mail and gets the full profile without a password

- Linked criteria: REQ-001 / AC-94 (also BR-56, BR-57, BR-8)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none (response field names are the architect's; the case checks the presence of the profile fields the design lists, and the absence of `password`)
- Preconditions: Service running on a temporary database. Seeded admin logged in. U exists (ACTIVE, role USER).
- Test data: `POST /api/v1/user-lookups` with body `{"email": "user.u.<RUN>@example.com"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/user-lookups` with the ADMIN token and the body. | HTTP 200. The response holds one account, U, with its profile fields (id, email, firstName, lastName, dateOfBirth, role, accountStatus). |
| 2 | Search the response body for `password` and the password value. | Neither is present. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-127: A lookup with an e-mail no account uses returns 404 USER_NOT_FOUND

- Linked criteria: REQ-001 / AC-95 (also BR-58)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seeded admin logged in.
- Test data: `{"email": "nobody.<RUN>@example.com"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/user-lookups` with the ADMIN token. | HTTP 404, error code `USER_NOT_FOUND`. No account data in the body. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-128: A lookup differing from the stored e-mail only in letter case finds the account

- Linked criteria: REQ-001 / AC-96 (also BR-60, BR-7)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-006 (the case rule is BR-7, ASSUMPTION A-2)
- Preconditions: U exists with e-mail `user.u.<RUN>@example.com`.
- Test data: `{"email": "USER.U.<RUN>@EXAMPLE.COM"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/user-lookups` with the ADMIN token and the upper-case e-mail. | HTTP 200. The profile of U. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-129: A partial e-mail is not a match and never returns a list

- Linked criteria: REQ-001 / AC-97 (also BR-56, BR-58)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U exists with e-mail `user.u.<RUN>@example.com`.
- Test data: `{"email": "user.u.<RUN>@example"}`; `{"email": "user.u"}`; `{"email": "example.com"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST each partial value with the ADMIN token. | HTTP 404, error code `USER_NOT_FOUND`, for each. No account data. No list in the body. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-130: A lookup with the e-mail field missing, null or not a string is refused with 400 and no lookup

- Linked criteria: REQ-001 / AC-98 (also BR-58; the 400 result is OQ-096 (a), contract user-service 1.2.2)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seeded admin logged in.
- Test data: body `{}`; body `{"email": null}`; body `{"email": 12345}`; body `{"email": ["a@example.com"]}`; body with the e-mail only in the query string (`?email=user.u.<RUN>@example.com`, no body); body with the e-mail only in the URL path.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST each body with the ADMIN token. | HTTP 400, error code `VALIDATION_FAILED`, for each. No account data in the body. |
| 2 | For the query-string and path forms, check the response. | HTTP 400 (the e-mail was not in the request body). No account data. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-131: A USER token gets 403 for a registered, an unregistered and a malformed e-mail, and the three responses are the same

- Linked criteria: REQ-001 / AC-99 (also BR-59)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: U logged in (USER token). U's e-mail is registered.
- Test data: `{"email": "user.u.<RUN>@example.com"}` (registered); `{"email": "nobody.<RUN>@example.com"}` (unregistered); `{"email": "not-an-email"}` (malformed).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/user-lookups` with U's token and the registered e-mail. | HTTP 403, error code `ACCESS_DENIED`. No account data. |
| 2 | Repeat with the unregistered e-mail. | HTTP 403, same body as step 1. |
| 3 | Repeat with the malformed value. | HTTP 403, same body as step 1. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-132: An anonymous caller gets 401 for a registered, an unregistered and a malformed e-mail, with no account data

- Linked criteria: REQ-001 / AC-100 (also BR-59)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: U exists.
- Test data: as TC-REQ001-131, with no Authorization header.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/user-lookups` with no token and the registered e-mail. | HTTP 401, error code `AUTHENTICATION_REQUIRED`. No account data. |
| 2 | Repeat with the unregistered e-mail and with the malformed value. | HTTP 401, for each. No account data. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-133: The log records the ADMIN's ID, the outcome and the request ID for each lookup, and never the e-mail

- Linked criteria: REQ-001 / AC-101 (also BR-61; OQ-023 is out of scope)
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: none (needs the log capture harness and a read of the service log)
- Preconditions: Service running with its log captured. Seeded admin logged in.
- Test data: one lookup that finds U, one with an unknown e-mail, one with the blank value `"   "`. The e-mail values are known to the harness.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Run the three lookups with the ADMIN token. | HTTP 200, 404 and 404. |
| 2 | Read the log lines for the three requests. | Each lookup has one log line with the ADMIN's user ID, the outcome and the request ID. |
| 3 | Search all log lines of the run for the e-mail values used. | None of the e-mail values appears in any log line. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-134: A lookup refused for a USER token or with no token writes no lookup log line, and no e-mail value in any log

- Linked criteria: REQ-001 / AC-101 (also BR-59, BR-61)
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: none
- Preconditions: As TC-REQ001-133.
- Test data: a lookup with U's token; a lookup with no token; both with a registered e-mail.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Run both lookups (403 and 401). | HTTP 403 and HTTP 401. |
| 2 | Read the log lines. | No lookup-outcome log line for these two requests. No log line contains the e-mail value. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-135: A blank or malformed e-mail value gets the same 404 as an unused e-mail

- Linked criteria: REQ-001 / AC-102 (also BR-58)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-006 (the exact definition of "malformed"; the case uses values that are malformed under any reasonable rule)
- Preconditions: Seeded admin logged in. Record the 404 body for an unused e-mail (TC-REQ001-127).
- Test data: `""` (empty); `"   "` (whitespace only); `"not-an-email"`; `"@example.com"`; `"user.u."`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST each value with the ADMIN token. | HTTP 404, error code `USER_NOT_FOUND`, for each. Not HTTP 400. |
| 2 | Compare each body with the body recorded for the unused e-mail. | The same as the unused-e-mail body (no difference a caller could use). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-136: A lookup that finds an account returns Cache-Control no-store

- Linked criteria: REQ-001 / AC-103 (also BR-57)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U exists.
- Test data: `{"email": "user.u.<RUN>@example.com"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/user-lookups` with the ADMIN token. | HTTP 200. Response header `Cache-Control` is `no-store`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-137: A lookup of a BLOCKED account returns its profile with its status

- Linked criteria: REQ-001 / AC-94 (also BR-57, BR-23; the ADMIN view of status is ASSUMPTION A-5)
- Type: Functional
- Priority: P2
- Automation: Yes
- Pending confirmation: OQ-015 (ADMIN reads a BLOCKED account, ASSUMPTION A-3), OQ-003 (ADMIN view includes status, ASSUMPTION A-5)
- Preconditions: U is BLOCKED (set by an ADMIN).
- Test data: `{"email": "user.u.<RUN>@example.com"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/user-lookups` with the ADMIN token. | HTTP 200. The profile of U with `accountStatus` = `BLOCKED`. No password. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area B: Login responses and Cache-Control (BR-63; AC-104, AC-109)

## TC-REQ001-138: A wrong-password login returns 401 with Cache-Control no-store and issues no token

- Linked criteria: REQ-001 / AC-104 (also AC-62, BR-63(a), BR-35)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U is ACTIVE with password `<TEST_PASSWORD>`.
- Test data: `{"email": "user.u.<RUN>@example.com", "password": "Wrong1!zz"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/sessions` with the body. | HTTP 401, error code `AUTHENTICATION_FAILED`. No token in the body. Header `Cache-Control` is `no-store`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-139: A login against a BLOCKED account returns 401 with Cache-Control no-store

- Linked criteria: REQ-001 / AC-104 (also AC-87, BR-63(a) BLOCKED part)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U is BLOCKED.
- Test data: wrong password `Wrong1!zz`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/sessions` with U's e-mail and the wrong password. | HTTP 401. No token. Header `Cache-Control` is `no-store`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-140: A login made after a duplicate self-registration returns no-store, with the outcome of the stored account

- Linked criteria: REQ-001 / AC-104 (b) (also BR-52, BR-63(b), AC-7); which password is used is open (P-O)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: P-O (interpretation: both passwords are tried)
- Preconditions: U exists with password `<TEST_PASSWORD>`. Duplicate self-registration with e-mail `user.u.<RUN>@example.com` and password `Zyxw9!ab` returns the success response (201) and creates no account.
- Test data: as stated.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/sessions` with U's e-mail and `Zyxw9!ab`. | HTTP 401. No token. Header `Cache-Control` is `no-store`. |
| 2 | POST `/api/v1/sessions` with U's e-mail and `<TEST_PASSWORD>`. | HTTP 200 with a token. Header `Cache-Control` is `no-store`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-141: A successful login returns 200, a token and Cache-Control no-store

- Linked criteria: REQ-001 / AC-109 (also AC-61, BR-63(c))
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U is ACTIVE.
- Test data: correct password `<TEST_PASSWORD>`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/sessions` with U's e-mail and the correct password. | HTTP 200. A token is in the body. Header `Cache-Control` is `no-store`. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area C: Re-registration after deletion (AC-105)

## TC-REQ001-142: A deleted user's e-mail can be registered again by self-registration

- Linked criteria: REQ-001 / AC-105 (also AC-80, BR-53, BR-4, BR-7)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: U exists with e-mail `user.u.<RUN>@example.com`. The seeded admin deletes U (AC-80).
- Test data: self-registration with e-mail `user.u.<RUN>@example.com`, valid other fields, no token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with no token. | HTTP 201. The new account is ACTIVE. |
| 2 | GET the new account with the ADMIN token. | `failedLoginAttempts` = 0. One account holds the e-mail. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-143: A deleted user's e-mail can be used again by an admin creation

- Linked criteria: REQ-001 / AC-105 (also AC-80, BR-53, BR-38)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: As TC-REQ001-142 (U deleted).
- Test data: POST `/api/v1/users` with the ADMIN token and the same e-mail, role USER.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with the ADMIN token. | HTTP 201. The new account is ACTIVE, with `failedLoginAttempts` = 0. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area D: Password length by characters (BR-10; AC-106)

## TC-REQ001-144: A 9-character password with non-ASCII letters, 13 bytes long, is accepted

- Linked criteria: REQ-001 / AC-106 (also BR-10, BR-11)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running.
- Test data: password `Abc1!éééé` (9 characters, 13 bytes in UTF-8); valid other fields; e-mail `chars9.<RUN>@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with no token. | HTTP 201. Length is counted in characters. |
| 2 | POST `/api/v1/sessions` with that e-mail and password. | HTTP 200 with a token. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-145: An 11-character password with non-ASCII letters is refused with 400

- Linked criteria: REQ-001 / AC-106 (also BR-10, BR-11)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running. Record the count of accounts for the test e-mail (none expected).
- Test data: password `Abcdefg1!éé` (11 characters); e-mail `chars11.<RUN>@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with no token. | HTTP 400, error code `VALIDATION_FAILED`, detail on `password`. |
| 2 | POST `/api/v1/users` with the same e-mail and a valid password. | HTTP 201. This shows no account was stored by step 1. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area E: Deleting ADMIN accounts (BR-53, BR-54; AC-107, AC-108, AC-113)

## TC-REQ001-146: A non-seed ADMIN cannot delete another ADMIN account, in either status

- Linked criteria: REQ-001 / AC-107 (also BR-53)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin) with a valid token. ADMIN X exists in ACTIVE status. Second ADMIN X2 exists in BLOCKED status (set by the seed admin).
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | DELETE `/api/v1/users/{X}` with A's token. | HTTP 403, error code `ACCESS_DENIED`. X still exists, unchanged. |
| 2 | DELETE `/api/v1/users/{X2}` with A's token. | HTTP 403. X2 still exists, still BLOCKED. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-147: A non-seed ADMIN cannot delete the seed admin

- Linked criteria: REQ-001 / AC-107 (the seed admin is another ADMIN account; also BR-53)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin) with a valid token.
- Test data: the seed admin's user ID.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | DELETE `/api/v1/users/{seedAdminId}` with A's token. | HTTP 403, error code `ACCESS_DENIED`. The seed admin still exists and is ACTIVE. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-148: The seed admin deletes another ADMIN that is the only other active ADMIN, and the seed admin stays active

- Linked criteria: REQ-001 / AC-108 (also BR-53, BR-54, AC-34 for the later read)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none (HTTP 200 as in AC-80; 204 is not in the confirmed set)
- Preconditions: Seed admin logged in. ADMIN X is the only ACTIVE ADMIN other than the seed admin.
- Test data: X's user ID.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | DELETE `/api/v1/users/{X}` with the seed admin's token. | HTTP 200. |
| 2 | GET `/api/v1/users/{X}` with the seed admin's token. | HTTP 404 (AC-34). |
| 3 | GET `/api/v1/users/{seedAdminId}` with the seed admin's token. | HTTP 200. `accountStatus` = `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-149: An ADMIN who is not the seed admin cannot delete their own account

- Linked criteria: REQ-001 / AC-113 (also BR-53)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin) with a valid token.
- Test data: A's user ID.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | DELETE `/api/v1/users/{A}` with A's token. | HTTP 400, error code `VALIDATION_FAILED`, detail code `VALUE_NOT_ALLOWED` on `userId`. Not 403. |
| 2 | GET `/api/v1/users/{A}` with the seed admin's token. | HTTP 200. A still exists, unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-150: The seed admin cannot delete its own account

- Linked criteria: REQ-001 / AC-113 (also BR-53, BR-64)
- Type: Negative
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin logged in.
- Test data: seed admin's user ID.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | DELETE `/api/v1/users/{seedAdminId}` with the seed admin's token. | HTTP 400, error code `VALIDATION_FAILED`, detail code `VALUE_NOT_ALLOWED` on `userId`. |
| 2 | GET `/api/v1/users/{seedAdminId}` with the seed admin's token. | HTTP 200. Account still exists and is ACTIVE. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area F: Blocking, demoting and promoting ADMIN accounts (BR-29, BR-54, BR-65; AC-110, AC-111, AC-112, AC-117)

## TC-REQ001-151: A non-seed ADMIN cannot block another ADMIN, and nothing changes

- Linked criteria: REQ-001 / AC-110 (also BR-29, BR-53, BR-65)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin) with a valid token. X is an ACTIVE ADMIN.
- Test data: PATCH `/api/v1/users/{X}` with `{"accountStatus": "BLOCKED"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with A's token. | HTTP 403. The contract gives no error code for this case; check the status code. |
| 2 | GET `/api/v1/users/{X}` with the seed admin's token. | `accountStatus` = `ACTIVE`. No other account changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-152: A non-seed ADMIN cannot unblock a BLOCKED ADMIN, and nothing changes

- Linked criteria: REQ-001 / AC-110 (also BR-29, BR-65)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin). X is BLOCKED (set by the seed admin, AC-111).
- Test data: PATCH `/api/v1/users/{X}` with `{"accountStatus": "ACTIVE"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with A's token. | HTTP 403. |
| 2 | GET `/api/v1/users/{X}` with the seed admin's token. | `accountStatus` = `BLOCKED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-153: A non-seed ADMIN cannot demote another ADMIN to USER, and nothing changes

- Linked criteria: REQ-001 / AC-110 (also BR-29, BR-54, BR-65)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin). X is an ADMIN.
- Test data: PATCH `/api/v1/users/{X}` with `{"role": "USER"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with A's token. | HTTP 403. |
| 2 | GET `/api/v1/users/{X}` with the seed admin's token. | `role` = `ADMIN`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-154: A non-seed ADMIN sends the role ADMIN for another ADMIN, which is the current role

- Linked criteria: REQ-001 / AC-110 (the "to ADMIN" wording) and AC-117(a) (equal value, 200 with no change)
- Type: Boundary
- Priority: P2
- Automation: Yes
- Pending confirmation: P-M (AC-110 "to ADMIN" versus AC-117(a); the expected result is 200 under AC-117(a), and the owner or BA confirms it)
- Preconditions: ADMIN A (not the seed admin). X is an ADMIN.
- Test data: PATCH `/api/v1/users/{X}` with `{"role": "ADMIN"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with A's token. | HTTP 200 under AC-117(a), with nothing changed. If the round 23 reading of AC-110 holds, HTTP 403. The owner decides. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-155: The seed admin blocks, unblocks and demotes another ADMIN, and the change is stored

- Linked criteria: REQ-001 / AC-111 (also BR-54: the calling seed admin is an active ADMIN other than X, so the rule is met)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin logged in. X is an ADMIN in ACTIVE status.
- Test data: step 1 `{"accountStatus": "BLOCKED"}`; step 2 `{"accountStatus": "ACTIVE"}`; step 3 `{"role": "USER"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with the seed admin's token, block. | HTTP 200. `accountStatus` = `BLOCKED`. |
| 2 | PATCH with unblock. | HTTP 200. `accountStatus` = `ACTIVE`. |
| 3 | PATCH with role USER. | HTTP 200. `role` = `USER`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-156: The seed admin's block of an ADMIN is allowed even when it is the last other ADMIN (calling seed admin counts)

- Linked criteria: REQ-001 / AC-111 (also BR-54, AC-85); see P-P
- Type: Boundary
- Priority: P2
- Automation: Yes
- Pending confirmation: P-P (the refusal branch of BR-54 cannot be reached with the seed admin as caller; this case checks the 200 path)
- Preconditions: Two ADMINs: the seed admin and X. X is the only other ADMIN.
- Test data: PATCH X with `{"accountStatus": "BLOCKED"}` by the seed admin.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with the seed admin's token. | HTTP 200. The seed admin is still ACTIVE. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-157: Any ADMIN can block, unblock and change the role of a USER account

- Linked criteria: REQ-001 / AC-112 (also BR-29; BR-54 does not apply to USER targets)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin) and the seed admin. U is an ACTIVE USER.
- Test data: A: PATCH U with `{"accountStatus": "BLOCKED"}`, then `{"accountStatus": "ACTIVE"}`. The seed admin: PATCH U with `{"role": "ADMIN"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | A's PATCH to BLOCKED on U. | HTTP 200. `accountStatus` = `BLOCKED`. |
| 2 | A's PATCH to ACTIVE on U. | HTTP 200. `accountStatus` = `ACTIVE`. |
| 3 | The seed admin's PATCH of U's role to ADMIN. | HTTP 200. `role` = `ADMIN`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-158: A non-seed ADMIN sends the current status for another ADMIN, and nothing changes

- Linked criteria: REQ-001 / AC-117(a) (also BR-65)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin). X1 is ACTIVE; X2 is BLOCKED (set by the seed admin).
- Test data: PATCH X1 with `{"accountStatus": "ACTIVE"}`; PATCH X2 with `{"accountStatus": "BLOCKED"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH X1 with A's token and ACTIVE. | HTTP 200. Nothing changed. |
| 2 | PATCH X2 with A's token and BLOCKED. | HTTP 200. Nothing changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area G: Protecting the seed admin and other ADMIN profiles (BR-64, BR-65, BR-43; AC-114, AC-115, AC-116, AC-120)

## TC-REQ001-159: The seed admin cannot be blocked by itself

- Linked criteria: REQ-001 / AC-114 (also BR-64)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin logged in.
- Test data: PATCH `/api/v1/users/{seedAdminId}` with `{"accountStatus": "BLOCKED"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with the seed admin's own token. | HTTP 403, error code `ACCESS_DENIED`. |
| 2 | GET the seed admin with its token. | HTTP 200. `accountStatus` = `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-160: Another ADMIN cannot block the seed admin

- Linked criteria: REQ-001 / AC-114 (also BR-64)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin) with a valid token.
- Test data: PATCH the seed admin with `{"accountStatus": "BLOCKED"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with A's token. | HTTP 403, error code `ACCESS_DENIED`. |
| 2 | GET the seed admin with the seed admin's token. | `accountStatus` = `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-161: A non-seed ADMIN cannot change a profile field of another ADMIN

- Linked criteria: REQ-001 / AC-115 (also BR-65, BR-29)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin). X is an ADMIN with firstName `Xavier`.
- Test data: PATCH X with `{"firstName": "Changed"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with A's token. | HTTP 403. |
| 2 | GET X with the seed admin's token. | `firstName` = `Xavier`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-162: A non-seed ADMIN cannot change the last name, phone number, e-mail or date of birth of another ADMIN

- Linked criteria: REQ-001 / AC-115 (also BR-65)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: As TC-REQ001-161.
- Test data: one request per field: `{"lastName": "Changed"}`; `{"phoneNumber": "+4915100000000"}`; `{"email": "admin.x.new.<RUN>@example.com"}`; `{"dateOfBirth": "1985-03-03"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH X with A's token, once per field. | HTTP 403 for each. X's stored values are unchanged (checked with the seed admin's token). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-163: A non-seed ADMIN cannot force a password reset of another ADMIN

- Linked criteria: REQ-001 / AC-115 (also BR-43, BR-65)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin). X has password `<TEST_PASSWORD>`.
- Test data: PUT `/api/v1/users/{X}/password` with body `{"newPassword": "Wxyz5@qr"}` (field name per the contract).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT `/api/v1/users/{X}/password` with A's token. | HTTP 403. |
| 2 | POST `/api/v1/sessions` for X with `<TEST_PASSWORD>`. | HTTP 200 (the old password still works). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-164: A non-seed ADMIN cannot force a password reset of the seed admin

- Linked criteria: REQ-001 / AC-115 (the seed admin is an ADMIN in either status, also BR-43, BR-65)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin).
- Test data: PUT `/api/v1/users/{seedAdminId}/password` with body `{"newPassword": "Wxyz5@qr"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT with A's token. | HTTP 403. |
| 2 | POST `/api/v1/sessions` for the seed admin with `<SEED_ADMIN_PASSWORD>`. | HTTP 200 (unchanged). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-165: The seed admin changes a profile field of another ADMIN, and the change is stored

- Linked criteria: REQ-001 / AC-116 (also BR-65, BR-43)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin logged in. X is an ADMIN with firstName `Xavier`.
- Test data: PATCH X with `{"firstName": "Changed"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with the seed admin's token. | HTTP 200. `firstName` = `Changed`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-166: The seed admin forces a password reset of another ADMIN; a weak new password is refused and a valid one is stored

- Linked criteria: REQ-001 / AC-116 (also AC-54, BR-10, BR-11)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin logged in. X has password `<TEST_PASSWORD>`.
- Test data: step 1 new password `abc` (too short and missing types); step 2 new password `Wxyz5@qr`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT `/api/v1/users/{X}/password` with the seed admin's token and `abc`. | HTTP 400, error code `VALIDATION_FAILED`, detail on the password. X's password is unchanged. |
| 2 | PUT with the seed admin's token and `Wxyz5@qr`. | HTTP 200. |
| 3 | POST `/api/v1/sessions` for X with `Wxyz5@qr`. | HTTP 200 with a token. |
| 4 | POST `/api/v1/sessions` for X with `<TEST_PASSWORD>`. | HTTP 401. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-167: A non-seed ADMIN sends the stored values of another ADMIN's profile, and nothing changes

- Linked criteria: REQ-001 / AC-120 (a) (also BR-65, AC-115; letter case ignored for e-mail, OQ-106 closed)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin). X has firstName `Xavier`, lastName `Example`, e-mail `admin.x.<RUN>@example.com`, phoneNumber `+4915112345678`, dateOfBirth `1985-03-03`.
- Test data: PATCH X with all five fields equal to the stored values, with the e-mail in upper case: `ADMIN.X.<RUN>@EXAMPLE.COM`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with A's token and the body. | HTTP 200. Nothing changed (the seed admin reads X and sees the stored values). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-168: A non-seed ADMIN sends one different profile value for another ADMIN, and nothing changes, including the equal fields

- Linked criteria: REQ-001 / AC-120 (b) (also BR-65, AC-115)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: As TC-REQ001-167.
- Test data: PATCH X with `{"firstName": "Xavier", "lastName": "Changed"}` (firstName equal, lastName different).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with A's token and the body. | HTTP 403. |
| 2 | GET X with the seed admin's token. | `lastName` = `Example` (unchanged). `firstName` = `Xavier` (unchanged). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-169: A non-seed ADMIN sends the stored values of the seed admin's profile, and nothing changes

- Linked criteria: REQ-001 / AC-120 (a) with the seed admin as X (also BR-65)
- Type: Boundary
- Priority: P2
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin). Seed admin's stored firstName and lastName are known.
- Test data: PATCH the seed admin with its stored firstName and lastName.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{seedAdminId}` with A's token and the stored values. | HTTP 200. Nothing changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-170: A non-seed ADMIN sends an equal status and a different role for another ADMIN, and the whole request is refused

- Linked criteria: REQ-001 / AC-117 (b) (also BR-65, AC-110)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin). X is ACTIVE and ADMIN.
- Test data: PATCH X with `{"accountStatus": "ACTIVE", "role": "USER"}`. The status equals X's stored status; the role differs.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH `/api/v1/users/{X}` with A's token and the body. | HTTP 403, because one value differs from X's stored role (AC-117 (b)). |
| 2 | GET X with the seed admin's token. | `role` = `ADMIN` and `accountStatus` = `ACTIVE`. Nothing changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area H: Seed login and failed attempts (BR-67; AC-119)

## TC-REQ001-171: The seed admin is not locked by three wrong passwords and still logs in with the correct one

- Linked criteria: REQ-001 / AC-119 (also BR-67, BR-35; the counter value is P-N)
- Type: Negative
- Priority: P0
- Automation: Yes
- Pending confirmation: P-N (the failed-login counter of the seed admin is not asserted; BR-35 does not contain the round 26 note)
- Preconditions: Seed admin ACTIVE. Seed admin's e-mail is `admin@gmail.com`.
- Test data: three logins with `Wrong1!zz`; then one login with `<SEED_ADMIN_PASSWORD>`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/sessions` with the wrong password, three times. | Each time HTTP 401, no token. |
| 2 | GET `/api/v1/users/{seedAdminId}` with ADMIN A's token from the setup (A is an ADMIN other than the seed admin). | HTTP 200. `accountStatus` = `ACTIVE`. (No token is issued after a wrong password, so the seed admin's own token is not used here.) |
| 3 | POST `/api/v1/sessions` with the correct password. | HTTP 200 with a token. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area I: A calling ADMIN that becomes BLOCKED (BR-66; AC-118)

## TC-REQ001-172: A non-seed ADMIN whose account is BLOCKED cannot make any write request with its token

- Linked criteria: REQ-001 / AC-118 (also BR-66; the seed admin is another ACTIVE ADMIN, so the 401 branch applies)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: P-Q (the 403 branch of AC-118 cannot occur; this case covers the 401 branch)
- Preconditions: ADMIN A (not the seed admin) has a valid token issued before the block. The seed admin blocks A (PATCH A with `{"accountStatus": "BLOCKED"}`). U is an ACTIVE USER.
- Test data: POST `/api/v1/users` (create a USER); PATCH U with `{"firstName": "Blocked"}`; DELETE U.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with A's old token and a new valid USER body. | HTTP 401. No account created. |
| 2 | PATCH `/api/v1/users/{U}` with A's old token. | HTTP 401. U is unchanged. |
| 3 | DELETE `/api/v1/users/{U}` with A's old token. | HTTP 401. U still exists. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-173: A blocked calling ADMIN's write is refused when the block happens before the write is saved (timing case)

- Linked criteria: REQ-001 / AC-118 (the save-time check; also BR-66)
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: none (needs controlled ordering of two requests; the harness must not use sleeps)
- Preconditions: ADMIN A is ACTIVE with a valid token. The seed admin is ready to block A.
- Test data: a write request by A and a block request by the seed admin, in an order the harness controls.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | The block of A is saved first; A's write is saved second. | A's write is refused with HTTP 401. Nothing stored. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area J: The seed e-mail is reserved (BR-68 to BR-71; AC-123 to AC-126)

## TC-REQ001-174: Self-registration with the seed e-mail is refused with 409, while the seed admin holds it

- Linked criteria: REQ-001 / AC-123 (also BR-68, AC-7, AC-58 for this one e-mail)
- Type: Negative
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin holds `admin@gmail.com`.
- Test data: POST `/api/v1/users` with no token, e-mail `admin@gmail.com`, valid other fields.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with no token. | HTTP 409, error code `EMAIL_ALREADY_REGISTERED`. No account created. |
| 2 | GET `/api/v1/users/{seedAdminId}` with the seed admin's token. | HTTP 200. Still one seed admin with the same e-mail. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-175: Self-registration with the seed e-mail in another case, or with spaces around it, is refused with 409

- Linked criteria: REQ-001 / AC-123 (also BR-68)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin holds `admin@gmail.com`.
- Test data: `Admin@Gmail.com`; ` admin@gmail.com ` (leading and trailing spaces).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with no token and `Admin@Gmail.com`. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. |
| 2 | POST `/api/v1/users` with no token and ` admin@gmail.com `. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-176: Self-registration with the seed e-mail is refused with 409 when no account holds it

- Linked criteria: REQ-001 / AC-123 (the refusal applies "whether or not any account currently holds" the e-mail; also BR-68)
- Type: Boundary
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: The seed admin changes its own e-mail to `seed.moved.<RUN>@example.com` (BR-27), so no account holds `admin@gmail.com`.
- Test data: POST `/api/v1/users` with no token and `admin@gmail.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH the seed admin's e-mail to `seed.moved.<RUN>@example.com` with its own token. | HTTP 200. |
| 2 | POST `/api/v1/users` with no token and `admin@gmail.com`. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-177: An ADMIN creating a USER with the seed e-mail is refused with 409

- Linked criteria: REQ-001 / AC-124 (also BR-69; AC-93 for the case where the seed admin holds it)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin holds `admin@gmail.com`. Record the count of accounts.
- Test data: POST `/api/v1/users` with the ADMIN token, role USER, e-mail `admin@gmail.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with the seed admin's token. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-178: An ADMIN creating an ADMIN with the seed e-mail is refused with 409

- Linked criteria: REQ-001 / AC-124 (also BR-69)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: As TC-REQ001-177.
- Test data: POST with role ADMIN and e-mail `Admin@Gmail.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with the seed admin's token. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-179: An admin creation with the seed e-mail is refused with 409 when no account holds it

- Linked criteria: REQ-001 / AC-124 (the refusal applies "whether or not any account currently holds" the e-mail; also BR-69)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: As TC-REQ001-176 (the seed admin has moved its e-mail away from `admin@gmail.com`).
- Test data: POST with role USER and e-mail `admin@gmail.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST `/api/v1/users` with the seed admin's token. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-180: A USER cannot change their own e-mail to the seed e-mail

- Linked criteria: REQ-001 / AC-125 (also BR-70; AC-41 for this one e-mail)
- Type: Negative
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: U is ACTIVE with a valid token. Seed admin holds `admin@gmail.com`.
- Test data: PATCH `/api/v1/users/{U}` with `{"email": "admin@gmail.com"}` and U's token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with U's token. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. U's e-mail unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-181: An ADMIN cannot change another user's e-mail to the seed e-mail, in any case

- Linked criteria: REQ-001 / AC-125 (also BR-70)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin logged in. U's e-mail is `user.u.<RUN>@example.com`.
- Test data: PATCH U with `{"email": "Admin@Gmail.com"}`; then with `{"email": " admin@gmail.com "}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with the seed admin's token and `Admin@Gmail.com`. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. U's e-mail unchanged. |
| 2 | PATCH with ` admin@gmail.com `. | HTTP 409. U's e-mail unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-182: A non-seed ADMIN cannot change its own e-mail to the seed e-mail

- Linked criteria: REQ-001 / AC-125 (ADMIN's own account is covered, round 36; also BR-70)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN A (not the seed admin) with a valid token. Seed admin holds `admin@gmail.com`.
- Test data: PATCH `/api/v1/users/{A}` with `{"email": "admin@gmail.com"}` and A's token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with A's token. | HTTP 409, `EMAIL_ALREADY_REGISTERED`. A's e-mail unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-183: The seed admin changing its own e-mail to the same address in another case is not a change

- Linked criteria: REQ-001 / AC-125 (same-address exception, round 36; BR-70)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin holds `admin@gmail.com`.
- Test data: PATCH the seed admin with `{"email": "Admin@Gmail.com"}`; then with `{"email": " admin@gmail.com "}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with the seed admin's token and `Admin@Gmail.com`. | HTTP 200 with nothing changed. Not HTTP 409. The stored e-mail is still `admin@gmail.com`. |
| 2 | PATCH with ` admin@gmail.com `. | HTTP 200 with nothing changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-184: The seed admin cannot set its own role to USER, whichever e-mail it holds

- Linked criteria: REQ-001 / AC-126 (also BR-71, BR-28, BR-53)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seed admin logged in; its e-mail is `admin@gmail.com`.
- Test data: PATCH `/api/v1/users/{seedAdminId}` with `{"role": "USER"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with the seed admin's own token. | HTTP 403, error code `ACCESS_DENIED`. |
| 2 | GET the seed admin with its token. | `role` = `ADMIN`, `accountStatus` = `ACTIVE`. No other account changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-185: The seed admin cannot set its own role to USER after it has moved its e-mail away from the seed e-mail

- Linked criteria: REQ-001 / AC-126 (also BR-71, round 38: the e-mail condition is removed)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: The seed admin changed its e-mail to `seed.moved.<RUN>@example.com` (BR-27).
- Test data: PATCH the seed admin with `{"role": "USER"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with the seed admin's token. | HTTP 403, `ACCESS_DENIED`. `role` remains `ADMIN`. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area K: Start-up with the seed e-mail (BR-53 rules 1 to 3; AC-121, AC-122)

## TC-REQ001-186: The service refuses to start when the seed e-mail belongs to a non-ADMIN account without the seed flag

- Linked criteria: REQ-001 / AC-121 (clause a; also BR-53 rule 1)
- Type: Negative
- Priority: P0
- Automation: Later
- Pending confirmation: none (process-control harness needed; the database is prepared at the migration 0002 state with a USER account on `admin@gmail.com`)
- Preconditions: Database with migration 0003 applied and a USER account on `admin@gmail.com` with no seed flag. `APP_ENV` set explicitly.
- Test data: none beyond the database state.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service. | The service refuses to start. The start-up message names `SEED_ADMIN_PASSWORD` and does not show its value. |
| 2 | Read the database copy (read-only) for the account. | The account is unchanged and not flagged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-187: The service refuses to start when the seed e-mail belongs to an ADMIN without the seed flag and no flagged account exists

- Linked criteria: REQ-001 / AC-121 (clause b; also BR-53 rule 2a)
- Type: Negative
- Priority: P0
- Automation: Later
- Pending confirmation: none (process-control harness)
- Preconditions: Database with migration 0003 applied, no flagged account, and an unflagged ADMIN account on `admin@gmail.com`.
- Test data: none beyond the database state.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service. | The service refuses to start. The message names `SEED_ADMIN_PASSWORD` only. |
| 2 | Read the database copy (read-only). | The ADMIN account is unchanged and not flagged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-188: The service starts when a flagged seed admin exists and an unflagged ADMIN holds the seed e-mail

- Linked criteria: REQ-001 / AC-122 (also BR-53 rule 2b)
- Type: Boundary
- Priority: P1
- Automation: Later
- Pending confirmation: none (process-control harness)
- Preconditions: Database with migration 0003 applied; a flagged seed account exists; an unflagged ADMIN account holds `admin@gmail.com`.
- Test data: none beyond the database state.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service. | The service starts normally. No start-up refusal. |
| 2 | Read the database copy (read-only). | The flagged account is still the seed admin. The unflagged ADMIN is not changed and not flagged. |

Actual result (filled during execution): Not run
Status: Not run

---

