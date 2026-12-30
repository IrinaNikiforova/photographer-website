# ADR-0010: A duplicate e-mail on self-registration and e-mail change gets the success response

- Status: Accepted (owner, 2026-12-01). Amended (owner, 2026-12-01): decision 1 gains the seed e-mail exception (REQ-001 BR-68, AC-123). Amended again in place (owner, 2026-12-01; design revision 15): one sentence under decision 1 on the same-address rule (REQ-001 BR-70, AC-125). The owner accepted the trade-offs listed in Consequences (Q5).
- Date: 2026-12-01
- Related requirements: REQ-001 BR-52 (STATED, round 16, OQ-044), AC-7, AC-41, AC-58 (replace the 409 of the earlier draft); BR-7 (unique e-mail); BR-68, BR-70, AC-123 and AC-125 (seed e-mail exception and same-address rule, amended 2026-12-01). Open: OQ-077 (consequences: a registrant who cannot log in, admin-created duplicates, recovery path), OQ-020b (password recovery is out of scope).
- Related designs and contracts: `docs/architecture/services/user-service.md` sections 5.1, 5.4, 9.4 and 4 rule 3; `docs/architecture/overview.md` section 3.4 and the security table; `docs/architecture/openapi/user-service.yaml` (409 responses at lines 85 and 177).

## Owner decision (2026-12-01)

- Q5: accepted. A duplicate e-mail on self-registration and on e-mail change gets the success response, with no account change (decisions 1 and 2). An ADMIN who creates a user with a duplicate e-mail keeps 409 `EMAIL_ALREADY_REGISTERED` (decision 3).
- Architect reading of "no account change", recorded for the owner to confirm: a PATCH whose `email` is taken changes nothing at all, including other fields in the same request, and returns the stored record with HTTP 200.
- Not answered by the owner: the support path for a registrant who cannot log in (Consequences, OQ-077). It is outside the system and does not block the implementation.

## Context

The owner decided (OQ-044) that the system sends no e-mail in the MVP, and that a duplicate e-mail gets the same response as a success. No account is created or changed. The accepted design answers a duplicate with 409 `EMAIL_ALREADY_REGISTERED`, which lets anyone check whether an address is registered (design section 9.4 records that trade-off).

The uniqueness rule (BR-7, case-insensitive, enforced by the unique index `ux_users_email_nocase`) stays. Only the answer changes.

## Decision

1. **Self-registration (`POST /api/v1/users`, no token, or a USER token refused by BR-14).** A duplicate e-mail returns the same status, headers and body shape as a successful self-registration: **201**, with a body that is the self view (the same fields as AC-1, without `failedLoginAttempts` and `createdAt`).
   - The `id` in the body is a new random UUID v4 that is **not stored**. The other fields show the submitted values.
   - The request takes the same path as a new registration up to the insert: the password is validated and hashed before the write transaction (ADR-0004), so the timing is close. The insert hits the unique index, and the service returns the response above instead of an error. No row is written.
   - The response reveals nothing about the existing account.
   - **Seed e-mail exception (amended 2026-12-01; owner decision; REQ-001 BR-68, AC-123).** The e-mail `admin@gmail.com`, compared case-insensitively after trimming, is refused with **409 `EMAIL_ALREADY_REGISTERED`** whether or not an account holds it, and nothing is stored. The check runs after body validation and before hashing. This is the only e-mail for which self-registration does not return the success response. Amended 2026-12-01: for an e-mail change, a request that sends the address the account already holds, differing only in letter case or in leading or trailing spaces, is not a change and gets 200 with no change, not 409 (REQ-001 BR-70, AC-125).
2. **E-mail change (`PATCH /api/v1/users/{userId}`, `email` set to an address used by another account).** The response is **200** with the self view of the caller, as on success. The stored state is shown: the e-mail is **unchanged**, so the body shows the caller's old address. The caller learns only about their own account.
   - Option rejected: echoing the requested address. It would show a change that did not happen, and a later GET would contradict it.
3. **Admin creation (`POST /api/v1/users` with an ADMIN token).** Not covered by OQ-044. Proposed: keep **409 `EMAIL_ALREADY_REGISTERED`** (OQ-077 part c). The caller is an ADMIN who already has full read access, so the enumeration concern does not apply to them, and the admin needs the error to correct the input. Owner decision Q5: kept (2026-12-01).
4. **Contract changes.** Remove the 409 response from `POST /api/v1/users` (for anonymous and USER-token callers) and from `PATCH /api/v1/users/{userId}`. Add the success descriptions above. Keep `EMAIL_ALREADY_REGISTERED` in the `Error.code` enum, because admin creation still uses it.
5. **The uniqueness guarantee holds.** Two accounts can never share an address (BR-7). The database index is the only guard; no check-then-insert.

## Alternatives considered

- **A. 409 for a duplicate (current design, AC-7 of the earlier draft).** Gives the registrant a clear signal, and allows enumeration by anyone. The owner has changed this (OQ-044). Not proposed.
- **B. Same success response with a fresh, unstored `id` (chosen).** Matches the owner's answer. The cost is described below.
- **C. Send an e-mail to the address ("you already have an account").** Needs an e-mail flow, which the owner has ruled out (OQ-031, no e-mail in the MVP).
- **D. Return 202 "accepted" for every registration.** Would also hide the difference, but a 202 is not a result the registrant can act on, and the contract would need a new status meaning. Rejected: the owner's answer says the same response as success.

## Consequences

Positive:
- A caller cannot learn from the create or e-mail-change responses whether an address is registered. The account-enumeration risk of the registration path is closed (design section 9.4 is withdrawn).
- No new status code, no new error code, no state added.

Negative and user-facing (the owner must accept these):
- **A person who already has an account and registers again gets "success" and no account.** They cannot log in with the password they just submitted, unless it is the password of the existing account. The system gives no signal (OQ-077 part a).
- **There is no recovery path in the MVP.** Password recovery is out of scope (OQ-020b), and no e-mail is sent. A person who forgets they registered can only be helped by an ADMIN, who can read a user only by ID and cannot search by e-mail. Support must be defined outside the system.
- **The returned `id` is not real.** A client that stores the `id` from a registration response will get 404 later. The API documentation must say so.
- **The e-mail-change response shows the old address.** Only the caller sees it, but the body is not byte-identical to a success. The owner should accept this reading of "the same response".

Follow-up work:
- Owner: Q5 accepted (2026-12-01). The support path for a registrant who cannot log in is still undefined; it is open for the owner and does not block the implementation.
- Developer (after the owner's approval of the OpenAPI change): `app/accounts.py` `create` and the duplicate raise (line 64 `ApiError(409, ...)`) and the insert path (around lines 100 to 110); the e-mail change path in `update_user`; `app/repository.py` insert and update (map the unique-index violation). Update `tests/api/test_create_user.py` (lines 138 to 152, which expect 409) and `tests/api/test_users_update.py` (lines 83 to 86). Add tests that a duplicate response equals a success response in status and keys, and that no row is written.
- QA (not changed here): `docs/qa/test-plans/REQ-001-user-management.md` (R-9 expects 409) and the test cases for AC-7, AC-41 and AC-58.
