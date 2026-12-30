# Architecture overview

- Status: Accepted by owner (revision 5, 2026-12-01). Revision 4 accepted 2026-12-01 (PNG metadata rule); revision 3 accepted 2026-12-01; revision 2 accepted 2026-11-11. Services: `user-service` (design revision 6, contract 1.2.2; implementation pending), `photo-service` (design revision 3, contract 1.0.0; final metadata methods), `catalog-booking-service` (design revision 2, contract 1.0.0; grid, last start and time zone answered 2026-12-01, OQ-090 closed). REQ-002 and REQ-003 are Draft.
- Date: 2026-12-01 (revision 5)
- Related: ADR-0001 (REST over HTTP/JSON), ADR-0002 (microservices, SQLite per service), ADR-0003 (tokens; decision 6 bullet 2 superseded by ADR-0009), ADR-0004 (password hashing), ADR-0005 (web layer), ADR-0007 (service split), ADR-0008 (photo storage and upload), ADR-0009 (token rule on password change), ADR-0010 (duplicate e-mail), ADR-0011 (admin hard delete), REQ-001 (Ready), REQ-002 and REQ-003 (Draft)

## 1. Services

| Service | Status | Owns (data) | Responsibility | Design |
|---------|--------|-------------|----------------|--------|
| `user-service` (port 8001) | Designed and implemented (REQ-001); contract 1.1.0 accepted | `user-service` SQLite file: accounts, password hashes, tokens, failed-login counter | Registration, login, tokens, profile, password, roles and status, admin hard delete | [services/user-service.md](services/user-service.md), [openapi/user-service.yaml](openapi/user-service.yaml) |
| `photo-service` (port 8002) | Design accepted (REQ-002, Draft) | `photo-service` SQLite file (photo metadata, selected user ID, uploader ID, likes); photo files on local disk (`PHOTO_STORAGE_DIR`) | Photo upload, replacement, deletion, sharing with one selected user, paged list, likes, metadata removal from JPEG and PNG | [services/photo-service.md](services/photo-service.md), [openapi/photo-service.yaml](openapi/photo-service.yaml) |
| `catalog-booking-service` (port 8003) | Design accepted (REQ-003, Draft) | `catalog-booking-service` SQLite file: packages, bookings (slots are computed, not stored) | Packages (draft and published), package browsing, bookings created by choosing a package or by an ADMIN | [services/catalog-booking-service.md](services/catalog-booking-service.md), [openapi/catalog-booking-service.yaml](openapi/catalog-booking-service.yaml) |

Each service has its own SQLite file (ADR-0002). No service reads another service's file. Cross-service references are IDs only (`userId`, `selectedUserId`, `uploadedByUserId`).

## 2. Interactions

```mermaid
flowchart LR
  client["Client apps (web, mobile, scripts)"]

  subgraph user_service["user-service (port 8001)"]
    api_u["REST /api/v1"]
    db_u[("user-service SQLite")]
    api_u --- db_u
  end

  subgraph photo_service["photo-service (port 8002)"]
    api_p["REST /api/v1"]
    db_p[("photo-service SQLite")]
    files_p[("photo files on local disk")]
    api_p --- db_p
    api_p --- files_p
  end

  subgraph catalog_service["catalog-booking-service (port 8003)"]
    api_c["REST /api/v1"]
    db_c[("catalog-booking-service SQLite")]
    api_c --- db_c
  end

  client -->|"REST/JSON, Bearer token"| api_u
  client -->|"REST/JSON, Bearer token (or none for public reads)"| api_p
  client -->|"REST/JSON, Bearer token (or none for public reads)"| api_c
  api_p -.->|"GET /api/v1/users/me; GET /api/v1/users/{userId} (ADMIN selects a user)"| api_u
  api_c -.->|"GET /api/v1/users/me; GET /api/v1/users/{userId} (ADMIN books for a user)"| api_u
```

Rules:
- Clients call each service directly. There is no gateway in the MVP. A gateway needs its own ADR.
- The new services call `user-service` only. Neither calls the other. No events or queues (ADR-0001).
- `user-service` makes no outbound calls.
- No service writes to another service's data.

Dependency list:

| Caller | Callee | Endpoint | Purpose | Requirement |
|--------|--------|----------|---------|-------------|
| Any service with protected endpoints | `user-service` | `GET /api/v1/users/me` | Validate a token; read `id`, `role`, `accountStatus` | ADR-0003, REQ-001 BR-40, BR-25 |
| `photo-service` | `user-service` | `GET /api/v1/users/{userId}` (ADMIN's token) | Check that a selected user exists and has role USER | REQ-002 BR-14, AC-13 |
| `catalog-booking-service` | `user-service` | `GET /api/v1/users/{userId}` (ADMIN's token) | Check that the account for an ADMIN-created booking exists | REQ-003 BR-16 |
| Clients | each service | its OpenAPI file | Use the features | REQ-001, REQ-002, REQ-003 |

## 3. Shared conventions

These apply to every service unless an ADR says otherwise.

### 3.1 API versioning and URIs

- Every URI starts with `/api/v1` (ADR-0001).
- Resource names are plural nouns. No verbs in paths. Actions are sub-resources (`/sessions`, `/password`, `/cancellation`) or a resource created by POST.
- A non-breaking change (new optional field, new endpoint, new response code that is defined in the contract) stays in `/api/v1`. A breaking change needs `/api/v2` and an ADR. user-service 1.1.0 removes the `address` property and changes the duplicate-e-mail responses inside `/api/v1`; the owner must confirm that no client already relies on 1.0.0 (section 10).
- The literal segment `me` is reserved. `/users/me` is the caller (user-service). `/photos/{photoId}/likes/me` is the caller's like (photo-service). In both, `me` never matches an ID parameter. `PATCH /users/me` returns 405, and `/users/me/password` returns 404 `NOT_FOUND`.
- Health endpoint: `GET /api/v1/health` returns `{"status": "ok"}` in every service. [ASSUMPTION: not in REQ-001; added for operations.]

### 3.2 Media type, JSON and values

- Request and response bodies are JSON (`Content-Type: application/json; charset=utf-8`). Other media types are refused with 415 (OQ-046).
- Field names are `camelCase`.
- Dates are ISO 8601 calendar dates (`YYYY-MM-DD`). Timestamps are ISO 8601 in UTC with a `Z` suffix.
- IDs are UUID version 4 strings, opaque to clients.
- Money is a decimal string in CAD with up to 4 decimal places (catalog-booking-service). No floating-point money.
- File content is base64 text inside JSON (photo-service, ADR-0008). Binary response bodies are not used.
- **Unknown fields rule (all request bodies, all services):** unknown fields are ignored. They are never applied and never cause a 400. Known fields are fully validated (owner decision OQ-020c; design section 3.4 of user-service).

### 3.3 Authentication

- Protected endpoints require `Authorization: Bearer <token>` (ADR-0003).
- Tokens are never accepted in query strings or request bodies.
- Tokens, passwords, file content and base64 strings are never logged.

### 3.4 HTTP status codes

| Code | Name | Used when | Source |
|------|------|-----------|--------|
| 200 | OK | Successful read, update, password change, login, deletion, cancellation, like removal. **A success without a body is never 204: it is 200 with a JSON body** (owner decision Q7) | AC-31, AC-37, AC-61, AC-80; Q7; ADR-0011 |
| 201 | Created | Account created (also a duplicate e-mail on self-registration other than the seed e-mail, which returns 201 with an unstored ID, ADR-0010; the seed e-mail gets 409); photo uploaded; like recorded; package and booking created | AC-1, AC-7, AC-12; ADR-0010 |
| 400 | Bad Request | Malformed JSON, missing or invalid field, policy failure, age rule failure, empty update (`NO_UPDATABLE_FIELD`), self-delete by an ADMIN (`VALIDATION_FAILED`, detail `VALUE_NOT_ALLOWED` on `userId`, no new code), refused upload (`UNSUPPORTED_FILE_FORMAT`, `FILE_TOO_LARGE`), user not selectable, slot not on the grid, package not choosable, unknown user in a booking | AC-2, AC-4, AC-5, AC-16, AC-39; Q3; user-service design 5.9 (ADR-0011 decision 5, owner 2026-12-01) |
| 401 | Unauthorized | No token where one is required, token unknown or expired, login with wrong or unknown credentials, BLOCKED account | AC-15, AC-27, AC-28, AC-36 |
| 403 | Forbidden | Token is valid but the action is not allowed for its role or ownership; user-service last-active-ADMIN guard (block or demotion); user-service seed-admin rules: an ADMIN target changed by an ADMIN other than the seed admin (status, role, profile, password, delete), and the seed admin cannot be blocked (any caller). Self-delete is not a 403 (see 400) | AC-11, AC-14, AC-32, AC-43, AC-44, AC-45, AC-81, AC-85; Q6; ADR-0011 (amended 2026-12-01, third amendment) |
| 404 | Not Found | Unknown user, or a malformed user ID (any role); unknown or malformed photo, package or booking ID; a DRAFT package for a non-ADMIN; a path that matches no operation (`NOT_FOUND`) | AC-34, AC-83; design sections |
| 405 | Method Not Allowed | Known path, method not defined. Response carries an `Allow` header | [ASSUMPTION] |
| 409 | Conflict | ADMIN creating a user whose e-mail is already used (ADR-0010); the seed e-mail `admin@gmail.com` on self-registration, admin creation and e-mail change, whether or not an account holds it (owner exception 2026-12-01, REQ-001 BR-68 to BR-70); slot taken (`SLOT_UNAVAILABLE`); booking not changeable (`BOOKING_NOT_CHANGEABLE`) | ADR-0010; AC-27 (Proposed) |
| 415 | Unsupported Media Type | Request body is not `application/json` | OQ-046 |
| 500 | Internal Server Error | Unexpected failure. No internal details in the body | Standard |
| 503 | Service Unavailable | user-service unreachable, timed out or 5xx during token validation; database busy beyond the timeout | Section 4; overview 3.7 |

No status code outside this table is used. 413 is not used.

Validation status code: 400 (not 422), as the acceptance criteria state (REQ-001 AC-2, AC-4, AC-5, AC-16, AC-39).

A token that is valid but whose owner is BLOCKED gets 401, not 403 (BR-25).

### 3.5 Error response format

Every error response, in every service, has this JSON body:

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "The request is not valid.",
    "details": [
      { "field": "password", "code": "POLICY_NOT_MET", "message": "Password must contain a letter, a digit and a special character." }
    ],
    "requestId": "7f2c1d0e-4b1a-4f0e-9a7e-2d1f5c0b9e11"
  }
}
```

- `error.code`: stable, upper-snake-case machine code. Clients branch on this, not on `message`.
- `error.message`: short English text for developers. It may change between releases.
- `error.details`: optional array of `{field, code, message}`. Present for validation errors. It never repeats a submitted password, token or file content.
- `error.requestId`: echoes the request ID (`X-Request-ID` if the client sends one, otherwise generated by the service). [ASSUMPTION]

Each service defines its codes in `components/schemas/Error` of its OpenAPI file. The shared schema is the same in all three files: `error` with `code` and `message` required, `details` and `requestId` optional, `additionalProperties: false`.

| `error.code` | HTTP status | Services | Meaning |
|--------------|-------------|----------|---------|
| `VALIDATION_FAILED` | 400 | all | Malformed JSON, invalid or missing field, empty update. `details` gives the field and detail code |
| `AUTHENTICATION_REQUIRED` | 401 | all | No token where one is required |
| `AUTHENTICATION_FAILED` | 401 | all | Token unknown, expired or BLOCKED; wrong login credentials |
| `ACCESS_DENIED` | 403 | all | Token is valid but the action is not allowed for the role, ownership or a guard |
| `USER_NOT_FOUND` | 404 | user-service | The user does not exist, or the user ID is malformed |
| `EMAIL_ALREADY_REGISTERED` | 409 | user-service | ADMIN creation with an e-mail already used (ADR-0010); the seed e-mail `admin@gmail.com` on self-registration, admin creation and e-mail change (owner exception 2026-12-01) |
| `PHOTO_NOT_FOUND` | 404 | photo-service | The photo does not exist, or the ID is malformed |
| `PACKAGE_NOT_FOUND` | 404 | catalog-booking-service | The package does not exist, is a draft for a non-ADMIN, or the ID is malformed |
| `BOOKING_NOT_FOUND` | 404 | catalog-booking-service | The booking does not exist, or the ID is malformed |
| `SLOT_UNAVAILABLE` | 409 | catalog-booking-service | The slot overlaps an ACTIVE booking |
| `BOOKING_NOT_CHANGEABLE` | 409 | catalog-booking-service | The booking is CANCELLED |
| `PACKAGE_NOT_PUBLISHED` | 409 | catalog-booking-service | An ADMIN chose a DRAFT package for a booking (AC-35, owner decision 2026-12-10) |
| `NOT_FOUND` | 404 | all | The path matches no operation |
| `METHOD_NOT_ALLOWED` | 405 | all | The path exists but not with this method; `Allow` lists the methods of the path |
| `UNSUPPORTED_MEDIA_TYPE` | 415 | all | Request body is not `application/json` |
| `SERVICE_UNAVAILABLE` | 503 | all | Temporary failure, for example user-service is unreachable or the database is busy |
| `INTERNAL_ERROR` | 500 | all | Unexpected failure. No internal details |

Detail codes (`details[].code`) are per service: user-service uses `REQUIRED`, `INVALID`, `TOO_SHORT`, `TOO_LONG`, `POLICY_NOT_MET`, `MINIMUM_AGE_NOT_MET`, `CANNOT_BE_CLEARED`, `VALUE_NOT_ALLOWED`, `NO_UPDATABLE_FIELD`; photo-service adds `UNSUPPORTED_FILE_FORMAT`, `FILE_TOO_LARGE`, `NOT_SELECTABLE`, `NO_UPDATABLE_FIELD`; catalog-booking-service adds `TOO_SHORT`, `NOT_A_SLOT`, `NOT_CHOOSABLE`, `UNKNOWN_USER`, `NO_UPDATABLE_FIELD`.

Requests that match no operation are answered without authentication:
- An unknown path returns 404 `NOT_FOUND`.
- A known path with a method not defined for it returns 405 `METHOD_NOT_ALLOWED`. The `Allow` header lists exactly the methods defined for that path; `HEAD` is listed when `GET` is defined.
- `OPTIONS` is not part of the contract and returns 405.
- All of these responses use the error body above, never HTML or plain text.

### 3.6 Pagination

- user-service: no collection endpoint, so no pagination.
- photo-service: cursor pagination; page size fixed at 10 (REQ-002 BR-16). No `limit` parameter. Lists are newest first with `nextCursor` (null on the last page).
- catalog-booking-service: `GET /packages` uses cursor paging, 10 per page, no `limit` parameter, as photo-service (owner decision 2026-12-10). Order and cursor: catalog-booking-service design, section 4.1.
- Offset paging is not used (unstable under concurrent writes and more costly with SQLite).

### 3.7 Timeouts, retries and failure handling

- Every outbound call between services sets an explicit connect timeout of 1 second and a total timeout of 3 seconds (configuration, section 8).
- Retry: at most once, for `GET` calls only, and only after a connection failure or a 5xx. Not after a total timeout. Fixed delay 100 ms [ASSUMPTION].
- A timeout or a 5xx from user-service during token validation means the caller cannot authenticate the request. The calling service returns 503 `SERVICE_UNAVAILABLE` and never treats the request as authenticated.
- A service that cannot reach its own SQLite file returns 503 for the affected request and does not partially write.

### 3.8 SQLite operation (all services)

- Each service opens its own database file on local disk.
- Journal mode WAL, foreign keys enforced, busy timeout 5000 ms.
- Write transactions are short and take the write lock at the start (`BEGIN IMMEDIATE`). Password hashing, file decoding and other slow work run outside transactions.
- Schema changes are applied by versioned migrations at service start (`PRAGMA user_version`). The migration tool is chosen in a later ADR.

### 3.9 Configuration and logging

- Configuration comes from environment variables with local-development defaults (CLAUDE.md, Python conventions). Secrets (seed admin password, token secret if any) have no production default.
- Logging uses the standard `logging` module. Logs contain request ID, route, status code and duration. They never contain passwords, tokens, full e-mail addresses, file content or base64 strings.

### 3.10 Local development ports

- `user-service` 8001, `photo-service` 8002, `catalog-booking-service` 8003. Set by `PORT` [ASSUMPTION: placeholders; per-service ports are set in configuration].

## 4. Token validation for protected calls

Applies to `photo-service` and `catalog-booking-service` (ADR-0003, decision 8).

1. No `Authorization` header: 401 `AUTHENTICATION_REQUIRED`. No call to `user-service`.
2. `Authorization: Bearer <token>` present: call `GET {USER_SERVICE_BASE_URL}/api/v1/users/me` with the same header, with the timeouts of section 3.7.
3. Result of the call:

| `user-service` result | Caller's response | Notes |
|-----------------------|-------------------|-------|
| 200, `accountStatus` = `ACTIVE` | Continue with `id` and `role` | Use only `id`, `role` and `accountStatus`. Do not store name, e-mail or any other field. |
| 200, `accountStatus` other than `ACTIVE` | 401 `AUTHENTICATION_FAILED` | Defence in depth. `user-service` already returns 401 for BLOCKED. |
| 401 | 401 `AUTHENTICATION_FAILED` | Unknown, expired or BLOCKED token. Pass the failure on; do not call again. |
| 5xx, timeout, connection refused, or any other status | 503 `SERVICE_UNAVAILABLE` | Never continue as authenticated. |

4. The result is used for this request only. It is not cached (a cache needs its own ADR). The caller never reads the `user-service` database.

## 5. Latency and availability impact

- Each protected request adds one local HTTP round trip and one indexed SELECT on `user-service`. Upload and replacement add one more call when a selected user is set.
- Latency is not measured. The developer measures `GET /users/me` on the target host and records the numbers in the service README.
- `user-service` runs Waitress with a configured thread count. Every protected call of all services queues on it, so the thread count is measured before release.
- A protected call succeeds only if both its service and `user-service` are up: availability is approximately the product of the two. The owner has not set an availability target.
- Public calls (anonymous package browsing, REQ-003 BR-8) need only `catalog-booking-service`.

## 6. Deployment sketch (MVP)

- Each service runs as one process with one SQLite file on local disk (ADR-0002). The processes can run on one host. A process manager or container setup is a later ADR.
- `photo-service` also has `PHOTO_STORAGE_DIR` on the same local disk. Backups copy the SQLite file and the photo directory together, so rows and files match.
- Start-up order: `user-service` first. The others call it at request time, so the order is not required, but photo and catalog services report 503 until it is up.

## 7. When user-service is down or slow

| Request | Behaviour |
|---------|-----------|
| Any protected call to `photo-service` or `catalog-booking-service` | 503 `SERVICE_UNAVAILABLE`. No write. |
| Public package browsing without a token (REQ-003 BR-8) | Served. No call to `user-service`. |
| Public package browsing with a token | 503. The token must be validated (BLOCKED users must get 401). |
| Login, registration, profile reads at `user-service` | Not affected by the other services. Only `user-service` is down. |
| Upload with a selected user | 503 before any file is written (the selection check runs first). |
| Health (`GET /api/v1/health`) of each service | Served. Health does not call `user-service`. |

No circuit breaker, queue or retry beyond section 3.7 in the MVP. Each would need an ADR.

## 8. Configuration (variables by service)

| Variable | Service | Purpose | Default (local) |
|----------|---------|---------|-----------------|
| `USER_SERVICE_DB_PATH` | user-service | SQLite file | `./data/user-service.sqlite3` |
| `PHOTO_SERVICE_DB_PATH` | photo-service | SQLite file | `./data/photo-service.sqlite3` |
| `PHOTO_STORAGE_DIR` | photo-service | Photo files, local disk, mode 0700 | `./data/photos` |
| `PHOTO_UPLOAD_WORKERS` | photo-service | Bounded pool for upload and replacement (ADR-0008) | `2` |
| `CATALOG_BOOKING_DB_PATH` | catalog-booking-service | SQLite file | `./data/catalog-booking-service.sqlite3` |
| `SLOT_TIME_ZONE` | catalog-booking-service | Calendar time zone (owner decision, 2026-12-01) | `America/Toronto` |
| `SLOT_OPENING_TIME` | catalog-booking-service | First slot start (Q10) | `08:00` |
| `SLOT_LAST_START_TIME` | catalog-booking-service | Last slot start (owner decision, 2026-12-01); the last slot runs to 16:00 | `15:00` |
| `USER_SERVICE_BASE_URL` | photo-service, catalog-booking-service | user-service base URL | `http://127.0.0.1:8001` |
| `USER_SERVICE_CONNECT_TIMEOUT_S` | photo-service, catalog-booking-service | Connect timeout (seconds) | `1` |
| `USER_SERVICE_TIMEOUT_S` | photo-service, catalog-booking-service | Total timeout (seconds) | `3` |
| `HOST`, `PORT`, `LOG_LEVEL`, `SQLITE_BUSY_TIMEOUT_MS` | each | As in user-service | `127.0.0.1`; `8001`, `8002`, `8003`; `INFO`; `5000` |

The slot length and grid step are fixed at 60 minutes in code (Q10). The user-service variables are in its design, section 8.

## 9. Risks (system level)

| Risk | Affects | Mitigation |
|------|---------|------------|
| SQLite single writer per file | All services | Short write transactions; no replicas writing one file; migration to a server database needs a new ADR |
| Single point of failure for token validation | All protected calls | Explicit timeouts; 503 on failure; availability target to be set by the owner |
| No cross-service transactions | Photo and booking flows across services | Each write stays in one service's file; a booking and its slot check are one transaction; stale IDs after deletion (ADR-0011) |
| Stale IDs after a user is deleted | photo-service, catalog-booking-service | No events in MVP (ADR-0001). ADMIN can change selections and cancel bookings. A cleanup needs a later ADR |
| Account enumeration | user-service | Duplicate e-mail gets the success response on self-registration and e-mail change (ADR-0010); ADMIN creation keeps 409; the fixed seed e-mail `admin@gmail.com` gets 409 on every flow, whatever its holder state (owner exception 2026-12-01); dummy password verify on unknown e-mail (ADR-0004) |
| Token theft | All protected calls | Hashed storage; 8-hour expiry; a BLOCKED account's tokens are rejected at the next request; a password change, reset or sign-out does not end a token, so a stolen token stays valid until expiry (ADR-0016, accepted by the owner 2026-12-14) |
| Photo row and file drift | photo-service | Write order and orphan sweep (ADR-0008) |
| Large uploads and memory | photo-service | 10,000,000-byte limit; base64 in JSON (about 13.3 MB); worker pool of 2 (ADR-0008) |
| Metadata leakage in photos | photo-service | All metadata removed from JPEG and PNG by the final methods (owner decision Q13, 2026-12-01; photo-service design 5.7). A damaged JPEG or PNG is refused with 400 |
| Double booking of a slot | catalog-booking-service | Overlap check and insert in one `BEGIN IMMEDIATE` transaction |

## 10. Open items (system level)

- Owner: availability target for protected calls.
- Closed 2026-12-01: the slot grid (08:00 to 15:00 last start, last slot 15:00 to 16:00), OQ-090, and the time zone `America/Toronto` of the grid. Recorded in the catalog-booking-service design, section 6.3.
- Closed 2026-12-01: Q13 metadata methods for JPEG and PNG, and the 400 for a damaged file in both formats (photo-service design, section 5.7). The JPEG method removes all application and comment segments except JFIF and ICC. Known effect: the APP14 (Adobe) segment is removed (ADR-0008 consequences).
- Owner: whether any client relies on user-service 1.0.0. If yes, the 1.1.0 changes (address removed; duplicate-e-mail responses) need a new ADR and version (section 3.1).
- Owner: intent of the last-admin guard (user-service design, OI-22).
- BA: REQ-001 AC-89 and OQ-014 still say no counter reset on unblock; owner decision Q8 reverses that. REQ-002 BR-24 (replacement keeps likes) is overridden by Q9. REQ-003 BR-12 and AC-17 (24-hour maximum) are overridden by Q12. The BA updates REQ-001 BR-52 to BR-55 and AC-80 to AC-92, REQ-002 and REQ-003 to match.
- Developer: measure latency of `GET /users/me` and set the user-service thread count.
- Architect (later ADR, not proposed for the MVP): gateway, container setup, events for deletion, a validation cache, a circuit breaker.

## 11. Document history

| Revision | Date | Change | Basis | Status |
|----------|------|--------|-------|--------|
| 1 | 2026-11-11 | First version: user-service only. | Architect | Accepted 2026-11-11 |
| 2 | 2026-11-11 | Sections 3.1, 3.2, 3.4 and 3.5 changed; unknown-fields rule accepted. | Owner decisions | Accepted 2026-11-11 |
| 3 | 2026-12-01 | Adds photo-service and catalog-booking-service; token validation section; success without a body is 200 (Q7); 409 narrowed to ADMIN creation, slot and booking conflicts (ADR-0010); DELETE 200 (ADR-0011); the shared error schema rules; slot configuration (Q10); draft-to-contract merge. Merged from `overview-proposal-rev3.md`. | Owner decisions Q1 to Q13 (2026-12-01); ADR-0007 to ADR-0011 | Accepted by owner 2026-12-01 |
| 4 | 2026-12-01 | PNG metadata rule added to the metadata risk and the photo-service rules (the header of revision 4 records this; the history row was missing and is added in revision 5). | Owner decision Q13, PNG part (2026-12-01) | Accepted by owner 2026-12-01 |
| 5 | 2026-12-01 | Header and status of the three services updated. Catalog: `SLOT_CLOSING_TIME` renamed `SLOT_LAST_START_TIME`; `SLOT_TIME_ZONE` and the last start resolved (OQ-090 closed; no OQ ID for the time zone); open items in section 10 updated. Photo: metadata risk row and section 10 updated to the final JPEG and PNG methods (photo-service revision 3). No endpoint or contract change in this overview. | Owner answers of 2026-12-01 (grid, time zone, config name; Q13 metadata methods) | Accepted by owner 2026-12-01 |
