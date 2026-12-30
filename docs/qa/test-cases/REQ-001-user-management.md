# Test Cases: REQ-001 User Management

- Requirement: docs/requirements/REQ-001-user-management.md (status Ready, last updated 2026-11-11)
- Test plan: docs/qa/test-plans/REQ-001-user-management.md
- Case ID format: TC-REQ001-NN
- Status of all cases: Not run (no execution has been done yet)
- Retired: TC-REQ001-81 and TC-REQ001-82 (BR-55 withdrawn; ADR-0016 decision 1, 2026-12-14). IDs kept, not reused.
- Revised 2026-12-14 (ADR-0016): TC-REQ001-72, 75, 86, 90, 91, 96 (no revocation; block and unblock per ADR-0016 Q1, option A; OQ-035 answered).

Conventions used in every case:
- `<RUN>` is a unique suffix per test run (for example a timestamp). Test accounts are created and removed by the test run, and every email uses the reserved domain `example.com`.
- `Abcd1!xy` (8 characters) is the default valid test password. Other passwords in these cases are throwaway test values for a local temporary database only.
- `admin@gmail.com` is the seeded ADMIN account (REQ-001 BR-19). Its password is the value of `SEED_ADMIN_PASSWORD`. `admin!1` is used only in cases that run with `APP_ENV=development`; it is the documented local development default and is never a production value.
- "Pending confirmation" lists the open question (OQ-NNN), the design item, or the proposed conflict that the case depends on. A case with "OQ-037 (HTTP code only)" depends only on the status code, so the behaviour is stated and the code is pending. Such cases are automatable, and the status codes should be kept in one place.
- "No AC" means that the expected result comes from the design (docs/architecture/services/user-service.md), the OpenAPI contract (docs/architecture/openapi/user-service.yaml) or the overview, and REQ-001 has no acceptance criterion for it. These are coverage gaps.
- Listing users is out of scope, so "no account created" is verified by registering the same email again with valid data and expecting 201 (proof that no record was stored).
- Error codes and the error body shape are taken from the OpenAPI `Error` schema. REQ-001 does not state them.

---

## Area A: Create user, self-registration

## TC-REQ001-01: Self-registration with valid data returns 201 and the self view

- Linked criteria: REQ-001 / AC-1 (also BR-4, BR-8, BR-25, BR-39)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP code only)
- Preconditions: Service running on a temporary database. Seeded admin exists. No account with the test email.
- Test data: email `user.a.<RUN>@example.com`; password `Abcd1!xy`; dateOfBirth `1990-05-17`; firstName `Ann`; lastName `Example`. No role, phoneNumber or address.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no Authorization header and the test data as JSON. | HTTP 201. Body contains id, email, firstName, lastName, dateOfBirth, role `USER`, accountStatus `ACTIVE`. Body has no password field, no failedLoginAttempts, no createdAt and no token. |
| 2 | Log in as the seeded admin and GET /api/v1/users/{id} of the new user. | HTTP 200. failedLoginAttempts is 0. createdAt is a UTC timestamp ending in `Z`. role `USER`, accountStatus `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-02: A new account is usable at once, with no verification step

- Linked criteria: REQ-001 / AC-60 (also BR-4, BR-47, OQ-031)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP code only)
- Preconditions: Service running on a temporary database.
- Test data: email `usable.<RUN>@example.com`; password `Abcd1!xy`; dateOfBirth `1990-05-17`; firstName `Ben`; lastName `Example`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token and the test data. | HTTP 201. |
| 2 | Immediately POST /api/v1/sessions with the same email and password. | HTTP 200 with an accessToken. No verification step is required. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-03: Self-registration with a mandatory field missing is refused

- Linked criteria: REQ-001 / AC-2 (also BR-1, BR-18)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP code only)
- Preconditions: Service running on a temporary database.
- Test data: valid body from TC-REQ001-01 with one field removed per row: email, password, dateOfBirth, firstName, lastName. Use email `missing.<RUN>@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | For each of the five rows, POST without that one field and without a token. | HTTP 400, error.code `VALIDATION_FAILED`, details name the missing field. No account is stored. |
| 2 | After all rows, POST the full valid body with email `missing.<RUN>@example.com`. | HTTP 201. Proves that no partial record was stored by the refused requests. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-04: Self-registration without phone number and address is accepted

- Linked criteria: REQ-001 / AC-3 (also BR-2)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running on a temporary database.
- Test data: email `nophone.<RUN>@example.com`; password `Abcd1!xy`; dateOfBirth `1990-05-17`; firstName `Cara`; lastName `Example`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the mandatory fields only. | HTTP 201. phoneNumber and address are absent or null in the response. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-05: Phone number and address given at self-registration are stored

- Linked criteria: REQ-001 / AC-38 (format only), BR-2
- Type: Functional
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-008 (phone format), OQ-009 (address format)
- Preconditions: Service running on a temporary database.
- Test data: email `phone.<RUN>@example.com`; phoneNumber `+4915112345678`; address `1 Example Street, Springfield`; other mandatory fields as in TC-REQ001-04.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with phoneNumber and address. | HTTP 201. phoneNumber and address are returned as sent (trimmed). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-06: System-set fields in the self-registration body are ignored

- Linked criteria: REQ-001 / AC-1 (stored values), BR-3, BR-4, BR-15, AC-67 (BR-49)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP code only)
- Preconditions: Service running on a temporary database.
- Test data: valid body from TC-REQ001-01 with email `sysfields.<RUN>@example.com` plus accountStatus `BLOCKED`, failedLoginAttempts `5`, createdAt `2000-01-01T00:00:00Z`, role `USER`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 201. Response accountStatus is `ACTIVE`. |
| 2 | Log in as admin and GET the new user. | failedLoginAttempts is 0. createdAt is the time of creation, not 2000-01-01. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-07: Anonymous self-registration with role ADMIN is refused and never downgraded

- Linked criteria: REQ-001 / AC-8, AC-15 (also BR-15, BR-16, BR-38)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 401 code only). Note: BR-15 says "authorization error" and does not give a code; the design picks 401 (design OI-1).
- Preconditions: Service running on a temporary database. No token.
- Test data: email `adminreg.<RUN>@example.com`; role `ADMIN`; other mandatory fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no Authorization header and role `ADMIN`. | HTTP 401. No account is created. No token is returned. |
| 2 | POST /api/v1/users again with the same email, no role field, all other fields valid. | HTTP 201 with role `USER`. The earlier request left no ADMIN account. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-08: Self-registration with explicit role USER creates a USER account

- Linked criteria: REQ-001 / BR-14
- Type: Functional
- Priority: P2
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP code only)
- Preconditions: Service running on a temporary database.
- Test data: email `roleuser.<RUN>@example.com`; role `USER`; other mandatory fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token and role `USER`. | HTTP 201. Response role is `USER`. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area B: Create user, administrator flow and token rules

## TC-REQ001-09: A caller with a USER token cannot create an account

- Linked criteria: REQ-001 / AC-11, AC-19 (also BR-14, OQ-032)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 403 code only)
- Preconditions: User A `user.a.<RUN>@example.com` exists and is ACTIVE. User A has logged in and holds a USER token.
- Test data: email `blocked.create.<RUN>@example.com`; valid mandatory fields; no role field.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with User A's token and the test data. | HTTP 403, error.code `ACCESS_DENIED`. No account is created. |
| 2 | POST /api/v1/users with no token and the same email and valid fields. | HTTP 201. Proves that the USER-token request created no account. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-10: A caller with a USER token cannot create an ADMIN account

- Linked criteria: REQ-001 / AC-14 (also BR-16, BR-41)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 403 code only)
- Preconditions: User A holds a USER token (see TC-REQ001-09).
- Test data: email `adminbyuser.<RUN>@example.com`; role `ADMIN`; valid mandatory fields.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with User A's token and role `ADMIN`. | HTTP 403. No account is created. |
| 2 | POST /api/v1/users with no token, the same email, no role field. | HTTP 201 with role `USER`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-11: An ADMIN token creates a USER account

- Linked criteria: REQ-001 / AC-12 (also BR-17, BR-39)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seeded admin logged in with an ADMIN token.
- Test data: email `adminuser.<RUN>@example.com`; valid mandatory fields; no role field.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the ADMIN token. | HTTP 201. Body has role `USER`, accountStatus `ACTIVE`, no token, no password. |
| 2 | GET the new user with the ADMIN token. | failedLoginAttempts is 0. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-12: An ADMIN token creates an ADMIN account

- Linked criteria: REQ-001 / AC-13 (also BR-16, BR-41)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: Seeded admin logged in with an ADMIN token.
- Test data: email `newadmin.<RUN>@example.com`; password `Abcd1!xy`; role `ADMIN`; valid mandatory fields.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the ADMIN token and role `ADMIN`. | HTTP 201. Body role is `ADMIN`. |
| 2 | POST /api/v1/sessions with the new email and password. | HTTP 200 with an accessToken. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-13: Admin creation with a mandatory field missing is refused

- Linked criteria: REQ-001 / AC-16 (also BR-18)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: valid body without lastName; email `adminmissing.<RUN>@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the ADMIN token and the body without lastName. | HTTP 400, error.code `VALIDATION_FAILED`, details name lastName. |
| 2 | POST /api/v1/users with the ADMIN token and the full valid body, same email. | HTTP 201. No partial record was stored. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-14: Admin creation of a person younger than 18 is refused

- Linked criteria: REQ-001 / AC-17 (also BR-44)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 400 code only)
- Preconditions: ADMIN token.
- Test data: email `adminminor.<RUN>@example.com`; dateOfBirth `2010-01-01` (16 years old on 2026-11-12); other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the ADMIN token. | HTTP 400, details field `dateOfBirth`. No account is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-15: Admin creation with a password that fails the policy is refused

- Linked criteria: REQ-001 / AC-18 (also BR-12, BR-10, BR-11)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 400 code only)
- Preconditions: ADMIN token.
- Test data: password `abcdef` (no digit, no special character); email `adminweak.<RUN>@example.com`; other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the ADMIN token. | HTTP 400, details field `password`, code `POLICY_NOT_MET`. No account is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-16: Admin creation with an email that is already registered is refused

- Linked criteria: REQ-001 / BR-7, BR-17
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 409 code only). Coverage gap: no AC for the admin path.
- Preconditions: Account `dupadmin.<RUN>@example.com` exists. ADMIN token.
- Test data: same email as the existing account; other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the ADMIN token and the existing email. | HTTP 409, error.code `EMAIL_ALREADY_REGISTERED`. No second account is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-17: Create with an invalid or unknown token is refused

- Linked criteria: REQ-001 / none (no AC). Source: design user-service.md 5.1 (invalid, expired or BLOCKED token gives 401). Coverage gap.
- Type: Permission
- Priority: P1
- Automation: Later
- Pending confirmation: design-only (user-service.md 5.1); OQ-037 (HTTP 401 code)
- Preconditions: Service running on a temporary database.
- Test data: header `Authorization: Bearer invalid-token-value-000000000000` (not a real token); email `badtoken.<RUN>@example.com`; valid fields.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the invalid token. | HTTP 401, error.code `AUTHENTICATION_FAILED`. No account is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-18: An admin-set initial password is not forced to change at first login

- Linked criteria: REQ-001 / none (BR-17 says the initial password handling is pending OQ-020). Source: design 5.1 and OI-15.
- Type: Functional
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-020 (part a is open; first-login behaviour not answered)
- Preconditions: ADMIN token.
- Test data: email `firstlogin.<RUN>@example.com`; password `Abcd1!xy`; valid fields.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | ADMIN creates the account with password `Abcd1!xy`. | HTTP 201. |
| 2 | The new user logs in with `Abcd1!xy` and calls GET on their own record. | Login succeeds. The record is returned. No forced password change is required (design OI-15). |

Actual result (filled during execution): Not run
Status: Not run

---

## Area C: Password policy (self-registration, password change and admin-set passwords)

## TC-REQ001-19: A password of 4 characters is refused

- Linked criteria: REQ-001 / AC-4 (also BR-10)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running on a temporary database.
- Test data: password `Ab1!` (4 characters); email `pw4.<RUN>@example.com`; other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 400, details field `password`, code `POLICY_NOT_MET`. No account created. |
| 2 | Register the same email with password `Abcd1!xy`. | HTTP 201. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-20: A password without a letter, without a digit or without a special character is refused

- Linked criteria: REQ-001 / AC-5 (also BR-11, BR-13)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running on a temporary database.
- Test data: three rows, each with otherwise valid fields and its own email `pwclass<n>.<RUN>@example.com`:
  - `Abcd!` (no digit)
  - `1234!` (no letter)
  - `Abc12` (no special character)

| # | Step | Expected result |
|---|------|-----------------|
| 1 | For each row, POST /api/v1/users with no token. | HTTP 400, details field `password`, code `POLICY_NOT_MET`. No account created for that email. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-21: A password of exactly 5 characters with a letter, a digit and a special character is accepted

- Linked criteria: REQ-001 / AC-6 (also BR-10, BR-11)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running on a temporary database.
- Test data: password `Abc1!` (5 characters); email `pw5.<RUN>@example.com`; other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 201. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-22: A password of exactly 10 characters is accepted

- Linked criteria: REQ-001 / AC-56 (also BR-10)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running on a temporary database.
- Test data: password `Abcdefg1!x` (10 characters, letters, digit and special character); email `pw10.<RUN>@example.com`; other fields valid. Note: the AC-56 example text `Abcdefg1!...` is not a 10-character string; this value replaces it.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 201. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-23: A password of 11 characters is refused

- Linked criteria: REQ-001 / AC-57 (also BR-10)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 400 code only)
- Preconditions: Service running on a temporary database.
- Test data: password `Abcdefgh1!x` (11 characters, meets BR-11); email `pw11.<RUN>@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 400, details field `password`, code `POLICY_NOT_MET`. No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-24: A space or a non-ASCII printable character counts as a special character

- Linked criteria: REQ-001 / BR-13 (no AC)
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-043 (design OI-11 default: yes). If the owner answers no, the expected result becomes 400.
- Preconditions: Service running on a temporary database.
- Test data: row 1 password `Abcd 1` (space is the special character, 6 characters); row 2 password `Abcd1€` (euro sign is the special character, 6 characters). Emails `spc1.<RUN>@example.com` and `spc2.<RUN>@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users for row 1. | HTTP 201 under the design default. |
| 2 | POST /api/v1/users for row 2. | HTTP 201 under the design default. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-25: A non-printable control character does not count as a special character

- Linked criteria: REQ-001 / BR-13 (definition "printable character")
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-043 (the handling of non-standard characters is open; the expected result is derived from the printable definition in BR-13)
- Preconditions: Service running on a temporary database.
- Test data: password `Abcd1` followed by a TAB character (JSON escape `\t`), 6 characters; email `ctrl.<RUN>@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the TAB password. | HTTP 400, details field `password`, code `POLICY_NOT_MET`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-26: Password length counts characters, not bytes

- Linked criteria: REQ-001 / BR-10 (characters)
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-043 (non-ASCII handling; design 3.3 counts code points)
- Preconditions: Service running on a temporary database.
- Test data: row 1 password `Abcdefg€1!` (10 characters, 12 bytes in UTF-8); row 2 password `Abcdefgh€1!` (11 characters). Emails `len10.<RUN>@example.com` and `len11.<RUN>@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users for row 1. | HTTP 201 (10 characters is within the limit). |
| 2 | POST /api/v1/users for row 2. | HTTP 400, details field `password`, code `POLICY_NOT_MET`. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area D: Email uniqueness and format

## TC-REQ001-27: Self-registration with an email that is already used returns the success response and stores nothing

- Revised 2026-12-04: BR-52 (owner, approved round 21)
- Linked criteria: REQ-001 / AC-7 (also BR-52, BR-7)
- Type: Negative
- Priority: P0
- Automation: Yes
- Pending confirmation: none. The silent response for a duplicate e-mail is owner-approved (BR-52).
- Preconditions: Account `dup.<RUN>@example.com` exists with password `Abcd1!xy`.
- Test data: same email, password `Zyxw9!ab`, other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the existing email. | HTTP 201, the same response as a successful self-registration (AC-1): same body shape, no password, no token, no failed login count or creation date. The returned id is not a stored account. No second account is stored and the existing account is not changed. No error code, and no signal that the e-mail is already used. |
| 2 | POST /api/v1/sessions with the existing email and `Abcd1!xy`. | HTTP 200 with a token. The original account is intact and its password is still `Abcd1!xy`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-28: Self-registration with the same email in a different letter case returns the success response and stores nothing

- Revised 2026-12-04: BR-52 (owner, approved round 21)
- Linked criteria: REQ-001 / AC-58 (also BR-52, BR-7)
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-006 (case-insensitive uniqueness is an ASSUMPTION, design A-2). If uniqueness turns out to be case-sensitive, this request creates a new account and the expected result is HTTP 201 with a stored account; this case must then be revised again.
- Preconditions: Account `Ann.<RUN>@Example.com` exists.
- Test data: email `ann.<RUN>@example.com` (lower case); valid other fields.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with the lower-case email. | HTTP 201, the same response as a successful self-registration (AC-1 and AC-7): same body shape, no password, no token, no signal that the e-mail is already used. The returned id is not a stored account. No second account is stored and the existing account is not changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-29: Malformed email addresses are refused

- Linked criteria: REQ-001 / BR-7 (format rule is open; no AC covers the format). Coverage gap.
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-006 (email format rule still open). Expected 400 comes from design 3.3 only.
- Preconditions: Service running on a temporary database.
- Test data: rows for `no-at-sign.example.com`, `user@nodot`, `user name@example.com` (space), `@example.com` (empty local part). Other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | For each row, POST /api/v1/users with no token. | HTTP 400, details field `email`. No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-30: Email length boundary of 254 and 255 characters

- Linked criteria: REQ-001 / BR-7 (no AC). Source: design 3.3 (3 to 254 characters). Coverage gap.
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-006 (format rule open; the length limit is from design 3.3 only)
- Preconditions: Service running on a temporary database.
- Test data: row 1 email of 254 characters: 242 letters `a` + `@example.com`; row 2 email of 255 characters: 243 letters `a` + `@example.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with row 1 email. | HTTP 201 (design 3.3). |
| 2 | POST /api/v1/users with row 2 email. | HTTP 400, details field `email`. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area E: Age rule (18 or older)

## TC-REQ001-31: Registration on the 18th birthday is accepted

- Linked criteria: REQ-001 / AC-10 (also BR-44)
- Type: Boundary
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-029 (the age is computed on the server's UTC date; a boundary at a time zone edge depends on this). Recompute the date if the run is not on 2026-11-12.
- Preconditions: Service running on a temporary database. Run date 2026-11-12.
- Test data: dateOfBirth `2008-11-12` (turns 18 on the run date); email `age18.<RUN>@example.com`; other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 201. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-32: Registration one day before the 18th birthday is refused

- Linked criteria: REQ-001 / AC-9 (also BR-44)
- Type: Boundary
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-037 (HTTP 400 code), OQ-029 (time zone of the boundary)
- Preconditions: Service running on a temporary database. Run date 2026-11-12.
- Test data: dateOfBirth `2008-11-13` (17 years old on the run date); email `age17.<RUN>@example.com`; other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 400, details field `dateOfBirth`, code `MINIMUM_AGE_NOT_MET` (OpenAPI enum). No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-33: Registration with a future date of birth is refused

- Linked criteria: REQ-001 / BR-44 (derived: a future date gives an age below 18). No AC. Coverage gap.
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-029 (plausible-range rules are not defined). The expected 400 is derived from BR-44.
- Preconditions: Service running on a temporary database.
- Test data: dateOfBirth `2030-01-01`; email `future.<RUN>@example.com`; other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 400, details field `dateOfBirth`. No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-34: An invalid calendar date is refused

- Linked criteria: REQ-001 / BR-1 (no AC for the format). Source: design 3.3 (YYYY-MM-DD). Coverage gap.
- Type: Negative
- Priority: P2
- Automation: Later
- Pending confirmation: design-only (user-service.md 3.3); OQ-037 (HTTP 400 code)
- Preconditions: Service running on a temporary database.
- Test data: dateOfBirth `1990-02-30`; email `baddate.<RUN>@example.com`; other fields valid.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token. | HTTP 400, details field `dateOfBirth`. No account created. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area F: Get user details, /users/me and authorization for reads

## TC-REQ001-35: An ADMIN reads any user's details by ID

- Linked criteria: REQ-001 / AC-33 (also BR-23, BR-25, BR-8)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none (AC-33 states the fields; the account status field is covered by TC-REQ001-36)
- Preconditions: User A exists. ADMIN token.
- Test data: target = User A.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{id of User A} with the ADMIN token. | HTTP 200. Body has id, email, firstName, lastName, dateOfBirth, role, failedLoginAttempts, createdAt. Body has no password. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-36: The admin view includes the account status

- Linked criteria: REQ-001 / AC-33 (status part is an ASSUMPTION); design A-5 / OI-4
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-003 (admins see all attributes except the password, including account status)
- Preconditions: User A exists and is ACTIVE. ADMIN token.
- Test data: target = User A.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{id of User A} with the ADMIN token. | Body contains accountStatus `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-37: A user reads their own details, without the counter and the creation date

- Linked criteria: REQ-001 / AC-31 (also BR-21, BR-22, BR-25). Covers users who registered themselves.
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A registered through self-registration and logged in (User A token).
- Test data: target = User A.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{id of User A} with User A's token. | HTTP 200. Body has id, email, firstName, lastName, dateOfBirth, role, accountStatus `ACTIVE`. Body has no failedLoginAttempts, no createdAt and no password. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-38: A USER cannot read another user's details

- Linked criteria: REQ-001 / AC-32 (also BR-24)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 403 code only)
- Preconditions: User A and User B exist and are ACTIVE. User A logged in.
- Test data: target = User B.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{id of User B} with User A's token. | HTTP 403, error.code `ACCESS_DENIED`. Body contains no field of User B (no email, name or date of birth). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-39: A USER gets 403 for a well-formed ID that does not exist

- Linked criteria: REQ-001 / AC-32 (no AC for an unknown ID). Source: design 2.1 and 5.3 (403 whether or not the ID exists, to avoid enumeration). Coverage gap.
- Type: Permission
- Priority: P1
- Automation: Later
- Pending confirmation: design-only (user-service.md 2.1, 5.3); no OQ
- Preconditions: User A logged in.
- Test data: well-formed UUID v4 that is not used: `00000000-0000-4000-8000-000000000000`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{unknown id} with User A's token. | HTTP 403, error.code `ACCESS_DENIED`. The response is the same as for an existing other user. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-40: An ADMIN gets 404 for an unknown user ID

- Linked criteria: REQ-001 / AC-34
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: `00000000-0000-4000-8000-000000000000`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{unknown id} with the ADMIN token. | HTTP 404, error.code `USER_NOT_FOUND`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-41: A malformed user ID returns 404 for both an ADMIN and a USER

- Linked criteria: REQ-001 / AC-66 (also BR-48)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none (the 404 for every caller is STATED by the owner; the anonymous case is TC-REQ001-42)
- Preconditions: User A logged in (USER token). ADMIN token.
- Test data: malformed IDs `not-a-uuid` and `ME` (the value `ME` is not reserved; design 5.8).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/not-a-uuid with the ADMIN token. | HTTP 404, error.code `USER_NOT_FOUND`. |
| 2 | GET /api/v1/users/not-a-uuid with User A's token. | HTTP 404, error.code `USER_NOT_FOUND` (not 403). |
| 3 | GET /api/v1/users/ME with User A's token. | HTTP 404, error.code `USER_NOT_FOUND`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-42: An anonymous caller with a malformed user ID (conflict between AC-66 and the design)

- Linked criteria: REQ-001 / AC-66 (the owner says "for every caller, anonymous included"; also BR-48)
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: CONFLICT, proposed OQ-P-A (not filed yet). Design user-service.md 2.2 step 1 and 5.3 return 401 for an anonymous caller before the ID check. The expected result must be decided before this case runs.
- Preconditions: No token.
- Test data: malformed ID `not-a-uuid`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/not-a-uuid with no token. | Per AC-66: HTTP 404 USER_NOT_FOUND. Per design 2.2: HTTP 401. Do not execute until the owner or BA decides. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-43: An anonymous caller cannot read user details

- Linked criteria: REQ-001 / AC-36
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 401 code only)
- Preconditions: Service running; User A exists.
- Test data: target = User A; no Authorization header.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{id of User A} with no token. | HTTP 401, error.code `AUTHENTICATION_REQUIRED`. No details in the body. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-44: A request with an invalid or unknown token is refused

- Linked criteria: REQ-001 / none (no AC for a random token). Source: design 5.3 and OpenAPI `Unauthorized`. Coverage gap.
- Type: Permission
- Priority: P1
- Automation: Later
- Pending confirmation: design-only (user-service.md 5.3); OQ-037 (HTTP 401 code)
- Preconditions: User A exists.
- Test data: header `Authorization: Bearer invalid-token-value-000000000000`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{id of User A} with the invalid token. | HTTP 401, error.code `AUTHENTICATION_FAILED`. No details in the body. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-45: No response contains the password or a password hash

- Linked criteria: REQ-001 / AC-35 (also BR-8, BR-9)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none for the password value. The hash format itself is pending the architect (ADR-0004; OQ-025), so the check is only that no password or hash field appears.
- Preconditions: User A exists and is logged in. ADMIN token.
- Test data: password of User A `Abcd1!xy`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Collect the bodies of: self-registration 201, GET own record, GET other record as ADMIN, PATCH own record, PUT password, and POST sessions. | No body contains the value `Abcd1!xy`. No body contains a key named `password`, `passwordHash` or `password_hash`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-46: A token sent in the query string is not accepted

- Linked criteria: REQ-001 / none. Source: design and ADR-0003 (tokens are not accepted in query strings or bodies); OpenAPI bearerAuth. Coverage gap.
- Type: Permission
- Priority: P1
- Automation: Later
- Pending confirmation: design-only (ADR-0003, OpenAPI securitySchemes); OQ-037 (HTTP 401 code)
- Preconditions: User A logged in. Token value is held in a variable and not written to logs.
- Test data: GET /api/v1/users/{id of User A}?access_token=<token>, with no Authorization header.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send the request with the token only in the query string. | HTTP 401. No details in the body. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-47: GET /api/v1/users/me returns the caller's own record

- Linked criteria: REQ-001 / none (endpoint is in the OpenAPI contract and design 5.6, not named in REQ-001). Coverage gap.
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-042 (extra endpoints in the contract are not confirmed)
- Preconditions: User A logged in. ADMIN token.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/me with User A's token. | HTTP 200 with the self view of User A. |
| 2 | GET /api/v1/users/me with the ADMIN token. | HTTP 200 with the admin view. |
| 3 | GET /api/v1/users/me with no token. | HTTP 401. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area G: Update user details

## TC-REQ001-48: A user updates their own first name

- Linked criteria: REQ-001 / AC-37 (first-name part; also BR-26, BR-27, BR-32), AC-55 (no password in the update response)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in with a USER token. Current firstName `Ann`.
- Test data: PATCH body `{"firstName": "Anna"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH /api/v1/users/{id of User A} with User A's token and the body. | HTTP 200. firstName is `Anna`. Other fields (email, dateOfBirth, lastName, role, accountStatus) are unchanged. No password in the body. |
| 2 | POST /api/v1/sessions with the old email and password. | HTTP 200. Password is unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-49: A user updates their own phone number and address

- Linked criteria: REQ-001 / AC-37 (phone and address part), AC-38 (format)
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-008 (phone format, country rules), OQ-009 (address format)
- Preconditions: User A logged in.
- Test data: PATCH body `{"phoneNumber": "+4915112345678", "address": "2 Example Road, Springfield"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200. phoneNumber and address show the new values. Other fields unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-50: A user changes their own email to a new unique value, which takes effect at once

- Linked criteria: REQ-001 / AC-42 (also BR-27, BR-47, OQ-031)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only)
- Preconditions: User A logged in. Email `user.a.<RUN>@example.com`, password `Abcd1!xy`.
- Test data: PATCH body `{"email": "user.a2.<RUN>@example.com"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200. email is the new value. |
| 2 | POST /api/v1/sessions with the new email and `Abcd1!xy`. | HTTP 200 immediately, with no verification step. |
| 3 | POST /api/v1/sessions with the old email and `Abcd1!xy`. | HTTP 401, error.code `AUTHENTICATION_FAILED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-51: A user changes their email to an address used by another account, and nothing changes

- Revised 2026-12-04: BR-52 (owner, approved round 21)
- Revised 2026-12-14: step 1 body now carries a second field, `firstName` `Anna`, in the same PATCH, so the case tests the "no other field in the same request is changed" clause of AC-41 (BR-52, ADR-0010 decision 2). Expected stored firstName is `Ann`. Preconditions now name User A's firstName.
- Linked criteria: REQ-001 / AC-41 (also BR-52, BR-7)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none. The silent response for a duplicate e-mail on an e-mail change is owner-approved (BR-52).
- Preconditions: User A and User B exist. User A logged in. User A's firstName is `Ann` (original value, set by the run).
- Test data: PATCH body `{"email": "<email of User B>", "firstName": "Anna"}`. The second field `firstName` is `Anna`, which differs from the stored value `Ann`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200, the same response as a successful email change (AC-42): the stored record of User A, with User A's original email. No error code, and no signal that the e-mail is already used. No other field of User A is changed: firstName in the response is `Ann`, not `Anna`. |
| 2 | GET own record. | HTTP 200. email is still User A's original value. firstName is still `Ann` (the stored value is not `Anna`). All other fields are unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-52: A user changes their own email to the same address in a different letter case

- Linked criteria: REQ-001 / BR-7 (design 5.4: same user, allowed). No AC. Coverage gap.
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-006 (case-insensitive uniqueness is an ASSUMPTION)
- Preconditions: User A has email `ann.<RUN>@example.com`.
- Test data: PATCH body `{"email": "Ann.<RUN>@Example.com"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200. Not refused as a duplicate. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-53: A user cannot clear the first name or the last name

- Linked criteria: REQ-001 / AC-39 (also BR-31)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in.
- Test data: rows `{"firstName": null}`, `{"lastName": ""}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | For each row, PATCH own record. | HTTP 400, error.code `VALIDATION_FAILED`, details name the field. |
| 2 | GET own record. | firstName and lastName are unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-54: Invalid phone number or address format is refused on update

- Linked criteria: REQ-001 / AC-38
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-008 (phone format), OQ-009 (address format). The rule is not yet confirmed.
- Preconditions: User A logged in.
- Test data: rows `{"phoneNumber": "0123456789"}` (leading zero), `{"phoneNumber": "12345"}` (no plus sign), `{"address": ""}` (empty after trimming).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | For each row, PATCH own record. | HTTP 400, details name the field. Nothing is stored. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-55: A user sets their own date of birth to a valid adult date

- Linked criteria: REQ-001 / BR-27, BR-44 (no AC covers a successful date-of-birth change). Coverage gap.
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in.
- Test data: PATCH body `{"dateOfBirth": "1985-03-04"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200. dateOfBirth is `1985-03-04`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-56: A user sets their own date of birth to make them younger than 18

- Linked criteria: REQ-001 / AC-40 (also BR-44)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 400 code only)
- Preconditions: User A logged in.
- Test data: PATCH body `{"dateOfBirth": "2010-01-01"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 400, details field `dateOfBirth`, code `MINIMUM_AGE_NOT_MET`. |
| 2 | GET own record. | dateOfBirth is unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-57: A user cannot change their own role

- Linked criteria: REQ-001 / AC-43 (also BR-28)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 403 code only)
- Preconditions: User A logged in with a USER token.
- Test data: PATCH body `{"role": "ADMIN"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 403, error.code `ACCESS_DENIED`. |
| 2 | GET own record. | role is `USER`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-58: A user cannot change their own account status

- Linked criteria: REQ-001 / AC-44 (also BR-28). Note: the AC-44 example "from BLOCKED" cannot happen, because a BLOCKED user has no valid token (see TC-REQ001-90). This case uses ACTIVE to BLOCKED instead.
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 403 code only)
- Preconditions: User A ACTIVE and logged in.
- Test data: PATCH body `{"accountStatus": "BLOCKED"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 403, error.code `ACCESS_DENIED`. |
| 2 | GET own record. | accountStatus is still `ACTIVE`. The user can still use the token. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-59: A user sends their current role or status unchanged

- Linked criteria: REQ-001 / BR-28 (no AC). Source: design OI-7 (accepted as "no change"; BA to confirm).
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: design OI-7 (BA confirmation pending; no OQ)
- Preconditions: User A logged in, role `USER`, status `ACTIVE`.
- Test data: PATCH body `{"role": "USER", "accountStatus": "ACTIVE"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200 under design OI-7. role and accountStatus are unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-60: An ADMIN tries to change their own role or status

- Linked criteria: REQ-001 / BR-28 (applied to ADMIN by design OI-6). No AC.
- Type: Permission
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-039 (may an ADMIN change their own role or status; design default is 403)
- Preconditions: Seeded admin logged in.
- Test data: PATCH own record with `{"accountStatus": "BLOCKED"}` and separately with `{"role": "USER"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with each body. | Per design OI-6: HTTP 403. Nothing changes. Do not run the step that would lock out the only admin. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-61: A USER cannot update another user's record

- Linked criteria: REQ-001 / AC-45 (also BR-33)
- Type: Permission
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 403 code only)
- Preconditions: User A and User B exist. User A logged in.
- Test data: PATCH User B with `{"firstName": "Hacked"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH /api/v1/users/{id of User B} with User A's token. | HTTP 403, error.code `ACCESS_DENIED`. |
| 2 | GET User B as ADMIN. | firstName is User B's original value. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-62: An ADMIN updates another user's profile

- Linked criteria: REQ-001 / AC-46 (also BR-29)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only)
- Preconditions: User A exists. ADMIN token.
- Test data: PATCH User A with `{"lastName": "Updated"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH /api/v1/users/{id of User A} with the ADMIN token. | HTTP 200. lastName is `Updated`. The response is the admin view. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-63: An ADMIN changes another user's role from USER to ADMIN and back

- Linked criteria: REQ-001 / AC-47 (also BR-29)
- Type: Functional
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only)
- Preconditions: User A exists with role `USER`. ADMIN token.
- Test data: PATCH bodies `{"role": "ADMIN"}` then `{"role": "USER"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH User A with `{"role": "ADMIN"}`. | HTTP 200. role is `ADMIN`. |
| 2 | PATCH User A with `{"role": "USER"}`. | HTTP 200. role is `USER`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-64: An ADMIN sets another user's account status to BLOCKED

- Linked criteria: REQ-001 / AC-48 (also BR-29)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only)
- Preconditions: User A exists and is ACTIVE. ADMIN token.
- Test data: PATCH User A with `{"accountStatus": "BLOCKED"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH /api/v1/users/{id of User A} with the ADMIN token. | HTTP 200. accountStatus is `BLOCKED`. |
| 2 | POST /api/v1/sessions for User A with the correct password. | HTTP 401. No token is returned (see TC-REQ001-89). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-65: Changing the creation date or the failed-login counter has no effect

- Linked criteria: REQ-001 / AC-49, AC-67 (also BR-30, BR-49). The AC-49 marker "ignore rather than reject is an ASSUMPTION" is stale: OQ-020 part (c) was answered in the twelfth round (BR-49, AC-67).
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A ACTIVE and logged in. Record the admin view values of failedLoginAttempts and createdAt first.
- Test data: PATCH body `{"firstName": "Anna", "failedLoginAttempts": 9, "createdAt": "2000-01-01T00:00:00Z"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200. firstName is `Anna`. |
| 2 | GET User A as ADMIN. | failedLoginAttempts equals the recorded value (not 9). createdAt equals the recorded value (not 2000-01-01). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-66: A password sent in a profile update does not change the password

- Linked criteria: REQ-001 / AC-51 (also BR-43, BR-45, BR-8)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only)
- Preconditions: User A ACTIVE with password `Abcd1!xy`. Logged in.
- Test data: PATCH body `{"firstName": "Anna", "password": "Zyxw9!ab"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200. The response has no password. |
| 2 | POST /api/v1/sessions with `Abcd1!xy`. | HTTP 200. The password is unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-67: An update that contains only unknown fields is refused

- Linked criteria: REQ-001 / AC-67 (BR-49). Source: design 5.4 (NO_UPDATABLE_FIELD) and OpenAPI UserUpdateRequest `minProperties: 1`. Conflict with overview 3.2, which says unknown fields "never cause a 400" (see the plan, conflict P-D).
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: CONFLICT P-D (overview 3.2 versus design 5.4 and OpenAPI). Expected result follows the design and OpenAPI until the conflict is resolved.
- Preconditions: User A logged in.
- Test data: PATCH body `{"nickname": "Annie"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | Per design 5.4: HTTP 400, error.code `VALIDATION_FAILED`, details code `NO_UPDATABLE_FIELD` on field `body`. Nothing is stored. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-68: An unknown field is ignored and the other field is applied

- Linked criteria: REQ-001 / AC-67 (also BR-49)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in.
- Test data: PATCH body `{"lastName": "Example-Two", "nickname": "Annie"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH own record with the body. | HTTP 200. lastName is `Example-Two`. The response is the same as for the body without `nickname`. No field named nickname appears. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-69: An ADMIN updates a user ID that does not exist

- Linked criteria: REQ-001 / AC-50
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: ADMIN token.
- Test data: PATCH `/api/v1/users/00000000-0000-4000-8000-000000000000` with `{"firstName": "Nobody"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with the ADMIN token. | HTTP 404, error.code `USER_NOT_FOUND`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-70: A USER updates a user ID that does not exist

- Linked criteria: REQ-001 / AC-50 (text says 404; its annotation and design 2.1 say 403 for a USER token)
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: CONFLICT P-B (AC-50 text versus its annotation and design 2.1). Do not execute until the expected result is decided.
- Preconditions: User A logged in.
- Test data: PATCH `/api/v1/users/00000000-0000-4000-8000-000000000000` with `{"firstName": "Nobody"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with User A's token. | Per AC-50 text: HTTP 404. Per AC-50 annotation and design 2.1: HTTP 403. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-71: A malformed user ID on PATCH returns 404 for both roles

- Linked criteria: REQ-001 / AC-66 (also BR-48)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in. ADMIN token.
- Test data: PATCH `/api/v1/users/not-a-uuid` with `{"firstName": "Nobody"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH with the ADMIN token. | HTTP 404, error.code `USER_NOT_FOUND`. |
| 2 | PATCH with User A's token. | HTTP 404, error.code `USER_NOT_FOUND`. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area H: Password change

## TC-REQ001-72: A user changes their own password without the current password

- Linked criteria: REQ-001 / AC-53 (also BR-43, OQ-026, BR-8). No revocation: BR-55 WITHDRAWN; ADR-0016 decision 1.
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only).
- Preconditions: User A ACTIVE with password `Abcd1!xy`.
- Test data: PUT body `{"newPassword": "Wxyz5@qr"}` (no current password field). T1 is the token from step 1.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Log in as User A with `Abcd1!xy`. Keep the token as T1. | HTTP 200. T1 is held. |
| 2 | PUT /api/v1/users/{id of User A}/password with the body and T1. | HTTP 200. The response contains no password. |
| 3 | GET /api/v1/users/{id of User A} with T1. | HTTP 200. T1 still works: a password change ends no token; T1 is valid until its own expiry (AC-53, ADR-0016 decision 1). |
| 4 | POST /api/v1/sessions with the old password `Abcd1!xy`. | HTTP 401. The old password no longer works. |
| 5 | POST /api/v1/sessions with `Wxyz5@qr`. | HTTP 200. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-73: A password change ignores an unknown currentPassword field

- Linked criteria: REQ-001 / BR-43, BR-49, AC-67. Source: design 3.4 and 5.5 (no current password is checked).
- Type: Negative
- Priority: P2
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only)
- Preconditions: User A ACTIVE with password `Abcd1!xy`, logged in.
- Test data: PUT body `{"newPassword": "Wxyz5@qr", "currentPassword": "not-checked-value"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT own password with the body. | HTTP 200. The wrong currentPassword value does not cause a refusal. |
| 2 | POST /api/v1/sessions with `Wxyz5@qr`. | HTTP 200. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-74: A USER cannot change another user's password

- Linked criteria: REQ-001 / BR-43, BR-33 (by analogy). No AC covers this. Source: design 5.5 table. Coverage gap.
- Type: Permission
- Priority: P1
- Automation: Later
- Pending confirmation: design-only (user-service.md 5.5); OQ-037 (HTTP 403 code)
- Preconditions: User A and User B exist. User A logged in.
- Test data: PUT User B's password with `{"newPassword": "Wxyz5@qr"}` using User A's token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT /api/v1/users/{id of User B}/password with User A's token. | HTTP 403, error.code `ACCESS_DENIED`. User B's password is unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-75: An ADMIN forces a password reset of another user without the current password

- Linked criteria: REQ-001 / AC-54 (also BR-43). No revocation: BR-55 WITHDRAWN; ADR-0016 decision 2.
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only)
- Preconditions: User A ACTIVE with password `Abcd1!xy`. ADMIN token.
- Test data: PUT User A's password with `{"newPassword": "Wxyz5@qr"}`. T1 is the token from step 1.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Log in as User A with `Abcd1!xy`. Keep the token as T1. | HTTP 200. T1 is held. |
| 2 | PUT /api/v1/users/{id of User A}/password with the ADMIN token. | HTTP 200. The response contains no password. |
| 3 | GET /api/v1/users/{id of User A} with T1. | HTTP 200. The reset ends no token; T1 is valid until its own expiry (AC-54, ADR-0016 decision 2). |
| 4 | POST /api/v1/sessions with `Abcd1!xy`. | HTTP 401. |
| 5 | POST /api/v1/sessions with `Wxyz5@qr`. | HTTP 200. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-76: An ADMIN reset with a password that fails the policy is refused

- Linked criteria: REQ-001 / AC-54 (policy part), BR-12
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 400 code only)
- Preconditions: User A ACTIVE with password `Abcd1!xy`. ADMIN token.
- Test data: PUT body `{"newPassword": "abcdefgh"}` (no digit, no special character).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT User A's password with the body and the ADMIN token. | HTTP 400, details field `newPassword`, code `POLICY_NOT_MET`. |
| 2 | POST /api/v1/sessions with `Abcd1!xy`. | HTTP 200. The old password is still valid. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-77: A password change that fails the policy keeps the old password

- Linked criteria: REQ-001 / AC-52 (also BR-12)
- Type: Negative
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 400 code only)
- Preconditions: User A ACTIVE with password `Abcd1!xy`, logged in.
- Test data: PUT body `{"newPassword": "abcdefgh"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT own password with the body. | HTTP 400, details field `newPassword`, code `POLICY_NOT_MET`. |
| 2 | POST /api/v1/sessions with `Abcd1!xy`. | HTTP 200. The old password remains valid. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-78: A password change to 11 characters is refused

- Linked criteria: REQ-001 / AC-57 (password change path; also BR-10)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 400 code only)
- Preconditions: User A logged in.
- Test data: PUT body `{"newPassword": "Abcdefgh1!x"}` (11 characters).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT own password with the body. | HTTP 400, details field `newPassword`, code `POLICY_NOT_MET`. The old password remains valid. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-79: A password change to 10 characters is accepted

- Linked criteria: REQ-001 / AC-56 (password change path; also BR-10)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in.
- Test data: PUT body `{"newPassword": "Abcdefg1!x"}` (10 characters).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT own password with the body. | HTTP 200. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-80: An anonymous caller cannot change a password

- Linked criteria: REQ-001 / BR-43 (no AC). Source: design 5.5 table. Coverage gap.
- Type: Permission
- Priority: P1
- Automation: Later
- Pending confirmation: design-only (user-service.md 5.5); OQ-037 (HTTP 401 code)
- Preconditions: User A exists.
- Test data: PUT User A's password with `{"newPassword": "Wxyz5@qr"}` and no token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT with no token. | HTTP 401, error.code `AUTHENTICATION_REQUIRED`. Password unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-81: A user's own password change ends the user's own tokens (RETIRED)

- Status: RETIRED. Reason: BR-55 withdrawn; ADR-0016 decision 1 (2026-12-14).
- Linked criteria at retirement: REQ-001 / AC-90 (WITHDRAWN), BR-55 (WITHDRAWN). Previously BR-43 with the design OI-3 token effect.
- Type: Functional
- Priority: P1
- Automation: No (retired; do not automate)
- Pending confirmation: none (retired; OQ-038 resolved by ADR-0016)
- Preconditions: none (retired).
- Test data: none (retired).

The steps below are kept unchanged for traceability. Do not run them. Step 2 expects a revocation that is no longer in the MVP. The replacement check, that a token survives a password change, is step 3 of TC-REQ001-72.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT own password with T1. | HTTP 200. |
| 2 | GET own record with T1. | Withdrawn. The former HTTP 401 is not expected; T1 stays valid (ADR-0016 decision 1). |

Actual result (filled during execution): Not run (retired)
Status: Retired

---

## TC-REQ001-82: An ADMIN reset ends the target user's tokens (RETIRED)

- Status: RETIRED. Reason: BR-55 withdrawn; ADR-0016 decision 1 (2026-12-14).
- Linked criteria at retirement: REQ-001 / AC-91 (WITHDRAWN), BR-55 (WITHDRAWN). Previously BR-43 with the design OI-3 token effect. The no-revocation rule for an ADMIN reset is ADR-0016 decision 2.
- Type: Functional
- Priority: P1
- Automation: No (retired; do not automate)
- Pending confirmation: none (retired; OQ-038 resolved by ADR-0016)
- Preconditions: none (retired).
- Test data: none (retired).

The steps below are kept unchanged for traceability. Do not run them. Step 2 expects a revocation that is no longer in the MVP. The replacement check, that a token survives an ADMIN reset, is step 3 of TC-REQ001-75.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT User A's password with the ADMIN token. | HTTP 200. |
| 2 | GET own record with T1. | Withdrawn. The former HTTP 401 is not expected; T1 stays valid (ADR-0016 decision 2). |

Actual result (filled during execution): Not run (retired)
Status: Retired

---

## TC-REQ001-83: A password change without newPassword is refused

- Linked criteria: REQ-001 / BR-1 (required input, by analogy). Source: OpenAPI PasswordChangeRequest `required: [newPassword]`. Coverage gap.
- Type: Negative
- Priority: P2
- Automation: Later
- Pending confirmation: design-only (OpenAPI); OQ-037 (HTTP 400 code)
- Preconditions: User A logged in.
- Test data: PUT body `{"currentPassword": "Abcd1!xy"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT own password with the body. | HTTP 400, error.code `VALIDATION_FAILED`, details field `newPassword`. Password unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-84: A password is stored only in a protected form

- Linked criteria: REQ-001 / BR-9 (BR-8 for the response side)
- Type: Negative
- Priority: P1
- Automation: No
- Pending confirmation: OQ-025 (storage form to confirm; algorithm is the architect's decision, ADR-0004)
- Preconditions: Service running on a temporary database. The database file is read only by the QA run, for inspection. No change to application code.
- Test data: email `storage.<RUN>@example.com`; password `Abcd1!xy`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Register the test user through POST /api/v1/users. | HTTP 201. |
| 2 | Search a copy of the temporary database file for the byte string `Abcd1!xy`. | The string is not found. |
| 3 | Read the stored password column for that user from the copy (read only). | The value is not equal to the password and is not a readable form of it. The exact format is pending OQ-025. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area I: Login and account lockout

## TC-REQ001-85: Login with the correct password returns a token

- Linked criteria: REQ-001 / AC-61 (also BR-46, BR-39)
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only); OQ-034 (response fields beyond the token are not asserted)
- Preconditions: User A ACTIVE with password `Abcd1!xy`.
- Test data: POST body `{"email": "user.a.<RUN>@example.com", "password": "Abcd1!xy"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/sessions with the body. | HTTP 200. accessToken is present and is a non-empty string of at least 32 characters (OpenAPI). |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-86: A wrong password is refused, issues no token, and counts one failed attempt

- Linked criteria: REQ-001 / AC-62 (also BR-35)
- Type: Negative
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 401 code only)
- Preconditions: User A ACTIVE with password `Abcd1!xy`, failed count 0. ADMIN token.
- Test data: POST /api/v1/sessions with password `Wrong1!zz`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/sessions with the wrong password. | HTTP 401, error.code `AUTHENTICATION_FAILED`. No accessToken. |
| 2 | GET User A as ADMIN. | failedLoginAttempts is 1. accountStatus is `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-87: Two failed attempts keep the account ACTIVE

- Linked criteria: REQ-001 / AC-24 (also BR-35)
- Type: Boundary
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 401 code only)
- Preconditions: User A ACTIVE with password `Abcd1!xy`, failed count 0. ADMIN token. Do not log in with the correct password in this case, because a success resets the counter (OQ-014).
- Test data: two POST /api/v1/sessions with `Wrong1!zz`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send the first wrong-password login. | HTTP 401. |
| 2 | Send the second wrong-password login. | HTTP 401. |
| 3 | GET User A as ADMIN. | accountStatus is `ACTIVE`. failedLoginAttempts is 2. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-88: The third failed attempt blocks the account

- Linked criteria: REQ-001 / AC-25 (also BR-35, OQ-013)
- Type: Boundary
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 401 code of the third attempt)
- Preconditions: as TC-REQ001-87.
- Test data: three POST /api/v1/sessions with `Wrong1!zz`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send three wrong-password logins. | Each returns an authentication error with no token. |
| 2 | GET User A as ADMIN. | accountStatus is `BLOCKED`. failedLoginAttempts is 3. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-89: The correct password on a BLOCKED account is refused and no token is issued

- Linked criteria: REQ-001 / AC-27 (also BR-25)
- Type: Negative
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 401 code only)
- Preconditions: User A BLOCKED (by TC-REQ001-88 or TC-REQ001-64).
- Test data: POST /api/v1/sessions with `Abcd1!xy`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/sessions with the correct password. | HTTP 401, error.code `AUTHENTICATION_FAILED`. No accessToken. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-90: A BLOCKED user's own token cannot read their own details

- Linked criteria: REQ-001 / AC-28 (also BR-25). Block behaviour: ADR-0016 Q1, option A (owner answer 2026-12-14): the token is rejected at the next request by the status check; no token is deleted.
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 401 code only)
- Preconditions: User A ACTIVE. User A logs in and holds token T1, issued while ACTIVE. ADMIN token.
- Test data: T1; three wrong-password logins with `Wrong1!zz`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send three wrong-password logins for User A. | Each returns 401. The third blocks the account. |
| 2 | GET User A with the ADMIN token. | HTTP 200. accountStatus is `BLOCKED`. |
| 3 | GET /api/v1/users/{id of User A} with T1. | HTTP 401, error.code `AUTHENTICATION_FAILED`. No details in the body. T1 is not deleted; it is rejected by the status check on the request (AC-28, BR-25, ADR-0016 option A). |

Note: the token row is kept, so the observable effect of a block is the 401 in step 3. The return of T1 after unblock is checked in TC-REQ001-91.

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-91: An ADMIN unblocks a BLOCKED account, and the user can log in again

- Linked criteria: REQ-001 / AC-29 (also BR-35, BR-29). Unblock behaviour: ADR-0016 Q1, option A: a token issued before the block works again after unblock, until its own expiry.
- Type: Functional
- Priority: P0
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 200 code only). The login after unblock is the purpose of unblock (BR-35); no AC states it directly.
- Preconditions: User A holds token T1, issued while ACTIVE, and is BLOCKED (as TC-REQ001-90). ADMIN token.
- Test data: PATCH User A with `{"accountStatus": "ACTIVE"}`. T1 from TC-REQ001-90.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH User A with the ADMIN token. | HTTP 200. accountStatus is `ACTIVE`. |
| 2 | GET /api/v1/users/{id of User A} with T1. | HTTP 200. T1 works again, because it was not deleted and has not expired (ADR-0016 Q1, option A). Within the 8-hour lifetime only. |
| 3 | POST /api/v1/sessions with `Abcd1!xy`. | HTTP 200 with an accessToken. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-92: A USER cannot unblock another user's account

- Linked criteria: REQ-001 / AC-30 (also BR-28, BR-29)
- Type: Permission
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 403 code only)
- Preconditions: User A BLOCKED. User B ACTIVE and logged in.
- Test data: PATCH User A with `{"accountStatus": "ACTIVE"}` using User B's token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH User A with User B's token. | HTTP 403, error.code `ACCESS_DENIED`. |
| 2 | GET User A as ADMIN. | accountStatus is still `BLOCKED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-93: Unblocking resets the failed-attempt counter to 0

- Linked criteria: REQ-001 / BR-35 (BR-36 is out of scope). Source: design OI-9 (ASSUMPTION).
- Type: Functional
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-014 (counter reset rules are open; design default is reset on unblock)
- Preconditions: User A BLOCKED with failed count 3. ADMIN token.
- Test data: PATCH User A with `{"accountStatus": "ACTIVE"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH User A with the ADMIN token. | HTTP 200. |
| 2 | GET User A as ADMIN. | failedLoginAttempts is 0 under design OI-9. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-94: An attempt against a BLOCKED account does not change the counter

- Linked criteria: REQ-001 / BR-35 (ASSUMPTION). Source: design OI-10.
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-040 (design default: no change)
- Preconditions: User A BLOCKED with failed count 3. ADMIN token.
- Test data: POST /api/v1/sessions with `Wrong1!zz`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/sessions with the wrong password. | HTTP 401. No token. |
| 2 | GET User A as ADMIN. | failedLoginAttempts is still 3. accountStatus is `BLOCKED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-95: A successful login resets the failed-attempt counter

- Linked criteria: REQ-001 / BR-35 (ASSUMPTION). Source: design OI-9.
- Type: Boundary
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-014 (is the counter reset on success; the question says "consecutive")
- Preconditions: User A ACTIVE with failed count 0. ADMIN token.
- Test data: two wrong logins with `Wrong1!zz`, then one correct login with `Abcd1!xy`, then two more wrong logins.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Two wrong logins, then one correct login. | The correct login returns HTTP 200 with a token. |
| 2 | GET User A as ADMIN. | failedLoginAttempts is 0 under design OI-9. |
| 3 | Two more wrong logins, then GET User A as ADMIN. | accountStatus is `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-96: An unknown email and a wrong password give the same 401 response

- Linked criteria: REQ-001 / BR-35, AC-62 (the error must not reveal which case applies). OQ-035 is answered (2026-12-11, recorded 2026-12-14): one common sign-in error for both cases.
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-037 (HTTP 401 code)
- Preconditions: User A ACTIVE with password `Abcd1!xy`.
- Test data: row 1 `{"email": "nobody.<RUN>@example.com", "password": "Wrong1!zz"}`; row 2 `{"email": "user.a.<RUN>@example.com", "password": "Wrong1!zz"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/sessions with row 1. | HTTP 401, error.code `AUTHENTICATION_FAILED`. No token. |
| 2 | POST /api/v1/sessions with row 2. | HTTP 401, error.code `AUTHENTICATION_FAILED`. No token. |
| 3 | Compare the two responses, ignoring error.requestId. | Status codes and error bodies are identical. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-97: Attempts with an unknown email do not count against any account

- Linked criteria: REQ-001 / AC-26 (ASSUMPTION; also BR-35)
- Type: Boundary
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-012 (an attempt with a non-existent email is not counted; ASSUMPTION)
- Preconditions: User A ACTIVE with failed count 0. ADMIN token.
- Test data: five POST /api/v1/sessions with `nobody.<RUN>@example.com` and `Wrong1!zz`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send five login attempts with the unknown email. | HTTP 401 each. No token. |
| 2 | GET User A as ADMIN. | failedLoginAttempts is 0. accountStatus is `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-98: Login with the email in a different letter case is accepted

- Linked criteria: REQ-001 / BR-7 (no AC). Source: design 5.2 step 2 (case-insensitive lookup). Coverage gap.
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: OQ-006 (case-insensitive uniqueness and lookup is an ASSUMPTION)
- Preconditions: User A with email `ann.<RUN>@example.com`.
- Test data: POST /api/v1/sessions with `ANN.<RUN>@EXAMPLE.COM` and `Abcd1!xy`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/sessions with the upper-case email. | HTTP 200 with an accessToken. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-99: Login without email or password is refused

- Linked criteria: REQ-001 / none (no AC). Source: design 5.2 step 1 and OpenAPI LoginRequest. Coverage gap.
- Type: Negative
- Priority: P2
- Automation: Later
- Pending confirmation: design-only (user-service.md 5.2); OQ-037 (HTTP 400 code)
- Preconditions: Service running.
- Test data: rows `{"email": "user.a.<RUN>@example.com"}` (no password), `{"password": "Abcd1!xy"}` (no email).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | For each row, POST /api/v1/sessions. | HTTP 400, error.code `VALIDATION_FAILED`. No token. The counter of any account is not changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-100: The login response carries Cache-Control: no-store

- Linked criteria: REQ-001 / none. Found only in services/user-service/README.md (line 168) and services/user-service/app/routes.py. Not in REQ-001, the design or the OpenAPI contract. Coverage gap and undocumented requirement.
- Type: API
- Priority: P1
- Automation: Later
- Pending confirmation: CONFLICT / gap P-E (the requirement source for this header is missing; the owner or BA must decide whether it is a requirement)
- Preconditions: User A ACTIVE.
- Test data: POST /api/v1/sessions with `Abcd1!xy`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/sessions with the correct password and inspect the response headers. | HTTP 200. Header `Cache-Control` is `no-store`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-101: An ADMIN can read a BLOCKED account

- Linked criteria: REQ-001 / BR-25 (ASSUMPTION). Source: design A-3 and OI-5.
- Type: Permission
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-015 (an ADMIN can still read a BLOCKED account; ASSUMPTION)
- Preconditions: User A BLOCKED. ADMIN token.
- Test data: GET User A.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/users/{id of User A} with the ADMIN token. | HTTP 200. accountStatus is `BLOCKED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area J: Seeded admin account (process start and restart)

Preconditions for every case in this area: the service is started from services/user-service with the environment variables stated in the case, against a temporary database under the scratchpad folder. A process-control harness is needed, so these cases are Automation Later unless stated. Checks of the database use a read-only copy of the file.

## TC-REQ001-102: First start with APP_ENV=development creates the seeded admin with the default profile

- Linked criteria: REQ-001 / AC-64, AC-20, AC-23, BR-19
- Type: Functional
- Priority: P0
- Automation: Later
- Pending confirmation: OQ-037 (HTTP 200 code of the login check)
- Preconditions: Empty temporary database. Environment: `APP_ENV=development`. `SEED_ADMIN_PASSWORD` unset. Other seed variables unset.
- Test data: email `admin@gmail.com`; password `admin!1` (documented local development default only).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service. | The service starts and serves requests. |
| 2 | POST /api/v1/sessions with `admin@gmail.com` and `admin!1`. | HTTP 200 with an accessToken. |
| 3 | GET own record as the seeded admin. | firstName `Admin`, lastName `Admin`, dateOfBirth `1980-01-01`, role `ADMIN`, accountStatus `ACTIVE`, failedLoginAttempts 0. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-103: First start outside development without SEED_ADMIN_PASSWORD refuses to start

- Linked criteria: REQ-001 / AC-63 (also BR-19, OQ-002)
- Type: Negative
- Priority: P0
- Automation: Later
- Pending confirmation: none (a startup refusal has no HTTP code; the exit code value is not stated, so only "non-zero" is asserted)
- Preconditions: Empty temporary database. `SEED_ADMIN_PASSWORD` unset. Rows for the environment:
  - row 1: `APP_ENV` unset
  - row 2: `APP_ENV=production`
  - row 3: `APP_ENV=Development` (case differs, so it is not exactly `development`)
- Test data: none beyond the rows.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | For each row, start the service. | The process exits with a non-zero status and does not serve requests. |
| 2 | Inspect a read-only copy of the database for each row. | No row with email `admin@gmail.com` exists. |
| 3 | For row 2, start again with `SEED_ADMIN_PASSWORD` set to a test value (see TC-REQ001-104 for the rule). | The seed uses the configured value, not `admin!1`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-104: A development start with a configured SEED_ADMIN_PASSWORD uses that password

- Linked criteria: REQ-001 / BR-19 (password comes from configuration). Source: design 6.1 step 4.1. No AC covers this exact case.
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: design-only (user-service.md 6.1 step 4.1)
- Preconditions: Empty temporary database. `APP_ENV=development`. `SEED_ADMIN_PASSWORD=Seedpw1!`. Test value only.
- Test data: email `admin@gmail.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service. | Starts normally. |
| 2 | POST /api/v1/sessions with `Seedpw1!`. | HTTP 200. |
| 3 | POST /api/v1/sessions with `admin!1`. | HTTP 401. The development default is not used. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-105: A seed password that fails the policy stops the first start

- Linked criteria: REQ-001 / BR-10, BR-11. Source: design 6.1 step 5. Coverage gap for the refusal.
- Type: Negative
- Priority: P1
- Automation: Later
- Pending confirmation: design-only (user-service.md 6.1 step 5)
- Preconditions: Empty temporary database. `SEED_ADMIN_PASSWORD=admin` (the first-draft value that fails the policy; see OQ-001).
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service. | The process exits with a non-zero status. The error names the variable `SEED_ADMIN_PASSWORD` and does not print its value. No account is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-106: Seed profile values can be overridden when the account is created

- Linked criteria: REQ-001 / BR-19 (overridable by configuration). Source: design 6.1 and 8. Variable names are an ASSUMPTION (BR-19; architect to confirm).
- Type: Functional
- Priority: P2
- Automation: Later
- Pending confirmation: ASSUMPTION on variable names `SEED_ADMIN_FIRST_NAME`, `SEED_ADMIN_LAST_NAME`, `SEED_ADMIN_DATE_OF_BIRTH` (architect to confirm; BR-19)
- Preconditions: Empty temporary database. `APP_ENV=development`. `SEED_ADMIN_FIRST_NAME=Root`, `SEED_ADMIN_LAST_NAME=Owner`, `SEED_ADMIN_DATE_OF_BIRTH=1985-06-30`.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service, log in as `admin@gmail.com` with `admin!1`, GET own record. | firstName `Root`, lastName `Owner`, dateOfBirth `1985-06-30`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-107: A seed date of birth younger than 18 stops the first start

- Linked criteria: REQ-001 / BR-44 (derived for the seed), BR-19. Source: design 6.1 step 5. Coverage gap.
- Type: Boundary
- Priority: P2
- Automation: Later
- Pending confirmation: design-only (user-service.md 6.1 step 5); ASSUMPTION on variable names (BR-19)
- Preconditions: Empty temporary database. `APP_ENV=development`. `SEED_ADMIN_DATE_OF_BIRTH=2015-01-01`.
- Test data: none.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service. | The process exits with a non-zero status. The error names the variable and not its value. No account is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-108: A restart with an existing seed account leaves its password, status and profile unchanged

- Linked criteria: REQ-001 / AC-21 (also BR-20)
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: none
- Preconditions: Seed account created as in TC-REQ001-102. Its password is `admin!1` and it is ACTIVE.
- Test data: restart with `APP_ENV=development` and `SEED_ADMIN_PASSWORD=Seedpw1!` (a different value).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Restart the service. | The service starts. |
| 2 | Read-only copy of the database. | Exactly one row with email `admin@gmail.com`. |
| 3 | POST /api/v1/sessions with `admin!1`. | HTTP 200. The password was not reset to the configured value. |
| 4 | POST /api/v1/sessions with `Seedpw1!`. | HTTP 401. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-109: A restart with an existing seed account needs no seed password

- Linked criteria: REQ-001 / AC-65 (also BR-19, BR-20)
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: none
- Preconditions: Seed account exists and is ACTIVE with password `admin!1`.
- Test data: restart with `APP_ENV` unset and `SEED_ADMIN_PASSWORD` unset.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Restart the service. | The service starts normally and does not ask for the password. |
| 2 | GET own record as the seeded admin after login. | Profile, role `ADMIN`, accountStatus `ACTIVE` and password are unchanged. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-110: A deleted seed account is recreated on the next start

- Linked criteria: REQ-001 / AC-69 (also BR-20, OQ-024)
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: none
- Preconditions: Seed account exists. Delete its row in the temporary database (test setup, not through the API). Environment `APP_ENV=development`, `SEED_ADMIN_PASSWORD` unset.
- Test data: email `admin@gmail.com`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Start the service. | The seed account is created again. |
| 2 | POST /api/v1/sessions with `admin!1`. | HTTP 200. |
| 3 | GET own record. | firstName `Admin`, lastName `Admin`, dateOfBirth `1980-01-01`, role `ADMIN`, accountStatus `ACTIVE`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-111: A blocked seed account is not recreated

- Linked criteria: REQ-001 / AC-70 (also BR-20, OQ-024)
- Type: Functional
- Priority: P1
- Automation: Later
- Pending confirmation: none
- Preconditions: Seed account exists and is BLOCKED (set through the ADMIN PATCH, see TC-REQ001-64, or by lockout).
- Test data: restart with `APP_ENV` unset and `SEED_ADMIN_PASSWORD` unset.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Restart the service. | The service starts. |
| 2 | Read-only copy of the database. | Exactly one row with email `admin@gmail.com`, and its accountStatus is `BLOCKED`. |
| 3 | POST /api/v1/sessions with `admin!1`. | HTTP 401. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-112: The development default password admin!1 passes the password policy

- Linked criteria: REQ-001 / AC-22 (second clause; also BR-10, BR-11)
- Type: Boundary
- Priority: P2
- Automation: Yes
- Pending confirmation: none. This is a proxy check: the policy is applied at self-registration with the same value.
- Preconditions: Service running on a temporary database.
- Test data: email `policy.<RUN>@example.com`; password `admin!1`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | POST /api/v1/users with no token and password `admin!1`. | HTTP 201. |

Actual result (filled during execution): Not run
Status: Not run

---

## Area K: HTTP-level behaviour and request handling

## TC-REQ001-113: An unknown path returns 404 NOT_FOUND in the standard error body

- Linked criteria: REQ-001 / none. Source: overview 3.5 and OpenAPI description; design 5.8. Coverage gap.
- Type: API
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: Service running.
- Test data: GET /api/v1/does-not-exist.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/does-not-exist with no token. | HTTP 404. Content-Type is JSON. Body has error.code `NOT_FOUND`, a message and a requestId. Not HTML or plain text. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-114: An undefined method on a known path returns 405 with an Allow header

- Linked criteria: REQ-001 / none. Source: overview 3.4 (405 is an ASSUMPTION) and 3.5; design 5.8. Coverage gap.
- Type: API
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 405 code; overview 3.4 marks it ASSUMPTION)
- Preconditions: Service running.
- Test data: PUT /api/v1/users (only POST is defined on this path).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PUT /api/v1/users with no token. | HTTP 405, error.code `METHOD_NOT_ALLOWED`, header `Allow: POST`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-115: PATCH on /api/v1/users/me returns 405

- Linked criteria: REQ-001 / AC-68 (also BR-50)
- Type: API
- Priority: P1
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in.
- Test data: PATCH /api/v1/users/me with `{"firstName": "Anna"}`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | PATCH /api/v1/users/me with User A's token. | HTTP 405, error.code `METHOD_NOT_ALLOWED`. The user record is not changed. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-116: The Allow header on /api/v1/users/me lists GET and HEAD, and other methods are 405

- Linked criteria: REQ-001 / none (BR-50 covers PATCH only). Source: design 5.6 and 5.8; OpenAPI /users/me description. Coverage gap.
- Type: API
- Priority: P2
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 405 code)
- Preconditions: User A logged in.
- Test data: methods PUT, POST, DELETE on /api/v1/users/me.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send each method with User A's token. | HTTP 405 each. Header `Allow: GET, HEAD` each time. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-117: Any method on /api/v1/users/me/password returns 404 NOT_FOUND

- Linked criteria: REQ-001 / none. Source: overview 3.1 and design 5.8. Coverage gap.
- Type: API
- Priority: P2
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in.
- Test data: GET, PUT and PATCH on /api/v1/users/me/password.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send each method with User A's token. | HTTP 404, error.code `NOT_FOUND`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-118: OPTIONS returns 405 METHOD_NOT_ALLOWED

- Linked criteria: REQ-001 / none. Source: overview 3.5. Coverage gap.
- Type: API
- Priority: P2
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 405 code)
- Preconditions: Service running.
- Test data: OPTIONS /api/v1/users/{id of User A}.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | OPTIONS on the path. | HTTP 405, error.code `METHOD_NOT_ALLOWED`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-119: HEAD on a GET endpoint returns the GET status and headers with no body

- Linked criteria: REQ-001 / none. Source: overview 3.5. Coverage gap.
- Type: API
- Priority: P2
- Automation: Yes
- Pending confirmation: none
- Preconditions: User A logged in.
- Test data: HEAD /api/v1/users/{id of User A} and GET on the same path.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send GET and HEAD with User A's token. | Same status code and same headers (except as allowed by HTTP). HEAD has no body. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-120: A request body that is not application/json is refused with 415

- Linked criteria: REQ-001 / none. Source: overview 3.2 and 3.4 (ASSUMPTION), OpenAPI 415 responses. Coverage gap.
- Type: API
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 415 code; overview marks it ASSUMPTION)
- Preconditions: Service running.
- Test data: POST /api/v1/users with `Content-Type: text/plain` and a valid JSON-looking body.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send the request with no token. | HTTP 415, error.code `UNSUPPORTED_MEDIA_TYPE`. No account is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-121: A malformed JSON body is refused with 400 VALIDATION_FAILED

- Linked criteria: REQ-001 / none. Source: overview 3.4 and 3.5; design 3.4 rule 5. Coverage gap.
- Type: API
- Priority: P1
- Automation: Yes
- Pending confirmation: OQ-037 (HTTP 400 code)
- Preconditions: Service running.
- Test data: POST /api/v1/users with `Content-Type: application/json` and the body `{"email": ` (truncated).

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send the request with no token. | HTTP 400, error.code `VALIDATION_FAILED`. No account is created. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-122: Every error response uses the standard error body

- Linked criteria: REQ-001 / none. Source: overview 3.5 and OpenAPI `Error` schema. The presence of requestId is an ASSUMPTION in overview 3.5. Coverage gap.
- Type: API
- Priority: P1
- Automation: Later
- Pending confirmation: overview 3.5 ASSUMPTION on requestId (no OQ)
- Preconditions: User A logged in.
- Test data: one error response each of 400, 401, 403, 404, 409 from the cases above.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Collect one error response of each status code. | Each body is JSON with an `error` object containing `code` and `message`. No extra top-level field. The `details` array appears only on 400 validation errors. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-123: The health endpoint returns ok without authentication

- Linked criteria: REQ-001 / none. Source: design 5.7 and OpenAPI /api/v1/health. Extra endpoint (OQ-042).
- Type: API
- Priority: P1
- Automation: Later
- Pending confirmation: OQ-042 (extra endpoints in the contract are not confirmed)
- Preconditions: Service running.
- Test data: GET /api/v1/health with no token.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | GET /api/v1/health. | HTTP 200 with body `{"status": "ok"}`. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-124: Two simultaneous self-registrations with the same email both get the success response and create one account

- Revised 2026-12-04: BR-52 (owner, approved round 21)
- Linked criteria: REQ-001 / AC-7 (also BR-52, BR-7). Concurrency variant of AC-7; AC-7 does not state simultaneous requests. Source: design section 4 rule 3.
- Type: Negative
- Priority: P2
- Automation: Later
- Pending confirmation: none
- Preconditions: Service running on a temporary database. Two clients send at the same time.
- Test data: two POST /api/v1/users with email `race.<RUN>@example.com`, valid fields.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send both requests at the same time. | Both responses are HTTP 201, the same response as a successful self-registration (AC-1), and neither is 409 or 500. Exactly one account with that e-mail is stored; the other request stores nothing (BR-52, BR-7). Never two accounts. |

Actual result (filled during execution): Not run
Status: Not run

---

## TC-REQ001-125: Two simultaneous wrong-password logins both count

- Linked criteria: REQ-001 / BR-35 (each wrong attempt counts). Source: design section 4 rule 4. Coverage gap.
- Type: Negative
- Priority: P2
- Automation: Later
- Pending confirmation: none
- Preconditions: User A ACTIVE with failed count 0. ADMIN token.
- Test data: two concurrent POST /api/v1/sessions with `Wrong1!zz`.

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Send both requests at the same time. | Both return 401. |
| 2 | GET User A as ADMIN. | failedLoginAttempts is 2 (no lost update). |

Actual result (filled during execution): Not run
Status: Not run
