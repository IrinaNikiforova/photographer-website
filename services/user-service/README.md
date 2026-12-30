# user-service

Photographer Website user-service (REQ-001, User Management): user accounts, login sessions (opaque bearer tokens),
profile read and update, password change, admin account deletion, the ADMIN exact e-mail lookup and the seeded
admin account.

- Requirement: [REQ-001](../../docs/requirements/REQ-001-user-management.md)
- Design: [services/user-service.md](../../docs/architecture/services/user-service.md) (revision 18)
- Contract: [openapi/user-service.yaml](../../docs/architecture/openapi/user-service.yaml), version 1.5.4 (the code must match it)
- Decisions: ADR-0002 (SQLite per service), ADR-0003 (opaque tokens; decision 6 superseded in part by ADR-0016),
  ADR-0004 (Argon2id), ADR-0005 (web layer: Flask served by Waitress), ADR-0009 (token rule on password change;
  superseded in full as to revocation by ADR-0016), ADR-0010 (duplicate e-mail), ADR-0011 (admin hard delete and the
  seed flag), ADR-0012 (ADMIN exact e-mail lookup), ADR-0016 (no token revocation; tokens end by expiry)

Status: implemented for every operation of the OpenAPI contract version 1.5.4. Package version 1.2.0 (owner decision;
the package version and the contract version differ by design). Schema versions 1 to 3 (migrations 0001 to 0003).
The open items are listed at the end of this file.

## Requirements

- Python 3.12 or later.
- SQLite 3.35 or later (for `UPDATE ... RETURNING` and `ALTER TABLE ... DROP COLUMN` in migration 0002).
- The database file must be on local disk (ADR-0002).
- Runtime dependencies (pinned in `pyproject.toml`): `argon2-cffi` (ADR-0004), `flask` and `waitress` (ADR-0005).
- Dev dependency: `types-waitress` (type stubs for mypy; Waitress ships none).

## Setup

```sh
cd services/user-service
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Run locally

```sh
APP_ENV=development .venv/bin/python -m app
```

The service listens on `http://127.0.0.1:8001` by default. On start it applies the pending migrations to
`./data/user-service.sqlite3` (the directory is created), then runs the seed step described below.

Seeded admin (BR-19): `admin@gmail.com`, role ADMIN, status ACTIVE, profile `Admin Admin`, born `1980-01-01`
(overridable, see Configuration). Its password is chosen when the account is created:

1. `SEED_ADMIN_PASSWORD`, when set, in every environment (it must pass the password policy).
2. Otherwise `admin!1`, only when `APP_ENV` is exactly `development`.
3. Otherwise the service refuses to start, but only when the account has to be created. If the account already
   exists, the service starts without a seed password.

The seed variables (`SEED_ADMIN_PASSWORD`, `SEED_ADMIN_FIRST_NAME`, `SEED_ADMIN_LAST_NAME` and
`SEED_ADMIN_DATE_OF_BIRTH`) are read, defaulted and checked only when the seed account is created. A start that finds
the flagged seed account reads none of them, so a weak password or an invalid name in the environment does not stop it
(exit code `0`). A start that is refused by the rules below reads none of them either. An invalid value found when the
account is created stops the start (exit code `2`), before anything is written. No message shows a value. The name and
date errors name their variable; the password error gives the policy message (BR-10, BR-11).

An existing account is never changed by a restart (BR-20).

The seed account is found by an internal flag (`is_seed_admin`, ADR-0011 decision 8), not by its e-mail. The flag is
never in a request or a response. A start that finds a flagged account reads no seed setting, and the flagged account
logs in with its own current e-mail and stored password. The start that applies migration `0003` flags the account
that holds the seed e-mail only if its role is ADMIN. A flagged account with an unflagged ADMIN holder of the seed
e-mail starts normally, and the unflagged account is left unchanged (OI-35, owner answer of 2026-12-01).

The start is refused (exit code `2`), and no account is changed or flagged, when:
- the seed e-mail is held by an account whose role is not ADMIN, with or without a flagged account, even if no ADMIN
  exists (ADR-0011 sixth amendment, rule 1);
- no flagged account exists and an unflagged ADMIN account holds the seed e-mail (rule 2, OI-29).

The refusal message names only `SEED_ADMIN_PASSWORD` and shows no value (design 6.1, step 3; AC-121).

The seed admin cannot be blocked by any request (BR-64, 403 `ACCESS_DENIED`), cannot lower its own role to USER
(BR-71, AC-126, 403 `ACCESS_DENIED`, whatever e-mail its account holds; there is only one seed account, and it is
always the seed admin, BR-53), and the login lockout never blocks it (BR-67). Its failed-login counter still counts
wrong passwords and is visible to ADMIN.

The seed e-mail `admin@gmail.com` is reserved (owner decision of 2026-12-01, REQ-001 BR-68 to BR-70, AC-123 to AC-125).
The comparison is case-insensitive and ignores surrounding spaces; only that exact address is reserved, so
`admin@gmail.co`, `xadmin@gmail.com` and `admin2@gmail.com` are ordinary addresses. The rule applies whether or not an
account holds the e-mail, and a refused request stores nothing:

1. Self-registration (`POST /api/v1/users` without a token) is refused with `409 EMAIL_ALREADY_REGISTERED`. This is the
   exception to the success response for a duplicate e-mail (BR-52, ADR-0010).
2. Admin creation (`POST /api/v1/users` with an ADMIN token, role `USER` or `ADMIN`) is refused with
   `409 EMAIL_ALREADY_REGISTERED`, checked inside the write transaction after the admin-write check and before the insert.
3. An e-mail change to the seed e-mail (`PATCH /api/v1/users/{userId}`) is refused with `409 EMAIL_ALREADY_REGISTERED` by
   a USER for the own account, by an ADMIN for another user, and by an ADMIN for the own account (design OI-36, REQ-001
   OQ-115). Nothing in the request is applied, so the token of the account still works. A request that sends the address
   the account already holds (any letter case or spaces) is not a change: it is answered `200` with the e-mail stored
   as before, and the other fields of the request are applied (design OI-37).

Other e-mails keep their responses: the success response for self-registration and e-mail change, and 409 for ADMIN
creation of a duplicate (BR-52, ADR-0010).

Quick check (development):

```sh
curl -s http://127.0.0.1:8001/api/v1/health
curl -s -X POST http://127.0.0.1:8001/api/v1/sessions \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@gmail.com","password":"admin!1"}'
```

Exit codes: `0` normal stop, `1` the database is refused (schema newer than this code, or a failed migration),
`2` invalid configuration, including a missing seed password when the seed account must be created, and the seed
e-mail held by an account that is not a flagged ADMIN account (the start is refused; no value is shown).

### Configuration

| Variable | Default | Purpose |
|----------|---------|---------|
| `APP_ENV` | `production` | Only the exact value `development` enables the seed password default `admin!1` |
| `USER_SERVICE_DB_PATH` | `./data/user-service.sqlite3` | SQLite file |
| `PORT` | `8001` | HTTP port |
| `HOST` | `127.0.0.1` | Bind address (design section 8) |
| `SEED_ADMIN_PASSWORD` | unset | Seed admin password. Read and checked only when the seed account is created; required then unless `APP_ENV=development` |
| `SEED_ADMIN_FIRST_NAME` | `Admin` | Seed admin first name (same rules as user names). Read and checked only when the seed account is created |
| `SEED_ADMIN_LAST_NAME` | `Admin` | Seed admin last name (same rules as user names). Read and checked only when the seed account is created |
| `SEED_ADMIN_DATE_OF_BIRTH` | `1980-01-01` | Seed admin date of birth (`YYYY-MM-DD`, must satisfy the age rule today). Read and checked only when the seed account is created |
| `AUTH_TOKEN_TTL_SECONDS` | `28800` | Token lifetime (8 hours, OI-8) |
| `ARGON2_MEMORY_KIB` | `19456` | Argon2id memory cost |
| `ARGON2_TIME_COST` | `2` | Argon2id time cost |
| `ARGON2_PARALLELISM` | `1` | Argon2id parallelism |
| `HASH_WORKERS` | `2` | Concurrent hash or verify operations |
| `SQLITE_BUSY_TIMEOUT_MS` | `5000` | SQLite busy timeout |
| `LOG_LEVEL` | `INFO` | One of `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` (any other value stops the start, exit 2) |

The seed variables are checked only when the seed account is created (see Seeded admin above). Invalid values then stop
the start with exit code 2. For the profile variables, a blank value (spaces included) counts as unset and the default
applies. An empty `SEED_ADMIN_PASSWORD` counts as unset; a password of spaces is a value and fails the policy.

## Tests and lint

```sh
.venv/bin/pytest                 # all tests (unit and API)
.venv/bin/pytest tests/unit      # business rules, database and seed without HTTP
.venv/bin/pytest tests/api       # endpoints over a live Waitress server on an ephemeral port
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy app               # strict
```

Tests are traceable: each test carries `@pytest.mark.ac(...)` with the REQ-001 acceptance criteria (`AC-n`) and
business rules (`BR-n`) it covers, or a design, ADR or open-item reference. The suite uses a reduced Argon2 cost for
speed. The production defaults are checked in `tests/unit/test_security.py` and `tests/unit/test_config.py`.
`pyproject.toml` sets `faulthandler_timeout = 120`, so a hung test dumps all thread stacks after two minutes.

## Layout

```
app/
  __main__.py, main.py    entry point (python -m app), exit codes
  config.py               environment configuration, seed admin password and profile rules
  factory.py              builds the application (database, migrations, seed, Flask routes)
  web.py                  Flask application: error body, request IDs, JSON responses, unmatched requests, request log
  server.py               Waitress server: connection timeout and body limit
  routes.py               endpoint table (paths and methods from the OpenAPI contract), one view per operation
  accounts.py             create, read, update, delete, password change; the seed-only and admin-write rules
  lookups.py              ADMIN exact e-mail lookup: role rule, body rule, lookup and the outcome log line
  sessions.py             login, failed-login counter, token validation
  seed.py                 seeded admin account: start-up decision, refusal, creation
  validation.py           field rules (password policy, e-mail, names, phone, age, enums)
  security.py             Argon2id hashing with a bounded worker limit; opaque tokens
  db.py                   connections (WAL, busy timeout, foreign keys), transactions, migrations and the 0003 back-fill
  repository.py           parameterized SQL
  views.py                self view, admin view and deletion result
  errors.py               error codes and detail codes from the contract; ApiError
  util.py                 clock, timestamps, JSON and bearer header parsing, user ID check
migrations/
  0001_initial_schema.sql schema version 1: users and auth_tokens
  0002_drop_address.sql   schema version 2: drops the address column (OQ-009)
  0003_seed_admin_flag.sql schema version 3: internal seed flag and its partial unique index (ADR-0011 decision 8)
tests/
  unit/                   business rules, validation, security, config, database, seed flag, request helpers
  api/                    endpoint tests against a live server
```

## Database

- One SQLite file per service. Schema changes are versioned SQL files in `migrations/`, applied in order at start,
  tracked with `PRAGMA user_version`.
- Migrations: `0001` creates `users` and `auth_tokens`; `0002` drops `users.address` (owner answer OQ-009; the stored
  addresses are lost by design); `0003` adds `users.is_seed_admin` (0 or 1) and the partial unique index `ux_users_seed_admin`.
  The `0003` start also runs the seed-flag back-fill (design 6.1, step 2) in the same transaction: the account whose
  e-mail is the seed e-mail (case-insensitive) and whose role is ADMIN gets the flag. No other start back-fills.
- Each migration runs in its own write transaction together with its `PRAGMA user_version` update. The version is
  read inside `BEGIN IMMEDIATE`. A failed migration leaves its own version unchanged, so the next start retries it.
  A database whose version is newer than the highest migration known to the code is refused (exit code 1); the file is
  not changed.
- Connections: `journal_mode=WAL`, `foreign_keys=ON`, `synchronous=NORMAL`, busy timeout from configuration.
- Writes start with `BEGIN IMMEDIATE`. Hashing runs outside transactions.
- The failed-login counter is one atomic `UPDATE ... RETURNING` (design section 4, rule 4).
- Email uniqueness is the case-insensitive unique index `ux_users_email_nocase`. The repository raises
  `DuplicateEmailError` only for that violation, in `insert_user` and `replace_user_profile`. The service maps it per
  flow (ADR-0010): 409 for ADMIN creation, a success-shaped answer for self-registration and e-mail change. The seed
  e-mail is refused with 409 on all three flows before the write (BR-68 to BR-70), so it never reaches the index.
- A database that cannot be locked within the busy timeout returns 503 `SERVICE_UNAVAILABLE` with no partial write.

## Argon2id measurement (ADR-0004)

Verification with the default parameters (19456 KiB, time cost 2, parallelism 1) on a development laptop
(Intel Core i7-8750H, 2.20 GHz, 16 GB RAM, macOS, Python 3.15.2, argon2-cffi 25.1.0):
median 99 ms, min 98 ms, max 101 ms over 15 runs. This is inside the 50 to 250 ms target. The target host is not
known yet; re-measure there before release.

## HTTP behaviour

- Server: Waitress (production WSGI server) serves the Flask application (ADR-0005). Settings in `app/server.py`:
  an idle connection is closed after 15 seconds (`channel_timeout`, checked every 5 seconds), so a stalled client
  does not hold the server. The server refuses bodies of 1 MiB or more with its own plain-text 413 (see Open items).
- Error body: `{"error": {"code", "message", "details"?, "requestId"}}` on every error response, including 404 and
  405 for unmatched requests. `X-Request-ID` is echoed when well formed, otherwise generated, and is on every response.
- Unmatched requests: an unknown path is 404 `NOT_FOUND`. A known path with a method it does not define is 405
  `METHOD_NOT_ALLOWED` with `Allow` listing exactly that path's methods (HEAD is listed when GET is). Both are checked
  before authentication. `OPTIONS` is not defined and gets 405.
- `HEAD` on a GET operation returns the GET status and headers with no body, including for error responses.
- The literal segment `me` is reserved (design 5.8): `PATCH`, `PUT`, `POST` and `DELETE` on `/api/v1/users/me` return
  405 with `Allow: GET, HEAD`. Any method on `/api/v1/users/me/password` returns 404 `NOT_FOUND`.
- A malformed `userId` (not a canonical UUID) returns 404 `USER_NOT_FOUND` for every role, after authentication
  and before the ownership check.
- Check order: authentication, authorization, existence, body validation, conflicts (design section 2.2).
  A `Content-Type` other than `application/json` on a body endpoint is refused with 415 before authentication.
  The lookup endpoint is the exception: 415 comes after the ADMIN check (ADR-0012 decision 5).
- Unknown fields in any request body are ignored, never applied and never rejected (design 3.4). A body that is not
  a JSON object is 400. A body with no updatable field is 400 `NO_UPDATABLE_FIELD` on field `body`.
- Request bodies over 64 KiB are refused with 400 `VALIDATION_FAILED` (message: "The request body is too large.").
  Chunked request bodies are decoded by Waitress and accepted.
- Login failures (unknown e-mail, wrong password, BLOCKED account) return the same 401 body and headers.
- Login responses that carry a token, and the failure responses of login, carry `Cache-Control: no-store`.
- Token: 256 random bits, sent only as `Authorization: Bearer`. Only its SHA-256 hash is stored. Lifetime 28800 seconds
  (`AUTH_TOKEN_TTL_SECONDS`), absolute, no renewal and no refresh. Role and status are read on every request.
- No token is revoked (ADR-0016; BR-55 withdrawn). A password change (own or ADMIN reset) and a lock delete no token
  row. A BLOCKED account's token gets 401 at the next request (status check); after an unblock, earlier tokens work
  again until their own expiry. Expired rows are purged at login. Deleting an account removes its tokens (cascade).
  There is no logout or refresh endpoint: sign-out is local to the client.
- Password change (AC-53, AC-54): the password outcome only. A forced reset of an ADMIN account by another ADMIN gets
  403 (only the seed admin may do it).
- Duplicate e-mail (ADR-0010, AC-7, AC-41, AC-58, AC-93):
  - self-registration with an e-mail already in use: 201 with the self view and a new random `id` that is not stored;
    no row is written;
  - e-mail change to an e-mail already in use: 200 with the stored record; the whole PATCH changes nothing;
  - ADMIN creation with an e-mail already in use: 409 `EMAIL_ALREADY_REGISTERED`.
- Seed e-mail `admin@gmail.com` (REQ-001 BR-68 to BR-70, AC-123 to AC-125; see Seeded admin above): 409
  `EMAIL_ALREADY_REGISTERED` for self-registration, for ADMIN creation (role USER or ADMIN), and for an e-mail change
  by a USER for the own account, by an ADMIN for another user, or by an ADMIN for the own account, whether or not an
  account holds it. Nothing is stored or changed, and the token keeps working. Order of checks on PATCH: the
  admin-write check, the seed-only rules for an ADMIN target (403), the seed admin's own-role refusal (403), the
  same-address test, this 409, then the last-admin count. Sending the seed address the account already holds (other
  letter case or spaces) is not a change: 200, the e-mail is unchanged, and the other fields apply.
- Admin hard delete (ADR-0011, AC-80 to AC-83, AC-107, AC-108, AC-113): `DELETE /api/v1/users/{userId}`, ADMIN only.
  Success is 200 with `{"id": "...", "deleted": true}`. The account and its tokens are removed; other services keep
  the ID. Any ADMIN may delete a USER account, whatever its status. Only the seed admin may delete another ADMIN
  account (403 for any other ADMIN). No one may delete their own account: 400 `VALIDATION_FAILED` with detail
  `VALUE_NOT_ALLOWED` on `userId`. The last-admin count does not apply to deletion. Order of checks: authentication
  (401), malformed ID (404), USER caller (403); then in one `BEGIN IMMEDIATE`: the shared admin-write check, unknown
  ID (404), own account (400), ADMIN target when the caller is not the seed admin (403), delete.
- ADMIN exact e-mail lookup (ADR-0012, BR-56 to BR-62, AC-94 to AC-101): `POST /api/v1/user-lookups` with body
  `{"email": "..."}`. Check order: no or invalid token (401), USER token (403, for every e-mail value), content type not
  `application/json` (415), body (400 when the body is not a JSON object, or `email` is missing, null or not a string),
  then the lookup.
  - Found: 200 with the admin view of the one account (the fields of `GET /api/v1/users/{userId}` for an ADMIN, no
    password or token). The response has `Cache-Control: no-store`. A BLOCKED account is found; a deleted one is not.
  - Match: the trimmed value must equal the stored e-mail, ignoring case (`email = ? COLLATE NOCASE`, one bound
    parameter). No partial match, wildcard or list.
  - Not found: 404 `USER_NOT_FOUND`, the same body as an unknown address. A string that cannot be an e-mail (blank,
    partial such as `ann@example`, containing a space, or over 254 characters after trimming) also gets this 404
    (OQ-096 a; design 5.10; ADR-0012 decision 6, amended; OpenAPI 1.2.2).
  - Logging: one INFO line per ADMIN request that reaches the lookup, with the ADMIN's user ID, the outcome
    (`found`, `not_found`, or `refused` for a 400 or 415) and the request ID. Refused USER and anonymous requests get no
    outcome line (OQ-096 b). The request log line (method, route, status, request ID, duration) is written for every
    lookup request. The e-mail, the request body and the response body are never logged.
  - Other methods on the path: 405 with `Allow: POST`.
- Admin writes by a blocked caller (BR-66, AC-118): every write by an ADMIN caller (PATCH, PUT password, DELETE,
  `POST /users`) first re-reads the caller inside the write transaction. A caller that is no longer ACTIVE gets 401
  `AUTHENTICATION_FAILED` while another ACTIVE ADMIN exists, and 403 `ACCESS_DENIED` when none exists.
- Last active ADMIN (BR-54, AC-85, OI-22; owner reading of 2026-12-01): block or demotion of an ACTIVE ADMIN is refused
  with 403 when the count of other ACTIVE ADMIN accounts, taken inside the write transaction, is 0. The caller counts
  as an "other" ADMIN, so an ADMIN may block or demote another ADMIN while the caller stays ACTIVE.
- Changes to another ADMIN account (BR-29, BR-43, BR-64, BR-65, AC-110 to AC-117): only the seed admin may block,
  unblock, promote, demote, change the profile of, or force a password reset of another ADMIN account. Any other
  ADMIN gets 403 `ACCESS_DENIED` and nothing in the request is applied. A value equal to the stored one is not a
  change (200): for an e-mail, letter case is ignored in that comparison (OQ-106). USER accounts are not affected.
- Self-registration with `role: ADMIN` and no token returns 401 (design OI-1, see Open items).
- A USER reading or updating a well-formed ID that is not their own gets 403 before any lookup.
- Update: an ADMIN may change any field of another user. A non-admin, or an admin on their own record, who sends a
  different `role` or `accountStatus` gets 403. Sending the current value is accepted (OI-6, OI-7).
  The check order for PATCH is: existence (404), then body parsing (400).
- Failed-login counter (BR-35, OI-9, owner decision Q8): reset to 0 on a successful login and when an ADMIN unblocks
  (`accountStatus` from BLOCKED to ACTIVE). A correct login after two failures leaves the counter at 0 (AC-88).
  The seed admin's counter counts wrong passwords and is never a reason to block it (BR-67).
- Special characters in passwords (OQ-043, AC-92): one of the 32 printable ASCII punctuation characters. A space and
  any non-ASCII character are not special.

## Open items

Settled by the design or the owner, and implemented here: the contract is at 1.5.3; `VALUE_NOT_ALLOWED` is in the
contract and used for the self-delete refusal; the seed profile, `HOST`, `LOG_LEVEL` and the seed variables are in
design section 8; the phone rule, the seed password rule and the `body` field of `NO_UPDATABLE_FIELD` follow design
sections 3.3, 6.1 and 5.4; the lookup 404 rule for malformed strings follows OQ-096 a; the lookup access line follows
OQ-096 b; the last-admin reading follows OI-22; ADR-0005 is Accepted.

Still open:

1. **AC-8 and AC-15 conflict (design OI-1).** Self-registration with `role: ADMIN` and no token: AC-8 expects 201 with
   role USER, AC-15 expects 401 and no account. The code returns 401 and never downgrades silently. **BA to fix AC-8
   or AC-15.** Test: `test_self_registration_with_role_admin_is_refused_with_401_and_creates_nothing`.
2. **OI-37 (owner).** A request that sends the address the account already holds, differing only in letter case or in
   spaces, is not a change: 200. The design reads "no change" as the e-mail only, so the other valid fields of the same
   request are applied. ADR-0010 changes nothing in a whole request for a duplicate of another account. **Owner to
   confirm the reading.** Test: `test_seed_admin_sending_its_own_email_with_another_field_applies_only_the_other_field`.
3. **OQ-105 b (owner).** The seed admin has no lock and no rate limit; wrong passwords are counted and visible to ADMIN.
   **Owner to confirm that no further limit is wanted, and to accept the residual risk before release** (design 9.4).
4. **Design assumptions pending confirmation (design sections 9.1 and 9.2).** OI-4 and OI-5 (admin view and BLOCKED
   reads), OI-6 (no one changes their own role or status), OI-8 (token lifetime), OI-13 (age on the UTC date), OI-15
   (no forced password change for admin-created accounts), OI-18 (`/users/me` and `/health` are not named in REQ-001)
   and OI-19 (BR-24 scope for malformed IDs). The code uses the design values. **Owner or BA to confirm.**
5. **E-mail case rule for non-ASCII letters (OQ-006).** SQLite `NOCASE` folds ASCII letters only, so non-ASCII case
   variants are different e-mails. **BA or owner to confirm.**
6. **Protocol-level responses are plain text (ADR-0005).** Waitress answers a malformed request line, an invalid
   `Content-Length`, a body of 1 MiB or more, and idle connections without the JSON error body. Application errors,
   including framework 404, 405 and 500, use the JSON body. **Architect to decide whether this stays.**
7. **Not verified.** Concurrency at HTTP level beyond the repository-level tests (ten parallel writers on the counter);
   login load under the two-worker limit; Argon2 timing on the target host.
8. **Seed e-mail reservation (design 9.4).** The address `admin@gmail.com` cannot be used by any other account, whether or
   not an account holds it, and only a change of the rule frees it. **Owner to accept this trade-off before release.**
9. **Package version.** `pyproject.toml` stays at 1.2.0 by owner decision. It is not the contract version.
