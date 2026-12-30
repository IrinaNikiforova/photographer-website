# user-service design

- Status: Accepted by owner (2026-11-11), revision 2. Revision 18 records the owner approval of ADR-0016 on 2026-12-14: no token revocation in the MVP; tokens end by expiry; a BLOCKED account's tokens are rejected at the next request by the status check (Q1 option A), with no token row deleted; token lifetime 28800 s (8 hours), absolute (sections 4, 5.2, 5.4, 5.5, 5.10, 6.3, 9.2 OI-3 and OI-8, 9.3 OQ-036, 9.4; OpenAPI 1.5.4, text only). Revision 17 records the owner reason of 2026-12-04 for the seed admin's own-role refusal (section 5.4 reason sentence, also in section 9.4; behaviour unchanged; OpenAPI 1.5.3, text only). Revision 16 records the owner answer of 2026-12-02 on the seed admin's own role (REQ-001 BR-71 and AC-126, round 38): the seed admin cannot lower its own role to USER whatever e-mail its account holds; the e-mail condition of revision 15 is removed (sections 5.4, 7, 9.2 OI-38, 9.4, 10.13, 10.14). Revision 15 records the owner answers of 2026-12-01 on the seed e-mail and the seed admin's own role (REQ-001 BR-70 and AC-125, round 36; BR-71 and AC-126, round 37): an ADMIN who changes the ADMIN's own e-mail to `admin@gmail.com`, including the seed admin, gets 409 (OI-36 resolved); a request that sends the address the account already holds, differing only in letter case or in leading or trailing spaces, is not a change and gets 200 with no change, checked before the seed refusal (sections 5.4, 9.2 OI-37, 9.4); the seed admin cannot lower its own role to USER (403 `ACCESS_DENIED`, section 5.4, BR-71, AC-126; OI-38, resolved in revision 16). Revision 14 records the owner exception of 2026-12-01 for the seed e-mail `admin@gmail.com` (REQ-001 BR-68, BR-69, BR-70, AC-123 to AC-125; ADR-0010 decision 1 amended in place): a self-registration, an admin creation and an e-mail change to that address are refused with 409 `EMAIL_ALREADY_REGISTERED`, nothing stored or changed, whether or not an account holds it (sections 2.1, 2.2, 4, 5.1, 5.4, 7, 9.2 OI-36, 9.4). Revision 13 records the owner answer of 2026-12-01 on OI-35 (option 2: the start continues with the flagged account as the seed admin, and the unflagged ADMIN account is not changed; AC-122 in REQ-001; OI-35 resolved) and the derived migration-commit reading of section 6.1, step 2 (a consequence of the design, not a new rule). Revision 12 records the owner final rules of 2026-12-01 on the start-up path of the seed admin (rules 1 to 5): a non-ADMIN holder of the seed e-mail refuses the start always, with or without a flagged account and even if no ADMIN exists (OQ-112 answered; OI-33 and OI-34 resolved for that case); the back-fill at migration 0003 flags only an ADMIN holder; the flagged account is the seed admin whatever its e-mail and logs in with the seed login (OQ-110 b answered); the seed step never creates a second flagged row; an unflagged ADMIN holder with a flagged account present is OI-35, open. Revision 11 records the owner decisions of 2026-12-01 on the seed flag back-fill (OQ-108 superseded, OQ-109 and OQ-110 answered; OI-30 resolved, OI-31 and OI-32 closed, OI-33 and OI-34 added): the back-fill at migration 0003 matches the seed e-mail again, only in the 0003 start, in the same transaction, and only when an ADMIN account exists; the seed step creates the seed account only when no flagged account exists and no account holds the seed e-mail. Revision 10 records the owner answers of 2026-12-01 on the seed admin (OQ-100, OQ-105, OQ-106, OQ-107; OI-27, OI-28 and OI-29 resolved; OI-30 added): the seed flag is set whenever the seed step creates the seed account, at any start; the back-fill of the flag onto an existing account runs only in the start that applies migration 0003; the seed admin is never BLOCKED by the login lockout, and its failed-login counter counts wrong passwords and is visible to ADMIN; the stored-value comparison of an e-mail ignores letter case; the start-up refusal names only the `SEED_ADMIN_PASSWORD` setting, never its value. Revision 9 records the owner decisions of 2026-12-01 (OI-26): the seed admin cannot be blocked by anyone (PATCH to BLOCKED gets 403); another ADMIN may not change the profile fields or force-reset the password of an ADMIN target (403; only the seed admin may); the stored-value reading for an ADMIN target (equal value 200 with no change, differing value 403 for a non-seed ADMIN); the back-fill of the seed flag runs only in the start that applies migration 0003; self-delete 400 with `VALUE_NOT_ALLOWED` confirmed (no new code); the stale-caller rule written as the shared admin-write check of section 5.4 (ADR-0011 third amendment). Revision 8 records the owner decisions of 2026-12-01 on ADMIN targets: only the seed admin may block, unblock, promote, demote or delete another ADMIN account (403 for any other ADMIN); self-delete gets 400 instead of 403; the seed-admin flag mechanism is confirmed (OI-25), with the back-fill rule (section 6.1, step 3; ADR-0011 second amendment). Revision 7 records the owner decision of 2026-12-01 on admin deletion: only the seed admin may delete another ADMIN account, and the last-other-active-ADMIN rule does not apply to deletion (ADR-0011 amended; OQ-078 b answered). Revision 3 accepted by owner (2026-12-01): owner decisions Q4 to Q8, ADR-0009, ADR-0010 and ADR-0011. Revision 4 accepted by owner (2026-12-01): ADR-0012 (owner decisions Q1 to Q8, ADMIN exact e-mail lookup). Revision 5 records the owner decisions of 2026-12-01: Q9 (`Cache-Control: no-store` on the lookup response, yes) and the OI-22 reading (last-admin guard). Revision 6 records the owner answers to OQ-096 of 2026-12-01: (a) a string that cannot be an e-mail address in the ADMIN lookup gets 404 `USER_NOT_FOUND`, and only a missing, null or non-string e-mail gets 400 (section 5.10; ADR-0012 decision 6, amended); (b) the access log rule (sections 5.10, 9.4). BA confirmation of the section 9 assumptions and of OI-19 scope is still pending
- Date: 2026-12-14 (revision 18); 2026-12-04 (revision 17); 2026-12-02 (revision 16); 2026-12-01 (revision 15; revision 14; revision 13; revision 12; revision 11; revision 10; revision 9; revision 8, revision 7, revision 6, revision 5, revision 4 and revision 3 dated 2026-12-01; revision 2 dated 2026-11-11)
- Requirement: REQ-001 (Ready). All rules trace to BR-n and AC-n in that file. The BA is updating REQ-001 for the revision 3 and 4 decisions in parallel; the BR and AC IDs below are those of the current file (BR-56 and AC-94 are Proposed there until the BA records the approval).
- Decisions: ADR-0002 (service boundary, SQLite per service), ADR-0003 (opaque tokens; decision 6 bullet 2 superseded by ADR-0009; decision 6 superseded in full by ADR-0016), ADR-0004 (Argon2id), ADR-0005 (web layer, Accepted 2026-11-11; does not change this design's behaviour), ADR-0009 (token rule on password change and admin reset; revocation superseded in full by ADR-0016), ADR-0010 (duplicate e-mail answered as success; amended 2026-12-01 for the seed e-mail and the same-address sentence), ADR-0011 (admin hard delete, amended 2026-12-01, fourth amendment in revision 10), ADR-0012 (ADMIN exact e-mail lookup for support), ADR-0016 (no token revocation in the MVP; tokens end by expiry; local sign-out only; Accepted 2026-12-14)
- OpenAPI contract: [../openapi/user-service.yaml](../openapi/user-service.yaml), version 1.5.4 (the contract; code must match it). Version 1.5.4 (revision 18, ADR-0016) is text only: no password change, reset or lock ends any token; a BLOCKED account's tokens fail the next request; the lifetime is 28800 s, absolute. No path, schema, error code, status code set or header changed in 1.5.4. Version 1.5.3 (revision 17) is text only: the PATCH description gives the reason for the seed admin's own-role refusal (owner reason 2026-12-04; BR-53); no path, schema, error code, status code set or header changed. Version 1.5.2 (revision 16) is text only: the PATCH description states that the seed admin's own role change to USER is refused with 403 `ACCESS_DENIED` whatever e-mail the seed admin holds (owner answer 2026-12-02; REQ-001 BR-71, AC-126); no path, schema, error code, status code set or header changed. Version 1.5.1 (revision 15) is text only: the PATCH description states the ADMIN own-account case (409), the same-address 200 with no change, and the seed admin's own-role refusal (403); no path, schema, error code, status code set or header changed. Version 1.5.0 (revision 14) changes the behaviour for one e-mail: the seed e-mail is refused with 409 on self-registration, admin creation and e-mail change; a 409 response is added to `PATCH /api/v1/users/{userId}`; the Conflict text is corrected. No path, schema, error code, status code set or header changed. Version 1.4.1 (revision 9) is text only: the PATCH, PUT password, DELETE and POST /users descriptions state the seed rules, the stored-value reading and the shared admin-write check; no schema, path or status code changed. Version 1.4.0 (revision 8) adds the seed-admin-only rule for ADMIN targets to `PATCH /api/v1/users/{userId}` and changes the self-delete result of `DELETE` from 403 to 400 (with the 400 response documented). Version 1.3.0 adds the seed-admin rule to `DELETE /api/v1/users/{userId}` and removes the last-admin refusal from it (revision 7). Version 1.2.2 is the previous contract. Version 1.2.1 adds `Cache-Control: no-store` to the 200 response of `POST /api/v1/user-lookups` (Q9). Version 1.2.2 changes the 400 and 404 split of the lookup (OQ-096 a)

Tags used in this document:
- **[ASSUMPTION]**: a design choice where the requirement is silent or pending. Each one is listed in section 9 with the open question it depends on.
- **[CONFLICT]**: two requirement statements that do not agree. The design picks one and asks the BA to confirm (section 9).

---

## 1. Responsibility

The user-service is the single owner of:
- user accounts (identity fields, role, account status, failed-login counter, creation date) — BR-1 to BR-6;
- credentials (password hashes) — BR-8, BR-9;
- login sessions (issuing and validating tokens) — BR-39, BR-40, BR-46;
- the lockout rule — BR-35, except that the seed admin is never BLOCKED by it (BR-67, revision 10);
- the seeded admin account — BR-19, BR-20;
- the deletion of user accounts by an ADMIN — BR-53 (ADR-0011, amended 2026-12-01: an ADMIN account only by the seed admin; BR-54 applies to block and demotion, not to deletion);
- the status and role of ADMIN accounts: block, unblock, promotion and demotion of an ADMIN account only by the seed admin (revision 8, owner decision 2026-12-01; ADR-0011 second amendment).

It is the only service that decides who a caller is and what role and status they have. Other services validate tokens through it (ADR-0003).

### 1.1 In scope (REQ-001)

| Capability | Endpoints |
|------------|-----------|
| Create user (self-registration and admin creation) | `POST /api/v1/users` |
| Login (email and password, returns a token) | `POST /api/v1/sessions` |
| Get user details by ID | `GET /api/v1/users/{userId}` |
| Update user details | `PATCH /api/v1/users/{userId}` |
| Change password (own, or forced by admin) | `PUT /api/v1/users/{userId}/password` |
| Delete a user account (ADMIN only; an ADMIN account only by the seed admin; hard delete) | `DELETE /api/v1/users/{userId}` |
| Current caller (token validation for other services) | `GET /api/v1/users/me` |
| Exact-match e-mail lookup, ADMIN only (support; section 5.10) | `POST /api/v1/user-lookups` |
| Health | `GET /api/v1/health` |

### 1.2 Out of scope

| Item | Why | Trace |
|------|-----|-------|
| Listing or searching users | Out of scope, with one explicit exception: the ADMIN lookup of one account by its exact e-mail (section 5.10). No partial match, prefix, wildcard, list or other filter (owner decision Q2, ADR-0012) | REQ-001 Out of scope; BR-56, AC-94 |
| Logout, token refresh, token expiry notification | Not in MVP: local sign-out only; no refresh; no revocation (owner answer 2026-12-14) | BR-46, OQ-036, ADR-0016 |
| Password recovery (forgotten password) | Not mentioned by owner | REQ-001 Out of scope (OQ-020b) |
| Email verification | Not applicable | BR-47, OQ-031 |
| Audit trail of role, status and counter changes, and of deletions | Not decided; no audit table | OQ-023, ADR-0011 decision 2 |
| Rate limiting and brute-force protection beyond lockout | Not mentioned | REQ-001 Out of scope (OQ-036) |
| Re-authentication for password change | Owner answered no; security note recorded | BR-43, OQ-033 |
| Cascading deletion of a user's data in other services | Needs events or a background job, not in MVP | ADR-0011 decision 6 |
| Business data (requests, offers) | Other services | ADR-0002 |

---

## 2. Actors and authorization

The caller is either **anonymous** (no `Authorization` header), or **authenticated** as a user with a role (USER or ADMIN) and an account status. A BLOCKED account is never authenticated (BR-25, section 6.3).

### 2.1 Authorization matrix

| Operation | Anonymous | USER token (own record) | USER token (other record) | ADMIN token |
|-----------|-----------|-------------------------|---------------------------|-------------|
| Create USER account, no role in body or role USER | 201 (self-registration; duplicate e-mail also 201, ADR-0010; seed e-mail 409, revision 14, BR-68) | 403 (BR-14, AC-11) | 403 | 201 (BR-17); duplicate e-mail 409 (ADR-0010); seed e-mail 409 (BR-69, revision 14) |
| Create ADMIN account | 401 [CONFLICT, section 9] | 403 (BR-16, AC-14) | 403 | 201 (BR-16, AC-13) |
| Read user details | 401 (AC-36) | 200 self view (BR-22, AC-31) | 403 (BR-24, AC-32) | 200 admin view (BR-23, AC-33) |
| Update own profile fields (name, phone, email, DOB) | — | 200 (BR-26, BR-27, AC-37); seed e-mail 409 (BR-70, revision 14) | 403 (BR-33, AC-45) | 200 (BR-29, AC-46); seed e-mail 409 (BR-70). Another ADMIN target: 200 when the caller is the seed admin; 403 `ACCESS_DENIED` when a value differs from the stored one and the caller is another ADMIN (revision 9, section 5.4) |
| Change own role or status | — | 403 (BR-28, AC-43, AC-44) | 403 | 403 for own record [ASSUMPTION; see OI-6] |
| Change another user's role or status | — | 403 | 403 | USER target: 200 (BR-29, AC-47, AC-48), except the last-admin guard (403, BR-54, section 5.4). ADMIN target: 200 when the caller is the seed admin (BR-54 guard still applies); 403 `ACCESS_DENIED` when the caller is any other ADMIN (owner decision 2026-12-01, section 5.4). A stored value sent again is 200 with no change. Setting BLOCKED on the seed admin is 403 for every caller (revision 9) |
| Change own password (no current password) | — | 200 (BR-43, AC-53) | 403 | 200 (own, same as USER) |
| Force password reset of another user | — | 403 (BR-43) | 403 | USER target: 200 (BR-43, AC-54). ADMIN target: 200 when the caller is the seed admin; 403 `ACCESS_DENIED` for any other ADMIN (revision 9, section 5.5) |
| Delete a user account (`DELETE /users/{userId}`) | 401 | 403 (AC-81) | 403 (AC-81) | 200 for a USER target of any status; 200 for an ADMIN target only when the caller is the seed admin; 403 for an ADMIN target when the caller is another ADMIN (owner decision 2026-12-01, section 5.9); 400 `VALIDATION_FAILED` (detail `VALUE_NOT_ALLOWED` on `userId`) for own account (ADR-0011, Q6; 400 since revision 8, was 403); 404 unknown ID (AC-83). The last-admin rule (BR-54) does not apply to deletion |
| Login | 200 or 401 (BR-46) | — | — | — |
| Current caller (`/users/me`) | 401 | 200 | — | 200 |
| Support lookup by exact e-mail (`POST /api/v1/user-lookups`, section 5.10) | 401 (AC-94) | 403 for every e-mail, matching or not (ADR-0012) | 403 | 200 admin view when an account matches; 404 `USER_NOT_FOUND` when no account matches or the e-mail is a string that cannot be an e-mail address (blank, partial, malformed; OQ-096 a); 400 `VALIDATION_FAILED` when `email` is missing, null or not a string (BR-56, AC-94; ADR-0012 decision 6, amended) |

Notes:
- For a USER token, a request for another user's ID is denied (403) before the service checks whether that ID exists. This prevents using the API to discover which IDs exist.
- A `userId` that is not a UUID is not a user ID. It returns 404 `USER_NOT_FOUND` for every role, before the ownership check (section 2.2, step 2; section 5.8). The table above therefore covers well-formed IDs only.
- The ADMIN row "403 for own role or status" applies the rule in BR-28 ("a user must not be able to change their own role or account status") to every user, including admins. [ASSUMPTION; see OI-6.]
- A duplicate e-mail on self-registration gets 201 and no account is created (ADR-0010). The seed e-mail `admin@gmail.com` is the exception and gets 409 on every flow (revision 14; BR-68 to BR-70). The matrix shows the status only.

### 2.2 Check order

Every request is evaluated in this order. The first failing check decides the response:

1. Authentication: token present when required and valid (401).
2. Target identifier: a `userId` that is not a UUID is treated as an unknown user, for every role (404 `USER_NOT_FOUND`). Section 5.8. [Revision 2, accepted by owner; OI-19]
3. Authorization: the caller's role and ownership allow the operation (403).
4. Existence: the target user exists, for callers allowed to know (404).
5. Body validation: format, mandatory fields, password policy, age rule (400).
6. Business rules: for a write by an ADMIN caller (`PATCH`, `PUT` password, `DELETE`, `POST /users` with an ADMIN token), the shared admin-write check first, inside the write transaction (401 or 403 for a caller blocked during the request; section 5.4, revision 9). Then for `PATCH` on an ADMIN target, the seed-admin rules (403, section 5.4, revisions 8 and 9) and, for block and demotion, the last-admin guard (403, BR-54, section 5.4). For `PUT` password on an ADMIN target, the seed-admin rule (403, section 5.5, revision 9). For `DELETE`, the self-delete guard (400, revision 8) and the seed-admin rule (403, ADR-0011 as amended 2026-12-01); the last-admin rule is not applied to deletion. A duplicate e-mail is not an error for self-registration and e-mail change (ADR-0010). It is 409 `EMAIL_ALREADY_REGISTERED` for ADMIN creation only, and for the seed e-mail on all three flows (revision 14; sections 5.1 and 5.4). The seed e-mail refusal runs after the 403 rules of the operation (including the seed admin's own-role refusal, revision 15) and before any write. A request that sends the address the target already holds, differing only in letter case or in leading or trailing spaces, is not a change and gets 200 (revision 15).

For `POST /api/v1/user-lookups` the content type check (415) runs after step 3 and before step 5 (ADR-0012, decision 5).

Requests that match no operation (unknown path, method not defined for a known path) are answered before step 1 (section 5.8).

---

## 3. Data model

One SQLite file: `user-service.sqlite3` (path in configuration). Only this service opens it (ADR-0002).

### 3.1 Schema outline

```sql
CREATE TABLE users (
  id                    TEXT    PRIMARY KEY,              -- UUID v4
  email                 TEXT    NOT NULL,                 -- trimmed, as entered
  password_hash         TEXT    NOT NULL,                 -- Argon2id PHC string (ADR-0004)
  first_name            TEXT    NOT NULL,
  last_name             TEXT    NOT NULL,
  date_of_birth         TEXT    NOT NULL,                 -- YYYY-MM-DD
  phone_number          TEXT    NULL,
  role                  TEXT    NOT NULL CHECK (role IN ('USER', 'ADMIN')),
  account_status        TEXT    NOT NULL CHECK (account_status IN ('ACTIVE', 'BLOCKED')),
  failed_login_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_login_attempts >= 0),
  created_at            TEXT    NOT NULL,                 -- UTC, ISO 8601 with Z
  updated_at            TEXT    NOT NULL,                 -- UTC; internal, not exposed (OQ-023)
  is_seed_admin         INTEGER NOT NULL DEFAULT 0 CHECK (is_seed_admin IN (0, 1))  -- 1 only for the seed admin; internal (ADR-0011 decision 8, OI-25)
);
CREATE UNIQUE INDEX ux_users_email_nocase ON users (email COLLATE NOCASE);
CREATE UNIQUE INDEX ux_users_seed_admin ON users (is_seed_admin) WHERE is_seed_admin = 1;  -- at most one seed admin row

CREATE TABLE auth_tokens (
  token_hash  TEXT PRIMARY KEY,                           -- SHA-256 hex of the token (ADR-0003)
  user_id     TEXT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  created_at  TEXT NOT NULL,
  expires_at  TEXT NOT NULL                               -- UTC
);
CREATE INDEX ix_auth_tokens_user    ON auth_tokens (user_id);
CREATE INDEX ix_auth_tokens_expires ON auth_tokens (expires_at);
```

The schema version is kept with `PRAGMA user_version`. Migrations run at service start (tool chosen in a later ADR).

Revision 3: the `address` column is removed by migration `0002_drop_address.sql` (`ALTER TABLE users DROP COLUMN address;`, owner answer OQ-009). The column is not in the outline above. Stored addresses are lost, as the owner intended. The migration needs SQLite 3.35 or later, the same minimum as `RETURNING` (section 4).

Revision 7: migration `0003_seed_admin_flag.sql` adds the `is_seed_admin` column and the partial unique index `ux_users_seed_admin` shown above (ADR-0011 decision 8, amended 2026-12-01). The migration SQL itself does not set the flag.

Revision 8 (owner decision 2026-12-01, OI-25 confirmed): a seed account created before migration 0003 has flag 0 until the back-fill sets it. Revision 9 (owner decision 3, 2026-12-01; OI-26 c): the back-fill runs only in the start that applies migration 0003, in the same transaction as that migration (section 6.1, step 2). It is not run on later starts. No other code path sets the flag, except the seed insert (section 6.1, step 6).

Revision 10 (owner decision 1, 2026-12-01; OQ-100 answered; replaces the "set once only" wording of round 24, decision 3): the seed step sets the flag whenever it creates the seed account, at any start, including a start after migration 0003 that re-creates a deleted seed account. The back-fill onto an existing account (the seed e-mail and no flag) runs only in the start that applies migration 0003, in the same transaction, and never on a later start. So every account created by the seed step carries the flag, and the only other flagged account can come from that one back-fill. Open residual cases of the e-mail-only back-fill are OI-30 (section 9.2).

Revision 11 (owner decisions 1 to 3, 2026-12-01; OQ-108 superseded, OQ-109 and OQ-110 answered): the back-fill at migration 0003 matches the seed e-mail `admin@gmail.com` (case-insensitive), as in revision 10. The round 27 rule that flagged the first ADMIN by creation date is withdrawn. The back-fill runs only in the start that applies 0003, in the same transaction, and only when at least one ADMIN account (any status) exists in the database at that point; otherwise no flag is set. The seed step creates the seed account only when no account has the flag and no account holds the seed e-mail (section 6.1, step 3). So at most one row carries the flag at any time (partial unique index), and the seed step never adds a second flagged row. OI-30 is resolved by the e-mail criterion (section 9.2).

Revision 12 (owner final rules 1 to 5, 2026-12-01; OQ-112 and OQ-110 (b) answered; ADR-0011 sixth amendment): the back-fill at migration 0003 flags only the account whose e-mail is the seed e-mail and whose role is ADMIN, so a non-ADMIN holder is never flagged. A non-ADMIN holder of the seed e-mail refuses the start (section 6.1, step 3). The revision 11 precondition on the existence of an ADMIN account is therefore no longer a separate condition: with no holder nothing is flagged, and with a non-ADMIN holder the start is refused. The flagged account is the seed admin whatever its e-mail; it logs in with its own current e-mail and the seed login (BR-19). The seed step creates the seed account only when no account has the flag and no account holds the seed e-mail, so it never creates a second flagged row (rule 5). The partial unique index keeps at most one flagged row at any time.

### 3.2 Column traceability

| Column | Rule | Trace |
|--------|------|-------|
| `id` | Identifies the user in URIs; opaque to clients | BR-21, BR-40 |
| `email` | Mandatory; unique across users, case-insensitive; login identifier; no verification step. The stored-value comparison in the ADMIN rules ignores letter case (section 5.4) | BR-1, BR-7, BR-47, AC-7, AC-41, AC-58, AC-120, OQ-106 |
| `email` unique index | Case-insensitive uniqueness enforced by the database, not by a check-then-insert | BR-7 [ASSUMPTION: case-insensitive, OQ-006] |
| `password_hash` | Stored only as a hash; never returned | BR-8, BR-9, AC-35, AC-55 |
| `first_name`, `last_name` | Mandatory; cannot be cleared | BR-1, BR-31, AC-39 |
| `date_of_birth` | Mandatory; age at least 18 at create and at any update that sets it | BR-1, BR-44, AC-9, AC-10, AC-17, AC-40 |
| `phone_number` | Optional; may be absent | BR-2, AC-3 |
| `role` | Set by system; USER or ADMIN only | BR-3, BR-5, BR-16, BR-29, AC-13, AC-47 |
| `account_status` | Set by system or admin; ACTIVE or BLOCKED | BR-3, BR-6, BR-25, BR-29, AC-25, AC-29, AC-48 |
| `failed_login_attempts` | System-controlled counter; starts at 0; visible to ADMIN only. For the seed admin it counts wrong passwords and never sets BLOCKED (section 4, rule 4; revision 10) | BR-3, BR-4, BR-25, BR-30, BR-35, BR-67, AC-24, AC-25, AC-62, AC-119, OQ-105 |
| `created_at` | System-set, read-only; visible to ADMIN only | BR-3, BR-4, BR-25, BR-30, AC-1, AC-33 |
| `updated_at` | Internal; not exposed in any response | OQ-023 (no rule yet) |
| `is_seed_admin` | Internal flag; 1 only for the account created by the seed step (section 6.1). Set in the seed insert (step 6) and by the back-fill (step 2, only in the start that applies migration 0003; the back-fill matches the seed e-mail on an account whose role is ADMIN, revision 12). Never in a response, never in a request allow-list, never changed by any API operation. Used by the seed-admin rules of `PATCH` (section 5.4), the forced password reset (section 5.5), `DELETE` (section 5.9) and the shared admin-write check (section 5.4), and by the seed existence check (section 6.1, step 3) | ADR-0011 decision 8 (amended 2026-12-01; second and third amendments), OI-25 (confirmed 2026-12-01), OI-26 (c) (resolved, revision 9); OQ-100 (answered, owner decision 1, revision 10) |
| `auth_tokens.*` | Login sessions; the token is never stored, only its hash | BR-39, BR-40, BR-46, AC-61, AC-27, AC-28 (ADR-0003) |

### 3.3 Field formats (validation)

| Field | Rule | Trace |
|-------|------|-------|
| `email` | String, trimmed; 3 to 254 characters; exactly one `@`; non-empty local part; domain with at least one dot; no whitespace. [ASSUMPTION: format rule pending OQ-006] | BR-1, BR-7, OQ-006 |
| `password` / `newPassword` | Length 5 to 10 Unicode code points (BR-10); at least one letter `a-z`/`A-Z`, one digit `0-9`, one special character (BR-11, BR-13). **Special character (owner decision OQ-043, AC-92): one of the 32 printable ASCII punctuation characters `! " # $ % & ' ( ) * + , - . / : ; < = > ? @ [ \ ] ^ _ ` { \| } ~`.** A space and any non-ASCII character are not special. Equivalent test: `char.isascii() and char.isprintable() and not char.isalnum() and char != " "`. Users whose stored password relied on a space or a non-ASCII character can still log in (the policy is not checked at login, section 5.2); they cannot set that password again. Length counting in code points stays (OQ-080 open). | BR-10, BR-11, BR-12, BR-13, AC-4, AC-5, AC-6, AC-56, AC-57, AC-92 |
| `firstName`, `lastName` | String, trimmed; 1 to 100 characters; no control characters; any other Unicode character allowed. [ASSUMPTION: OQ-010 open] | BR-1, BR-31, AC-39 |
| `phoneNumber` | Optional. If present: E.164 format, a leading `+`, then 8 to 15 digits, the first digit being 1 to 9 (no leading zero). Pattern `^\+[1-9][0-9]{7,14}$`, as in the OpenAPI file. On update, `null` clears it. [ASSUMPTION: OQ-008 open] | BR-2, AC-38 |
| `dateOfBirth` | ISO 8601 date (`YYYY-MM-DD`). The person must be at least 18 years old on the registration date (create) or on the update date (any update that sets it). Age is computed on the UTC date of the server. [ASSUMPTION: time zone, OQ-029; no upper bound yet, OQ-029] | BR-1, BR-44, AC-9, AC-10, AC-17, AC-40 |
| `role` | Enum: `USER`, `ADMIN` | BR-5, BR-16 |
| `accountStatus` | Enum: `ACTIVE`, `BLOCKED` | BR-6 |

The `address` field is removed (owner answer OQ-009, BR-2, BR-27, AC-38). A request that still sends `address` gets the unknown-field rule (section 3.4): the field is ignored, and the response has no `address` key.

The password is validated before hashing, and the error detail never contains the password value (ADR-0004).

### 3.4 Request body rules: unknown fields [Revision 2, accepted by owner; OQ-020c]

Rule, for every request body of this service (overview section 3.2 states the same rule for all services):
1. Known fields are validated as in section 3.3 (type, format, length, policy, age, enum).
2. Unknown fields are ignored. They are not validated, not applied, and do not change the status code. Field names are matched exactly (case-sensitive camelCase), so `account_status` or `accountstatus` is an unknown field.
3. Only the allow-listed fields of each operation are read. Unknown names can never reach a stored column.
4. Unknown field values are never logged.
5. A body that is not a JSON object is still 400 (malformed body), and a body with no known updatable field is still 400 (`NO_UPDATABLE_FIELD`, section 5.4).

Previous state: create and update already ignored unknown fields; login and password change rejected them (400, `additionalProperties: false`). Revision 2 makes login and password change ignore them too.

Reason for ignoring (compatibility):
- BR-15, BR-30 and BR-45 say system-set and password values in a request are ignored, and AC-49 and AC-51 expect the other valid fields of such an update to be applied (HTTP 200). Rejection would contradict these acceptance criteria.
- Clients that send back a full object (for example, an admin client that edits a GET response, which contains `failedLoginAttempts` and `createdAt`) keep working.
- One rule for all bodies is easier to test and to document than two.

Security note and mitigation:
- Rejection would give earlier feedback for typing errors and a smaller input surface. Ignoring relies on the allow-list in rule 3 for safety, which is the same control as in the current code.
- A typing error in an admin update (for example `accountstatus`) is not applied. The 200 response shows the stored `accountStatus`, so the admin sees that it did not change.
- For password change, ignoring `currentPassword` does not weaken anything: no current password is checked (BR-43).

If the owner chooses rejection instead: BA changes AC-49, AC-51, BR-15 and BR-45 first (they require success for the other fields); then this section, overview 3.2 and the OpenAPI body schemas change together with `additionalProperties: false` on the request schemas. A new ADR is not required, but the change is recorded in the document history.

---

## 4. Concurrency and SQLite settings

SQLite allows one writer at a time per file (ADR-0002). The design keeps writes short and makes every counter and uniqueness rule atomic in the database.

Settings at connection open (proposed):
- `journal_mode = WAL` (readers do not block the writer);
- `busy_timeout = 5000` ms (configuration `SQLITE_BUSY_TIMEOUT_MS`);
- `foreign_keys = ON`;
- `synchronous = NORMAL`.

Rules:
1. **Write transactions start with `BEGIN IMMEDIATE`**, so the write lock is taken before reading.
2. **No slow work inside a write transaction.** Password hashing and verification run before the transaction opens.
3. **Email uniqueness is enforced by the unique index.** The service inserts or updates and maps the unique-index violation to the response that the rule for that flow gives (revision 3, ADR-0010):
   - self-registration (anonymous or USER caller) and e-mail change: a success response, with no row written and no account changed (section 5.1, 5.4), except the seed e-mail, which is refused with 409 (revision 14);
   - admin creation (ADMIN caller): 409 `EMAIL_ALREADY_REGISTERED`. The seed e-mail is refused by an explicit check before the insert, on every flow, because it must be refused whether or not a row holds it (revision 14). The unique index is not the guard for it.
   The service does not check first and insert afterwards, because that check-then-insert is a race.
4. **The failed-login counter is updated with one atomic statement:**

   ```sql
   UPDATE users
      SET failed_login_attempts = failed_login_attempts + 1,
          account_status = CASE WHEN failed_login_attempts + 1 >= 3 AND is_seed_admin = 0
                                THEN 'BLOCKED' ELSE account_status END,
          updated_at = :now
    WHERE id = :user_id AND account_status = 'ACTIVE'
    RETURNING failed_login_attempts, account_status;
   ```

   The statement reads and writes in one step, so two concurrent wrong passwords cannot lose an increment. The `WHERE account_status = 'ACTIVE'` clause means a BLOCKED account's counter does not move. The `AND is_seed_admin = 0` condition in the CASE means that the seed admin's counter still counts wrong passwords, but this statement never sets the seed admin to BLOCKED (BR-67, owner decision 2, 2026-12-01; revision 10). When the statement reports that the account became BLOCKED, the same transaction deletes no token; the validation check rejects the user's tokens at the next request (ADR-0016, option A; section 6.3). `RETURNING` needs SQLite 3.35 or later.
5. **Successful login is a conditional write.** The transaction resets the counter and inserts the token only with `WHERE account_status = 'ACTIVE'`. If zero rows change (the account was blocked by a concurrent request), the login returns 401 and issues no token.
6. **Token validation and reads do not take the write lock** (WAL readers).
7. **If the busy timeout is exceeded**, the request returns 503 `SERVICE_UNAVAILABLE` and no partial change is kept (single transaction per request).

---

## 5. Endpoints

All paths are under `/api/v1`. Full schemas and examples are in the OpenAPI file. Error bodies follow the shared format in [overview.md](../overview.md#35-error-response-format).

### 5.1 `POST /api/v1/users` — create a user

Serves two flows on one path. The authorization is decided by the presence and role of the token (BR-37, BR-38).

| Caller | Body `role` | Result | Trace |
|--------|-------------|--------|-------|
| No token | absent or `USER` | 201, role USER | BR-14, BR-37, AC-1, AC-3 |
| No token | `ADMIN` | 401, no account | BR-16, AC-15 [CONFLICT: AC-8 says 201 with role USER; see OI-1] |
| USER token | any | 403, no account | BR-14, BR-16, AC-11, AC-14 |
| ADMIN token | absent or `USER` | 201, role USER | BR-17, AC-12 |
| ADMIN token | `ADMIN` | 201, role ADMIN | BR-16, BR-41, AC-13 |
| Invalid, expired or BLOCKED token | any | 401, no account | ADR-0003, AC-28 |

Behaviour:
- Mandatory fields: email, password, dateOfBirth, firstName, lastName (BR-1). Missing one → 400 (AC-2, AC-16).
- Optional field: phoneNumber (BR-2, AC-3).
- System-set fields in the body (`accountStatus`, `failedLoginAttempts`, `createdAt`) are ignored; the account gets ACTIVE, 0 and the current time (BR-3, BR-4, BR-15, AC-8). Any other unknown field is ignored too (section 3.4). [Owner decision: ignore everywhere, OQ-020c]
- Password policy (BR-10 to BR-13) → 400 `VALIDATION_FAILED` with detail code `POLICY_NOT_MET` on field `password` (AC-4, AC-5, AC-18, AC-57, AC-92).
- Age rule (BR-44) → 400 `VALIDATION_FAILED` with detail code `MINIMUM_AGE_NOT_MET` on field `dateOfBirth` (AC-9, AC-17).
- Email already used (case-insensitive, other than the seed e-mail below), caller anonymous or USER (self-registration): **201** with the self view (the fields of AC-1, without `failedLoginAttempts` and `createdAt`). The `id` in the body is a new random UUID v4 that is **not stored**; the other fields show the submitted values. The password is validated and hashed before the write transaction, as for a new registration (ADR-0004). The unique-index violation is caught and the response above is returned. No row is written, and the response reveals nothing about the existing account (ADR-0010 decision 1, AC-7, AC-58).
- Seed e-mail (revision 14; owner decision 2026-12-01; REQ-001 BR-68, BR-69, AC-123, AC-124): an e-mail equal to `admin@gmail.com` after trimming, compared case-insensitively, is refused with **409** `EMAIL_ALREADY_REGISTERED` whether or not an account holds it, and nothing is stored. For self-registration (no token) the check runs after body validation and before hashing, so the refused request computes no hash and writes nothing. For admin creation (role USER or ADMIN) it runs in the write transaction, after the shared admin-write check of section 5.4 and before the insert. A USER token is refused with 403 first, as above.
- Email already used, caller ADMIN: **409** `EMAIL_ALREADY_REGISTERED`. No second account (BR-18, ADR-0010 decision 3, Q5). The seed e-mail rule above applies on the same path.
- The created account is ACTIVE and usable at once (BR-4, BR-47, AC-60).
- The response contains no token (BR-39, AC-1, AC-12). Response: the self view when the caller is anonymous (AC-1: no failed-login count and no creation date), the admin view when the caller is an ADMIN (BR-25).
- Password is not in the response (BR-8).
- An ADMIN caller's creation runs the shared admin-write check of section 5.4 first, inside the write transaction (revision 9). A caller blocked during the request gets 401 or 403 and no account is created.
- Admin-created initial password: supplied in the request. The new user is not forced to change it at first login. [ASSUMPTION: OQ-020a]

### 5.2 `POST /api/v1/sessions` — login

Login creates a session, identified by a token. Trace: BR-46, AC-23, AC-61, AC-62, AC-27.

Behaviour (in order):
1. Body requires `email` and `password` as non-empty strings → 400 otherwise. Unknown fields are ignored (section 3.4). The password policy is not checked at login (it is not a creation rule and must not reveal policy details).
2. Look up the user by email, case-insensitively (same index as in 3.1).
3. **Unknown email:** run one Argon2id verification against a fixed dummy hash, then return 401 `AUTHENTICATION_FAILED`. No counter changes, because an attempt with a non-existent email is not counted (BR-35, AC-26). [ASSUMPTION: OQ-012]
4. **Wrong password, account ACTIVE:** run the atomic counter update (section 4, rule 4). Return 401 `AUTHENTICATION_FAILED`. The third failure makes the account BLOCKED in the same response (BR-35, AC-24, AC-25, AC-62). For the seed admin (`is_seed_admin` = 1) the counter is updated in the same way, but the account is never made BLOCKED: each wrong password gets 401, the status stays ACTIVE, and the counter is visible to ADMIN (BR-67, AC-119; owner decision 2, 2026-12-01; revision 10).
5. **Wrong password, account BLOCKED:** no counter change. Return 401 `AUTHENTICATION_FAILED` (AC-27). [ASSUMPTION: a BLOCKED account's attempts are not counted; the counter stays at 3.]
6. **Correct password, account ACTIVE:** in one write transaction (rule 5):
   - reset `failed_login_attempts` to 0 (BR-35; reset on success, owner decision Q8, 2026-12-01);
   - if the stored hash uses older Argon2 parameters, store the rehashed value [ASSUMPTION, ADR-0004];
   - delete expired tokens (`expires_at < now`);
   - insert a new token row (hash, user_id, created_at, expires_at);
   - return 200 with the token.
7. **Correct password, account BLOCKED:** 401 `AUTHENTICATION_FAILED`, no token (AC-27, BR-25).

Response (200): `accessToken` (the plain token, shown once), `tokenType` = `Bearer`, `expiresIn` = lifetime in seconds (ADR-0003). [ASSUMPTION: the response details beyond the token are not answered, OQ-034. The expiry fields are proposed so that clients know when to log in again.]

Login errors: wrong password, unknown email and BLOCKED all return the same 401 body, so the response does not reveal which case applies. [ASSUMPTION: OQ-035 open; the owner may allow distinct errors.]

There is no logout or refresh endpoint (ADR-0016, decision 4). Sign-out is local: the browser ends the signed-in state, and the token stays valid at this service until its own expiry (at most 8 hours). A new token is obtained only by logging in again.

### 5.3 `GET /api/v1/users/{userId}` — get user details

Trace: BR-21 to BR-25, BR-40, AC-31 to AC-36.

| Caller | Target | Result |
|--------|--------|--------|
| No token | any | 401 (AC-36) |
| Invalid, expired or BLOCKED token | any | 401 (AC-28) |
| USER | own ID | 200 self view (AC-31) |
| USER | other ID (exists or not) | 403, no details (BR-24, AC-32) |
| ADMIN | existing ID | 200 admin view (AC-33) |
| ADMIN | unknown ID | 404 `USER_NOT_FOUND` (AC-34) |
| any authenticated role | malformed ID (not a UUID) | 404 `USER_NOT_FOUND`, checked before the ownership rule (2.2 step 2, 5.8). Revision 2, accepted by owner; OI-19 |

Self view fields: `id`, `email`, `firstName`, `lastName`, `dateOfBirth`, `phoneNumber`, `role`, `accountStatus`. Admin view adds `failedLoginAttempts` and `createdAt`. The password is never included (BR-8, AC-35). The self view does not show `failedLoginAttempts` or `createdAt` (BR-25, AC-31). Admin view shows `accountStatus` [ASSUMPTION: admins see all attributes except password; OI-4]. An ADMIN can read a BLOCKED account [ASSUMPTION: OI-5].

### 5.4 `PATCH /api/v1/users/{userId}` — update user details

Partial update: only supplied fields change (BR-32). Trace: BR-26 to BR-33, BR-44, BR-45, BR-54, AC-37 to AC-50, AC-85. A malformed `userId` gets 404 for every role (section 5.8).

Updatable fields and who may change them:

| Field | Self (USER or ADMIN) | Other user (ADMIN only) | Trace |
|-------|----------------------|--------------------------|-------|
| `firstName`, `lastName`, `phoneNumber` | Yes | Yes. For an ADMIN target: seed admin only for a differing value (revision 9) | BR-26, BR-27 |
| `email` | Yes; takes effect at once | Yes. For an ADMIN target: seed admin only for a differing value (revision 9) | BR-27, BR-47, AC-42 |
| `dateOfBirth` | Yes, age rule applies | Yes, age rule applies. For an ADMIN target: seed admin only for a differing value (revision 9) | BR-27, BR-44, AC-40 |
| `role` | No, 403 if the value differs from current | Yes. For an ADMIN target, seed admin only (403 for any other ADMIN; revision 8) | BR-28, BR-29, AC-43, AC-47 |
| `accountStatus` | No, 403 if the value differs from current | Yes. For an ADMIN target, seed admin only (403 for any other ADMIN; revision 8) | BR-28, BR-29, AC-44, AC-48 |

Rules:
- A non-admin sending `role` or `accountStatus` with a value different from the current one gets 403 `ACCESS_DENIED`. Sending the current value is accepted and changes nothing. [ASSUMPTION: OI-7]
- A USER updating another user → 403 (BR-33, AC-45) before any existence check.
- Validation of each supplied field follows section 3.3 (BR-31). A mandatory field set to null or empty is 400 (AC-39).
- Email uniqueness excludes the user being updated. Changing one's own email to the same address in a different case is allowed (same user). An e-mail already used by another account gets **200** with the stored record: the e-mail is unchanged, the body shows the caller's current address, and nothing in the account changes, including the other fields of the same request (ADR-0010 decision 2, owner decision Q5; AC-41). Uniqueness is still guaranteed by the index (BR-7). The seed e-mail is the exception (next bullet).
- **Seed e-mail (revision 14; owner decision 2026-12-01; REQ-001 BR-70, AC-125).** A request that changes the stored e-mail of the target to `admin@gmail.com` (after trimming, compared case-insensitively) is refused with **409** `EMAIL_ALREADY_REGISTERED`, and nothing in the request is applied: no other field, no status change, no token deletion, no password change. It applies to a USER for the own account, to an ADMIN for another user, and to an ADMIN for the own account, including the seed admin (revision 15; owner answer to OQ-115, 2026-12-01; OI-36 resolved). It applies whether or not an account holds the address. **Same-address exception (revision 15; owner answer, 2026-12-01; REQ-001 BR-70, AC-125).** If the trimmed request e-mail equals the stored e-mail after case folding (the ASCII rule of section 3.1), the value is not a change. The request is not refused with 409: it gets 200 with the e-mail unchanged. The test is made before the seed refusal, so a holder of `admin@gmail.com` that sends its own address in another letter case, or with leading or trailing spaces, gets 200. The other fields of such a request are handled as in any PATCH under the rules of this section; the reading is open point OI-37. Order inside the write transaction: the shared admin-write check first; then the seed-only rules for an ADMIN target, the seed block refusal and the seed admin's own-role refusal (below); then the same-address test; then this 409 for a differing value that equals the seed e-mail; then the last-admin count. For an ADMIN target, the 403 rules therefore win over the 409.
- Seed-only rules for an ADMIN target (owner decisions 2026-12-01: revision 8 for `accountStatus` and `role`, ADR-0011 second amendment; revision 9 for the profile fields and the password, owner decisions 2 and 4, ADR-0011 third amendment). The target is an ADMIN account other than the caller, and the caller is an ADMIN whose `is_seed_admin` is 0. For such a request, the following is refused with 403 `ACCESS_DENIED`, and nothing in the request is applied (no other field of the same request, and no password):
  - `accountStatus` or `role` with a value that differs from the target's stored value (block, unblock, promotion, demotion);
  - a profile field (`firstName`, `lastName`, `phoneNumber`, `email`, `dateOfBirth`) with a value that differs from the stored value;
  - the forced password reset of the target (section 5.5), for any password value.
  A value equal to the stored value is not a change: the request is accepted with 200 and no change (OI-7; owner decision 4). The equal-value reading is stated by the owner for `accountStatus` and `role`. This revision applies it to the profile fields too, because "cannot change" does not refuse an unchanged value. The owner answered this reading for the profile fields on 2026-12-01 (BA register, round 25, decision 2, BR-65, AC-120), so OI-27 is resolved in revision 10.
  **E-mail letter case (owner decision 3, 2026-12-01; AC-120; OQ-106).** In the stored-value reading, an e-mail that differs from the stored one only in letter case is equal to it, so a non-seed ADMIN gets 200 with no change. The comparison uses the same letter-case rule as the `NOCASE` index of section 3.1 (ASCII letters), applied to the trimmed value. Where the caller may change the value (the seed admin, or any ADMIN for a USER target), no comparison refuses it: the trimmed value is stored as entered, so a letter-case-only change is applied. One predicate implements the reading for all profile fields (OI-27 note, revision 9).
  The caller's `is_seed_admin`, the target's stored values and the other ADMIN count are read inside the write transaction (see the shared check below). The seed admin passes these rules, and the last-admin guard below still applies to its block and demotion of an ADMIN target. A USER target is not an ADMIN target: its status, role, profile and password are changed by any ADMIN as before (BR-29), including promotion of a USER to ADMIN.

  **Seed-only rules identify the seed admin by the flag (revision 12; owner rule 4, 2026-12-01).** Every seed-only rule of this design identifies the seed admin by `is_seed_admin` = 1, never by its e-mail or its login: the seed block refusal, the seed-only rules for an ADMIN target in this section, the forced password reset (section 5.5) and the deletion guard (section 5.9). A changed e-mail does not change the identity of the seed admin (BR-29). Its login is the seed login (section 6.1).
- Seed admin cannot be blocked (owner decision 1, 2026-12-01; revision 9). A request that sets `accountStatus` to BLOCKED for the seed admin account (`is_seed_admin` = 1) gets 403 `ACCESS_DENIED` from any caller, the seed admin included, and nothing in the request is applied. The test is on the flag, not on the e-mail or the role. The login lockout (BR-35) does not block the seed admin either (BR-67; owner decision 2, 2026-12-01; OI-28 resolved; section 5.2, step 4).
- Seed admin cannot demote itself (revision 15, amended revisions 16 and 17; REQ-001 BR-71, AC-126; owner decisions 2026-12-01, 2026-12-02 and 2026-12-04). A request by the seed admin on its own account that sets `role` to USER is refused with 403 `ACCESS_DENIED` whatever e-mail the seed admin's account holds, including after it changed its e-mail away from `admin@gmail.com`, and nothing in the request is applied. Reason: there is only one seed account, and it is always the seed admin (BR-53), so it cannot lower its own role to USER. BR-28 and AC-86 already refuse every ADMIN's change of its own role with 403 (section 2.1, OI-6), so this rule names the error code and the reason for the seed admin and does not loosen BR-28. The refusal is made before the last-admin count, so the count does not apply to it. A value equal to the stored `role` is not a change and gets 200 (stored-value reading).
- Last-admin guard (BR-54, AC-85, owner answer OQ-041): when the target is an ACTIVE ADMIN and the request sets `accountStatus` to BLOCKED or `role` to USER, the number of other ACTIVE ADMIN accounts is counted inside the same `BEGIN IMMEDIATE` transaction. If the count is 0, the response is 403 `ACCESS_DENIED` and nothing changes. The count inside the write lock prevents two admins from demoting each other at the same time. For an ADMIN target and a non-seed caller, the seed-admin rule above gives the 403 first; both give the same response.
- Age rule applies whenever `dateOfBirth` is supplied (BR-44, AC-40).
- `failedLoginAttempts`, `createdAt`, `password`, `address` (removed in revision 3) and any other unknown field are ignored (BR-30, BR-45, AC-49, AC-51; section 3.4). [Owner decision: ignore everywhere, OQ-020c]
- A body with no updatable field → 400 `VALIDATION_FAILED` with detail code `NO_UPDATABLE_FIELD` on field `body`. A body that contains only unknown fields has no updatable field. [ASSUMPTION; Revision 2 resolves README open issue 6]
- Status change to `BLOCKED` by an admin: sets `account_status = BLOCKED` and nothing else. No token row is deleted. The user's existing tokens are rejected at the next request by the validation check (token hash, expiry and account status; sections 2.2 step 1 and 6.3). This is option A of ADR-0016 Q1, approved by the owner on 2026-12-14. After an unblock, the earlier tokens work again until their own expiry (ADR-0016).
- Status change to `ACTIVE` on a BLOCKED account (unblock): sets `account_status = ACTIVE` and resets `failed_login_attempts` to 0 (BR-35; owner decision Q8, 2026-12-01: the counter resets on a successful login and on an ADMIN unblock).
- Response 200: the self view for self, the admin view for an ADMIN (AC-37, AC-46, AC-55).

**Shared admin-write check (revision 9; owner decision 6, 2026-12-01; ADR-0011 third amendment).** Every write by an ADMIN caller runs this check: `PATCH` (this section), `PUT` password (section 5.5), `DELETE` (section 5.9) and `POST /api/v1/users` with an ADMIN token (section 5.1). It runs inside the write transaction, after body validation (section 2.2, step 5) and before any other business rule of the operation. A caller blocked before the request is refused at authentication as before (401, section 2.2, step 1).

1. Open the write transaction with `BEGIN IMMEDIATE` (section 4, rule 1).
2. Read the caller's stored `account_status`, `role` and `is_seed_admin` by the caller's ID, inside the lock.
3. If the caller's stored `account_status` is BLOCKED (the caller was blocked after authentication and before this write):
   - a. if at least one other ACTIVE ADMIN account exists (an ADMIN row with `account_status` ACTIVE and an ID other than the caller's), the response is 401 `AUTHENTICATION_FAILED`;
   - b. otherwise the response is 403 `ACCESS_DENIED` (the last-admin rule, BR-54).
   In both cases nothing is written and the transaction ends without a change.
4. Otherwise run the operation's own rules in the same transaction: for `PATCH`, the seed-admin rules, the seed block refusal and the seed admin's own-role refusal of this section, then the same-address test and the seed e-mail refusal (409, revisions 14 and 15), then the last-admin count for block and demotion (BR-54); for `PUT` password, the seed-admin rule of section 5.5; for `DELETE`, the guards of section 5.9; for creation, the duplicate e-mail rule and the seed e-mail refusal of section 5.1.
5. Commit only when the operation succeeds. A refused request writes nothing.

### 5.5 `PUT /api/v1/users/{userId}/password` — change password

Separate from the profile update (BR-43, BR-45). Trace: BR-8, BR-9, BR-12, BR-43, AC-52 to AC-54 (BR-55, AC-90 and AC-91 withdrawn; ADR-0016).

| Caller | Target | Result |
|--------|--------|--------|
| No token | any | 401 |
| USER | own ID | 200, no current password needed (BR-43, AC-53) |
| USER | other ID | 403 (BR-43) |
| ADMIN | existing USER account, or own ID | 200, forced reset, no current password (BR-43, AC-54) |
| ADMIN | existing ADMIN account other than the caller, caller not the seed admin | 403 `ACCESS_DENIED`, nothing changes, for any password value (revision 9; owner decision 2; OI-26 (b) resolved) |
| ADMIN | existing ADMIN account, caller is the seed admin | 200, forced reset, no current password (revision 9) |
| ADMIN | unknown ID | 404 |

A malformed `userId` gets 404 for every role (section 5.8).

A forced reset of an ADMIN account is a seed-only action (revision 9, owner decision 2). Order: a body that fails the policy gets 400 first (section 2.2, step 5); then the shared admin-write check and the seed rule (section 5.4) give 403 for a non-seed caller. A blocked ADMIN caller is refused by the shared check first (section 5.4).

Body: `newPassword` (required). Policy as in section 3.3 → 400 `VALIDATION_FAILED` with detail code `POLICY_NOT_MET` on field `newPassword`; the old password stays valid (AC-52, AC-57). Unknown fields, such as `currentPassword`, are ignored (section 3.4).

Transaction (single write):
1. Hash the new password before the transaction opens (ADR-0004).
2. `UPDATE users SET password_hash = …, updated_at = …`.
3. No token is revoked (ADR-0016, decision 1). The operation deletes no `auth_tokens` row, for a change by the user (own, including an ADMIN's own) and for a reset by an ADMIN. The token presented with the request and the user's other tokens stay valid until their own expiry (AC-53, AC-54). The presented token hash is not needed by this operation. A lock does not delete tokens either (section 6.3).

Response 200: the self view or the admin view, as for the update endpoint. The password is never returned (BR-8).

Note: a password change does not end any token (ADR-0016, decision 1). A token issued before the change, including a stolen one, stays valid until its own expiry (at most 8 hours). The owner accepted this trade-off on 2026-12-14 (ADR-0016, Consequences).

### 5.6 `GET /api/v1/users/me` — current caller

Used by other services to validate a token (ADR-0003, BR-40). Not a REQ-001 capability on its own; it is the self view of the caller.

- No token, invalid, expired or BLOCKED token → 401.
- USER → self view (200). ADMIN → admin view (200).
- `PATCH`, `PUT`, `POST` and `DELETE` on `/users/me` → 405 `METHOD_NOT_ALLOWED` with `Allow: GET, HEAD`. The path exists and only GET is defined on it (section 5.8). [Revision 2, accepted by owner; OI-19]

### 5.7 `GET /api/v1/health` — health

Returns 200 `{"status": "ok"}` when the process is up and the database can be opened. Not authenticated. [ASSUMPTION: not in REQ-001; operational endpoint, see overview section 3.1]

### 5.8 Identifier rules and unmatched requests [Revision 2, accepted by owner; OI-19]

Reserved segment `me`:
- The literal segment `me` is reserved. It is the caller only in `GET /api/v1/users/me`, and it never matches the `{userId}` parameter (overview section 3.1).
- `PATCH /api/v1/users/me` returns 405 `METHOD_NOT_ALLOWED` with `Allow: GET, HEAD`. The path exists, and the method is not defined for it. A 404 would wrongly say that the resource is missing.
- Any method on `/api/v1/users/me/password` returns 404 `NOT_FOUND`. No such path is defined, and `me` is not an alias for a user ID.
- The value `ME` or `Me` is not reserved. It is a malformed user ID (below).

Malformed user ID:
- A `userId` that is not a UUID is malformed. A UUID is the canonical 36-character hyphenated form with hexadecimal digits in either case. Any UUID version is accepted by the check; a well-formed ID that is not a version 4 ID cannot exist and gets the usual unknown-user result.
- A malformed `userId` returns 404 `USER_NOT_FOUND` for every role, after authentication (401 when no valid token) and before the authorization check (2.2 step 2). Both roles get the same result, and the response does not depend on whether any user exists.
- A well-formed ID that is not the caller's own still gets 403 for a USER (BR-24), whether or not it exists. A malformed ID is therefore reported as 404 for USER callers, while a well-formed unknown ID is reported as 403. This reveals only the format, not the existence of any account.
- Alternatives rejected: 403 for USER and 404 for ADMIN (the current inconsistent behaviour); 400 for malformed IDs (it would add a second error path for path parameters, and the REST resource does not exist either way).
- BA to confirm that BR-24 ("a user token cannot read another user's details; denied") does not require 403 for a value that is not a user ID (OI-19).

Unmatched requests (overview sections 3.4 and 3.5):
- An unknown path returns 404 `NOT_FOUND`. This is checked before authentication.
- A known path with a method not defined for it returns 405 `METHOD_NOT_ALLOWED` with the `Allow` header listing exactly the methods of that path (HEAD included when GET is listed). This is checked before authentication.
- `OPTIONS` is not defined and returns 405 in the same way.
- `HEAD` on a GET operation returns the GET status and headers with no body.
- All these responses use the standard error body, never HTML or plain text.

### 5.9 `DELETE /api/v1/users/{userId}` — delete a user account [Revision 3, ADR-0011, owner decisions Q6 and Q7; amended revision 7, owner decision 2026-12-01; self-delete 400 and ADMIN target rule, revision 8]

An ADMIN deletes a user account. This is a hard delete: the `users` row is removed, and its `auth_tokens` rows are removed by `ON DELETE CASCADE` (section 3.1). Trace: BR-53, BR-24, BR-33, AC-80 to AC-83, ADR-0011 (amended 2026-12-01). BR-54 is not applied to deletion (see the rules below).

Who may delete whom (owner decision, 2026-12-01):
- An ADMIN may delete a USER account, whatever its account status (BLOCKED or ACTIVE).
- An ADMIN may delete an ADMIN account only when the caller is the seed admin (the caller's `is_seed_admin` is 1, section 3.1). Any other ADMIN gets 403 `ACCESS_DENIED`.
- No one may delete their own account. The response is 400 `VALIDATION_FAILED` with the detail code `VALUE_NOT_ALLOWED` on field `userId` (owner decision 2026-12-01, revision 8; was 403 under Q6). Confirmed by the owner on 2026-12-01 (revision 9, OI-26 (a)): no new error code.
- The last-other-active-ADMIN rule (BR-54, AC-85) does not apply to deletion. It still applies to blocking and demotion (section 5.4). The seed admin may therefore delete the last other active ADMIN.

Check order (ADR-0011 decision 4, section 2.2):

| Step | Caller and target | Result |
|------|-------------------|--------|
| 1 | No token, or a token that is invalid, expired or BLOCKED | 401 (AC-82) |
| 2 | Malformed `userId` (any role) | 404 `USER_NOT_FOUND` (section 5.8) |
| 3 | USER caller, any ID (own or other) | 403 `ACCESS_DENIED` (AC-81) |
| 4 | ADMIN, well-formed ID that does not exist | 404 `USER_NOT_FOUND` (AC-83) |
| 5 | ADMIN deleting their own account | 400 `VALIDATION_FAILED`, detail `VALUE_NOT_ALLOWED` on field `userId` (owner decision 2026-12-01, revision 8; was 403 under Q6, OQ-078 a) |
| 6 | ADMIN deleting an account whose role is ADMIN, when the caller is not the seed admin (`is_seed_admin` is 0) | 403 `ACCESS_DENIED` (owner decision 2026-12-01, ADR-0011 decision 5) |
| 7 | ADMIN deleting a USER account, or an ADMIN account as the seed admin; guards passed | 200, body `{"id": "<deleted id>", "deleted": true}` (AC-80, Q7) |

Steps 5 and 6 give different results (400 and 403), so their order matters. Step 5 comes first: the seed admin deleting their own account gets 400, never the step 6 result. The order is fixed so that the tests can name each case.

The last-admin count (BR-54) is not a step. Deletion does not count other ACTIVE ADMIN accounts (owner decision 2026-12-01).

Transaction (one `BEGIN IMMEDIATE`): the shared admin-write check of section 5.4 runs first (revision 9; a caller blocked during the request gets 401 or 403 and nothing is deleted). Then re-read the target's role and the caller's `is_seed_admin`, apply steps 5 and 6 to those values, and, if they pass, delete the `users` row. Reading inside the write lock means a role change committed by a concurrent request is seen before the delete.

Effects:
- The deleted account's tokens stop validating at once (the row is gone, and the cascade removes its token rows). A login with its e-mail returns 401, as for an unknown e-mail.
- The e-mail can be registered again. The new account gets a new random UUID; old IDs are not reused.
- No other service is told. The references are stale IDs (ADR-0011 decision 6): `photo-service` keeps `selectedUserId` and likes; `catalog-booking-service` keeps bookings with `userId`. An ADMIN can change those data in those services.
- The seed admin cannot be deleted through the API: its own delete is refused with 400 (step 5), and any other ADMIN is refused with 403 by step 6. The seed recreates the account on the next start only if the row was removed outside the API (OQ-024, OI-17).

Note (owner decision 2026-12-01): deletion does not remove the caller, so the caller stays the ACTIVE ADMIN that made the request. The last-admin count applies to blocking and demotion only (section 5.4, OI-14, OI-22). Deletion has no count.

---

### 5.10 `POST /api/v1/user-lookups` — exact e-mail lookup (ADMIN only, support) [Revision 4, ADR-0012, owner decisions Q1 to Q8]

An ADMIN finds the one account that holds an exact e-mail address, so that the ADMIN can help a registrant who cannot log in (ADR-0010 consequence, OQ-077 a, OQ-094). Trace: REQ-001 BR-56, AC-94, BR-7, BR-8, BR-23, ADR-0011. The operation is a lookup request sent by POST with the e-mail in the body; it stores nothing and returns at most one account (ADR-0012, naming check).

Check order (ADR-0012 decision 5, section 2.2):

| Step | Caller and input | Result |
|------|------------------|--------|
| 1 | No token | 401 `AUTHENTICATION_REQUIRED` (AC-94) |
| 1 | Invalid, expired or BLOCKED token | 401 `AUTHENTICATION_FAILED` |
| 2 | USER token, any e-mail value (matching or not) | 403 `ACCESS_DENIED`, the same status and body for every e-mail (ADR-0012 decision 4) |
| 3 | Content type is not `application/json` | 415 `UNSUPPORTED_MEDIA_TYPE` |
| 4 | Body is not valid JSON, or is not a JSON object | 400 `VALIDATION_FAILED`. For a body that is not an object, field `body`, detail `INVALID` |
| 5 | Missing, null or non-string `email` | 400 `VALIDATION_FAILED`, field `email`, detail `REQUIRED` (missing or null) or `INVALID` (not a string). The error does not repeat the value |
| 6 | String `email` that cannot be an e-mail address: blank or whitespace-only, partial, malformed under the registration rule, or longer than 254 characters after trimming | 404 `USER_NOT_FOUND`, the same response as row 8 (OQ-096 a; ADR-0012 decision 6, amended) |
| 7 | ADMIN, an account has this e-mail | 200, admin view (`AdminUserView`) |
| 8 | ADMIN, no account has this e-mail | 404 `USER_NOT_FOUND`. The message does not repeat the e-mail |

Behaviour:
- Validation split (ADR-0012 decision 6, amended; owner answer to OQ-096 a, 2026-12-01): a missing, null or non-string `email` gets 400 (rows 4 and 5). A string that cannot be an e-mail address gets 404 (row 6), the same response as no match, so a malformed value gives no membership information. The contract's `AccountLookupRequest.email` is a plain string with no length or format limit (OpenAPI 1.2.2). The code (`app/lookups.py`, `app/routes.py`) follows this split.
- Request body: `{"email": "<e-mail>"}`. The value is trimmed. Matching is exact and case-insensitive: the trimmed value must equal the stored e-mail, using `email = :email COLLATE NOCASE` with a bound parameter (BR-7, Q5). No `LIKE`, prefix, suffix, wildcard, `IN` or list. `%` and `_` are ordinary characters and match nothing unless they are in the stored address.
- The account is found in any status. A BLOCKED account is found (BR-23, OI-5). A deleted account is not found (ADR-0011).
- The result is never a list. The unique index (BR-7) means at most one account can match.
- Response 200: the admin view of the account (`AdminUserView`), with the same fields as `GET /api/v1/users/{userId}` for an ADMIN (Q4): `id`, `email`, `firstName`, `lastName`, `dateOfBirth`, `phoneNumber`, `role`, `accountStatus`, `failedLoginAttempts`, `createdAt`. No other field. No password, password hash or token (BR-8).
- The operation writes nothing: no counter change, no token change, no account change.
- Unknown body fields are ignored (section 3.4).
- Other methods on `/api/v1/user-lookups` return 405 `METHOD_NOT_ALLOWED` with `Allow: POST` (section 5.8).

Logging (Q6, ADR-0012 decision 8):
- Outcome line (ADR-0012 decision 8): one INFO line for each ADMIN request that reaches the lookup, with the ADMIN's user ID, the outcome (`found`, `not_found`, or `refused` for an ADMIN request refused with 400 or 415) and the request ID. A refused USER or anonymous request (401, 403) gets no outcome line (owner answer OQ-096 b, 2026-12-01).
- Access line (owner answer OQ-096 b, 2026-12-01): the general request line of section 9.4 is written for every lookup request, including refused ones. It carries the method, route, status, request ID and duration, and never the e-mail or the body.
- Never logged: the e-mail value (in the request or in any error), the response body, any profile field, and any token.
- Logs and error bodies carry no personal data from the lookup. The rule applies to every outcome, including 400 and 404.

Personal data and caching:
- The 200 response contains personal data (name, date of birth, phone number, failed-login counter, status). It carries `Cache-Control: no-store` (owner decision Q9, 2026-12-01; OpenAPI 1.2.1; ADR-0012 decision 9). The 404 and 4xx responses carry no such header, because the contract defines it for the 200 response only.

Limits and risks (owner decisions):
- No rate limit in the MVP (Q8, OQ-045). A stolen ADMIN token can test addresses. The owner accepts this and revisits it before release.

Recovery procedure outside the system (Q7, ADR-0012 decision 10). The owner's support runbook is not part of this design:
1. The ADMIN finds the account with this lookup.
2. The ADMIN verifies the registrant's identity by a method defined in the runbook. The system does not check it.
3. If access is restored, the ADMIN sets a new password with `PUT /api/v1/users/{userId}/password` (section 5.5). No token is ended by the reset (ADR-0016).
4. The ADMIN gives the new password to the registrant out of band. The API never returns it.

---

## 6. Business rules as design

### 6.1 Seeded admin account (BR-19, BR-20, AC-20 to AC-23)

The seed is evaluated at every start, but its inputs are read and checked only when the account must be created. Owner decision, 2026-11-11 (revision 2): the seed password is required only when the seed admin account does not yet exist.

Start-up checks, in the order the code runs them:
1. **Configuration (non-seed settings).** Read and check `APP_ENV` (kept as the raw string; no default), `HOST`, `PORT`, `LOG_LEVEL`, `USER_SERVICE_DB_PATH`, `AUTH_TOKEN_TTL_SECONDS`, the Argon2 settings, `HASH_WORKERS` and `SQLITE_BUSY_TIMEOUT_MS`. An invalid value stops the start. The seed variables are not read in this step.
2. **Database.** Create the data directory if missing, open the SQLite file with the settings of section 4, and apply pending migrations in order (`PRAGMA user_version`). A failure stops the start.
   **Back-fill of the seed flag (revision 9; owner decision 3, 2026-12-01; OI-26 (c), option 2).** When this start applies migration `0003_seed_admin_flag.sql`, the back-fill described in this step runs in the same `BEGIN IMMEDIATE` transaction as that migration, after the column exists. The migration and the back-fill commit together or roll back together, so a failed start is retried whole. The back-fill (revision 12, owner rule 3, 2026-12-01; revision 11, owner decision 1): if an account whose e-mail is `admin@gmail.com` (case-insensitive) exists, its role is ADMIN and it has no flag, set its `is_seed_admin` to 1, and change nothing else. The e-mail is the criterion, as in BR-19; the first-ADMIN-by-creation-date rule of round 27 (OQ-108) is withdrawn. The e-mail unique index allows at most one such account, so no tie case arises. If no account holds the seed e-mail, or the holder's role is not ADMIN, this step flags nothing. A holder whose role is not ADMIN is refused in step 3 (owner rule 1, revision 12). The migration still commits in that case, so the next start applies no migration and refuses again until the account data is corrected. **Migration commit before the start-up checks (revision 13; derived, not a new rule; the owner did not object).** The migration (schema change and back-fill) commits in its own transaction, before the checks of step 3 run. So a start refused by rule 1 or rule 2 of step 3 leaves the schema change in place. No account is changed or flagged by a refused start: in the start that applies 0003, the only write before step 3 is the back-fill, which flags only an ADMIN holder, and a start refused by rule 1 has a non-ADMIN holder; a start refused by rule 2 applies no migration (in a start that applies 0003, the back-fill would already have flagged that ADMIN holder), so nothing is written before step 3. A start that does not apply migration 0003 never runs the back-fill, even when no flagged account exists; an account created by the seed step in such a start is flagged by step 6. OI-30 is resolved by the e-mail criterion (owner decision 1, 2026-12-01; section 9.2). The USER-holder case is refused (owner rules 1 and 3, 2026-12-01; OI-33 resolved, section 9.2).
3. **Existence check (owner decision 2026-12-01, OI-25 confirmed).** Look up the seed flag: an account with `is_seed_admin = 1` (section 3.1). The e-mail is not used to find the seed account, because any ADMIN can change an account's e-mail (BR-29), and a renamed seed account would not be found and a second seed row would be attempted. The seed e-mail is used only by the refusal checks of this step and by the back-fill of step 2 (revision 12).
   - **Refusal of a non-ADMIN holder (revision 12; owner rule 1, 2026-12-01; OQ-112 answered).** If an account holds the seed e-mail (`admin@gmail.com`, case-insensitive) and its role is not ADMIN, refuse to start. This applies with or without a flagged account, and even if no ADMIN account exists. The check runs first, before the flag check below. Nothing is read, created, changed or flagged. The refusal message is given below.
   - If a flagged account exists and no refusal above applies: skip steps 4 to 6. This includes the case of an unflagged ADMIN account holding the seed e-mail (OI-35, resolved below): that account is left unchanged and is not refused. `SEED_ADMIN_PASSWORD`, `SEED_ADMIN_FIRST_NAME`, `SEED_ADMIN_LAST_NAME` and `SEED_ADMIN_DATE_OF_BIRTH` are not read, and the service starts without `SEED_ADMIN_PASSWORD`. The existing password is not compared with the configured value. Its password, status, role, profile and e-mail are not changed (BR-20, AC-21). Go to step 7.
   - **Unflagged ADMIN holder with a flagged account present (OI-35; resolved by the owner, 2026-12-01, option 2; AC-122).** A flagged account exists, and an account holding the seed e-mail has role ADMIN and no flag. The service starts normally with no refusal. The flagged account remains the seed admin. Steps 4 to 6 are skipped, as above. The unflagged ADMIN account is neither changed nor flagged; it stays an ordinary ADMIN account. It is not treated as the seed admin, so the seed-only rules of section 5.4, 5.5 and 5.9 do not apply to it. Section 9.2, OI-35.
   - Otherwise (no flagged account): if an account with the seed e-mail exists, has role ADMIN and has no flag, refuse to start (rule 2; message below). Otherwise go to step 4. Seed creation guard (revision 11; owner decision 3, 2026-12-01): the seed account is created only when no account has `is_seed_admin` = 1 and no account holds the seed e-mail `admin@gmail.com` (case-insensitive). A flagged account that exists stops the creation, even when no account holds the seed e-mail. The back-fill is not run here. Step 2 runs it only in the start that applies migration 0003 (revision 9; the back-fill of a database created before that migration is done once, in that start). A later start does not back-fill, so a non-seed account that later holds the seed e-mail is never flagged by it. **Refusal message (revision 12; owner rules 1 and 2, 2026-12-01; OQ-107, OQ-112 and AC-121; OI-29 resolved).** A refusal in this step, or in step 6, stops the start before the seed password is read: no password setting is read, no account is created, changed or flagged, and the process does not serve requests. The start-up message names only the setting `SEED_ADMIN_PASSWORD` and never its value. The required text is: "Refusing to start: the seed e-mail is held by an account that is not a flagged ADMIN account. SEED_ADMIN_PASSWORD is the seed setting; no value is shown. Correct the account data, then start again." The developer may adjust the wording, but the message must keep the same facts and name only that variable. The refusal covers a non-ADMIN holder with or without a flagged account (rule 1), and an unflagged ADMIN holder when no flagged account exists (rule 2). The same refusal applies in step 6 (below). An unflagged ADMIN holder with a flagged account present does not refuse the start (OI-35, resolved 2026-12-01, option 2; see the bullet above).
4. **Seed password source** (only when creating). Evaluated in this order:
   1. If `SEED_ADMIN_PASSWORD` is set, use it, in every environment.
   2. Otherwise, if `APP_ENV` is exactly `development` (case-sensitive), use `admin!1`. This is the local development default only (BR-19, OQ-002).
   3. Otherwise refuse to start. No account is created and no password is defaulted.
5. **Seed input checks** (only when creating, before any write; owner decision: the profile and password checks run only at creation). The password must pass the policy (BR-10, BR-11; AC-22). The profile values must pass section 3.3 (names: 1 to 100 characters, no control characters; date of birth: `YYYY-MM-DD`, at least 18 years old on the seed date, UTC). Any failure refuses to start. Error messages name the variable, never its value.
6. **Create the account** (only when creating). Hash the password with Argon2id before the transaction opens (ADR-0004). Then, in one `BEGIN IMMEDIATE` transaction, insert the user with role ADMIN, status ACTIVE, `failed_login_attempts` 0, `is_seed_admin` 1 (ADR-0011 decision 8), the profile values and the current UTC time. The insert sets `is_seed_admin` = 1 at any start, including a start after migration 0003 that re-creates a deleted seed account (owner decision 1, 2026-12-01; OQ-100). The seed step never creates a second flagged row (owner rule 5, 2026-12-01). The seed creation guard of step 3 (no account with the flag and no account holding the seed e-mail) is checked again inside the same transaction, and so are the other existence checks of step 3. If a flagged account appears first, nothing is inserted and the seed is treated as done (no second flagged row). If an account holding the seed e-mail appears first and step 3 refuses it (a non-ADMIN holder, or an unflagged ADMIN holder when no flagged account exists), or the unique e-mail index rejects the insert, nothing is inserted and the start is refused with the step 3 message (revision 12; the race case is treated the same as the step 3 case).
7. **Serve.** Bind `HOST`:`PORT` and start handling requests.

Seed profile [owner decision, 2026-11-11; Revision 2]:
- First name `Admin`, last name `Admin`, date of birth `1980-01-01` by default. These fill the mandatory profile fields of BR-1, which REQ-001 does not give values for.
- Overridable by `SEED_ADMIN_FIRST_NAME`, `SEED_ADMIN_LAST_NAME` and `SEED_ADMIN_DATE_OF_BIRTH` (section 8). Read and checked only when the account is created.

Consequences of the rule:
- A seed account renamed by an ADMIN (e-mail changed) is still recognised by its flag, so a restart does not try to create a second seed row (revision 8, OI-25 confirmed).
- The flagged account is the seed admin whatever its e-mail (owner rule 4, 2026-12-01; OQ-110 b answered). It logs in with its own current e-mail and with the same password as the seed admin, which is its stored password; the seed login of BR-19 applies. The start never compares the stored password with `SEED_ADMIN_PASSWORD`.
- An operator who changes `SEED_ADMIN_PASSWORD` after the account exists sees no change. The value is not checked either, so a wrong value is not reported on a later start (BR-20).
- A missing `SEED_ADMIN_PASSWORD` stops the start only when the account must be created, that is, on a first start or after the account was removed, and only outside an explicit development start (AC-63 applies to that case). REQ-001 AC-63 does not mention an existing account; the BA to align it (section 9.2).
- The seed creates the account when none exists. Owner decision (OQ-024, 2026-11-11): if the seed admin account is deleted, the service recreates it on the next start. The seed admin cannot be BLOCKED (BR-64, BR-67), so no blocked seed account exists to be recovered or recreated. The seed account cannot be deleted through the API (section 5.9, ADR-0011 as amended 2026-12-01). Recreation on start therefore applies only when the row was removed outside the API. Recovery of blocked accounts is by another ADMIN (unblock).

### 6.2 Lockout (BR-35, AC-24 to AC-27, AC-29, AC-30)

- Threshold: 3 failed attempts (BR-35). Constant in code, not configuration, because the owner fixed it.
- Counter increments only for a wrong password on an ACTIVE account (section 5.2, steps 4 and 5).
- The seed admin is never BLOCKED by the lockout (BR-67; owner decision 2, 2026-12-01; OI-28 resolved). Its counter still counts each wrong password, is reset by a successful login (Q8) and is visible to ADMIN (BR-25; OQ-105 a). Its status stays ACTIVE, so its correct password keeps working (AC-119). No further limit is added for the seed account; OQ-105 b is read this way and the owner is asked to confirm it (section 9.3).
- Counter resets to 0 on successful login and on an ADMIN unblock (owner decision Q8, 2026-12-01).
- The counter is never set by a client (BR-30).
- BLOCKED is left only by an ADMIN (BR-35, AC-29). A USER cannot change own status (AC-44) and a USER's unblock attempt is 403 (AC-30).

### 6.3 Token effects of status, password and deletion changes

| Event | Effect on tokens | Trace |
|-------|------------------|-------|
| Account becomes BLOCKED (by lockout or admin; never the seed admin, BR-64, BR-67) | No token row is deleted. The status change is the only write. The validation check (token hash, expiry, account status) rejects the user's tokens at the next request (option A, ADR-0016 Q1) | BR-25, AC-28, ADR-0003 (decision 5), ADR-0016 |
| Account is unblocked | No token row was deleted, so the tokens issued before the lock work again until their own expiry (ADR-0016, Q1 option A) | BR-35, ADR-0016 |
| Password changed by the user (own) | No token is deleted. All tokens of the user, including the one presented, stay valid until their own expiry | BR-43, AC-53, ADR-0016 (decision 1) |
| Password reset by an ADMIN | No token is deleted. The target's tokens stay valid until their own expiry | BR-43, AC-54, ADR-0016 (decision 2) |
| Role changed | No token change; the role is read on every request | BR-29, AC-47 |
| Profile updated | No token change | BR-26 |
| Account deleted (ADMIN, section 5.9) | All tokens removed by `ON DELETE CASCADE` | BR-53, ADR-0011 |

### 6.4 Create authorization, summarized

Section 5.1 table. The key rule: a USER token never creates an account (BR-14, OQ-032), and an ADMIN account can only be created with an ADMIN token (BR-16, BR-41).

---

## 7. Traceability summary

| Requirement | Design element |
|-------------|----------------|
| BR-1 to BR-6 (fields, system-set attributes, role, status) | Section 3.1, 3.2, 3.3; 5.1 |
| BR-7 (unique email) | Unique index `ux_users_email_nocase`; 5.1, 5.4 |
| BR-8 (password never returned) | Schemas in OpenAPI have no password property in any response; 5.1 to 5.6 |
| BR-9 (protected storage) | ADR-0004 |
| BR-10 to BR-13 (password policy) | Section 3.3; applied in 5.1, 5.5 (not applicable: password not in profile update) |
| BR-14, BR-16, BR-37, BR-38, BR-41 | Section 5.1 table, 2.1 |
| BR-15, BR-30, BR-45 | Ignore rule, sections 3.2 and 3.4, 5.1, 5.2, 5.4, 5.5 |
| BR-19 (seed profile and password source, owner decision) | Section 6.1, section 8 |
| BR-24 (malformed IDs, OI-19) | Sections 2.2, 5.3, 5.8 |
| BR-17 | 5.1 (ADMIN token, role USER or ADMIN) |
| BR-18 | No insert before all checks pass; 4 rule 3 |
| BR-19, BR-20 | Section 6.1 |
| BR-21 to BR-25 | 5.3, schemas self view and admin view |
| BR-26 to BR-29, BR-31 to BR-33 | 5.4 |
| BR-34 (superseded by BR-53) | Section 5.9 (deletion) |
| BR-35, BR-36 | 6.2, 5.2, 5.4 (unblock) |
| BR-39, BR-40, BR-46 | ADR-0003, 5.2, 5.6 |
| BR-42 (superseded), BR-47 | 5.1, 5.4 (no verification step) |
| BR-43 | 5.5, ADR-0016 (BR-55 withdrawn) |
| BR-44 | 3.3, 5.1, 5.4 |
| BR-52 (duplicate e-mail gives the success response) | 5.1, 5.4, ADR-0010; the seed e-mail is the exception below |
| BR-68 (seed e-mail, self-registration, 409; AC-123) | 5.1 (seed e-mail bullet), 2.1, 2.2 step 6, 4 rule 3; ADR-0010 decision 1 (amended 2026-12-01) |
| BR-69 (seed e-mail, admin creation, 409; AC-124) | 5.1 (seed e-mail bullet, admin creation), 2.1, 2.2 step 6, 4 rule 3 |
| BR-70 (seed e-mail, e-mail change, 409, same-address exception; AC-125) | 5.4 (seed e-mail bullet, same-address test and order), 2.1, 2.2 step 6, 9.4; OI-36 resolved (ADMIN own account, revision 15); OI-37 (other fields of a same-address request) |
| BR-71 (seed admin cannot lower its own role to USER, whatever e-mail its account holds; AC-126) | 5.4 (seed admin own-role bullet and order), 2.2 step 6, 9.4; BR-28 and AC-86 (section 2.1); OI-38 (resolved, revision 16) |
| BR-53 (admin delete) | 5.9, ADR-0011 |
| BR-54 (last active ADMIN) | 5.4 (block or demote). Not applied to delete (revision 7, owner decision 2026-12-01) |
| BR-29, AC-47, AC-48 (ADMIN changes role and status) for an ADMIN target | 5.4 seed-admin rule (revision 8, owner decision 2026-12-01; ADR-0011 second amendment). USER targets unchanged. BA to record in REQ-001 |
| BR-53, AC-81, AC-83 (self-delete, ADMIN target) | 5.9 step 5 (400, revision 8) and step 6 (403, seed admin only) |
| ADR-0011 decision 8 (seed flag, back-fill) | 3.1, 3.2, 6.1 steps 2 and 3 (revision 8, OI-25 confirmed; back-fill only in the migration 0003 start, revision 9, OI-26 c) |
| Owner decision 1 of 2026-12-01 (seed admin cannot be blocked; ADR-0011 third amendment) | 5.4 (seed block refusal, any caller). BA to record in REQ-001 (BR-29 and the seed rule) |
| Owner decision 2 of 2026-12-01 (another ADMIN may not change the profile or reset the password of an ADMIN account; OI-26 b) | 5.4 (seed-only rules for an ADMIN target), 5.5 table. BA to record in REQ-001 |
| Owner decision 4 of 2026-12-01 (stored-value reading for an ADMIN target; OI-26 d) | 5.4 (equal value 200 no change; differing value 403 for a non-seed ADMIN). Profile reading to confirm (OI-27) |
| Owner decision 5 of 2026-12-01 (self-delete 400 `VALIDATION_FAILED`, `VALUE_NOT_ALLOWED` on `userId`, confirmed) | 5.9 step 5, 2.1, 2.2 step 6. ADR-0011 decision 5 |
| Owner decision 6 of 2026-12-01 (stale-caller rule; OI-26 e) | 5.4 shared admin-write check (steps 1 to 5), used by 5.1, 5.5, 5.9 and 5.4. 2.2 step 6 |
| AC-1 to AC-19 | 5.1 |
| AC-20 to AC-23 | 6.1 |
| AC-24 to AC-30 | 5.2, 6.2, 6.3 |
| AC-31 to AC-36 | 5.3 |
| AC-37 to AC-50 | 5.4 |
| AC-51 to AC-55 | 5.4, 5.5 |
| AC-56, AC-57, AC-92 | 3.3 (length, special characters) |
| AC-58 to AC-62 | 5.1, 3.1, 5.2 |
| AC-80 to AC-83 | 5.9 |
| AC-85 | 5.4 (last-admin guard) |
| AC-90, AC-91 withdrawn (BR-55 withdrawn); see ADR-0016 | 5.5, 6.3 (ADR-0016) |
| Owner decision 1 of 2026-12-01 (revision 10; OQ-100): flag set at creation at any start; back-fill only in the migration 0003 start | 3.1, 3.2, 6.1 steps 2 and 6 (ADR-0011 fourth amendment). Replaces the "set once" wording of round 24, decision 3 |
| Owner decision 2 of 2026-12-01 (revision 10; OQ-105; BR-67, AC-119): no lockout of the seed admin, counter counted and visible | 4 rule 4 (CASE), 3.2, 5.2 step 4, 6.2, 9.4 |
| Owner decision 3 of 2026-12-01 (revision 10; OQ-106; AC-120): e-mail stored-value comparison ignores letter case | 5.4 (stored-value reading, e-mail rule) |
| Owner decision 4 of 2026-12-01 (revision 10; OQ-107; AC-121, BR-53): start-up refusal names only `SEED_ADMIN_PASSWORD` | 6.1 step 3 (refusal before step 4) and step 6; OI-29 resolved |
| Owner decisions 1 to 3 of 2026-12-01 (revision 11; OQ-108 superseded, OQ-109 and OQ-110 answered): back-fill by e-mail at 0003 with the ADMIN precondition; seed creation guard | 3.1, 3.2, 6.1 steps 2, 3 and 6 (ADR-0011 fifth amendment). OI-30 resolved; OI-31 and OI-32 closed; OI-33 and OI-34 open |
| Owner rules 1 to 5 of 2026-12-01 (revision 12; OQ-112 and OQ-110 (b) answered): non-ADMIN holder refused; back-fill to an ADMIN holder only; flagged account logs in with the seed login; no second flagged row | 5.4 (seed-only rules identified by the flag), 6.1 steps 2, 3 and 6 and the consequences of 6.1 (ADR-0011 sixth amendment). OI-35 for an unflagged ADMIN holder with a flagged account present: resolved in revision 13 (option 2, AC-122) |
| BR-56, AC-94 (ADMIN exact e-mail lookup) | 5.10, 2.1, 1.2, ADR-0012 |

---

## 8. Dependencies

Outbound: none. The user-service does not call other services.

Inbound:
- Clients (web, mobile, scripts): all endpoints.
- Other services: `GET /api/v1/users/me` for token validation (ADR-0003, overview section 4). `photo-service` and `catalog-booking-service` also call `GET /api/v1/users/{userId}` with an ADMIN token (overview section 4).

Configuration (environment variables, local defaults in brackets):

| Variable | Purpose | Default |
|----------|---------|---------|
| `APP_ENV` | Environment name. Only the exact value `development` enables the seed password default (section 6.1) | No default. Unset means not development |
| `USER_SERVICE_DB_PATH` | SQLite file path | `./data/user-service.sqlite3` |
| `HOST` | Bind address. Loopback by default; binding to another address is an operator decision | `127.0.0.1` |
| `PORT` | HTTP port | `8001` |
| `LOG_LEVEL` | Standard logging level: `DEBUG`, `INFO`, `WARNING` or `ERROR` | `INFO` |
| `SEED_ADMIN_PASSWORD` | Seed admin password, used only when the seed admin account is created (section 6.1). Required only when the account does not yet exist. Named, never valued, in the start-up refusal of section 6.1, step 3 (revision 10) | `admin!1` only when the account is created, `APP_ENV` is exactly `development` and this variable is unset. Otherwise, when the account is created, required with no default |
| `SEED_ADMIN_FIRST_NAME` | Seed admin first name (section 6.1) | `Admin` |
| `SEED_ADMIN_LAST_NAME` | Seed admin last name (section 6.1) | `Admin` |
| `SEED_ADMIN_DATE_OF_BIRTH` | Seed admin date of birth, `YYYY-MM-DD` (section 6.1) | `1980-01-01` |
| `AUTH_TOKEN_TTL_SECONDS` | Token lifetime, absolute, no renewal | `28800` (8 hours; owner confirmed 2026-12-14, OI-8, ADR-0016) |
| `ARGON2_MEMORY_KIB`, `ARGON2_TIME_COST`, `ARGON2_PARALLELISM` | Hash parameters | `19456`, `2`, `1` (ADR-0004) |
| `HASH_WORKERS` | Concurrent hashing threads | `2` |
| `SQLITE_BUSY_TIMEOUT_MS` | Busy timeout | `5000` |

Security settings: no secret is logged. The seed password and token material never appear in logs or error details.

---

## 9. Open items

### 9.1 Assumptions for the REQ-001 owner (not yet confirmed)

These are the items the owner has not decided. The design uses the value shown.

| # | Item | Design uses | Requirement and question |
|---|------|-------------|--------------------------|
| A-1 | HTTP status codes | 200, 201, 400, 401, 403, 404, 409, 415 as in overview 3.4 | Many ACs; see the ASSUMPTION tags in REQ-001 |
| A-2 | Email uniqueness is case-insensitive | Unique index with NOCASE | BR-7, OQ-006 |
| A-3 | Admins read BLOCKED accounts | Yes | BR-25, OQ-015 |
| A-4 | Unknown-email login rule: not counted, same 401 as wrong password | Not counted; same body | BR-35, OQ-012, OQ-035 |
| A-5 | Admins see all attributes except the password, including account status | Admin view includes status and counter and created date | BR-25, OQ-003 |

### 9.2 Design assumptions and conflicts for the BA

| ID | Type | Item | Design choice | Needs |
|----|------|------|---------------|-------|
| OI-1 | [CONFLICT] | Self-registration with `role: ADMIN` and no token. AC-8 says the account is created with role USER (201). AC-15 says 401 and no account is created. BR-15 says ignore the role for self-registration. BR-16 says any caller who is not an ADMIN is refused. | Refused with 401. A role of ADMIN without an ADMIN token is refused, never silently downgraded. | BA to confirm and fix AC-8 or AC-15. Affects OQ-020c. |
| OI-2 | [CONFLICT] | Validation status code. The brief for this design says 422; REQ-001 states 400 (AC-2, AC-4, AC-5, AC-16, AC-39). | 400 (to match the acceptance criteria). | Owner or BA: confirm 400 or 422. Overview section 3.4. |
| OI-3 | [Resolved by ADR-0016, owner 2026-12-14] | No token is revoked by a password change, a reset or a lock (lock per Q1, option A). The ADR-0009 token rule is superseded. | Sections 5.4, 5.5 and 6.3. | None. |
| OI-4 | [ASSUMPTION] | Admin view includes account status. | Included. | Owner: confirm (OQ-003, A-5). |
| OI-5 | [ASSUMPTION] | Admin can read a BLOCKED account. | Yes. | Owner: confirm (OQ-015, A-3). |
| OI-6 | [ASSUMPTION] | No user, including an ADMIN, can change their own role or status (BR-28 applied to everyone). | 403 for own role or status change. | Owner: confirm. |
| OI-7 | [ASSUMPTION] | Sending the current role or status value is not an attempt to change it. | Accepted, no change. | BA: confirm, low risk. |
| OI-8 | [Resolved, owner 2026-12-14] | Token lifetime 8 hours, absolute, no renewal. | 28800 seconds (`AUTH_TOKEN_TTL_SECONDS`). | None. Owner confirmed 2026-12-14 (ADR-0016, decision 3). |
| OI-9 | [Resolved, owner Q8, 2026-12-01] | Failed-login counter resets on successful login and on an ADMIN unblock. | Reset to 0 in both cases (section 5.2, 5.4, 6.2). | None. The amendment proposal to remove the unblock reset was not approved. |
| OI-10 | [ASSUMPTION] | Attempts against a BLOCKED account do not change the counter. | No change. | BA: confirm (BR-35). |
| OI-11 | [Resolved, OQ-043, AC-92] | Special character = one of the 32 printable ASCII punctuation characters. A space and non-ASCII characters are not special. | Section 3.3. | None. |
| OI-12 | [ASSUMPTION] | Name and phone formats (1 to 100 characters; E.164). Address removed (OQ-009, owner answer). | As in 3.3. | Owner: OQ-008, OQ-010. |
| OI-13 | [ASSUMPTION] | Age is computed on the UTC date of the server, with no upper bound. | UTC; no upper bound. | Owner: OQ-029. |
| OI-14 | [Resolved, owner, BR-54, AC-85; delete part removed 2026-12-01] | An ADMIN cannot block or demote the last other active ADMIN. The rule does not apply to deletion (owner decision 2026-12-01). | Guard in section 5.4 (block or demote) only. Section 5.9 has no count. | Reading of the count confirmed by owner 2026-12-01 (OI-22). |
| OI-15 | [ASSUMPTION] | Admin-created accounts: the admin sets the initial password, and the user is not forced to change it. | No forced change. | Owner: OQ-020a. |
| OI-16 | [ASSUMPTION] | Unknown fields (including system-set fields, password and address in a profile update) are ignored, not rejected. Revision 2 applies this to every request body, including login and password change (section 3.4). | Ignore, all bodies. | Accepted by owner (OQ-020c). |
| OI-17 | [ASSUMPTION, accepted by owner (OQ-024); revision 7 note] | Seed behaviour: if the seed admin account is deleted, the service recreates it on the next start. Through the API the seed account cannot be deleted (section 5.9), so this applies only when the row is removed outside the API. A blocked seed account is not recreated, because it still exists. Recovery of a blocked account is by another ADMIN. | Section 6.1. | Accepted by owner. |
| OI-18 | [ASSUMPTION] | `GET /api/v1/users/me` and `GET /api/v1/health` are in the contract though not named in REQ-001. | Included. | BA: confirm `/users/me` is acceptable for token validation. |
| OI-19 | [ASSUMPTION, Revision 2, accepted by owner] | A malformed `userId` (not a UUID) returns 404 `USER_NOT_FOUND` for every role, before the ownership check. `PATCH /users/me` returns 405 with `Allow: GET, HEAD`. BR-24 ("a user token cannot read another user's details; the request is denied") does not say what a value that is not a user ID gets. | Section 5.8. | Accepted by owner (404 for malformed IDs, 405 for `/users/me`). BA: confirm that BR-24 does not require 403 for a value that is not a user ID. |
| OI-20 | [Resolved, owner Q5] | Duplicate e-mail on self-registration and e-mail change gets the success response; ADMIN creation keeps 409. | Sections 5.1, 5.4. | The architect's reading "no account change" covers the whole request (ADR-0010). Owner to confirm the reading. |
| OI-21 | [Resolved, owner Q6, Q7; amended 2026-12-01] | Admin hard delete. Guards: self-delete refused (400 since revision 8); an ADMIN account deleted only by the seed admin (owner decision 2026-12-01). The last-other-active-ADMIN guard does not apply to deletion. 200 with a JSON body. | Section 5.9; ADR-0011 amended. | None. |
| OI-22 | [Resolved, owner 2026-12-01; scope narrowed to block and demotion, revision 7] | The last-admin guard (BR-54, owner answer OQ-041) counts the ACTIVE ADMIN accounts other than the target. It does not apply to deletion (revision 7). Earlier text: ADR-0011 guard 2, which is withdrawn for deletion. Owner reading: the caller counts as an "other" active ADMIN. So an ADMIN may block or demote another ADMIN while the caller remains ACTIVE. The guard refuses only when the caller's status has changed by commit time (count 0). | Implemented as approved and confirmed (sections 5.4, 5.9); AC-85 read this way. No code change. | None. |
| OI-24 | [Resolved, ADR-0012, owner Q1 to Q8, 2026-12-01] | Support lookup: an ADMIN cannot find a registrant's account, because the registration `id` is not real and there is no search by e-mail (ADR-0010 consequence). Added as section 5.10. Renamed in revision 5 from the ID used in revision 4, because `test-automation.md` uses OI-23 for another item. | Section 5.10; OpenAPI 1.2.1, `POST /api/v1/user-lookups`, `lookUpUserByEmail`; full admin view on 200 (Q4); exact, case-insensitive match (Q5); no e-mail or response in logs (Q6); no rate limit (Q8); recovery by external runbook then password reset (Q7); `Cache-Control: no-store` on 200 (Q9). | Done for the design and the contract. Q9 decided 2026-12-01 (yes) and applied in OpenAPI 1.2.1; the developer sets and tests the header (implementation plan, group 2.9). |
| OI-25 | [Resolved, owner 2026-12-01, revision 8] | Identification of the seed admin for the seed-admin rules (sections 5.4, 5.9), without a public field. Rejected: match on the e-mail (any ADMIN can change an e-mail, BR-29); a fixed or derived UUID (IDs are random, and a recreated seed would reuse an ID). Chosen: internal column `users.is_seed_admin` (section 3.1, migration `0003_seed_admin_flag.sql`), set in the seed insert (section 6.1, step 6), with a partial unique index. | Owner confirmed (decision 1, 2026-12-01): the flag mechanism; the seed existence check uses the flag, not the e-mail (section 6.1, step 3); the back-fill rule for a database created before migration 0003 (section 6.1, step 2, revision 9: only in the start that applies migration 0003; ADR-0011 decision 8). The back-fill residual risk is resolved by OI-26 (c); the residual case after migration is OI-29. | None. |
| OI-26 | [Resolved, owner 2026-12-01, revision 9] | Points of the revision 8 decisions, all answered by the owner (2026-12-01). (a) Self-delete code: `VALIDATION_FAILED` with detail `VALUE_NOT_ALLOWED` on `userId`, no new code (owner decision 5). (b) Another ADMIN may not change the profile fields or force-reset the password of an ADMIN account; only the seed admin may (owner decision 2; sections 5.4, 5.5). (c) Back-fill: option 2, the back-fill runs only in the start that applies migration 0003, in the same transaction as the migration (owner decision 3; section 6.1, step 2). (d) Stored value: a non-seed ADMIN sending the stored `accountStatus` or `role` of an ADMIN target gets 200 with no change; a differing value gets 403 (owner decision 4; section 5.4). (e) Stale-caller rule: a blocked ADMIN caller gets 401 if another active ADMIN exists, otherwise 403 by the last-admin rule, for every admin write (owner decision 6; section 5.4, shared admin-write check). The profile reading of (d) and the open residual cases are OI-27, OI-28 and OI-29. | Owner answers, applied in revision 9 and OpenAPI 1.4.1 (text only); ADR-0011 third amendment. | None for OI-26. |
| OI-27 | [Resolved, owner decision 2 of round 25 (BA register, OQ-103 closed 2026-12-01), revision 10] | Stored-value reading for the profile fields of an ADMIN target. A value equal to the stored one is accepted with no change (200). A differing value gets 403 for a non-seed ADMIN, and nothing in the request is applied. The e-mail comparison ignores letter case (owner decision 3, OQ-106). | Section 5.4 (seed-only rules, stored-value reading and e-mail rule). OpenAPI 1.4.1 PATCH description. Tests in implementation plan group 2.5 | None. The reading is one predicate in the code, so a change of answer is one edit. |
| OI-28 | [Resolved, owner decision 2, 2026-12-01, revision 10; option 1] | The login lockout (BR-35) never sets the seed admin to BLOCKED (BR-67). The seed admin's failed-login counter counts each wrong password, is reset by a successful login (Q8) and is visible to ADMIN (OQ-105 a). Options as recorded in revision 9: (1) the lockout does not apply to the seed account (chosen); (2) a start resets a BLOCKED seed account; (3) operator recovery outside the API. | Section 4, rule 4 (the CASE excludes the seed); section 5.2, step 4; section 6.2; section 9.4. The seed-admin block refusal of section 5.4 is unchanged. | None for the design. ADR-0011 decision 5 still reads "open" and is not amended in this revision. |
| OI-29 | [Resolved, owner decision 3 (round 25) and decision 4 (2026-12-01), revision 10; option 2] | Residual case after migration 0003: the seed e-mail is held by an account without the seed flag, and no flagged account exists. The start is refused. The start-up message names only the setting `SEED_ADMIN_PASSWORD` and never its value (OQ-107). The account is neither changed nor flagged (AC-121). | Section 6.1, step 3 (refusal before step 4) and step 6 (the same refusal under the write lock). | None. Implementation plan group 2.7, test (b), asserts the refusal. |
| OI-30 | [Resolved, owner decision 1, 2026-12-01, revision 11; option 1] | The back-fill at migration 0003 finds the seed account only by its e-mail, because the flag does not exist yet. Owner decision 1 keeps this rule. Two residual cases follow from a seed account whose e-mail was changed before migration 0003, which BR-29 allowed. (a) A non-seed account has since taken `admin@gmail.com`: the back-fill flags that account, which may have role USER, and the seed admin is then never created. (b) Nobody holds the address: the start creates a second ADMIN with the seed flag, and the former seed account stays an ordinary, unflagged ADMIN. Options as recorded in revision 10: (1) keep the rule as decided; (2) back-fill only an account whose role is ADMIN, so a USER is never flagged; (3) an operator checks the data before migration 0003 and the release notes say so. Resolved by the owner (decision 1, 2026-12-01): option 1, the e-mail criterion, with the first-ADMIN rule withdrawn. Outcomes that follow from decisions 1 and 3: (a) the account holding the seed e-mail at 0003 is flagged whatever its role; (b) if nobody holds the address at 0003, no flag is set, and the next start creates a flagged seed account while any unflagged former seed stays an ordinary ADMIN. The USER case of (a) is part of OI-33. | Section 6.1, steps 2 and 3; section 3.1; ADR-0011 decision 8 (fifth amendment) | None for OI-30. |
| OI-31 | [Closed, owner decision 3, 2026-12-01, revision 11] | Two accounts with the seed flag (OQ-110 a). The partial unique index `ux_users_seed_admin` allows one flagged row, and the seed creation guard (section 6.1, steps 3 and 6) does not create a seed account while a flagged account exists. The back-fill sets at most one flag. The case cannot occur through the seed step or the back-fill. | Section 3.1; section 6.1, steps 2, 3 and 6 | None. |
| OI-32 | [Closed, owner decision 2, 2026-12-01, revision 11; the continue reading is superseded for a non-ADMIN holder by owner rule 1, revision 12] | No ADMIN account at migration 0003 (OQ-109 a). Owner: no flag is set and the start continues. The tie case (OQ-109 b) no longer arises, because the e-mail criterion selects at most one account. The USER case (OQ-109 c) is in OI-33. | Section 6.1, step 2 | None. |
| OI-33 | [Resolved, owner rules 1 and 3, 2026-12-01, revision 12] | The owner's decision 2 says both "no ADMIN at 0003: no flag is set and the service starts" and "the seed e-mail is held by an account without the flag after 0003: the start is refused". They conflict when no ADMIN exists and a USER account holds the seed e-mail. The design refuses the start there (section 6.1, step 3), because the refusal is the explicit rule for an unflagged holder. A related case: an ADMIN exists at 0003 and a USER account holds the seed e-mail; decision 1 flags that USER account (section 6.1, step 2). | Section 6.1, steps 2 and 3 | None. Rule 1 refuses the start for a non-ADMIN holder, with or without a flagged account, and even if no ADMIN exists (OQ-112 answered). Rule 3 flags only an ADMIN holder at migration 0003. |
| OI-34 | [Resolved for non-ADMIN holders, owner rule 1, 2026-12-01, revision 12; the unflagged ADMIN holder case is OI-35] | Scope of the start-up refusal when a flagged account also exists. Decision 2 can be read as refusing whenever an unflagged account holds the seed e-mail after 0003. Step 3 (as OI-29 defined it) refuses only when no flagged account exists; with a flagged account present the start continues, for example when the seed account was renamed and a USER account later took `admin@gmail.com`. | Section 6.1, step 3 | Owner rule 1 (revision 12): option 2 for a non-ADMIN holder, which is refused with or without a flagged account. Option 1 does not apply to that case. An unflagged ADMIN holder with a flagged account present is OI-35. |
| OI-35 | [Resolved by owner, 2026-12-01, revision 13; option 2] Owner rule 2 (2026-12-01): an ADMIN account holding the seed e-mail without the flag is refused when no flagged account exists (OI-29). Owner answer for the sub-case where a flagged account exists and the ADMIN holder is unflagged: the service starts with the flagged account as the seed admin, and the unflagged ADMIN account is not changed. Recorded in REQ-001 BR-53 (scope sub-rule (b)) and AC-122 (Approved by owner, 2026-12-01). | Section 6.1, step 3 (refusal rule 2 for the no-flag case; start continues for the flagged case); ADR-0011 sixth amendment (rule 2) and seventh amendment | None. The branch is coded as option 2 and tested (implementation plan group 2.7, revision 13, test (m)). |
| OI-36 (architect, revision 14; resolved in revision 15) | [Resolved, owner answer to OQ-115, 2026-12-01, round 36; recorded by the BA in REQ-001 BR-70 and AC-125] | An ADMIN who changes the ADMIN's own e-mail to `admin@gmail.com`, including the seed admin, is refused with 409 `EMAIL_ALREADY_REGISTERED`, as for other accounts; nothing is changed. The same-address reading (a request that sends the address the account already holds, differing only in letter case or in leading or trailing spaces, is 200 with no change) is also the owner's answer (BR-70 exception) | Section 5.4 (seed e-mail bullet); OpenAPI 1.5.1 PATCH description | None. The developer codes the 409 for every caller allowed to change the e-mail, with no special case for the ADMIN's own account |
| OI-37 (architect, revision 15) | [Open] | Same-address request: the owner's words are "the request is not a change ... 200 with no change". The design reads "no change" as the e-mail only: the other valid fields of the same request are applied, as for any equal stored value (section 5.4). The duplicate-with-another-account case (ADR-0010 decision 2) changes nothing in the whole request, so the two readings differ. The owner is asked which reading applies | Section 5.4 (same-address test); OpenAPI 1.5.1 PATCH description | No. The design reading is coded and test (h) of group 2.10 asserts it; if the owner answers otherwise, the change is one rule in `update_user` and one test |
| OI-38 (architect, revision 15; resolved in revision 16) | [Resolved by owner, 2026-12-02, round 38; REQ-001 BR-71 and AC-126] | The seed admin's own role change to USER is refused with 403 `ACCESS_DENIED` whatever e-mail the seed admin holds. The e-mail qualifier is removed, so the refusal holds after a rename. BR-28 and AC-86 already refuse every ADMIN's own role change with 403 | Section 5.4 (seed admin own-role bullet); section 2.1 (own role row, OI-6) | No. Test (m) in group 2.5 is unconditional (revision 16) |

### 9.3 Non-blocking open questions that affect this design

| OQ | Affects | Design position |
|----|---------|-----------------|
| OQ-006 | Email format and case rule | Format in 3.3; NOCASE index |
| OQ-008 | Phone format | E.164 (OI-12) |
| OQ-009 | Address | Removed from the user requirements (owner answer). Column dropped by migration 0002 |
| OQ-010 | Name characters and length | 1 to 100 (OI-12) |
| OQ-014 | Counter reset rules | Reset on success and on unblock (owner Q8, OI-9) |
| OQ-020 | Admin initial password, password recovery, system-set fields in requests | OI-15; password recovery out of scope. OQ-020c decided by owner: unknown fields ignored in every body (section 3.4, OI-16) |
| OQ-021 | Deletion | ADMIN hard delete, section 5.9 (ADR-0011, owner Q6) |
| OQ-023 | Audit trail and `updated_at` | `updated_at` kept internally; no audit table, also for deletions |
| OQ-024 | Seed recovery | OI-17 |
| OQ-025 | Protected storage confirmation | ADR-0004 (proposed) |
| OQ-029 | Date of birth upper bound and time zone | OI-13 |
| OQ-033 | Password change without re-authentication | Owner: no re-authentication. No token is ended by the change (ADR-0016; OI-3) |
| OQ-034 | Login response details | `accessToken`, `tokenType`, `expiresIn` only (5.2) |
| OQ-035 | Login error distinction | Same 401 for all login failures (5.2) |
| OQ-036 | Logout, refresh, token expiry | Answered 2026-12-14: local sign-out only; no refresh; no revocation; lifetime 8 hours (OI-8, ADR-0016) |
| OQ-077 | Consequences of ADR-0010 (support path) | Open for the owner; no design change (ADR-0010) |
| OQ-078 | Deletion: self, last admin, data of the deleted account, hard or soft | (a) self-delete refused, 400 since revision 8 (Q6, ADR-0011 second amendment). (b) answered by the owner 2026-12-01: the last-other-active-ADMIN rule does not apply to deletion; ADMIN accounts are deleted only by the seed admin (ADR-0011 amended; section 5.9). (c) data of other services stays stale (ADR-0011 decision 6, unchanged). (d) hard delete |
| OQ-094 | ADMIN path for a registrant who cannot log in (BR-56, AC-94) | Architect part answered by ADR-0012 (owner Q1 to Q8): endpoint `POST /api/v1/user-lookups`, full admin view, not-found 404. The BA owns closing OQ-094 and the status of BR-56 and AC-94 |
| OQ-096 (a), (b) | Gaps in the ADMIN lookup (BR-56 to BR-62): the answer for a blank or malformed e-mail; logging of refused lookups | Answered by the owner, 2026-12-01. (a) A string that cannot be an e-mail address gets 404 `USER_NOT_FOUND`; only a missing, null or non-string `email` gets 400 (section 5.10; ADR-0012 decision 6, amended; OpenAPI 1.2.2). (b) The general request line is kept for every lookup request; the outcome line is not written for refused USER and anonymous requests (sections 5.10, 9.4). Open for the BA: (c), the BR-52 wording. This design treats a whitespace-only value as blank (404); the whitespace reading is an ASSUMPTION in BR-58 for the BA to confirm |
| OQ-100 | Seed flag after recreation (BR-20, BR-53) | Answered, owner decision 1, 2026-12-01 (revision 10): the seed step sets the flag whenever it creates the seed account, at any start, including a start after migration 0003 that re-creates a deleted seed account. The back-fill onto an existing account runs only in the migration 0003 start. The tension recorded in round 24 is closed. Sections 3.1, 6.1 |
| OQ-105 | Failed-login counter of the seed admin, and other limits (BR-25, BR-67) | Answered, owner decision 2, 2026-12-01 (revision 10). (a) The counter counts wrong-password attempts against the seed admin and is visible to ADMIN; the seed admin is never BLOCKED. (b) The owner named no further limit, so the design adds none (no rate limit in the MVP, OQ-045). The owner is asked to confirm (b). Sections 4, 5.2, 6.2, 9.4 |
| OQ-106 | Letter case in the stored-value check (AC-120) | Answered, owner decision 3, 2026-12-01 (revision 10): for the e-mail field, a value that differs from the stored one only in letter case is a stored value (200, no change). Section 5.4 |
| OQ-107 | Setting named by the start-up refusal (AC-121) | Answered, owner decision 4, 2026-12-01 (revision 10): the refusal names only the setting `SEED_ADMIN_PASSWORD`, never its value. No seed e-mail setting exists (BR-19). Section 6.1, step 3 |
| OQ-108 | Back-fill of the seed flag at migration 0003 (which account) | Superseded, owner decision 1, 2026-12-01 (revision 11): the back-fill matches the seed e-mail `admin@gmail.com`, as in BR-19. The round 27 first-ADMIN-by-creation-date rule is withdrawn. Sections 3.1, 6.1 step 2 |
| OQ-109 | No ADMIN account at migration 0003 | Answered, owner decision 2, 2026-12-01 (revision 11): no flag is set and the start continues (section 6.1, step 2). The tie case no longer arises (OI-32). The USER-holder case is refused by owner rule 1 (revision 12; OQ-112 answered; OI-33 resolved). |
| OQ-110 | Two seed flags and the seed login | Answered, owner decision 3, 2026-12-01 (revision 11): the seed step does not create the seed account while any flagged account exists, and creates it only when no flagged account exists and no account holds the seed e-mail (section 6.1, steps 3 and 6). Two flags cannot occur (OI-31). (b), the seed login of a flagged account whose e-mail is not `admin@gmail.com`, is answered by owner rule 4 (2026-12-01, revision 12): the flagged account logs in with its own current e-mail and the seed login, whatever that e-mail (section 6.1, consequences). BA to record |
| OQ-112 | Conflict between the OQ-109 answer and the OI-34 answer when a flagged ADMIN exists and a USER account holds the seed e-mail | Answered, owner rule 1, 2026-12-01 (revision 12): the start is refused whenever an account holding the seed e-mail is not an ADMIN, with or without a flagged account, and even if no ADMIN exists. The OI-34 reading that let such a start continue is not kept for non-ADMIN holders. Section 6.1, step 3; ADR-0011 sixth amendment |

### 9.4 Security notes for the owner (not rules)

- **Account enumeration by registration.** Resolved by ADR-0010 (owner Q5): the duplicate response is the success response, with no account written. Residual: a registrant who cannot log in gets no signal, and the support path is not defined (ADR-0010 consequences). Seed e-mail (revision 14): `admin@gmail.com` gets 409 whatever the holder state, so the response does not show who holds it. The address is fixed and public (BR-19), so anyone can learn that it is refused. That reveals nothing about other accounts.
- **Account enumeration by email change.** Resolved by ADR-0010: a duplicate e-mail gets 200 with the stored record. The caller learns only their own address.
- **Lockout as denial of service.** Three wrong passwords block anyone's account (BR-35). This is by requirement; it can be used to lock out a known user. Rate limiting is out of scope (OQ-036).
- **Brute force across accounts.** Attempts with unknown emails are not counted and there is no rate limit. Owner to decide whether a rate limit is needed before release.
- **Password change without re-authentication (OQ-033).** A stolen token can change the password. A stolen token stays valid until expiry after a password change, reset or sign-out (ADR-0016, accepted by the owner 2026-12-14).
- **Admin deletion.** An ADMIN can delete any USER account and cannot delete themselves (400 since revision 8). Only the seed admin can delete another ADMIN account (owner decision 2026-12-01). The last-other-active-ADMIN rule does not apply to deletion, so the seed admin can delete every other ADMIN. The deletion is not audited (OQ-023). Owner to decide whether an audit record is needed before release.
- **Control of other ADMIN accounts (revision 8 and 9, owner decisions 2026-12-01).** Only the seed admin can block, unblock, promote, demote or delete another ADMIN account, change its profile fields, or reset its password (OI-26 (b) resolved). The seed admin cannot be blocked through the API (revision 9). A non-seed ADMIN can still change its own profile and password, and can still act on USER accounts. The residual exposure of the lockout on the seed admin is OI-28 (open).
- **Seed admin lockout (revision 10, OI-28 resolved).** The seed admin is never BLOCKED by BR-35 (BR-67). A wrong password is counted and visible to ADMIN, with no lock and no rate limit (OQ-045, OQ-105 b). So the seed password can be tried without limit by anyone who can reach the login endpoint. The owner accepted the lockout exemption on 2026-12-01; the owner is asked to accept this residual risk before release.
- **ADMIN exact e-mail lookup (ADR-0012).** For an exact e-mail, the lookup returns the full admin view of the account, which is personal data (Q4). Logs keep the ADMIN's ID, the outcome and the request ID only, never the e-mail or the response (Q6). There is no rate limit (Q8): a stolen ADMIN token can test addresses. The owner accepts this and revisits it before release. The 200 response carries `Cache-Control: no-store` (owner decision Q9, 2026-12-01), so that no HTTP cache stores the personal data.
- **Access log for lookups (owner answer OQ-096 b, 2026-12-01).** The general request line (method, route, status, request ID and duration; never the e-mail or a body) is written for every lookup request, including refused ones. The lookup outcome line is not written for a refused USER or anonymous request (401, 403). An ADMIN request refused with 400 or 415 gets the outcome `refused`. Owner to note: refused USER attempts are therefore visible only in the general request line, which carries no caller ID.
- **Seed e-mail reservation (revision 14; REQ-001 BR-68 to BR-70).** The refusal is the same whether or not an account holds `admin@gmail.com`, so it is not an existence test. The cost is that no registrant or account holder can use that address, and that the only way to free it is a change of the reservation rule. Owner to accept this trade-off.
- **Seed e-mail, own account and same address (revision 15; REQ-001 BR-70, AC-125).** The ADMIN own-account case is 409, as for any caller. The same-address answer (200, no change) reveals only the caller's own stored address, so it adds no enumeration risk. Open for the owner: OI-37 (other fields of a same-address request). OI-38 (the BR-71 rule after a rename) is resolved in revision 16.
- **Seed admin cannot demote itself (revision 15, amended revisions 16 and 17; REQ-001 BR-71, AC-126).** The refusal is the existing BR-28 rule with its error code and reason named. Reason: there is only one seed account, and it is always the seed admin (BR-53), so it cannot lower its own role to USER. It keeps the seed admin ADMIN, so the flagged account stays an ADMIN and the seed start finds it by its flag (section 6.1; BR-53). No new exposure is added.

---

## 10. Handoff notes for the developer

- Implement against the OpenAPI file. Any difference between code and the file is a bug in one of them, and the architect must resolve it.
- Do not add endpoints, fields or status codes that are not in the OpenAPI file.
- Test cases come from the AC IDs in REQ-001; the QA analyst maps them to test cases.
- Keep write transactions as described in section 4.
- The developer must not log passwords, tokens or emails.

### 10.1 Changes the developer must implement for revision 2

The contract (OpenAPI file) and the design are updated, and all revision 2 decisions are accepted by the owner. The code does not match them yet.

1. Start-up (section 6.1, in the order given there, and section 8): no default for `APP_ENV`; read and check the seed variables only when the seed admin account does not exist; then `admin!1` only when `APP_ENV` is exactly `development` and `SEED_ADMIN_PASSWORD` is unset, otherwise refuse to start (no account is created). Add `SEED_ADMIN_FIRST_NAME`, `SEED_ADMIN_LAST_NAME`, `SEED_ADMIN_DATE_OF_BIRTH` with defaults `Admin`, `Admin`, `1980-01-01`, validated with section 3.3 rules. Replace the placeholder seed profile (`System`, `Administrator`, `1990-01-01`).
2. Routing (section 5.8): `me` is reserved and never matches `{userId}`; `PATCH /users/me` returns 405 with `Allow: GET, HEAD`; `/users/me/password` returns 404 `NOT_FOUND`.
3. Malformed `userId` returns 404 `USER_NOT_FOUND` for every role, after authentication and before the ownership check (section 2.2, step 2). This replaces the current 403 for USER and 404 for ADMIN.
4. Unmatched requests (overview 3.5): unknown path returns 404 `NOT_FOUND`; undefined method on a known path returns 405 `METHOD_NOT_ALLOWED` with a correct `Allow` header; `OPTIONS` returns 405; `HEAD` on GET has no body. All error bodies are JSON in the contract format, including framework-generated ones.
5. Unknown fields (section 3.4): remove the rejection in login and password change; ignore unknown fields in every body.
6. Empty update: `NO_UPDATABLE_FIELD` on field `body` (section 5.4). This is the current behaviour; it is now documented.
7. Phone validation: no code change expected (section 3.3 now matches the pattern); verify with a test for a leading zero.
8. Web layer: Flask on Waitress, as accepted in ADR-0005 (2026-11-11). Add the dependencies and pin them; the HTTP stack change is part of the developer's work.
9. Update `services/user-service/README.md` (Open issues 2, 3, 4, 5, 6, 7, 9 and the "Run locally" quick check). The README must state that `SEED_ADMIN_PASSWORD` is needed only when the seed account does not yet exist.

### 10.2 Changes the developer must implement for revision 3

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), section 2. In short:
1. Address removal: column, migration `0002_drop_address.sql`, the schema, views, validation and tests.
2. Special characters: the new `_is_special` rule (section 3.3).
3. Duplicate e-mail: 201 (self-registration) and 200 (e-mail change) with no change; 409 only for ADMIN creation (section 5.1, 5.4).
4. Password change: no token is ended by a password change or a reset (ADR-0016; section 5.5). Do not keep or delete token rows for these events.
5. Last-admin guard on block and demotion (section 5.4).
6. `DELETE /api/v1/users/{userId}` with the guards and check order of section 5.9.
7. The counter reset on unblock stays as it is (section 5.4, OI-9).

### 10.3 Changes the developer must implement for revision 4

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), group 2.9. In short:
1. Route `POST /api/v1/user-lookups` (OpenAPI 1.2.0, `lookUpUserByEmail`): exact, case-insensitive match with `COLLATE NOCASE` and a bound parameter; response is the admin view; check order of section 5.10.
2. Other methods on the path return 405 with `Allow: POST`.
3. Logs record the ADMIN ID, the outcome and the request ID only. The e-mail and the response are never logged.

### 10.4 Changes the developer must implement for revision 5

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), group 2.9. In short:
1. The 200 response of `POST /api/v1/user-lookups` carries `Cache-Control: no-store` (OpenAPI 1.2.1, Q9). The 404, 400, 401, 403 and 415 responses do not need it.
2. Add a test that checks the header on the 200 response.
3. No other change. The last-admin guard (section 5.4, 5.9) is implemented as it is (OI-22 resolved).

### 10.5 Changes the developer must implement for revision 6

No code change is needed. The code already follows revision 6 (checked 2026-12-01 in `app/lookups.py` and `app/routes.py`). The tests of group 2.9 must check it:
1. For an ADMIN, a string `email` that is blank, whitespace-only, partial, malformed or longer than 254 characters after trimming gets 404 `USER_NOT_FOUND`, with the same body as an unregistered address (except `requestId`). A missing, null or non-string `email` gets 400 `VALIDATION_FAILED`.
2. The lookup outcome line is written for an ADMIN request, including a 400 or 415 refusal (outcome `refused`). It is not written for a USER or anonymous refusal. The general request line is written for every lookup request.

### 10.6 Changes the developer must implement for revision 7

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), group 2.7. OI-25 is confirmed (2026-12-01, revision 8). In short:
1. `DELETE`: remove the last-other-active-ADMIN count from the delete path (section 5.9). Keep it for block and demotion (section 5.4).
2. `DELETE`: add the seed-admin rule (step 6, section 5.9). The caller's `is_seed_admin` and the target's role are read inside the `BEGIN IMMEDIATE` transaction.
3. Migration `0003_seed_admin_flag.sql` (section 3.1), and the seed insert sets `is_seed_admin` to 1 (section 6.1, step 6). No API path reads or writes the flag.
4. Tests: non-seed ADMIN deleting an ADMIN 403; seed deleting an ADMIN 200; seed deleting the last other ADMIN 200; self-delete 400 (revision 8; was 403); USER target deleted by any ADMIN 200.

### 10.7 Changes the developer must implement for revision 8

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), groups 2.5 and 2.7. Migration 0003 and the seed flag come first, because the seed-admin rules depend on them. In short:
1. `PATCH` (section 5.4): for an ADMIN target, a caller that is not the seed admin and changes `accountStatus` or `role` gets 403 `ACCESS_DENIED`, and nothing in the request is applied. A stored value sent again is not a change. The check reads the caller's `is_seed_admin` and the target's stored role inside the write transaction.
2. `DELETE` (section 5.9): self-delete returns 400 `VALIDATION_FAILED` with detail `VALUE_NOT_ALLOWED` on field `userId`. The 403 for a non-seed ADMIN deleting an ADMIN is unchanged.
3. Seed (section 6.1, step 3): the existence check uses the flag; the back-fill sets the flag on the seed-created account when no flag exists and the seed e-mail matches; no seed setting is read when a flagged account exists.
4. Tests: the list in the implementation plan, group 2.5 (non-seed ADMIN cannot block, unblock, promote or demote another ADMIN, 403; the seed admin can; a USER target is unchanged for any ADMIN; self-delete 400), group 2.7 (seed flag check on start, back-fill, no second flagged row, flag never in a response).
5. The developer does not implement OI-26 (e) (the stale-caller rule) until the owner confirms its wording.

### 10.8 Changes the developer must implement for revision 9

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), groups 2.5 and 2.7 (revision 9). In short:
1. `PATCH` (section 5.4): a request that sets `accountStatus` to BLOCKED for the seed admin (`is_seed_admin` = 1) gets 403 `ACCESS_DENIED` from any caller, with nothing applied.
2. `PATCH` and `PUT` password (sections 5.4, 5.5): for an ADMIN target, a caller that is another ADMIN gets 403 `ACCESS_DENIED` for a differing `accountStatus`, `role` or profile field, and for any forced password reset. A stored value sent again is accepted with no change (200). Nothing in a refused request is applied.
3. Shared admin-write check (section 5.4, steps 1 to 5) for `PATCH`, `PUT` password, `DELETE` and `POST /api/v1/users` with an ADMIN token: inside the `BEGIN IMMEDIATE` transaction, a caller blocked during the request gets 401 `AUTHENTICATION_FAILED` if another ACTIVE ADMIN exists, otherwise 403 `ACCESS_DENIED`; nothing is written. The existing implementation is checked against these steps; no change in behaviour is expected.
4. Seed (section 6.1, step 2): the back-fill of `is_seed_admin` runs only in the start that applies migration 0003, in the same transaction as that migration. A later start never back-fills.
5. Do not implement OI-28 (lockout of the seed admin) or OI-29 (residual seed case) until the owner answers. OI-27 (profile equal-value reading): implement the reading in section 5.4 and keep it in one predicate, so that a change of answer is one edit.

### 10.9 Changes the developer must implement for revision 10

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), group 2.7 (revision 10). In short:
1. Seed flag (section 6.1, step 6): the seed insert sets `is_seed_admin` = 1 at every start that creates the account, including a start after migration 0003. The back-fill (step 2) stays in the migration 0003 transaction and flags only an account without a flag.
2. Start-up refusal (section 6.1, step 3): when no flagged account exists and an unflagged account holds the seed e-mail, refuse to start before the seed password is read. The message names only `SEED_ADMIN_PASSWORD`. Step 6 applies the same refusal under the write lock. The current refusal in `app/seed.py` names no setting and runs after the password step; it changes.
3. Lockout (section 4, rule 4; section 5.2, step 4): the seed admin's counter counts wrong passwords and never sets BLOCKED. The `is_seed_admin = 0` condition is in the statement. Tests: the seed admin with three wrong passwords gets 401 each time, the status stays ACTIVE, the counter is visible to ADMIN, and a correct password gives 200.
4. E-mail stored-value comparison (section 5.4): for an ADMIN target, a letter-case-only difference from the stored e-mail is a stored value (200, no change); any other difference gets 403 for a non-seed ADMIN.
5. Do not implement a change for OI-30 until the owner answers. The code follows decision 1 as written.

### 10.10 Changes the developer must implement for revision 11

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), group 2.7 (revision 11). In short:
1. Back-fill (section 6.1, step 2): in the migration 0003 transaction only, the account with the seed e-mail (case-insensitive) and no flag gets the flag. No flag is set when no ADMIN account exists at that point; the start continues. Revision 12 changes the non-ADMIN holder case (refused, rule 1) and the flag rule (ADMIN holder only, rule 3); see section 10.11.
2. Seed creation guard (section 6.1, steps 3 and 6): create the seed account only when no account has the flag and no account holds the seed e-mail. Check it again under the write lock.
3. Do not write the tests for OI-33 or OI-34 until the owner answers.

### 10.11 Changes the developer must implement for revision 12

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), group 2.7 (revision 12). In short:
1. Start-up order (section 6.1, step 3): first, refuse when an account holds the seed e-mail (case-insensitive) and its role is not ADMIN, with or without a flagged account, even if no ADMIN exists. Second, when a flagged account exists, skip steps 4 to 6, except the open case of OI-35. Third, when no flagged account exists, refuse when an unflagged ADMIN account holds the seed e-mail. Otherwise run the creation guard. The refusal message names only `SEED_ADMIN_PASSWORD`.
2. Back-fill (section 6.1, step 2): flag only the account whose e-mail is the seed e-mail, whose role is ADMIN and which has no flag. The revision 11 precondition on the existence of an ADMIN account is not a separate check; with no holder nothing is flagged.
3. Seed insert (section 6.1, step 6): repeat the checks of step 3 under the write lock. The insert never creates a second flagged row.
4. Login: no change to the login path. The flagged account logs in by its current e-mail with its stored password (section 6.1, consequences). Do not compare `SEED_ADMIN_PASSWORD` with the stored password, and do not match the login on `admin@gmail.com`.
5. OI-35 (resolved by the owner, 2026-12-01, option 2): when a flagged account exists and an unflagged ADMIN account holds the seed e-mail, do not refuse. Skip steps 4 to 6, start with the flagged account as the seed admin, and change nothing on the unflagged account (no flag, no field). Test (m) in group 2.7 of the implementation plan (revision 13) is required.
6. Tests: the revision 12 list in group 2.7 of the implementation plan (`tests/unit/test_seed.py`, and the login test in `tests/api/test_sessions.py`).

### 10.12 Changes the developer must implement for revision 14

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), group 2.10. In short:
1. Self-registration (section 5.1): an e-mail equal to `admin@gmail.com` after trimming and case-insensitive comparison gets 409 `EMAIL_ALREADY_REGISTERED`, before hashing, with no write. Coded in `app/accounts.py` (`create_user`); tests listed in group 2.10.
2. Admin creation (section 5.1): the same 409 for an ADMIN caller, role USER or ADMIN. The check runs in the write transaction, after the shared admin-write check and before the insert, and it applies whether or not an account holds the address. Not coded yet.
3. E-mail change (section 5.4): a change of the stored e-mail to the seed e-mail gets 409, after the seed-only rules and before the last-admin count, inside the write transaction. Nothing in the request is applied. A request that sends the address the target already holds is not a change. Not coded yet.
4. Tests: the PATCH tests that send the seed e-mail and expect 200 (`tests/api/test_users_update.py`, tests at lines 100 to 147) must follow the owner rule. They are not weakened; they change to the 409 rule. The ADMIN own-account case is written as a test (OI-36 resolved in revision 15; the test is no longer conditional).

### 10.13 Changes the developer must implement for revision 15

The file-by-file list is in [../implementation-plan.md](../implementation-plan.md), groups 2.5 and 2.10 (revision 15). In short:
1. Seed admin's own role (section 5.4, BR-71, AC-126): a `PATCH` by the seed admin that sets its own `role` to USER gets 403 `ACCESS_DENIED` whatever its stored e-mail (revision 16), and nothing in the request is applied. Check it in the seed-only block of `update_user`, before the e-mail rules and the last-admin count (group 2.5).
2. Same-address test (section 5.4, seed e-mail bullet): compare the trimmed request e-mail with the stored e-mail, ASCII case-insensitively. When they are equal, there is no 409 and no e-mail write. Only then run the seed 409 check for a differing value. Use one predicate for this comparison.
3. The ADMIN own-account case gets 409 like any other caller. Do not add a special case.
4. Tests: group 2.5 (revision 15 items (k) to (m)) and group 2.10 (rule 3; tests (f), (h) and (k)). No test of these groups is marked as depending on an open item except OI-37 (test (h), design reading). Test (m) no longer depends on OI-38, which is resolved in revision 16.

### 10.14 Changes the developer must implement for revision 16

1. Seed admin's own role (section 5.4, BR-71, AC-126): remove the stored-e-mail condition from the seed-only own-role check in `update_user`. The check identifies the seed admin by `is_seed_admin` = 1. A request by that account that sets its own `role` to USER gets 403 `ACCESS_DENIED` with nothing applied, whatever the stored e-mail, including `admin@gmail.com` and any other address after a change. The stored-value reading of section 5.4 still applies (a stored `role` sent again gets 200).
2. Tests: group 2.5 tests (k) and (m) have no e-mail condition. No other test of revision 16 is new. No endpoint, schema, status code or error code changes.

## 11. Document history

| Revision | Date | Change | Basis | Status |
|----------|------|--------|-------|--------|
| 1 | 2026-11-11 | Design accepted by the owner: sections 1 to 10 as then written. | Owner acceptance; ADR-0002, ADR-0003, ADR-0004 | Accepted |
| 2 | 2026-11-11 | See the list below. | Owner decisions on APP_ENV and the seed profile (section 6.1); owner-approved error codes (overview 3.5); code review findings in `services/user-service/README.md`, Open issues 2 to 6 and 9; owner decisions on ADR-0005, unknown fields, malformed IDs and the seed password requirement | All revision 2 decisions accepted by the owner (2026-11-11); BA confirmation of BR-24 scope pending |
| 3 | 2026-12-01 | See the list below. | Owner decisions Q4 to Q8 (2026-12-01); ADR-0009, ADR-0010, ADR-0011; amendment proposal `user-service-amendments.md` (items 1, 3, 4 approved; item 2 reversed by Q8) | Accepted by owner (2026-12-01); BA to update REQ-001 to match (BR-52 to BR-55, AC-80 to AC-92) |
| 4 | 2026-12-01 | See the list below. | ADR-0012 (owner decisions Q1 to Q8, 2026-12-01); REQ-001 BR-56 and AC-94 (Proposed in REQ-001; BA to record the approval) | Accepted by owner (2026-12-01) |
| 5 | 2026-12-01 | See the list below. | Owner decisions of 2026-12-01: Q9 (`Cache-Control: no-store` on the lookup 200, yes) and the OI-22 reading (last-admin guard); OI-ID collision fixed for the lookup item | Accepted by owner (2026-12-01) |
| 6 | 2026-12-01 | See the list below. | Owner answers to OQ-096 (a) and (b), 2026-12-01: lookup validation split (404 for a string that cannot be an e-mail; 400 only for a missing, null or non-string value) and the access-log rule; ADR-0012 decision 6 amended; OpenAPI 1.2.2 | Owner answer (2026-12-01) |
| 7 | 2026-12-01 | See the list below. | Owner decision of 2026-12-01 on admin deletion: only the seed admin may delete another ADMIN account; the last-other-active-ADMIN rule does not apply to deletion; OQ-078 (b) answered. ADR-0011 amended; OpenAPI 1.3.0 | Accepted by owner (2026-12-01) for the rule. The seed-admin identification mechanism (OI-25) is proposed, owner to confirm |
| 8 | 2026-12-01 | See the list below. | Owner decisions of 2026-12-01: seed-only block, unblock, promote, demote and delete of an ADMIN target; self-delete 400; OI-25 confirmed (flag, existence check by flag, back-fill rule); ADR-0011 second amendment; OpenAPI 1.4.0 | Owner decisions (2026-12-01). Open points for the owner: OI-26 |
| 9 | 2026-12-01 | See the list below. | Owner decisions 1 to 6 of 2026-12-01 on OI-26: seed admin cannot be blocked; another ADMIN may not change the profile or reset the password of an ADMIN account; stored-value reading; back-fill only in the migration 0003 start; self-delete 400 confirmed; stale-caller rule as the shared admin-write check. ADR-0011 third amendment; OpenAPI 1.4.1 (text only) | Owner decisions (2026-12-01). Open points for the owner: OI-27, OI-28, OI-29 |
| 10 | 2026-12-01 | See the list below. | Owner answers of 2026-12-01 on the seed admin: flag set at creation at any start and back-fill only in the migration 0003 start (decision 1, OQ-100); no lockout of the seed admin, counter counted and visible (decision 2, OQ-105, OI-28); letter-case rule for the e-mail stored-value comparison (decision 3, OQ-106, OI-27); start-up refusal naming only `SEED_ADMIN_PASSWORD` (decision 4, OQ-107, OI-29). ADR-0011 fourth amendment (decision 8 lines); OpenAPI 1.4.1 (one description line, no schema change) | Owner answers (2026-12-01). Open points for the owner: OI-30 |
| 11 | 2026-12-01 | See the list below. | Owner answers of 2026-12-01 on the seed flag back-fill: back-fill by the seed e-mail at migration 0003, same transaction, only in that start (decision 1; OQ-108 superseded; OI-30 resolved); no flag and the start continues when no ADMIN account exists at 0003 (decision 2; OQ-109 answered; OI-32 closed); seed creation guard: no flagged account and no seed-e-mail holder (decision 3; OQ-110 answered; OI-31 closed). ADR-0011 fifth amendment (decision 8 lines only); OpenAPI 1.4.1 (no change) | Owner answers (2026-12-01). Open points for the owner: OI-33, OI-34 |
| 12 | 2026-12-01 | See the list below. | Owner final rules 1 to 5 of 2026-12-01 on the seed admin start-up path and the back-fill: refusal of a non-ADMIN holder of the seed e-mail, with or without a flagged account and even if no ADMIN exists (rule 1; OQ-112 answered; OI-33 and OI-34 resolved for that case); unflagged ADMIN holder with a flagged account present (rule 2; OI-35 open); back-fill to an ADMIN holder only (rule 3); flagged account logs in with the seed login by its own e-mail (rule 4; OQ-110 b answered); no second flagged row (rule 5). ADR-0011 sixth amendment (decision 8 lines, and the no-ADMIN case of the fifth amendment); OpenAPI 1.4.1 (no change) | Owner final rules (2026-12-01). Open points for the owner: OI-35 |
| 13 | 2026-12-01 | See the list below. | Owner answer on OI-35 of 2026-12-01 (option 2): a flagged account exists and an unflagged ADMIN account holds the seed e-mail; the service starts with the flagged account as the seed admin and the unflagged account is not changed (AC-122 in REQ-001; OI-35 resolved; section 6.1 step 3, 9.2, 10.11). Derived reading, not a new rule: the migration commits before the step 3 checks, so a refused start keeps the schema change and changes no account (section 6.1 step 2). ADR-0011 seventh amendment (decision 8 lines); OpenAPI 1.4.1 (no change) | Owner answer (2026-12-01). Open points for the owner: none |
| 14 | 2026-12-01 | See the list below. | Owner exception of 2026-12-01 for the seed e-mail `admin@gmail.com`: refused with 409 `EMAIL_ALREADY_REGISTERED`, nothing stored or changed, on self-registration (BR-68, AC-123), admin creation (BR-69, AC-124) and e-mail change by a USER for the own account or by an ADMIN for another user (BR-70, AC-125). ADR-0010 decision 1 amended in place (2026-12-01). OpenAPI 1.5.0. OQ-115 (ADMIN own account) is still open in REQ-001; the orchestrator's statement that it is answered is recorded as OI-36 | Owner decision (2026-12-01). Open points for the owner and the BA: OI-36 (OQ-115) |
| 15 | 2026-12-01 | See the list below. | Owner answers of 2026-12-01 on the seed e-mail (REQ-001 BR-70 and AC-125, round 36): an ADMIN's change of the ADMIN's own e-mail to `admin@gmail.com` gets 409 (OQ-115 closed; OI-36 resolved); the same address, differing only in letter case or in leading or trailing spaces, is no change and gets 200 (checked before the seed refusal). Owner decision on the seed admin's own role (REQ-001 BR-71 and AC-126, round 37): the seed admin cannot lower its own role to USER while it holds `admin@gmail.com` (403 `ACCESS_DENIED`). ADR-0010 decision 1 amended in place (one sentence, 2026-12-01); OpenAPI 1.5.1 (text only) | Owner answers (2026-12-01). Open points for the owner: OI-37 (other fields of a same-address request), OI-38 (the BR-71 qualifier after a rename) |
| 16 | 2026-12-02 | See the list below. | Owner answer of 2026-12-02 on the seed admin's own role (REQ-001 BR-71 and AC-126, round 38): the seed admin's own role change to USER is refused with 403 `ACCESS_DENIED` whatever e-mail its account holds; the e-mail condition of revision 15 is removed (sections 5.4, 7, 9.2 OI-38, 9.4, 10.13; section 10.14 added). OpenAPI 1.5.2 (text only). The reason clause is the owner's BR-53 rule 1 wording. | Owner answer (2026-12-02, round 38). Open points for the owner: OI-37 only. BA note: the BR-53 rule 1 reason describes a non-holder, which does not match a renamed seed admin (see the handoff report) |
| 17 | 2026-12-04 | See the list below. | Owner reason of 2026-12-04 for the seed admin's own-role refusal (REQ-001 BR-71, AC-126): "there is only one seed account, and it is always the seed admin (BR-53), so it cannot lower its own role to USER" (owner reason with conclusion, 2026-12-04; the conclusion is part of the reason text). Replaces the BR-53 rule 1 reason of revision 16 in section 5.4; the same sentence is added to section 9.4. Behaviour unchanged (403 `ACCESS_DENIED`, nothing changed). OpenAPI 1.5.3 (text only) | Owner reason (2026-12-04). Open points for the owner: OI-37 only |
| 18 | 2026-12-14 | See the list below. | ADR-0016 (no token revocation; tokens end by expiry; local sign-out only; Q1 option A for a BLOCKED account; lifetime 8 hours confirmed by the owner). Rows 3, 15, 16 and 17 are kept as records | Owner approval (2026-12-14). Open points for the architect: none. BA to update OQ-036 and OQ-038 (ADR-0016 follow-up) |

Revision 2 changes:
- **Error codes (accepted by owner, applied):** `NOT_FOUND` (unknown path) and `METHOD_NOT_ALLOWED` (undefined method) added to `Error.code` in the OpenAPI file and to the list in overview 3.5. Sections 5.6 and 5.8 document the behaviour.
- **APP_ENV and seed password (accepted by owner, applied):** section 6.1 and section 8. `admin!1` only when `APP_ENV` is exactly `development` and no password is set; otherwise `SEED_ADMIN_PASSWORD` is required, but only when the seed admin account is created (owner decision, 2026-11-11). The start-up checks are in the order given in section 6.1. OI-20 (required at every start) is removed: the owner chose the narrower rule.
- **Seed profile (accepted by owner, applied):** `Admin`, `Admin`, `1980-01-01`, overridable by `SEED_ADMIN_FIRST_NAME`, `SEED_ADMIN_LAST_NAME` and `SEED_ADMIN_DATE_OF_BIRTH`. Section 6.1 and section 8. Configuration table adds `HOST`, `LOG_LEVEL` and the new variables (section 8).
- **Unknown fields (accepted by owner, section 3.4, OQ-020c):** ignored in every request body, including login and password change. Overview 3.2 and the OpenAPI body schemas are changed to match.
- **Phone number (text aligned with the code and the OpenAPI pattern, no behaviour change):** section 3.3 now requires a first digit from 1 to 9 after the plus sign.
- **Malformed user ID (accepted by owner, OI-19):** 404 `USER_NOT_FOUND` for every role, checked before the ownership rule (sections 2.2, 5.3, 5.8). `PATCH /users/me` returns 405 with `Allow: GET, HEAD`; `/users/me/password` returns 404 `NOT_FOUND`. BA to confirm BR-24 scope.
- **Empty update field (resolves README open issue 6):** `NO_UPDATABLE_FIELD` on field `body` (section 5.4).
- **Web layer:** ADR-0005 accepted by owner (Flask on Waitress). This design does not change the HTTP stack; no behaviour in sections 2 to 6 depends on it.
- **Open items:** OI-19 added and accepted by owner. OI-16 accepted by owner. OI-20 added during revision 2 and then removed on the owner's decision (seed password required only at creation).
- **Not changed:** REQ-001 and its acceptance criteria. Requirements are the BA's; the items above that differ from REQ-001 wording are listed in section 9.2 for the BA.

Revision 3 changes (owner decisions of 2026-12-01):
- **Admin deletion (Q6, Q7; ADR-0011):** new section 5.9, `DELETE /api/v1/users/{userId}`, 200 with a JSON body. Section 1.1, 1.2, 2.1, 2.2, 6.1, 6.3 and 7 updated.
- **Duplicate e-mail (Q5; ADR-0010):** 201 for self-registration and 200 for e-mail change, with no account change; 409 only for ADMIN creation. Sections 2.1, 2.2, 4 rule 3, 5.1, 5.4, 9.4.
- **Password change and admin reset (Q4; ADR-0009):** the presenting token is kept when it belongs to the target user. Section 5.5, 6.3, OI-3.
- **Last active ADMIN (OQ-041, BR-54, AC-85):** 403 on block or demotion of the last other active ADMIN. Sections 2.1, 5.4, OI-14, OI-22.
- **Counter reset on unblock (Q8):** kept. The amendment proposal (item 2) to remove it is not approved. Sections 5.4, 6.2, OI-9.
- **Special characters (OQ-043, AC-92):** the 32 printable ASCII punctuation characters; space and non-ASCII are not special. Sections 3.3, 5.1, OI-11, 9.4.
- **Address removed (OQ-009):** column, validation, views and seed profile; migration `0002_drop_address.sql`. Sections 3.1, 3.2, 3.3, 3.4, 5.1, 5.3, 5.4, 6.1 and 10.2.
- **Traceability and open items:** sections 7, 9.2 (OI-3, OI-9, OI-11, OI-12, OI-14, OI-20 to OI-22) and 9.3 updated. Section 10.2 added.
- **Not changed:** REQ-001 wording. The BA updates REQ-001 for BR-52 to BR-55 and AC-80 to AC-92 (recorded in the owner decisions).

Revision 4 changes (owner decisions of 2026-12-01, ADR-0012):
- **Admin exact e-mail lookup (Q1 to Q8):** new section 5.10, `POST /api/v1/user-lookups`, ADMIN only. 200 with the full admin view (`AdminUserView`, Q4) or 404 `USER_NOT_FOUND`. Exact, case-insensitive match (Q5). Sections 1.1, 1.2 (explicit exception to "Listing or searching users", Q2), 2.1, 2.2 (415 position), 7, 9.3 (OQ-094), 9.4, 10.3 and OI-24 (added as resolved).
- **Logging (Q6):** the e-mail and the response are never logged.
- **Recovery (Q7):** external runbook, then the existing ADMIN password reset (ADR-0009). Not part of the system.
- **Rate limit (Q8):** none in the MVP; risk accepted by the owner.
- **Open decision at revision 4 (Q9, proposed, not applied):** `Cache-Control: no-store` on the lookup response. *(Decided 2026-12-01 in revision 5; see below.)*
- **Not changed:** every existing endpoint, schema and status code. OpenAPI 1.2.0 is additive. REQ-001 is the BA's; the BA records BR-56 and AC-94 there.

Revision 5 changes (owner decisions of 2026-12-01):
- **Cache-Control (Q9, yes):** the 200 response of `POST /api/v1/user-lookups` carries `Cache-Control: no-store`. Sections 1 (header line), 5.10 (personal data and caching), 9.4, 10.4 and ADR-0012 decision 9. OpenAPI 1.2.1 (additive, inline header; the file defines no reusable headers). No other change to the contract.
- **Last-admin guard (OI-22, resolved):** the caller counts as an "other" active ADMIN, so an ADMIN may block or demote another ADMIN while the caller remains ACTIVE. Sections 5.9 (note) and 9.2 (OI-22, OI-14). No code change.
- **OI-ID collision:** the lookup item is OI-24 in this document (it was OI-23, which `test-automation.md` uses for another item). Section 9.2 and the references in this section and in implementation-plan.md group 2.9 use OI-24. OI-23 does not exist in this document.
- **Not changed:** REQ-001, the other endpoints, and `test-automation.md`.

Revision 6 changes (owner answers to OQ-096, 2026-12-01):
- **Lookup validation (OQ-096 a):** a string `email` that cannot be an e-mail address gets 404 `USER_NOT_FOUND`; only a missing, null or non-string `email` gets 400. Sections 2.1, 5.10 (rows 4 to 8 and the validation split), 9.3 and 10.5. ADR-0012 decision 6 amended. OpenAPI 1.2.2: the 400 and 404 descriptions, the operation description, and `AccountLookupRequest.email` as a plain string. The code already matched this rule.
- **Access log (OQ-096 b):** the general request line is kept for every lookup request; the lookup outcome line is not written for refused USER and anonymous requests. Sections 5.10, 9.4; ADR-0012 consequences.
- **Not changed:** every other endpoint, schema and status code. REQ-001 is the BA's; the BR-52 wording (OQ-096 c) is open with the BA.

Revision 7 changes (owner decision of 2026-12-01 on admin deletion; ADR-0011 amended):
- **Seed-admin rule (section 5.9, step 6; section 2.1 DELETE row; section 2.2 step 6):** an ADMIN account can be deleted only by the seed admin. Any other ADMIN gets 403 `ACCESS_DENIED`. A USER account can be deleted by any ADMIN, whatever its status. Self-delete stays refused (403).
- **Last-admin rule not applied to deletion (section 5.9; OI-14, OI-21, OI-22; section 7 BR-54 row; section 9.4):** BR-54 and AC-85 still apply to block and demotion (section 5.4). `DELETE` has no count. Section 5.9 now has no step for the count.
- **Seed identification (section 3.1, 3.2, 6.1; OI-25):** internal column `is_seed_admin`, partial unique index, migration `0003_seed_admin_flag.sql`. Proposed, owner to confirm. The seed existence check (section 6.1, step 3) is a second open point in OI-25.
- **Seed account and OI-17:** the seed account cannot be deleted through the API, so the recreation on start (OQ-024) applies only when the row is removed outside the API (sections 5.9, 6.1, OI-17).
- **Open questions:** OQ-078 (b) answered (section 9.3). OI-25 added (section 9.2).
- **Developer (section 10.6):** group 2.7 of the implementation plan updated. The current code still applies the last-admin count to deletion (`services/user-service/app/accounts.py`); the developer changes it after the owner confirms OI-25.
- **OpenAPI:** 1.3.0 (`docs/architecture/openapi/user-service.yaml`), the DELETE description and its 403 response state the seed-admin rule.
- **Not changed:** REQ-001 wording (the BA records BR-53, BR-54 and AC-80 to AC-83 for this decision); the other endpoints; the 200 body of DELETE; ADR-0011 decisions 1 to 4, 6 and 7.

Revision 8 changes (owner decisions of 2026-12-01; ADR-0011 second amendment; OpenAPI 1.4.0):
- **Seed-only ADMIN targets (decision 2; section 5.4, 2.1, 2.2 step 6, 5.9):** a non-seed ADMIN gets 403 `ACCESS_DENIED` for a change of `accountStatus` or `role` on an ADMIN target (block, unblock, promote, demote), and for `DELETE` of an ADMIN target. The seed admin can do all of them. USER targets are unchanged. Profile fields and the password reset of an ADMIN target are not covered (OI-26 (b)).
- **Self-delete 400 (decision 4; section 5.9 rules and table step 5, 2.1, 2.2 step 6, ADR-0011 decision 5):** an ADMIN deleting their own account gets 400 `VALIDATION_FAILED`, detail `VALUE_NOT_ALLOWED` on field `userId`. No new error code (OI-26 (a)).
- **Seed flag (decision 1; OI-25 confirmed; sections 3.1, 3.2, 6.1 steps 3 and 6, ADR-0011 decision 8):** the existence check uses the flag, not the e-mail. Back-fill rule for a database created before migration 0003: the seed step sets the flag on the seed-created account (seed e-mail, no flag). The residual risk is OI-26 (c).
- **Open items:** OI-25 resolved; OI-26 added (the points for the owner). OI-21 and OQ-078 (a) updated for the 400. OI-22 unchanged. The last-admin count (decision 5) is unchanged: it applies to block and demotion, not to deletion.
- **Stale-caller rule (decision 3):** unchanged by this revision; not written in this document (OI-26 (e)).
- **Not changed:** REQ-001 (the BA records BR-29, AC-47, AC-48 for ADMIN targets, and the self-delete status); the USER rules; the other endpoints; the 200 body of DELETE; the token rules; ADR-0011 decisions 1 to 4, 6 and 7.

Revision 9 changes (owner decisions of 2026-12-01 on OI-26; ADR-0011 third amendment; OpenAPI 1.4.1):
- **Seed admin cannot be blocked (decision 1):** section 5.4 (seed block refusal, any caller), 2.1 matrix, 7, 10.8, OI-28 (lockout question).
- **Profile and password of an ADMIN target (decision 2):** section 5.4 (seed-only rules, field table), 5.5 (table and note), 2.1 matrix, 9.4. Non-seed ADMIN gets 403 for a differing value; the password reset gets 403.
- **Stored-value reading (decision 4):** section 5.4. Equal value 200 with no change; differing value 403 for a non-seed ADMIN. The reading for profile fields is OI-27.
- **Back-fill once (decision 3):** section 6.1, step 2 (in the migration 0003 start, same transaction), step 3 (no back-fill there); sections 3.1, 3.2 and 7. OI-29 (residual case) added.
- **Self-delete 400 (decision 5):** confirmed; section 5.9 (no new code). OI-26 (a) resolved.
- **Stale-caller rule (decision 6):** section 5.4, numbered shared admin-write check (used by PATCH, PUT password, DELETE and creation by an ADMIN caller); 2.2 step 6; 5.1; 5.9; 10.8. OI-26 (e) resolved.
- **Open items:** OI-26 resolved; OI-27 (profile equal-value reading), OI-28 (seed lockout), OI-29 (residual seed case) added.
- **Not changed:** REQ-001 (the BA records the decisions, see section 7); the other endpoints; the token rules; ADR-0011 decisions 1 to 4, 6 and 7.

Revision 10 changes (owner answers of 2026-12-01 on the seed admin; ADR-0011 fourth amendment; OpenAPI 1.4.1, one description line):
- **Seed flag timing (decision 1, OQ-100):** the flag is set by the seed step whenever it creates the seed account, at any start. The back-fill onto an existing account (seed e-mail, no flag) runs only in the migration 0003 start, in the same transaction. Replaces the "set once" wording of round 24, decision 3. Sections 3.1, 3.2, 6.1 (steps 2 and 6), 7, 10.9 and ADR-0011 decision 8.
- **No lockout of the seed admin (decision 2, OQ-105, BR-67, AC-119):** the counter statement excludes the seed admin from BLOCKED (section 4, rule 4); section 5.2 step 4, section 6.2, section 6.3, section 3.2, section 1 and section 9.4 updated. OI-28 resolved. The counter is counted and visible to ADMIN. OQ-105 b (further limits) is read as none; the owner is asked to confirm.
- **E-mail letter case (decision 3, OQ-106, AC-120):** the stored-value comparison of an e-mail ignores letter case, with the NOCASE rule of section 3.1 (section 5.4). OI-27 resolved (the profile reading is the owner's round 25 decision, recorded by the BA).
- **Start-up refusal (decision 4, OQ-107, AC-121, OI-29):** when an account with the seed e-mail exists without the flag, the start is refused before the seed password is read. The message names only `SEED_ADMIN_PASSWORD`, never its value (section 6.1, step 3; section 8 table). OI-29 resolved, option 2.
- **New open item OI-30 (architect):** the e-mail-only back-fill at 0003 has two residual cases (a non-seed account holding the seed e-mail, and a renamed seed account with nobody holding the address). Owner to choose (section 9.2).
- **OQ-100, OQ-105, OQ-106, OQ-107 answered in section 9.3.**
- **Not changed:** the other endpoints, schemas and status codes; the token rules; REQ-001 (the BA updates BR-53, BR-67, AC-119 to AC-121 and the OQ statuses); ADR-0011 decisions other than 8 (decision 5 still reads OI-28 as open; a later amendment is for the orchestrator).

Revision 11 changes (owner answers 1 to 3 of 2026-12-01; ADR-0011 fifth amendment; OpenAPI unchanged):
- **Back-fill by e-mail at migration 0003 (decision 1, OQ-108 superseded):** sections 3.1, 3.2, 6.1 step 2. The round 27 first-ADMIN rule is withdrawn. OI-30 resolved.
- **No ADMIN at 0003 (decision 2, OQ-109 answered):** section 6.1 step 2 (precondition: no flag, the start continues). OI-32 closed. The refusal sentence of decision 2 is in step 3; the combination with the ADMIN precondition for a USER holder is OI-33, and the refusal scope with a flagged account present is OI-34 (both open).
- **Seed creation guard (decision 3, OQ-110 answered):** section 6.1 steps 3 and 6; section 3.1. OI-31 closed (two flags cannot occur).
- **Not changed:** the endpoints, schemas and status codes; the token rules; the lockout rules; REQ-001 (the BA records the round 28 change; see the handoff).

Revision 12 changes (owner final rules 1 to 5 of 2026-12-01; ADR-0011 sixth amendment; OpenAPI unchanged):
- **Refusal of a non-ADMIN holder (rule 1, OQ-112 answered):** section 6.1, step 3 (checked first, with or without a flagged account, even with no ADMIN); step 6; the start-up message names only `SEED_ADMIN_PASSWORD`. OI-33 and OI-34 resolved for that case.
- **Unflagged ADMIN holder with a flagged account present (rule 2):** open, OI-35 (sections 6.1 step 3 and 9.2). No rule and no test yet.
- **Back-fill to an ADMIN holder only (rule 3):** section 6.1, step 2; sections 3.1 and 3.2. The revision 11 precondition on an existing ADMIN account is replaced by this rule. OI-32 is superseded for the non-ADMIN holder.
- **Flagged account and seed login (rule 4, OQ-110 b answered):** section 6.1, consequences; section 5.4 (seed-only rules identified by the flag).
- **No second flagged row (rule 5):** section 6.1, step 6.
- **Not changed:** the endpoints, schemas and status codes; the token rules; the lockout rules; the other steps of section 6.1 and section 8.

Revision 13 changes (owner answer on OI-35, 2026-12-01; ADR-0011 seventh amendment; OpenAPI 1.4.1, no change):
- **Unflagged ADMIN holder with a flagged account present (OI-35, option 2):** section 6.1, step 3 (the open case is now a resolved bullet; the flagged-account bullet no longer excludes it); section 9.2 (OI-35 row); section 10.11, item 5; section 7 (traceability row). The flagged account stays the seed admin, steps 4 to 6 are skipped, and the unflagged ADMIN account is neither changed nor flagged. AC-122 in REQ-001 (Approved by owner, 2026-12-01).
- **Migration commit before the start-up checks (derived; section 6.1, step 2):** the migration and back-fill commit before step 3 runs. A start refused by rule 1 or rule 2 keeps the schema change and changes no account. This follows from the design; it is not a new rule.
- **Not changed:** the refusal rules 1 and 2 (OQ-112, OI-29), the back-fill rule, the flag rules, the endpoints, schemas and status codes, the token rules and the lockout rules.

Revision 14 changes (owner exception of 2026-12-01 for the seed e-mail; ADR-0010 decision 1 amended in place; OpenAPI 1.5.0):
- **Seed e-mail on self-registration (BR-68, AC-123):** section 5.1 (seed bullet, checked after body validation and before hashing; no row), sections 2.1, 2.2 step 6, 4 rule 3. The only exception to the success response for a duplicate e-mail on self-registration.
- **Seed e-mail on admin creation (BR-69, AC-124):** section 5.1 (checked in the write transaction after the shared admin-write check), sections 2.1, 2.2 step 6, 4 rule 3.
- **Seed e-mail on e-mail change (BR-70, AC-125):** section 5.4 (seed bullet and order inside the write transaction), sections 2.1, 2.2 step 6, 7, 9.4.
- **Open point OI-36 (OQ-115):** an ADMIN who changes the ADMIN's own e-mail to the seed e-mail is refused, as the orchestrator's instruction states. BR-70 and the BA's OQ-115 do not yet say so. The holder sending its own address again is read as no change.
- **Consistency:** the 201 and 409 wording of sections 2.1 and 2.2 and the seed notes of 9.4 and 10.12 follow from the above. Every other duplicate rule (ADR-0010) is unchanged.
- **Not changed:** the endpoints, other status codes and schemas, the token rules, the lockout rules and the seed start-up rules.

Revision 15 changes (owner answers of 2026-12-01 on the seed e-mail and the seed admin's own role; ADR-0010 amended in place; OpenAPI 1.5.1, text only):
- **ADMIN own account (BR-70, AC-125; OQ-115 closed):** section 5.4 (seed e-mail bullet: the own-account case of an ADMIN, including the seed admin, gets 409); section 9.2 (OI-36 resolved); section 9.4 note; section 7.
- **Same address (BR-70, AC-125):** section 5.4 (same-address test, placed before the seed 409 and after the seed-only 403 rules); section 2.2 step 6; section 5.4 order in step 4 of the shared admin-write check. Section 4 rule 3 is unchanged. ADR-0010 decision 1 carries the sentence.
- **Seed admin cannot demote itself (BR-71, AC-126):** section 5.4 (new seed admin own-role bullet, and the order in the shared check step 4); section 2.2 step 6; section 7; section 10.13. BR-28 and AC-86 (section 2.1) already refuse the change; this names the error code and the reason.
- **Open points for the owner:** OI-37 (whether the other fields of a same-address request are applied) and OI-38 (whether the e-mail qualifier of BR-71 has any effect after a rename).
- **Not changed:** the endpoints, paths, schemas, status codes and error codes; the token rules; the lockout rules; the seed start-up rules; ADR-0011 (the own-role rule is not a deletion or block rule, so no ADR-0011 amendment is made here; the architect may record one later if the owner asks).

Revision 16 changes (owner answer of 2026-12-02 on the seed admin's own role; OpenAPI 1.5.2, text only):
- **Seed admin cannot demote itself (BR-71, AC-126; OI-38 resolved):** the e-mail condition ("while its account holds `admin@gmail.com`") is removed from section 5.4 (own-role bullet). Section 2.2 step 6 was checked and carries no such condition, so it is unchanged. The e-mail condition is also removed from section 7 (BR-71 row), section 9.2 (OI-38 row), section 9.4 (own-role note and the seed e-mail note), and section 10.13 (item 1 and item 4). Section 10.14 is new.
- **Reason:** the reason clause is the owner's wording, BR-53 rule 1. The earlier explanation of the reason (a non-ADMIN account would hold the seed e-mail at the next start) described a non-holder and is removed, because it does not apply to a renamed seed admin.
- **Not changed:** the endpoints, paths, schemas, status codes and error codes; the 1.5.1 and earlier history rows and lists (kept as records); ADR-0010 and ADR-0011; the overview (no qualifier found there).
- **Open points for the owner:** OI-37 only.

Revision 17 changes (owner reason of 2026-12-04 for the seed admin's own-role refusal; OpenAPI 1.5.3, text only):
- **Reason text (BR-71, AC-126):** section 5.4 own-role bullet: "The reason named by the owner is BR-53, rule 1." is replaced by "Reason: there is only one seed account, and it is always the seed admin (BR-53), so it cannot lower its own role to USER." The same sentence, with the conclusion, is added to the section 9.4 own-role note, where the reason is named. Section 10.14 and section 7 (BR-71 row) carry no reason clause, so they are unchanged. Section 9.2 (OI-38) keeps its resolved status.
- **Not changed:** endpoints, paths, schemas, status codes, error codes and the 403 behaviour; the revision 16 history row and block are kept as records of the BR-53 rule 1 wording that revision 16 used; ADR-0010 and ADR-0011; the overview.
- **Open points for the owner:** OI-37 only.
- **BA note (not edited by the architect):** the REQ-001 round 37 entry in `docs/requirements/README.md` still names "BR-53 rule 1" as the reason. The BA should align it with the owner's reason sentence, and check that BR-53 in REQ-001 carries that reason.

Revision 18 changes (owner approval of ADR-0016 on 2026-12-14; OpenAPI 1.5.4, text only):
- **No token revocation (ADR-0016, decision 1 and 2):** a password change (user or ADMIN) and an ADMIN reset delete no token row. Sections 5.5 (table note, step 3, note after the table), 6.3 (rows for password change and reset), 9.2 OI-3, 9.4 (password change risk), 10.2 item 4.
- **Block (Q1 option A; ADR-0016, decision 5):** a lock sets BLOCKED and nothing else. The validation check rejects the user's tokens at the next request. An unblock restores earlier tokens until their own expiry. Sections 4 (rule 4), 5.4 (BLOCKED status bullet), 6.3 (rows for block and unblock).
- **Logout and refresh (ADR-0016, decision 4 and 3):** local sign-out only; no logout endpoint; no refresh. Sections 1.2 (out of scope row), 5.2 (note after login errors), 9.3 (OQ-036 row).
- **Lifetime (ADR-0016, decision 3; owner confirmation 2026-12-14):** 28800 s, absolute. Sections 8 (configuration table), 9.2 OI-8, 9.3 OQ-036. The OpenAPI `expiresIn` text changes to match.
- **Trace (BR-55, AC-90, AC-91 withdrawn):** sections 5.5 (trace line), 7 (BR-43 row and AC-90, AC-91 row).
- **Developer (ADR-0016, follow-up):** remove the token deletion from the password change, the ADMIN reset and the block path, and the presented-hash plumbing; retire or remove the tests of AC-90 and AC-91 with the reason recorded. Section 10.2 item 4 is the revision 3 note, now superseded by ADR-0016.
- **Not changed:** the revision 3 history bullets (section 11, revision 3 block) and the rows of revisions 3, 15, 16 and 17; endpoints, schemas, status codes, error codes and the validation rules.
