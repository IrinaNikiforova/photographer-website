# ADR-0011: Admin-only hard delete of user accounts

- Status: Accepted (owner, 2026-12-01); amended 2026-12-01 (owner decision: only the seed admin may delete another ADMIN account; the last-other-active-ADMIN rule does not apply to deletion); amended 2026-12-01, second amendment (owner decisions: only the seed admin may block, unblock, promote or demote another ADMIN account; self-delete is answered with 400 instead of 403; the seed-admin flag mechanism is confirmed, with a back-fill rule); amended 2026-12-01, third amendment (owner decisions 1 to 4: the seed admin cannot be blocked; another ADMIN may not change the profile or reset the password of an ADMIN account; the stored-value reading for an ADMIN target; the back-fill runs only in the start that applies migration 0003); amended 2026-12-01, fourth amendment (owner answers: the seed flag is set at creation at any start, and the back-fill runs only in the start that applies migration 0003; decision 8 lines only); amended 2026-12-01, fifth amendment (owner answers 1 to 3: the back-fill at migration 0003 matches the seed e-mail, in the same transaction and only in that start; no ADMIN account at 0003 means no flag and the start continues; the seed creation guard; decision 8 lines only); amended 2026-12-01, sixth amendment (owner final rules 1 to 5: a non-ADMIN holder of the seed e-mail refuses the start, even with a flagged account or no ADMIN; the back-fill flags only an ADMIN holder; decision 8 lines, and the no-ADMIN case of the fifth amendment, only); amended 2026-12-01, seventh amendment (owner answer on OI-35, option 2: the start continues with the flagged account; decision 8 lines only). Changes the user-service scope: deletion was out of scope under BR-34, superseded by BR-53.
- Date: 2026-12-01 (amended 2026-12-01, seven times)
- Related requirements: REQ-001 BR-53 (STATED, round 16, OQ-021; wording Proposed), BR-34 (superseded), BR-24, BR-33, BR-54 (applies to block and demotion only, not to deletion, after the 2026-12-01 amendment), AC-80 to AC-83 (Proposed), AC-34, AC-36, AC-85 (block and demotion only). BR-29, AC-47 and AC-48 (ADMIN may change role and status) are narrowed for ADMIN targets by the second amendment (seed admin only); the BA records this in REQ-001. OQ-078: (a) ADMIN deleting own account, answered (refused); (b) deleting the last other ADMIN, answered by the owner on 2026-12-01 (the rule does not apply to deletion); (c) data of the deleted account in REQ-002 and REQ-003, and re-use of the e-mail, proposed in decision 6 and not changed by this amendment; (d) hard or soft delete, answered (hard).
- Related ADRs: ADR-0002 (IDs only across services), ADR-0003 (token rows), ADR-0007 (service split), ADR-0010 (duplicate e-mail), ADR-0001 (no events in the MVP).

## Owner decision (2026-12-01)

- Q6: accepted. Hard delete by an ADMIN only. An ADMIN cannot delete their own account (answered with 400 since the second amendment, 2026-12-01; it was 403). ~~An ADMIN cannot delete the last other active ADMIN.~~ *(Amended 2026-12-01, see the Amendment section: the last-admin refusal does not apply to deletion. Deleting another ADMIN is further limited to the seed admin.)* Other services keep stale IDs (decisions 1, 2, 5 and 6).
- Q7: accepted. A successful operation without a body returns 200 with a JSON body, not 204 (decision 3). This is a platform rule and is recorded in overview section 3.4.

## Amendment (2026-12-01, owner decision)

This amendment changes decisions 5 and 8 below. Everything else in this ADR is unchanged.

- **Seed-admin rule.** Only the seed admin (the admin account created at first start from the seed e-mail `admin@gmail.com`) may delete another ADMIN account. Any other ADMIN that calls `DELETE` on an ADMIN target gets 403 `ACCESS_DENIED`.
- **Last-admin rule not applied to deletion.** The "last other active ADMIN" refusal (BR-54, AC-85) does not apply to `DELETE`. It still applies to blocking and demoting (BR-54, AC-85, OQ-041; design section 5.4), unchanged.
- **Unchanged:** an ADMIN may delete a USER account of any status (decision 1 and the USER rows of section 5.9). The delete is a hard delete, and success returns 200 with a JSON body (decision 3, Q7). Self-delete was refused with 403 under this amendment; the second amendment below changes it to 400.
- **Seed identification (proposed in this amendment; confirmed by the owner in the second amendment, OI-25).** The code must recognise the seed admin without a new public field. Decision 8 is a stored internal flag set by the seed step at creation.

## Second amendment (2026-12-01, owner decision)

This amendment changes decisions 5 and 8 below and the consequences. Decisions 1 to 4, 6 and 7 are unchanged.

- **Seed-only changes of an ADMIN account.** Only the seed admin may change the `accountStatus` (block or unblock) or the `role` (promote to ADMIN or demote to USER) of another ADMIN account, and only the seed admin may delete an ADMIN account. Any other ADMIN gets 403 `ACCESS_DENIED` for PATCH of an ADMIN target with a changed status or role, and for DELETE of an ADMIN target. Nothing in the request changes. USER targets are unchanged: any ADMIN may change their status and role, and delete them.
- **Self-delete is 400.** An ADMIN who deletes their own account gets 400 `VALIDATION_FAILED`, not 403 (decision 5 gives the code).
- **Seed flag confirmed (OI-25).** The owner confirmed the flag mechanism of decision 8, and the seed existence check uses the flag, not the e-mail. The back-fill rule for a database created before migration 0003 is in decision 8.

## Third amendment (2026-12-01, owner decisions 1 to 4)

This amendment changes decisions 5 and 8 below (the third-amendment lines only). Decisions 1 to 4, 6 and 7, and the consequences, are unchanged.

- **Seed admin cannot be blocked.** A request that sets the seed admin's `accountStatus` to BLOCKED gets 403 `ACCESS_DENIED` from any caller (decision 5).
- **Another ADMIN may not change an ADMIN account's profile or reset its password.** Only the seed admin may change the profile fields (`firstName`, `lastName`, `phoneNumber`, `email`, `dateOfBirth`) of another ADMIN account, or force-reset its password. Any other ADMIN gets 403 `ACCESS_DENIED`, and nothing in the request changes (decision 5).
- **Stored-value reading.** For an ADMIN target, a value equal to the stored value is not a change and is accepted (200, no change). A value that differs from the stored value gets 403 for a non-seed ADMIN (decision 5).
- **Seed flag back-fill runs once (decision 8).** The back-fill runs only in the start that applies migration 0003, in the same transaction as that migration. A later start does not back-fill.

Design: `docs/architecture/services/user-service.md` revision 9 (sections 5.4, 5.5, 5.9, 6.1; OI-26 resolved, OI-27 to OI-29 open). Contract: `docs/architecture/openapi/user-service.yaml` 1.4.1 (text only).

## Fourth amendment (2026-12-01, owner answers on the seed admin)

This amendment changes decision 8 only (the decision 8 lines). Decisions 1 to 7 and the consequences are unchanged. The decision 5 line about the login lockout of the seed admin (design OI-28) is not changed here; the owner's answer on that point is recorded in the design (section 6.2, OI-28).

- **Flag at creation, at any start (owner answer, OQ-100).** The seed step sets `is_seed_admin` to 1 whenever it creates the seed account, at any start, including a start after migration 0003 that re-creates a deleted seed account. This replaces the "set once only" wording of the second and third amendments (round 24, decision 3).
- **Back-fill only in the migration 0003 start.** The back-fill flags an existing account that has the seed e-mail and no flag. It runs only in the start that applies migration 0003, in the same transaction. A later start never runs it.
- **Residual case resolved (design OI-29).** When the seed e-mail is held by an account without the flag after migration 0003, the start is refused. The start-up message names only the setting `SEED_ADMIN_PASSWORD` and never its value (owner answer, OQ-107).

Design: `docs/architecture/services/user-service.md` revision 10 (sections 3.1, 6.1 steps 2, 3 and 6; OI-29 resolved, OI-30 open). Contract: `docs/architecture/openapi/user-service.yaml` 1.4.1 (no schema change).

## Fifth amendment (2026-12-01, owner answers 1 to 3)

This amendment changes decision 8 only (the decision 8 lines). Decisions 1 to 7 and the consequences are unchanged.

- **Back-fill by e-mail at migration 0003 (owner decision 1; OQ-108 superseded).** The back-fill flags the account whose e-mail is `admin@gmail.com` (case-insensitive) and that has no flag. It runs in the same transaction as migration 0003, only in the start that applies it. The first-ADMIN-by-creation-date rule is withdrawn.
- **No ADMIN account at migration 0003 (owner decision 2; OQ-109 answered).** When no account with role ADMIN exists at that point, no flag is set and the start continues. *(Superseded in part by the sixth amendment: a non-ADMIN holder of the seed e-mail now refuses the start, even when no ADMIN exists.)*
- **Seed creation guard (owner decision 3; OQ-110 answered).** The seed step creates the seed account only when no account has the flag and no account holds the seed e-mail. A flagged account that exists stops the creation.
- Design: `docs/architecture/services/user-service.md` revision 11 (sections 3.1, 3.2, 6.1 steps 2, 3 and 6; OI-30 resolved, OI-31 and OI-32 closed, OI-33 and OI-34 open). Contract: `docs/architecture/openapi/user-service.yaml` 1.4.1 (no change).

## Sixth amendment (2026-12-01, owner final rules 1 to 5)

This amendment changes the decision 8 lines only. It also supersedes the no-ADMIN case of the fifth amendment's owner decision 2 (OQ-109): a start with no ADMIN account no longer continues when a non-ADMIN account holds the seed e-mail. Decisions 1 to 7 and the consequences are unchanged.

- **Refusal of a non-ADMIN holder (rule 1).** The start is refused whenever the seed e-mail `admin@gmail.com` (case-insensitive) belongs to an account whose role is not ADMIN, with or without a flagged account, and even if no ADMIN account exists. The refused account is neither changed nor flagged. The start-up message names only `SEED_ADMIN_PASSWORD`.
- **Unflagged ADMIN holder (rule 2).** With no flagged account, an unflagged ADMIN holder of the seed e-mail is refused, as in the fourth amendment. With a flagged account present, the owner has not answered; this amendment does not decide that case (design OI-35). **Resolved by the owner, 2026-12-01, seventh amendment: option 2.**
- **Back-fill to an ADMIN only (rule 3).** The migration 0003 back-fill flags the account whose e-mail is the seed e-mail only if its role is ADMIN. With no holder, no flag is set and the start continues to the seed step.
- **Flagged account and seed login (rule 4).** The flagged account is the seed admin whatever its e-mail. It logs in with its own current e-mail and the seed login of BR-19, with the stored password.
- **No second flagged account (rule 5).** The seed step never creates a second flagged account.

Design: `docs/architecture/services/user-service.md` revision 12 (sections 3.1, 3.2, 5.4, 6.1 steps 2, 3 and 6, and the consequences of 6.1; OI-33 and OI-34 resolved for the non-ADMIN case; OI-35 open). Contract: `docs/architecture/openapi/user-service.yaml` 1.4.1 (no change).

## Seventh amendment (2026-12-01, owner answer on OI-35)

This amendment changes the decision 8 lines only. Decisions 1 to 7 and the consequences are unchanged.

- **Unflagged ADMIN holder with a flagged account present (option 2 of OI-35).** When a flagged account exists and an unflagged ADMIN account holds the seed e-mail `admin@gmail.com`, the service starts. The flagged account is the seed admin. The unflagged ADMIN account is neither changed nor flagged. No refusal applies (REQ-001 BR-53 scope sub-rule (b); AC-122).
- **Unchanged:** the refusal of a non-ADMIN holder (sixth amendment, rule 1), the refusal of an unflagged ADMIN holder when no flagged account exists (sixth amendment, rule 2), the back-fill to an ADMIN holder only, and the seed flag rules.

Design: `docs/architecture/services/user-service.md` revision 13 (sections 6.1 step 3, 9.2 OI-35, 10.11 item 5). Contract: `docs/architecture/openapi/user-service.yaml` 1.4.1 (no change).

## Context

The owner answered OQ-021: an ADMIN can delete a user, and a USER cannot delete their own account. The accepted design and the test-automation design say there is no delete operation. Adding one changes the OpenAPI contract, so it needs owner approval first (CLAUDE.md).

Deleting an account affects data in other services. `photo-service` keeps `selectedUserId` and likes. `catalog-booking-service` keeps bookings with a `userId`. ADR-0002 forbids cross-service foreign keys, and ADR-0001 forbids events in the MVP, so no service is told about the deletion.

## Decision

1. **Operation:** `DELETE /api/v1/users/{userId}`, ADMIN token only.
2. **Hard delete.** The `users` row is removed. Its `auth_tokens` rows are removed by the existing `ON DELETE CASCADE` (foreign keys are on, design section 4). No tombstone and no audit table (OQ-023: no audit trail is required).
3. **Response: 200 with a JSON body** `{"id": "<deleted id>", "deleted": true}`. The confirmed code set has no 204 (OQ-037), and AC-80 expects 200. The api-conventions skill says DELETE returns 204; the owner's confirmed set wins (skill and owner decision disagree, reported in Q7).
4. **Check order** (user-service design section 2.2): authentication (401 without a valid token) → malformed `userId` (404 `USER_NOT_FOUND`) → role (USER: 403 for own or other ID, AC-81) → existence (404 `USER_NOT_FOUND`, AC-83) → guards below → delete in one `BEGIN IMMEDIATE` transaction.
5. **Guards (Q6, amended 2026-12-01):**
   - **Self-delete: 400 (second amendment, owner decision 2026-12-01; was 403).** An ADMIN cannot delete their own account. The response is 400 `VALIDATION_FAILED` with the detail code `VALUE_NOT_ALLOWED` on field `userId`. The code choice: the contract's `Error.code` enum has no code for a refused self-operation. `VALIDATION_FAILED` and the detail code `VALUE_NOT_ALLOWED` already exist in that enum, so no new code is added. The owner may prefer a new code; that would be a contract change needing approval. Confirmed by the owner on 2026-12-01 (third amendment, owner decision 5): no new code (design OI-26 a, resolved). The self-delete rule follows OQ-039 (no self-change of role or status) and BR-28. Answer to OQ-078 (a).
   - **Seed-admin rule for an ADMIN target (owner decision 2026-12-01; second amendment for block, unblock, promote and demote; third amendment for profile fields and password).** If the target has role ADMIN, only the seed admin may delete it, block or unblock it, change its role, change its profile fields, or reset its password. Any other ADMIN gets 403 `ACCESS_DENIED` and nothing changes; the whole request is refused. The rule covers `DELETE`, `PATCH` and the forced password reset (design sections 5.4, 5.5 and 5.9). For `PATCH` and a non-seed ADMIN, a value equal to the stored value is not a change and is accepted (design OI-7; third amendment, stored-value reading). The caller's seed status and the target's role are read inside the write transaction (decision 8 and design sections 5.4 and 5.9). The shared admin-write check of design section 5.4 runs first in that transaction.
   - **The seed admin cannot be blocked (third amendment, owner decision 1, 2026-12-01).** A request that sets the seed admin's `accountStatus` to BLOCKED gets 403 `ACCESS_DENIED` from any caller, the seed admin included, and nothing in the request changes (design section 5.4). Whether the login lockout (BR-35) may block the seed admin is open (design OI-28).
   - **No last-admin count on deletion (owner decision 2026-12-01; OQ-078 b).** The "last other active ADMIN" refusal of the original decision is removed for `DELETE`. The delete runs in one `BEGIN IMMEDIATE` transaction with the guard re-checked. BR-54 and AC-85 still refuse the block and demotion of the last other active ADMIN.
   - The seed admin cannot be deleted through the API: its own delete is refused (400, self-delete), and any other ADMIN is refused by the seed-admin rule (403). The seed recreates the account on the next start only if the row was removed outside the API (OQ-024, OI-17).
6. **Data of the deleted account in other services (answer to OQ-078 c and d, proposed).**
   - The user-service does not notify other services. The references stay as stale IDs. They are not reused, because each new account gets a new random UUID.
   - `photo-service`: a photo whose `selectedUserId` is the deleted account keeps the stale ID. The ADMIN can set the selection to another user or to none. The deleted account's likes stay in the like counts until the photo is changed or deleted. Known limitation, accepted for the MVP.
   - `catalog-booking-service`: bookings of the deleted account stay as history with the stale `userId`. An ADMIN can cancel them.
   - A deleted account's e-mail can be registered again (a new account, a new ID).
   - A stronger cleanup needs events or a background job. That is a future ADR (ADR-0001 excludes events today).
7. **Soft delete is not chosen.** A soft delete would keep the e-mail reserved and would need every read to filter it. The owner asked for deletion, not deactivation. Q6 asks the owner to confirm hard delete.
8. **Identifying the seed admin (added by the 2026-12-01 amendment; mechanism confirmed by the owner on 2026-12-01, OI-25).** The guards in decision 5 need to know whether the caller is the seed admin. The confirmed mechanism:
   - A new internal column `users.is_seed_admin INTEGER NOT NULL DEFAULT 0 CHECK (is_seed_admin IN (0, 1))`, added by migration `0003_seed_admin_flag.sql`.
   - The seed step sets it to 1 whenever it creates the seed account, at any start, including a start after migration 0003 that re-creates a deleted seed account (design section 6.1, step 6; fourth amendment). No other code path sets it, except the back-fill below. The seed step creates the seed account only when no account has the flag and no account holds the seed e-mail (seed creation guard, fifth amendment; design section 6.1, step 3). The seed step never creates a second flagged account (sixth amendment, owner rule 5).
   - A partial unique index `ON users (is_seed_admin) WHERE is_seed_admin = 1` allows at most one seed row.
   - The flag is not in any request allow-list, not in any response, and not in the OpenAPI contract. It is not a public field. Clients cannot read or set it.
   - The flagged account is the seed admin whatever its e-mail (sixth amendment, owner rule 4). It logs in with its own current e-mail and the seed login of BR-19, with the same password as the seed admin (the stored password). The seed step never creates a second flagged account (owner rule 5).
   - **The seed existence check uses the flag, not the e-mail (owner decision 2026-12-01; design section 6.1, step 3).** A start with a flagged row skips the seed steps 4 to 6 and reads no seed setting.
   - **Back-fill rule (owner decision 2026-12-01; third amendment, owner decision 3).** For a database created before migration 0003, the account whose e-mail matches the seed value (`admin@gmail.com`, case-insensitive) and that has no flag is flagged, as the e-mail criterion of BR-19 (fifth amendment; the first-ADMIN-by-creation-date rule is withdrawn). The e-mail is used only for this one-time back-fill; the runtime identifier remains the flag. The back-fill runs only in the start that applies migration 0003 (detected by `PRAGMA user_version`), in the same transaction as that migration, so a failed start is retried whole. A later start does not back-fill, so a non-seed account that later holds the seed e-mail is never flagged by the back-fill. If no such account exists, the seed creates the account and sets the flag (step 6). The back-fill flags only an account whose role is ADMIN (sixth amendment, owner rule 3). A holder of the seed e-mail whose role is not ADMIN is not flagged and refuses the start (sixth amendment, owner rule 1). With no holder, no flag is set and the start continues. Design section 6.1, step 2 and OI-26 (c) (resolved). A residual case, where the seed e-mail is held by an account without the flag after migration 0003, refuses the start (fourth amendment; design OI-29, resolved): the start-up message names only `SEED_ADMIN_PASSWORD` and never its value. Sixth amendment (owner rule 1): the refusal applies whenever an account holding the seed e-mail is not a flagged ADMIN account, so a non-ADMIN holder is refused with or without a flagged account, and even if no ADMIN exists. An unflagged ADMIN holder while a flagged account exists does not refuse the start: the start continues with the flagged account as the seed admin, and the unflagged account is not changed (seventh amendment; design OI-35, resolved). Design OI-30 is resolved by the e-mail criterion (owner decision 1, fifth amendment); its residual outcomes are recorded in design section 9.2.
   - Alternatives rejected:
     - *Match on the e-mail `admin@gmail.com`.* Rejected. Any ADMIN can change any account's e-mail (BR-29), so the e-mail does not identify the seed account, and another account could take the address.
     - *A fixed or derived UUID for the seed account.* Rejected. IDs are random UUID v4 values (design section 3.1), and a recreated seed account would reuse an ID, which decision 6 forbids.
     - *A separate table holding the seed user ID.* Rejected. It gives the same answer as a column for one row, with an extra table and foreign key and no benefit.

## Alternatives considered

- **A. Hard delete with stale references (chosen).** Simple and matches the request. Stale IDs are harmless because no one can log in as them and IDs are not reused.
- **B. Soft delete (`deleted_at`, BLOCKED-like state).** Keeps the e-mail reserved and keeps history readable. Adds a state to every query and a second meaning of "exists". Not chosen for the MVP; the owner has not asked for history.
- **C. Cascading deletion to photo and booking services, in a client-driven sequence.** The client would clear selections and cancel bookings before deleting. Not atomic, and it puts the consistency rule in the client. Rejected for the MVP.
- **D. Events (a delete event consumed by the other services).** Right for consistency, but a new messaging component. Rejected by ADR-0001 for now.

## Consequences

Positive:
- A clear, testable operation with the same error model as the rest of the contract.
- No cross-service writes. Each service keeps its own data.

Negative:
- Stale IDs in photo and booking data, and like counts that include a deleted account's likes. Visible to ADMIN users only.
- The seed admin cannot be deleted through the API. Recreation on start (OQ-024) applies only when the row is removed outside the API.
- Deleting never removes the calling ADMIN, so the caller stays the ACTIVE ADMIN that made the request. Block and demotion keep the BR-54 guard, so the last-admin protection is still in place for those operations.
- Only the seed admin can delete, block, unblock, promote or demote another ADMIN account. Other ADMINs get 403 for those operations on an ADMIN target. The BR-54 count still applies to the seed admin's block and demotion.
- Self-delete returns 400 `VALIDATION_FAILED` (detail `VALUE_NOT_ALLOWED`), which is a validation-class status for a refused business operation. This is the owner's choice; the api-conventions skill describes 400 as malformed input or a failed field check (reported as a conflict for the owner, design OI-26).
- The contract gains a DELETE, so the QA design that says "no delete endpoint" (`docs/architecture/test-automation.md`) must change after approval.
- The amendment adds one column and one migration (`0003_seed_admin_flag.sql`) to the user-service schema.

Follow-up work:
- Owner decisions Q6 and Q7 are recorded (2026-12-01). The 2026-12-01 amendment (seed-admin rule, last-admin rule not applied to deletion) is recorded above. Implementation is pending (`docs/architecture/implementation-plan.md`, group 2.7).
- Developer (after approval): `app/routes.py` (add `DELETE` to the `/api/v1/users/{userId}` route; `methods` at line 75), `app/accounts.py` (a `delete_user` method with the guards; remove the last-admin count from the delete path, currently at line 320), `app/repository.py` (a delete statement; the seed flag read; the migration 0003; the seed insert sets the flag in `app/seed.py`). Tests: AC-80 to AC-83, self-delete refusal, the seed-admin rule (non-seed ADMIN deleting an ADMIN 403; seed deleting an ADMIN 200; seed deleting the last other ADMIN 200), and USER target by any ADMIN 200.
- Architect: update `docs/architecture/services/user-service.md` (revision 7, done with this amendment), `docs/architecture/openapi/user-service.yaml` (1.3.0, done) and the implementation plan (group 2.7, done).
- Second amendment (2026-12-01): `docs/architecture/services/user-service.md` revision 8; `docs/architecture/openapi/user-service.yaml` 1.4.0 (PATCH and DELETE descriptions, DELETE 400 response); `docs/architecture/implementation-plan.md` groups 2.5 (seed-only PATCH rule and tests) and 2.7 (self-delete 400, flag back-fill, tests). Migration 0003 must be in place before the seed-only rules are coded.
- Third amendment (2026-12-01): `docs/architecture/services/user-service.md` revision 9; `docs/architecture/openapi/user-service.yaml` 1.4.1 (text only); `docs/architecture/implementation-plan.md` revision 9, groups 2.5 and 2.7 (seed block, profile and password rule, stored-value reading, back-fill only in the migration start). The developer must also check the back-fill code against the transaction rule.
- Fourth amendment (2026-12-01): `docs/architecture/services/user-service.md` revision 10; `docs/architecture/implementation-plan.md` revision 10, group 2.7 (flag at creation, refusal naming `SEED_ADMIN_PASSWORD`, tests). Design OI-30 (the e-mail-only back-fill at 0003) is open for the owner.
