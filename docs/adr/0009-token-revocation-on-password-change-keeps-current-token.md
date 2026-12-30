# ADR-0009: Token revocation on password change and admin reset keeps the presenting token

- Status: Accepted (owner, 2026-12-01). It supersedes the second bullet of decision 6 in ADR-0003 (the rule that a password change deletes all of the user's tokens). ADR-0003's status line points here.
- Date: 2026-12-01
- Related requirements: REQ-001 BR-55 (STATED, round 16, OQ-038), AC-53, AC-54, AC-90, AC-91; open OQ-079 (reading of an ADMIN reset). Related: BR-43, BR-25, OQ-033 (no re-authentication; owner answer).
- Related ADRs and designs: ADR-0003 (decision 6, bullet 2), ADR-0004, `docs/architecture/services/user-service.md` sections 5.5, 6.3 and OI-3.

## Owner decision (2026-12-01)

- Q4: accepted. A password change and an ADMIN password reset end every token of the target user, except the token presented with the request when that token belongs to the target user. A lock still ends all tokens (decision 4).
- Reading applied (decisions 2 and 3): an ADMIN who resets another user's password presents the ADMIN's token. That token does not belong to the target, so all of the target's tokens end. An ADMIN who resets their own password keeps the presenting token.
- Owner accepted the trade-off in Consequences: a stolen token can keep its session after the victim changes the password.

## Context

ADR-0003 and the user-service design revoke all tokens of a user on a password change or an admin reset, including the token of the caller who made the change. The owner has answered OQ-038 differently (REQ-001 BR-55):

- On a password change, or an ADMIN password reset, all tokens of the target user are revoked **except the token presented with the change, if that token belongs to the target user**.
- A lock (BLOCKED) still removes all tokens (BR-25, ADR-0003 decision 6, first bullet). This ADR does not change it.

The requirement and the accepted ADR conflict. The architect must resolve it with a new ADR (CLAUDE.md, "Do not silently change an Accepted ADR").

## Decision

1. **Password change by the user (BR-43, `PUT /api/v1/users/{userId}/password` with the user's own ID).** In the same write transaction as the password update, delete every token row of the user except the token presented with the request.
2. **Admin reset (BR-43, AC-54, reading of OQ-079 as stated in BR-55).** The caller holds the ADMIN's token. Unless the ADMIN resets their own password, every token of the target user is deleted. The ADMIN's token belongs to the ADMIN, so it is never affected.
3. **ADMIN resetting their own password** is the same as case 1. The presented token belongs to the target user, so it stays.
4. **Lock (BLOCKED) and failed-login lockout** keep deleting all tokens of the user (unchanged from ADR-0003, decision 6, first bullet).
5. **Validation (ADR-0003, decision 5) is unchanged.** Every token is checked on each request against its hash, its expiry and the account status. The "kept" token works because its row still exists and the account is ACTIVE.
6. **Implementation shape (for the developer, not a contract).** The authentication step already computes the hash of the presented token. The password change passes that hash to the delete, as "every token of this user except this hash" (`user_id = ? AND token_hash <> ?`). The presented hash is always available, because the endpoint requires a token.

## Alternatives considered

- **A. Revoke every token including the caller's (ADR-0003 as accepted, and the design's OI-3).** Simplest. The user must log in again after a change. Rejected by the owner's answer (OQ-038). It remains the fallback if the owner withdraws the answer.
- **B. Keep the presenting token and revoke the others (chosen, owner answer).** The user who changes the password stays logged in. A token held by someone else (for example a stolen token that was used to change the password) is revoked for everyone except the caller.
- **C. Require the current password or re-authentication before a change, then revoke all tokens.** Would address the stolen-token case better. The owner has refused re-authentication (OQ-033, OQ-026). Not proposed again.
- **D. Keep all tokens (no revocation).** Rejected: a password reset would not stop an attacker who holds a token, which defeats the purpose of the reset.

## Trade-offs

- The main risk of B is in the stolen-token case. An attacker who holds token T2 can change the password with T2. The rule then keeps T2 valid and revokes the victim's other tokens. Under option A, the attacker's own token would also end, but the attacker can still log in with the new password. Under B, the attacker keeps an active session, and the victim is locked out until they log in again with the new password (which the attacker set). **The owner must accept this trade-off explicitly** (question Q4).
- B keeps the user logged in after their own change, which is what users expect. An ADMIN reset cannot be used to keep the target's session alive, so the ADMIN reset case has no new risk.
- The rule is per token row, so it works with the current single-process SQLite design. No new state is added.

## Consequences

Positive:
- Matches REQ-001 BR-55 and AC-53, AC-54, AC-90 and AC-91 exactly.
- No new table or state. The change is one SQL predicate.

Negative:
- A stolen token can keep a session after the victim changes the password (trade-off above). The owner must accept it.
- The OpenAPI descriptions of `PUT /api/v1/users/{userId}/password` and the design's sections 5.5, 6.3 and the note at the end of 5.5 say "all tokens are ended". They must change.

Follow-up work:
- Owner: Q4 is recorded (2026-12-01), including the reading of OQ-079 (an ADMIN reset revokes all tokens of the target).
- Developer (user-service, after approval): `app/accounts.py` `change_password` (lines 251 to 270) and `app/repository.py` `delete_tokens_for_user` (lines 213 to 214) take the presented token hash; `app/sessions.py` `authenticate` (lines 97 to 104) must expose that hash to the account layer; `app/routes.py` `set_password` (lines 103 to 106) passes it. Update `tests/api/test_password.py` and `tests/api/test_sessions.py`. Add tests for AC-90 (T1 kept, T2 refused) and AC-91 (ADMIN reset).
- Architect: done (2026-12-01). `docs/architecture/services/user-service.md` (revision 3) and `docs/architecture/openapi/user-service.yaml` (1.1.0) carry the change. The ADR-0003 status line is updated.
