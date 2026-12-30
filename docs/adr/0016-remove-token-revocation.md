# ADR-0016: No token revocation in the MVP; tokens end by expiry; local sign-out only

- Status: Accepted
- Date: 2026-12-14
- Related requirements: REQ-001 BR-25, BR-35, BR-40, BR-43, BR-46, BR-55 (WITHDRAWN), AC-27, AC-28, AC-53, AC-54, AC-61, AC-90 (WITHDRAWN), AC-91 (WITHDRAWN); OQ-036 (answered 2026-12-14), OQ-038 (conflict, closed by this ADR), OQ-079 (no longer applies); REQ-004 BR-8, AC-24 (token expiry is referenced there).
- Supersedes in part: ADR-0003 (decision 6, all bullets, and the revocation parts of its consequences and follow-up work; see the list below). ADR-0009 (superseded in full as to revocation; see the list below).

## Context

REQ-001 round 40 (owner decision, 2026-12-14, OQ-036) changed the token rules in four ways:

1. **No token revocation in the MVP.** BR-55 is WITHDRAWN. It required that a password change or an ADMIN reset end the target's tokens, except the presenting token (ADR-0009). The owner has withdrawn it. AC-90 and AC-91 (the tests of BR-55) are WITHDRAWN. AC-53 and AC-54 keep their password outcomes and no longer revoke any token.
2. **Logout is local sign-out only.** The browser ends the signed-in state. The server has no sign-out endpoint and no call is made to the user-service (also reflected in ADR-0014, decision 10).
3. **No token refresh.**
4. **Token lifetime 8 hours** from issuance (owner confirmation, recorded in this ADR; see Consequences for the record that still needs updating).

Accepted ADR-0003 (decision 6) and ADR-0009 (decisions 1 to 4 and 6) describe the revocation that the owner has now withdrawn. The design (`docs/architecture/services/user-service.md`, sections 5.5, 6.3, OI-3) and the OpenAPI contract (`docs/architecture/openapi/user-service.yaml`) describe the same revocation. OQ-038 records this conflict. CLAUDE.md says accepted ADRs are not edited and that a new ADR replaces them, so this ADR states the supersession and leaves the old ADRs' text unchanged.

Other things that stay unchanged:

- A token is still an opaque bearer token, stored as a SHA-256 hash, sent in `Authorization: Bearer` (ADR-0003, decisions 1, 3, 7 and 8).
- Each request still checks the token hash, the expiry and the account status against the `users` row (ADR-0003, decision 5). Role and status changes still take effect on the next request (BR-29, AC-47, AC-48).
- Deleting an account (ADR-0011) removes its `auth_tokens` rows by cascade. That is removal of the account, not token revocation, and the account join already rejects its tokens. This ADR does not change ADR-0011.

## Decision

1. **Password change (user or ADMIN) does not end any token.** No token row is deleted when a password changes. The presented token and all other tokens of the user stay valid until their own expiry. Source: BR-43, BR-55 WITHDRAWN, AC-53.
2. **ADMIN password reset does not end any token.** The target's tokens stay valid until their own expiry. Source: BR-43, BR-55 WITHDRAWN, AC-54.
3. **Token lifetime is 8 hours** (28800 seconds) from issuance, absolute. No sliding renewal, no refresh token. Configuration `AUTH_TOKEN_TTL_SECONDS`, default `28800`. Source: owner confirmation (OI-8, OQ-036). This decision confirms ADR-0003 decision 4 and does not change it.
4. **Sign-out is local only.** There is no server-side logout endpoint. `DELETE /api/v1/sessions/current` (named as a possibility in ADR-0003, follow-up work) is not added. A signed-out client's token remains valid at the user-service until it expires (at most 8 hours). Source: OQ-036 (a), ADR-0014 decision 10.
5. **Blocking (lock) does not delete token rows.** The lock sets `account_status = BLOCKED` and nothing else. The question of whether a BLOCKED account's existing tokens stop validating at the next request is **open, see Question Q1 below**. Recommendation is stated there.
6. **Account deletion** keeps the cascade of ADR-0011. It is not a revocation rule.
7. **No revocation list, no token-state table, and no new state** is added for any of the above. The only token-related write at login is the existing purge of expired rows (ADR-0003, follow-up work).

### Question Q1 (for the owner): do a BLOCKED account's existing tokens stop at the next request?

The owner has not stated this point. Decisions 1 to 4 do not decide it. Source of the question: BR-25 and AC-28 (approved) require that a BLOCKED user "receives an authentication error and sees nothing" through a token they hold, which points to rejection at once. ADR-0009 decision 4 and design sections 5.4 and 6.3 also delete the account's tokens when it is blocked. That deletion is a revocation, so the owner's "no revocation" decision cuts against it.

Options:

- **A. Status check on every request, no rows deleted (recommended).** A token of a BLOCKED account gets 401 `AUTHENTICATION_FAILED` at the next request. The rows stay. This is the mechanism ADR-0003 decision 5 already describes ("No token list is needed for locks"). It meets BR-25 and AC-28 without a revocation. Side effect: after an ADMIN unblocks the account, its earlier tokens work again until their own expiry, so the user does not need to log in again. Within the 8-hour window only.
- **B. Block deletes the account's token rows (today's design, sections 5.4 and 6.3; ADR-0009 decision 4).** Strongest lock, and an unblocked user must log in again. But it is a token revocation, which the owner has ruled out for the MVP. Not recommended unless the owner wants a revocation for locks only.
- **C. Tokens of a BLOCKED account stay valid until expiry (no status check on tokens).** Simplest in code, but it breaks BR-25 and AC-28 for up to 8 hours, and those criteria are approved. It would need a requirement change first. Not recommended.

**Recommendation: option A.** The owner must confirm it. Until confirmed, the developer must not implement the lock-time deletion (B) or the no-check behaviour (C). Decision 5 above is written so that it holds for A; if the owner chooses B, decision 5 is amended before Accepted.

## Superseded statements

### ADR-0003 (Accepted), superseded in part by this ADR

| ADR-0003 location | Statement | Status after this ADR |
|---|---|---|
| Decision 6, bullet 1 | A BLOCKED account is rejected on the next request; no token list is needed for locks | Kept as option A of Q1. Final wording waits for the owner's answer. |
| Decision 6, bullet 2 | Password change deletes all of the user's tokens | Superseded by this ADR (decision 1). It was already superseded by ADR-0009; this ADR withdraws the ADR-0009 replacement too. |
| Decision 6, bullet 3 | Logout is not designed here; it depends on OQ-036 | Superseded by this ADR (decision 4): local sign-out only. |
| Consequences, Follow-up work, bullet 1 | Owner: confirm that a password change revokes all tokens | Superseded: no revocation (decision 1). |
| Consequences, Follow-up work, bullet 2 | Owner: decide logout and refresh (`DELETE /api/v1/sessions/current`) | Superseded: logout is local only; no refresh; no logout endpoint (decisions 3 and 4). |
| Alternatives A, Pros | "revocation is a row delete" | Not a decision; no longer a feature of the design. Noted only. |
| Decision 4 (lifetime) | 8 hours, owner to confirm | Not superseded. Confirmed by decision 3 of this ADR. |
| All other decisions (1, 2, 3, 5, 7, 8) | Token type, issuance, storage, validation, transport, other-service validation | Not superseded. |

ADR-0003 is not edited. Its existing status line, which points to ADR-0009, remains as it is.

### ADR-0009 (Accepted), superseded in full as to token revocation by this ADR

| ADR-0009 location | Statement | Status after this ADR |
|---|---|---|
| Owner decision, Q4 | Password change and ADMIN reset end every token of the target except the presenting token | Superseded (decisions 1 and 2). |
| Decision 1 | Password change deletes every token except the presented one | Superseded (decision 1). |
| Decision 2 | ADMIN reset deletes every token of the target | Superseded (decision 2). |
| Decision 3 | ADMIN resetting own password keeps the presenting token | Superseded (decision 1). |
| Decision 4 | Lock and failed-login lockout delete all tokens of the user | Superseded for the deletion part (decision 5 here; Q1). The lockout itself (BR-35) is unchanged. |
| Decision 5 | Validation on each request is unchanged, and the kept token works | Validation rule restated in this ADR (ADR-0003 decision 5 applies). The "kept token" reason no longer exists. |
| Decision 6 | Implementation shape: pass the presented hash to the delete | Superseded. The developer removes the plumbing (see the change list). |
| Alternatives, Trade-offs, Consequences (trade-off accepted by owner) | Stolen token keeps its session after a password change | Moot: the trade-off is now the general one in Consequences of this ADR. |
| Follow-up work | Developer and architect steps of 2026-12-01 | Superseded. |

ADR-0009 is not edited. Its status line ("Accepted (owner, 2026-12-01)") stays as it is.

## Alternatives considered

- **A. No revocation at all, tokens end by expiry (chosen).** Matches the owner decision. Simplest. The stolen-token window is up to 8 hours after any password change, reset or sign-out. The owner accepts it.
- **B. Keep ADR-0009 (keep presenting token, revoke the rest).** Rejected by the owner: BR-55 WITHDRAWN.
- **C. Revoke all tokens on password change and reset (ADR-0003 as accepted).** Rejected by the owner: BR-55 WITHDRAWN.
- **D. Add a revocation list or a token-state table so that changes end tokens at once.** Adds state, which the MVP does not want, and the owner has ruled out revocation. Not proposed.
- **E. Short token lifetime with refresh (ADR-0003 option C).** Out of MVP scope (OQ-036 (c)). Not proposed.

## Consequences

Positive:
- Fewer moving parts: no revocation writes, no presented-hash plumbing, no owner trade-off to track.
- Matches the owner decision and the withdrawn requirement; the design and the contract can be made to match.
- No new state. The token table keeps its current columns.

Negative (accepted by the owner's decision, to be stated in the requirement and the contract):
- After a password change or an ADMIN reset, any token that was issued before the change, including a stolen one, stays valid until its 8-hour expiry.
- After a sign-out in the browser, the token remains valid at the user-service for up to 8 hours. Anyone who holds the token can use it until then.
- Under option A (Q1), a token issued before a lock works again after the ADMIN unblocks the account, until its own expiry.
- The only immediate way to end a live token is to lock the account (option A, if the owner approves Q1 that way). A lock is not a revocation; it is a status change, and it also blocks the user from logging in.

Follow-up work (after the owner approves this ADR):

Owner:
- Answer Q1 (recommended: option A).
- Confirm the 8-hour lifetime in the record. OQ-036 still reads "expiry part still open" and OI-8 still reads "Owner: confirm". The BA must record the confirmation (see the handoff).

BA (`docs/requirements/`, not this ADR's author):
- OQ-036 row: expiry part answered (8 hours). Remove the "still open" text.
- OQ-038 row: mark resolved by ADR-0016.
- REQ-001 already states the withdrawn rules (BR-43, BR-46, BR-55, AC-53, AC-54, AC-90, AC-91). No REQ-001 change is needed for this ADR, unless Q1 changes BR-25 or AC-28 wording.

Architect (`docs/architecture/`), after owner approval of this ADR:
- Design `services/user-service.md` (see the change list in the handoff report).
- OpenAPI `openapi/user-service.yaml` (see the change list). This is a contract change and needs owner approval before the developer starts (CLAUDE.md).
- `docs/architecture/overview.md`, if it mentions revocation (not checked in this step).
- ADR index or README, if one lists ADR statuses (not checked in this step).

Developer (`services/user-service/`, after the contract change is approved):
- Remove the token-deletion statements from the password change (`app/accounts.py` `change_password`), the ADMIN reset path, and the block path (`app/accounts.py` or the admin-write path, whichever holds the status change).
- Remove the presented-hash plumbing added for ADR-0009 (`app/repository.py` `delete_tokens_for_user`, the hash parameter on `authenticate` and `set_password`), unless Q1 is answered B.
- Test changes: tests for AC-90 and AC-91 are for withdrawn criteria. They must be removed or retired with the reason recorded (CLAUDE.md: no silent deletion). Update the password and session tests that assert kept or deleted tokens.
- Keep the validation check (token hash, expiry, account status) and the expired-token purge at login.

QA (`docs/qa/`, `qa/`):
- qa-analyst: retire the test cases traced to AC-90 and AC-91, and update those traced to AC-53 and AC-54 (no revocation clause). Coordinate with the BA on Q1 test cases.
- qa-automation: update `qa/` tests and the `tc` markers that assert the old rule. Not done in this step.

## Change list for the design and the contract

The list is the basis for the architect's edits after approval. Line numbers are those of the files at 2026-12-14. They can shift.

### `docs/architecture/services/user-service.md`

- Header, line 3 (Status): add revision 18 and this ADR.
- Header, line 6 (Decisions): add ADR-0016; say that ADR-0003 decision 6 and ADR-0009 are superseded in part or in full as stated in ADR-0016.
- Line 47 (table of endpoints, "Logout, token refresh, token expiry notification"): replace "Pending owner decision" with "Not in MVP: local sign-out only; no refresh; no revocation (BR-46, OQ-036, ADR-0016)".
- Line 352 (section 5.4, "Status change to BLOCKED ... deletes that user's tokens"): change per Q1. Under option A: remove the deletion; state that a BLOCKED account's tokens are rejected by the validation check.
- Line 369 (section 5.5 trace line): remove BR-55, AC-90, AC-91 from the trace; keep AC-52 to AC-54.
- Lines 390 to 393 (section 5.5, step 3 "Revoke tokens"): delete the step, or replace it with "No token is revoked (ADR-0016)".
- Line 397 (note after 5.5): replace with "A password change does not end any token. A token issued before the change stays valid until its own expiry (ADR-0016, decision 1)."
- Line 514 (section 5.8 or the lock recovery text, "All tokens of the target end (ADR-0009)"): replace with "No token is ended by the reset (ADR-0016)."
- Line 566 (section 6.3, "Account becomes BLOCKED"): change per Q1 (option A: "Tokens are rejected at the next request by the status check; no token row is deleted").
- Line 567 (section 6.3, "Account is unblocked"): under option A, "No tokens exist; the user logs in again" is wrong. Change to "Tokens issued before the lock become valid again, until their own expiry (Q1, option A)".
- Lines 568 and 569 (section 6.3, password change and ADMIN reset): change to "No token is deleted (ADR-0016)". Remove the BR-55, AC-90 and AC-91 references and keep BR-43 and AC-53, AC-54.
- Line 602 (trace table, "BR-43, BR-55 | 5.5, ADR-0009"): change to "BR-43 | 5.5, ADR-0016 (BR-55 withdrawn)".
- Line 629 (trace table, "AC-90, AC-91 | 5.5, 6.3 (ADR-0009)"): change to "AC-90, AC-91 withdrawn (BR-55 withdrawn); see ADR-0016".
- Line 690 (OI-3): change to "Resolved by ADR-0016 (owner, 2026-12-14). No token is revoked by a password change, a reset or a lock (lock per Q1)".
- Line 695 (OI-8): change to "Owner confirmed 2026-12-14: 8 hours (28800 s), absolute, no renewal" and the owner confirmation reference.
- Line 744 (open-items table, OQ-036): change to "Answered 2026-12-14: local sign-out only; no refresh; no revocation; lifetime 8 hours (ADR-0016)".
- Line 764 (risks, "Password change without re-authentication ... the token that made the change stays valid, and the other tokens end"): change to "A stolen token stays valid until expiry after a password change, reset or sign-out (ADR-0016, accepted by owner 2026-12-14)".
- Line 804 (developer handoff note 4, "keep the presenting token ... the ADMIN reset ends all of the target's tokens"): change to "No token is ended by a password change or a reset (ADR-0016)".
- Section 11, document history: add row 18 (2026-12-14) and a "Revision 18 changes" list. Do not rewrite the text of rows 3, 15, 16 or 17. Lines 939 and 944-945 are the revision 3 bullets and the revision 3 "not changed" note. They are history and stay as they are. (The earlier request listed them; they are not current statements.)
- Section 4 or any "Logout" note: add that there is no logout endpoint, local sign-out only.

### `docs/architecture/openapi/user-service.yaml`

- Info block, lines 7 to 8 (design and ADR references): add ADR-0016 and remove "ADR-0009 (token rule on password change)".
- Version: 1.5.4, text only, if Q1 is option A and no path or status code changes. If Q1 is option B, the version changes to 1.6.0 (behaviour change). Owner approval needed for either.
- Line 212 (PATCH `accountStatus` BLOCKED note, "Setting accountStatus to BLOCKED ends all tokens of that user"): change per Q1. Option A: "Setting accountStatus to BLOCKED makes the user's existing tokens fail the next request with 401 (AUTHENTICATION_FAILED). No token is deleted." Option B: keep the wording and bump the version.
- Line 280 (DELETE 204-like response, "Its tokens no longer validate and its login is refused"): no change needed; the account row is removed. Optional: reword to "Its tokens are removed with the account and fail the next request."
- Lines 337 and 338 (PUT password description, "Tokens (ADR-0009, owner decision Q4): ... ends all tokens of the user except ... (AC-90). An ADMIN reset ends all tokens ... (AC-91)"): replace with "A password change or an ADMIN reset does not end any token. Tokens stay valid until their own expiry (ADR-0016; BR-55 withdrawn)."
- Optional, in the Sessions description (line 370): add "There is no logout or refresh endpoint. Sign-out is local; the token is valid until expiry (ADR-0016)."
- Schema `expiresIn` (line 912): change "(default 28800, ASSUMPTION OI-8)" to "(default 28800, 8 hours; owner confirmed 2026-12-14, ADR-0016)".

## Open questions

- Q1 (owner): BLOCKED account's existing tokens. Recommendation: option A (status check on every request, no row deletion). Blocks the design and contract edits for the lock path. Owner: user.
- Q2 (BA, not blocking this ADR): OQ-036 still reads "expiry part still open", and OI-8 still reads "owner to confirm". Confirm the 8-hour record. Owner: ba.
