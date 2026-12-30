# ADR-0003: Opaque server-side access tokens issued by the user-service

- Status: Accepted; decision 6 bullet 2 superseded by ADR-0009
- Date: 2026-11-11
- Related requirements: REQ-001 BR-22, BR-23, BR-24, BR-25, BR-26, BR-28, BR-29, BR-33, BR-37, BR-38, BR-39, BR-40, BR-41, BR-46; AC-23, AC-27, AC-28, AC-36, AC-61, AC-62. Open: OQ-017 (answered at requirement level), OQ-030 (answered), OQ-034, OQ-035, OQ-036, OQ-033.

## Context

REQ-001 requires that callers prove identity with a token (BR-40). The rules that depend on the token are:

- A token is issued only by login, after the account exists (BR-39, BR-46).
- A BLOCKED account gets an authentication error and sees nothing, including through a token it already holds (BR-25, AC-28). A lock therefore must stop an existing token at once, not at expiry.
- An admin role change or a status change takes effect for the target user's requests (BR-29, AC-47, AC-48).
- A USER token can read and update only the holder's own record. An ADMIN token can read any record (BR-23, BR-24, BR-33, BR-40).
- Logout, refresh and token expiry behaviour are not yet decided (OQ-036, non-blocking).
- Other services will need to know who is calling. The token mechanism must work for them, because they cannot read the user-service database (ADR-0002).

The token type, lifetime, storage and transport are the architect's decision (REQ-001 Dependencies, BR-40).

## Decision

1. **Token type:** an opaque bearer token. It is a random value of 256 bits from a cryptographically secure generator, encoded as URL-safe text. It carries no claims.
2. **Issuance:** `POST /api/v1/sessions` (login) is the only way to issue a token (BR-46, BR-39). Account creation never returns a token.
3. **Storage:** the user-service stores only a SHA-256 hash of each token, in table `auth_tokens` of its own SQLite file, with `user_id`, `created_at` and `expires_at`. A copy of the database cannot be used to call the API. The plain token is returned once, in the login response, and is never stored or logged.
4. **Lifetime:** absolute expiry of 8 hours from issuance (configuration `AUTH_TOKEN_TTL_SECONDS`, default `28800`). No sliding renewal and no refresh token, because refresh is out of MVP scope (OQ-036). Owner to confirm the value. [ASSUMPTION]
5. **Validation on each request:** the user-service looks up the token hash and joins the `users` row in the same query. The token is rejected (401) if it is unknown, expired, or the account is BLOCKED. The role and status are read from the `users` row on every request and never copied into the token. Role and status changes and locks therefore take effect on the next request.
6. **Revocation:**
   - A BLOCKED account is rejected on the next request, because validation checks the status (step 5). No token list is needed for locks.
   - A password change (user or admin) deletes all of that user's tokens in the same transaction (see ADR-0004 and the service design). [ASSUMPTION: owner to confirm; it protects against stolen tokens after a reset, given OQ-033.]
   - Logout is not designed here; it depends on OQ-036.
7. **Transport:** HTTP header `Authorization: Bearer <token>`. Tokens are never accepted in a query string, a cookie or a request body, so they are not written to access logs by default.
8. **Validation by other services:** a service that receives a token calls `GET /api/v1/users/me` on the user-service, forwarding the same `Authorization` header. A 200 response gives the caller's `id`, `role` and `accountStatus`. A 401 means the caller is not authenticated. The call uses the timeouts and retry rule in `docs/architecture/overview.md`. The user-service is the only component that interprets tokens.

## Alternatives considered

- **A. Opaque server-side tokens, validated by the user-service (chosen).**
  - Pros: locks and role changes apply at once with no extra state; revocation is a row delete; no signing keys to manage; the token is useless if the database is copied; simple to implement and test.
  - Cons: every validation by another service is a network call to the user-service, so the user-service is on the request path of every protected call. Each validation is a database read on the user-service. The user-service must be available for other services to work.
- **B. Signed JWT (HS256 with a shared secret, or EdDSA/RS256 with a public key) validated locally by each service.**
  - Pros: no call to the user-service on each request; services can validate offline.
  - Cons: a BLOCKED status or a role change is not seen until the token expires, unless each service checks a revocation list or calls the user-service anyway. That breaks BR-25 and AC-28 for the token's lifetime, and a revocation list adds state back. A shared HS256 secret must be given to every service, which widens the blast radius of a leak. With EdDSA, the private key stays in the user-service, but there is still no revocation without state. Tokens are larger, and claims go stale (role, status).
- **C. Short-lived JWT (for example 5 minutes) plus a refresh token.**
  - Pros: reduces the window of a stale claim.
  - Cons: adds a refresh endpoint, refresh-token storage and rotation, which is more than the MVP needs and depends on OQ-036 (refresh is not in MVP scope). The stale window still exists for up to 5 minutes.
- **D. Session cookies.**
  - Pros: familiar for browsers.
  - Cons: ADR-0001 requires broad client support (web, mobile, scripts) and JSON-only APIs; cookies add CSRF and CORS concerns and are awkward for service-to-service calls.

## Trade-off analysis

Option A puts the user-service on the path of every protected request. For an MVP with a small number of users and a few services, that cost is small, and it buys the strongest guarantee the requirements ask for: a lock or a role change applies immediately. Option B would be better for scale and offline validation, but it cannot meet the blocked-user rule without the state it was meant to avoid.

If validation traffic later becomes a measured bottleneck, a short cache of validation results (a few seconds) in the calling service is the next step. That trades a short staleness window for latency and needs a new ADR, because it weakens BR-25 for that window.

## Consequences

Positive:
- BR-25, BR-29 and AC-28 are met by design, not by timing.
- Stored tokens are hashed. A leaked database file does not give usable tokens.
- No signing keys or key rotation for the MVP.

Negative:
- The user-service is a runtime dependency of every protected call in the system. Its availability and latency affect the whole platform.
- Each validation is a database read on the user-service's single SQLite file, under the same single-writer limit.
- The token must be sent on every request, and clients must store it safely. Storage on the client is out of the backend's control.

Follow-up work:
- Owner: confirm the 8-hour lifetime (OQ-036, OQ-034).
- Owner: confirm that a password change revokes all tokens of that user (see the service design, open items).
- Owner: decide logout and refresh (OQ-036). Logout would be `DELETE /api/v1/sessions/current` and is not in the contract yet.
- Owner: decide whether re-authentication is needed for password change (OQ-033).
- Developer: implement the token lookup as a single query and the expired-token purge at login time.
