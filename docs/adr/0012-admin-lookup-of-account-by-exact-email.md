# ADR-0012: ADMIN lookup of an account by exact e-mail, for support

- Status: Accepted (owner decision, 2026-12-01, answers Q1 to Q8). Q9 decided by the owner on 2026-12-01 (yes): decision 9 and the Q9 section below; applied in OpenAPI 1.2.1. Decision 6 amended by the owner answer to OQ-096 (a), 2026-12-01 (the 400 and 404 split; marked "amended" in decision 6); applied in OpenAPI 1.2.2. Access-log rule of the owner answer to OQ-096 (b): consequences
- Date: 2026-12-01
- Related requirements: REQ-001 BR-56 and AC-94 (added in round 18, Proposed; the BA records the approved wording in parallel); BR-52, AC-7, AC-58 (ADR-0010 consequences); OQ-094 (the architect part is answered by this ADR; closing the OQ is the BA's); OQ-077 (a: "no recovery path in the MVP"); BR-7 (unique e-mail, case-insensitive); BR-8 (password never returned); BR-23, BR-24, BR-25 (ADMIN and USER read rules); BR-43 and AC-54 (ADMIN password reset); AC-93 (ADMIN duplicate e-mail gives 409); OQ-020 (b) (password recovery out of scope); OQ-023 (no audit trail); OQ-045 (no rate limit); the "Listing or searching users" out-of-scope item of REQ-001, which this ADR makes an explicit exception for the exact-match lookup (owner Q2).
- Related designs and contracts: `docs/architecture/services/user-service.md` (revision 6; revision 4 added this decision, sections 1.1, 1.2, 2.1, 2.2, 5.10, 7, 9.3, 9.4; revision 6 applies the OQ-096 answers to sections 2.1, 5.10, 9.3, 9.4); `docs/architecture/openapi/user-service.yaml` (version 1.2.2; 1.2.0 added the operation, 1.2.1 adds the Q9 header, both additive; 1.2.2 changes the 400 and 404 split of decision 6 for the lookup only). The draft `docs/architecture/openapi/user-service.support-lookup.draft.yaml` is applied and superseded by that file.
- Related ADRs: ADR-0010 (duplicate e-mail; not changed by this ADR), ADR-0009 (tokens end on an ADMIN password reset), ADR-0011 (hard delete: a deleted account is not found), ADR-0002 (no cross-service reads), ADR-0003 (tokens never in query strings or bodies), ADR-0001 (REST over HTTP with JSON).

## Context

ADR-0010 accepted that a person who already has an account and registers again gets the success response and no account. That person cannot log in with the password they just submitted, and the MVP has no e-mail and no password recovery. ADR-0010 said support "must be defined outside the system". The accepted design does not give support a way to find the account:

- The `id` in a registration response is not real (ADR-0010, decision 1), so the registrant cannot give support the account ID.
- An ADMIN can read a user only by ID (BR-23, `GET /api/v1/users/{userId}`). There is no search by e-mail.
- Support has no database access (ADR-0002).

Without a lookup, an ADMIN can help a locked-out registrant only by already knowing the ID. The support path is therefore blocked in practice, not only "undefined".

## Decision

Accepted by the owner on 2026-12-01 (Q1 to Q8). Add one ADMIN-only operation that finds at most one account by its exact e-mail address.

1. **Operation and naming (Q3).** `POST /api/v1/user-lookups` with body `{"email": "<e-mail>"}`. The e-mail is in the body, so it does not appear in the URL, in access logs, in proxy logs, in browser history or in the `Referer` header. The pattern follows `POST /api/v1/sessions`. See "Naming check" below.
2. **Result (Q1, Q4).**
   - One matching account: **200** with the full admin view, schema `AdminUserView`. The fields are exactly those that `GET /api/v1/users/{userId}` returns for an ADMIN: `id`, `email`, `firstName`, `lastName`, `dateOfBirth`, `phoneNumber`, `role`, `accountStatus`, `failedLoginAttempts`, `createdAt`. No other field is added.
   - No matching account: **404** `USER_NOT_FOUND` (reused code; no new code).
   - The result is never a list. The unique index (BR-7) means at most one account can match.
   - The response never contains a password, a password hash or a token (BR-8, ADR-0003).
   - Decision 4 of the Proposed text (the narrow view `id`, `email`, `role`, `accountStatus`, `createdAt`) is withdrawn by owner decision Q4. The narrow view is not used anywhere.
3. **Match rule (Q5): exact and case-insensitive, not partial.** The whole trimmed value must equal the stored e-mail, using the same `NOCASE` rule as the unique index `ux_users_email_nocase` (BR-7, OQ-006). The SQL is a parameterised equality (`email = :email COLLATE NOCASE`). It must not use `LIKE`, a prefix, a suffix, a wildcard, or `IN`. No other filter exists: no name, status, role, or paging.
4. **Access.**
   - No token: **401** `AUTHENTICATION_REQUIRED`.
   - Invalid, expired or BLOCKED token: **401** `AUTHENTICATION_FAILED`.
   - USER token: **403** `ACCESS_DENIED` for every e-mail value, whether or not an account matches. The role check runs before the body is read.
   - ADMIN token (ACTIVE): the lookup runs. An ADMIN may find a BLOCKED account (OI-5, BR-23). A deleted account is not found (ADR-0011).
5. **Check order.** Authentication (401), then role (403), then content type (415), then body validation (400), then the lookup (200 or 404). This matches design section 2.2 (authorization before body validation). The 415 position is stated explicitly for this operation in design section 2.2.
6. **Validation (amended 2026-12-01, owner answer to OQ-096 (a)).** The text of this decision as first accepted gave 400 for every missing or invalid `email`. That text is withdrawn. The owner split the rule by the kind of value:
   - A **missing, null or non-string** `email`, or a body that is not a JSON object: **400** `VALIDATION_FAILED`. Field `email` with detail `REQUIRED` (missing or null) or `INVALID` (not a string); a body that is not a JSON object gives field `body`. The error does not repeat the value.
   - A **string that cannot be an e-mail address**: a blank or whitespace-only string; a partial value (for example `ann@example` or `ann`); a value that fails the registration rule (`Email` schema: exactly one `@`, a non-empty local part, a domain with at least one dot, no whitespace, and the format rule in OQ-006); a value longer than 254 characters after trimming. The response is **404** `USER_NOT_FOUND`, the same response as no match. The result does not depend on whether an account exists, so the response gives no membership information beyond the 404 that an unregistered address also gets.
   - `AccountLookupRequest.email` is therefore a plain string in the contract, without the length and format limits of `Email`. Unknown fields are ignored (design section 3.4).
   - The developer's implementation already follows this split (`services/user-service/app/lookups.py`, checked 2026-12-01). The contract (OpenAPI 1.2.2) and the design (section 5.10) follow the code.
7. **No state change.** The operation writes nothing. It does not change the failed-login counter, tokens or any account.
8. **Logging (Q6).** The log line for this operation records the ADMIN's user ID, the outcome (found or not found) and the request ID. It never records the e-mail value. Because the 200 response carries personal data (name, date of birth, phone number, failed-login counter, status), neither the request body nor the response body is logged. This is a log line, not an audit table; OQ-023 stays as it is.
9. **Caching (Q9, decided 2026-12-01).** The 200 response carries `Cache-Control: no-store`. The first version of this decision added no header; the owner's decision adds it. The 404 and the 4xx responses do not carry it, because the contract defines it for the 200 response only. See the Q9 section below.
10. **Recovery procedure (Q7): external runbook, not part of the system.** The API adds no self-service recovery. The support runbook, written and owned by the owner outside this repository, is:
    1. The ADMIN finds the account with the lookup.
    2. The ADMIN verifies the registrant's identity by a method that the owner defines in the runbook. The system does not define or check it.
    3. If access is to be restored, the ADMIN sets a new password with the existing `PUT /api/v1/users/{userId}/password` (BR-43, AC-54). ADR-0009 applies: all tokens of the target user end.
    4. The ADMIN gives the new password to the registrant out of band. The API never returns it.
11. **Rate limit (Q8): none in the MVP.** The owner accepts the risk that a stolen ADMIN token is used to test addresses (OQ-045). The owner revisits this before release.

### Naming check (task 5)

- The path `/api/v1/user-lookups` is a plural, lowercase, hyphenated noun with the version prefix, no trailing slash and no verb. It passes the URI rules of api-conventions.
- `user-lookups` is a noun for a lookup request that the client creates by POST. It is a resource of the collection `user-lookups`, but no stored resource results: the response has no `id` of the lookup, no `Location` header, and the lookup cannot be read again later. Because nothing is created, the success code is **200**, not 201. This is the same pattern as `POST /api/v1/sessions`, which returns data for an action.
- The operation is **not a read of users**. It is not a list, and `/api/v1/users` is not extended. Only `POST` is defined on the path. Other methods return 405 `METHOD_NOT_ALLOWED` with `Allow: POST`, as for any other path.
- The POST is a deliberate choice for the body-carried e-mail (alternative A). A GET with the e-mail in the query string (alternative B) was rejected for the logging reason in Q3.

## Decision Q9: `Cache-Control: no-store` on the lookup response (owner: yes, 2026-12-01)

The owner asked whether the response needs `Cache-Control: no-store`. The owner answered yes on 2026-12-01. The analysis that was put to the owner:

- api-conventions requires `Cache-Control: no-store` on responses that carry a token. This response carries personal data but no token, so the existing rule does not require the header.
- HTTP caching (RFC 9111) does not make a POST response storable unless it carries explicit freshness information and a matching `Content-Location`. This response has neither, so a shared or private cache should not store it.
- Adding `Cache-Control: no-store` to the 200 response is still a low-cost defence in depth against non-standard proxies and client configurations.

**Recommendation (accepted):** add `Cache-Control: no-store` to the 200 response of `POST /api/v1/user-lookups`.

**Owner decision (2026-12-01): yes.** Applied as follows:
- `docs/architecture/openapi/user-service.yaml` version 1.2.1 (additive): the 200 response of `lookUpUserByEmail` has the header `Cache-Control` with the value `no-store`. The file defines no reusable headers, so the header is inline.
- `docs/architecture/services/user-service.md` revision 5 (section 5.10, 9.4, 10.4).
- `docs/architecture/implementation-plan.md` group 2.9: the developer sets the header on the 200 response and tests it.

## Alternatives considered

- **A. `POST /api/v1/user-lookups` with the e-mail in the body (chosen, owner Q3).**
  - For: the e-mail (personal data) stays out of the URL, so it is not written to access logs, proxy logs, browser history or the `Referer` header. It follows the body-based pattern of `POST /api/v1/sessions`. It returns 200 with data, which the api-conventions skill allows for an action that returns data. The shape is a single object or 404, with no list.
  - Against: `POST` is not the HTTP verb for a read (no safe retry or caching by clients). The name is a noun, but a reviewer may read it as an action.
- **B. `GET /api/v1/users?email=<e-mail>` (exact-match query filter on the collection).**
  - For: the most conventional REST read; the standard `GET` verb.
  - Against: the e-mail goes into the query string and into access logs, which breaks the logging rule. It turns `/api/v1/users` into a list endpoint in the URL space; api-conventions says the MVP has no list endpoints, and once a list exists the pagination rules apply. It also invites later filters (partial match, role, status), which the owner excluded. It changes the response of `/api/v1/users` for every other method (`Allow` gains `GET`), and USER callers would get 403 where they get 405 today.
- **C. `GET /api/v1/users/by-email/{email}` (e-mail in the path).**
  - Against: api-conventions says identifiers in paths are UUIDs. The e-mail must be percent-encoded (`@`, `+`, `.`), and it reaches the access logs. `by-email` reads as a sub-collection of users, which implies a list. Rejected.

## Enumeration analysis

- **Anonymous and USER callers.** Every request gets 401 or 403, whatever the e-mail. They learn nothing about membership. No new enumeration path is opened.
- **ADMIN callers.** A 200 or 404 answer tells the ADMIN whether an e-mail is registered. This is not a new fact for an ADMIN: `POST /api/v1/users` with a duplicate e-mail already returns 409 (AC-93) and creates nothing. The lookup makes the same check cheaper and gives it a clear name.
- **Scope of the full profile (Q4).** A hit gives the ADMIN the name, date of birth, phone number, status and failed-login counter of the account whose address was tested. An ADMIN can already read these fields by ID (BR-23), but must first know the ID. The lookup gives the ID and the profile from the e-mail alone. The owner accepted this with Q4.
- **Residual risk.** A stolen ADMIN token can be used to test a list of addresses, and there is no rate limit in the MVP (OQ-045). Accepted by the owner (Q8).

## Consequences

Positive:
- The ADR-0010 support gap is closed for ADMIN users, with one small operation.
- No new status code (200, 400, 401, 403, 404, 415, 503 are in the confirmed set). No new error code (`USER_NOT_FOUND`, `VALIDATION_FAILED`, `AUTHENTICATION_REQUIRED`, `AUTHENTICATION_FAILED`, `ACCESS_DENIED`, `UNSUPPORTED_MEDIA_TYPE` already exist).
- The response reuses the existing `AdminUserView` schema, so the lookup adds no new profile shape to keep in step.
- No state, no migration, no cross-service call.
- The public duplicate-e-mail responses are unchanged.
- A blank or malformed e-mail gets the same 404 as an unregistered address (OQ-096 a), so the lookup gives no extra information from a malformed value.

Negative:
- The response carries personal data (name, date of birth, phone number, failed-login counter, status). Logs must not contain it (Q6), and the implementation and tests must check this.
- Access log (owner answer to OQ-096 (b), 2026-12-01): the general request log line (method, route, status, request ID and duration; no e-mail and no body) is kept for every lookup request, including refused ones. Only the lookup outcome line is not written for refused USER and anonymous requests (401, 403). For an ADMIN request refused with 400 or 415, the outcome line is written with outcome `refused`. The design records this in `services/user-service.md` sections 5.10 and 9.4.
- A new ADMIN capability that can answer "is this address registered, and whose is it?". It is no wider than AC-93 for the registration fact, but it reveals the whole profile, and that is a deliberate, named feature.
- "Listing or searching users" is out of scope in REQ-001. The exact-match lookup is an explicit exception (Q2). It must stay exact and single-result; any later partial or list search needs a new ADR.
- The recovery procedure depends on people and a runbook, not on the system. The identity check is defined by the owner outside the system (Q7).
- No rate limit (Q8). A stolen ADMIN token can test addresses until the token expires or is revoked. The owner revisits this before release.
- An ADMIN who reads an account and sets its password is a privileged action. That already exists (BR-43); the lookup makes it easier to reach.

Follow-up work:
- **Architect (done in this step):** `user-service.yaml` version 1.2.0 with the operation, `AdminUserView` as the response and `AccountLookupRequest` as the request; `services/user-service.md` revision 4 (sections 1.1, 1.2, 2.1, 2.2, 5.10, 7, 9.3, 9.4, 10.3, 11); `implementation-plan.md` group 2.9.
- **Architect (2026-12-01, OQ-096 answers):** decision 6 amended; `user-service.yaml` 1.2.2; `services/user-service.md` revision 6 (sections 2.1, 5.10, 9.3, 9.4, 10.5, 12); `implementation-plan.md` group 2.9 updated to match.
- **Developer:** group 2.9 of the implementation plan. Route `POST /api/v1/user-lookups` (405 `Allow: POST` for other methods); repository query with `COLLATE NOCASE` equality; tests for each AC, including USER 403 for an existing and a non-existing e-mail (same status and body), `%` and `_` in the e-mail finding nothing, a BLOCKED account found, a deleted account not found, and no e-mail or personal data in logs.
- **BA:** BR-56 and AC-94 to Approved with the owner's approval of the wording; close OQ-094 (architect part answered by ADR-0012); the exception to "Listing or searching users" is already in REQ-001. The BA may add ACs for Q4 (full profile), Q5 (case-insensitive exact match) and Q6 (logging). This ADR does not edit `docs/requirements/`.
- **QA:** new test cases traced to BR-56 and AC-94.
- **Owner:** the runbook text for Q7 (outside the repository); the Q8 review before release. Q9 is decided (see above).

## Owner decisions recorded

| Q | Question | Owner answer (2026-12-01) | Where applied |
|---|----------|---------------------------|---------------|
| Q1 | Add an in-system ADMIN lookup? | Yes. Accepted. | Decision 1; ADR-0010 consequence |
| Q2 | Is an exact-match lookup an exception to "Listing or searching users"? | Yes. Accepted. | Consequences; design 1.2 |
| Q3 | Endpoint shape | POST with the e-mail in the body: `POST /api/v1/user-lookups`. Accepted. | Decision 1; naming check; alternatives |
| Q4 | Result fields | Full profile of the account (same fields as `GET /api/v1/users/{userId}` for an ADMIN). The narrow view is withdrawn. | Decision 2; `AdminUserView`; consequences |
| Q5 | Case rule | Case-insensitive exact match, as BR-7. | Decision 3 |
| Q6 | Logging | Log only the ADMIN user ID, the outcome and the request ID; never the e-mail. | Decision 8 |
| Q7 | Identity check and password reset | External runbook, then the existing ADMIN password reset (ADR-0009). The runbook is out of the system's scope. | Decision 10 |
| Q8 | Rate limit | None in the MVP. The owner accepts the risk of a stolen ADMIN token testing addresses. | Decision 11; consequences |
| Q9 | `Cache-Control: no-store` on the lookup response | **Yes (owner, 2026-12-01).** The 200 response carries the header. | Decision 9; OpenAPI 1.2.1; design 5.10, 9.4, 10.4; implementation plan 2.9 |
| OQ-096 (a) | Blank or malformed e-mail in a lookup | **404 `USER_NOT_FOUND`** for a string that cannot be an e-mail address. **400** `VALIDATION_FAILED` (`REQUIRED` or `INVALID`) only for a missing, null or non-string `email`. | Decision 6 (amended); OpenAPI 1.2.2; design 2.1, 5.10 |
| OQ-096 (b) | Logging of refused lookups | Keep the general request log line for every lookup request. Do not write the lookup outcome line for refused USER and anonymous requests. | Consequences (access log); design 5.10, 9.4 |
