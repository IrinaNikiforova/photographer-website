# user-service amendments (round 16 conflicts 4 to 7, owner decisions of 2026-12-01)

- Status: Decided by owner (2026-12-01). Items 1, 3 and 4 approved as proposed. Item 2 is reversed by owner decision Q8: the counter reset on unblock stays. The changes are applied to `services/user-service.md` (revision 3) and `openapi/user-service.yaml` (1.1.0). The code is not changed yet (see `docs/architecture/implementation-plan.md`).
- Date: 2026-12-01 (proposed 2026-12-01 by the architect)
- Related requirements: REQ-001 BR-54 (OQ-041), BR-25/BR-35 with BR-36 (OQ-014, OQ-076), BR-13 (OQ-043, AC-92), BR-2, BR-27 (OQ-009, AC-38, AC-84). Conflicts 1 to 3 are decided in ADR-0009 (OQ-038), ADR-0010 (OQ-044) and ADR-0011 (OQ-021).
- Scope: the four conflicts in `docs/requirements/open-questions.md`, section "Conflicts for the architect", that are not covered by an ADR.

Each item lists the owner decision, the design change, the OpenAPI change, the code the developer changes, and the tests affected. Tests that assert an old behaviour are rewritten to the decided rule with the reason recorded in the commit message. They are not deleted (CLAUDE.md, Testing).

## 1. Last-admin guard (OQ-041, BR-54, AC-85)

- Owner decision: approved. An ADMIN cannot block, or change to USER, the last other active ADMIN account. The refusal is 403 `ACCESS_DENIED`, nothing changes.
- Design: section 5.4 (block or demote). Delete: section 5.9 (ADR-0011).
- Open point (design OI-22, not blocking): the count excludes the target but includes the caller, who is an active ADMIN. As written, the guard refuses only when the caller's status changed by commit time. The owner is asked to confirm the intent.
- OpenAPI change: 403 described in the PATCH description (done, version 1.1.0).
- Developer files:
  - `services/user-service/app/accounts.py`: `update_user` (lines 159 to 196) and the status branch of `_validate_update` (around line 228 to 233). Add the guard inside the write transaction, before `replace_user_profile`.
  - `services/user-service/app/repository.py`: add a query that counts ACTIVE ADMIN rows excluding the target ID.
  - Tests: `tests/api/test_users_update.py` (add AC-85 cases: block the last other admin, demote it, allowed when a second admin exists) and `tests/unit/test_business_rules.py`.

## 2. Failed-login counter on unblock (OQ-014, BR-35, AC-89): reversed

- Owner decision Q8 (2026-12-01): the failed-login counter resets to 0 on a successful login **and** when an ADMIN unblocks the account. This reverses the proposal of the architect (remove the reset on unblock).
- Design change: none. Sections 5.2, 5.4, 6.2 and OI-9 already state the reset on unblock. OI-9 is marked resolved by Q8.
- OpenAPI change: none. The PATCH description keeps "Setting accountStatus from BLOCKED to ACTIVE (unblock) resets failedLoginAttempts to 0" and the login description states the reset on success.
- Code change: none. `services/user-service/app/accounts.py` `_merge` (lines 243 to 247, the reset on unblock) and `app/repository.py` `complete_login` (the reset on login) stay as they are.
- Tests: do not rewrite. `tests/api/test_users_update.py` `test_admin_unblock_resets_the_counter_so_one_failure_does_not_relock` (line 252) and `tests/api/test_sessions.py` `test_admin_unblock_restores_access_and_resets_the_counter` (line 127) keep their assertions. Add an AC-88 test: two failures, then a correct login, resets the counter to 0.
- Requirements: REQ-001 BR-35, AC-89 and the OQ-014 text still say that an ADMIN unblock does not reset the counter. The BA must change them to match Q8. Until then the requirement and the design conflict, and the design follows the owner.
- Consequence to note (OQ-076): the reset on unblock means an unblocked account gets a fresh count of 3 failures.

## 3. Special character rule (OQ-043, BR-13, AC-92)

- Owner decision: approved. A special character is one of the 32 printable ASCII punctuation characters. A space and any non-ASCII character are not special.
- Design change: section 3.3 (done). OI-11 resolved.
- OpenAPI change: `Password` schema description (done).
- Code (proposed): `services/user-service/app/validation.py`, function `_is_special` (lines 39 to 41). New body: `char.isascii() and char.isprintable() and not char.isalnum() and char != " "`.
- Existing data: stored hashes are not re-checked at login (design section 5.2). Users whose password relied on a space or a non-ASCII character can still log in. They cannot set that password again on change or reset.
- Developer files and tests:
  - `tests/unit/test_validation.py`: the parametrised test at lines 60 to 62 lists `" "`, `"é"` and `"€"` as special. These must now fail the policy. Rewrite the list to cover AC-92 (`Abc 12` and `Abc1é` refused). Keep the control-character test at line 66.
  - `tests/api/test_create_user.py` and `tests/api/test_password.py`: add AC-92 cases (HTTP 400, POLICY_NOT_MET).
- OQ-080 (length of a non-ASCII password in characters or bytes) is still open. Length counting is not changed.

## 4. Address removal (OQ-009, BR-2, BR-27, AC-38)

- Owner decision: approved. The address field is removed.
- Design change: sections 3.1 to 3.4, 5.1, 5.3, 5.4, 6.1 (done). OI-12 address part resolved.
- Migration: a new file `services/user-service/migrations/0002_drop_address.sql` with `ALTER TABLE users DROP COLUMN address;`. This needs SQLite 3.35 or later, the same minimum as `RETURNING`. Stored addresses are lost, as the owner intended.
- Behaviour after the change: a client that still sends `address` has the field ignored (unknown-field rule, design section 3.4). The response has no `address` key.
- OpenAPI change: `Address` schema and every `address` property removed; the create and PATCH text updated (done, version 1.1.0).
- Developer files:
  - `services/user-service/app/validation.py`: `ADDRESS_MAX_LENGTH` (line 23) and `validate_address` (lines 107 to 118).
  - `services/user-service/app/accounts.py`: the import (line 26), the field list (line 44), the create draft (line 106), the create validation (line 133), the update branch (lines 228 to 229).
  - `services/user-service/app/seed.py`: line 38 (`address=None`).
  - `services/user-service/app/views.py`: line 22 (the view key).
  - `services/user-service/app/repository.py`: lines 10, 28, 49, 87, 100, 110, 127 and 135 (select list, record field, mapping, insert, update).
  - `services/user-service/migrations/0002_drop_address.sql` (new).
  - `services/user-service/README.md`: line 113 (validation rules).
  - Tests: `tests/unit/test_validation.py` (import at line 14; tests at lines 152 to 164, remove); `tests/api/test_create_user.py` (line 30 field list; lines 79 to 94, rewrite as "an address in the body is ignored"); `tests/api/test_users_read.py` (line 17); `tests/api/test_users_update.py` (lines 35 to 41 and 50 to 51, rewrite the address cases as ignored fields; keep the phone case).

## Decided in ADR-0009, ADR-0010, ADR-0011 (not items of this file)

- Password change and admin reset keep the presenting token (ADR-0009, Q4).
- Duplicate e-mail on self-registration and e-mail change gets the success response; ADMIN creation keeps 409 (ADR-0010, Q5).
- Admin hard delete with guards, 200 with a JSON body (ADR-0011, Q6, Q7).

The file-by-file list for these is in `docs/architecture/implementation-plan.md`, section 2.

## Summary

| Item | Decision | Design sections changed | OpenAPI change | Code change | Tests |
|------|----------|-------------------------|----------------|-------------|-------|
| 1 Last-admin guard | Approved | 5.4, 5.9, OI-14 | PATCH description (403) | Yes | Yes |
| 2 Counter on unblock | Reversed (Q8): reset stays | OI-9 marked resolved only | None | None | Add AC-88 test; do not rewrite the two old tests |
| 3 Special characters | Approved | 3.3, OI-11 | Password description | Yes | Yes |
| 4 Address removal | Approved | 3.1 to 3.4, 5.1, 5.3, 5.4, 6.1 | Address removed | Yes, migration 0002 | Yes |

## Not verified

- No code was run or changed. The line numbers were checked against the current files on 2026-12-01 (`app/accounts.py`, `app/repository.py`, `app/routes.py`, `app/sessions.py`, `app/validation.py`, `app/views.py`, `app/seed.py`). They must be checked again when the developer starts.
