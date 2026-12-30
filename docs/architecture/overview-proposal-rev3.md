# Architecture overview amendment proposal (revision 3: photos and packages)

- Status: Merged into `docs/architecture/overview.md` (revision 3, accepted by owner 2026-12-01). Kept for history.
- Date: 2026-12-01
- Related: ADR-0007 (service split, proposed), ADR-0008 (photo storage, proposed), ADR-0009 to ADR-0011 (user-service changes, proposed), REQ-001 (Ready), REQ-002 and REQ-003 (Draft).
- Scope: services list, interactions, token validation for protected calls, latency and availability impact, deployment sketch, behaviour when user-service is down, configuration.

## 1. Services

| Service | Status | Owns (data) | Responsibility | Design |
|---------|--------|-------------|----------------|--------|
| `user-service` | Designed and implemented (REQ-001) | `user-service` SQLite file: accounts, password hashes, tokens, failed-login counter | Registration, login, tokens, profile, password, roles and status, admin deletion (proposed) | `services/user-service.md`, `openapi/user-service.yaml` |
| `photo-service` (proposed) | Proposed (REQ-002, Draft) | `photo-service` SQLite file (photos metadata, selected user ID, uploader ID, likes); photo files on local disk (`PHOTO_STORAGE_DIR`) | Photo upload, replacement, deletion, sharing with one selected user, paged list, likes | `services/photo-service.md`, `openapi/photo-service.draft.yaml` |
| `catalog-booking-service` (proposed) | Proposed (REQ-003, Draft) | `catalog-booking-service` SQLite file: packages, availability slots, bookings | Packages (draft and published), package browsing, bookings created by choosing a package or by an ADMIN | `services/catalog-booking-service.md`, `openapi/catalog-booking-service.draft.yaml` |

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

  subgraph photo_service["photo-service (port 8002, proposed)"]
    api_p["REST /api/v1"]
    db_p[("photo-service SQLite")]
    files_p[("photo files on local disk")]
    api_p --- db_p
    api_p --- files_p
  end

  subgraph catalog_service["catalog-booking-service (port 8003, proposed)"]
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
- Clients call each service directly. There is still no gateway (overview revision 2, section 2). A gateway would need its own ADR.
- The new services call `user-service` only. Neither calls the other. No events or queues (ADR-0001).
- `user-service` makes no outbound calls.

Dependency list (proposed):

| Caller | Callee | Endpoint | Purpose | Requirement |
|--------|--------|----------|---------|-------------|
| `photo-service` | `user-service` | `GET /api/v1/users/me` | Validate the token of every protected request; read `id`, `role`, `accountStatus` | ADR-0003, REQ-002 BR-10, REQ-001 BR-40 |
| `photo-service` | `user-service` | `GET /api/v1/users/{userId}` (with the ADMIN's token) | Check that a selected user exists and has role USER | REQ-002 BR-14, AC-13 |
| `catalog-booking-service` | `user-service` | `GET /api/v1/users/me` | Validate the token when the request carries one | ADR-0003, REQ-003 BR-9, AC-8, AC-31 |
| `catalog-booking-service` | `user-service` | `GET /api/v1/users/{userId}` (with the ADMIN's token) | Check that the account for an ADMIN-created booking exists | REQ-003 BR-16 |
| Clients | each service | its OpenAPI file | Use the features | REQ-001, REQ-002, REQ-003 |

## 3. Token validation for protected calls

Applies to `photo-service` and `catalog-booking-service`. Based on ADR-0003 (decision 8), made concrete here.

Flow for a request to a protected endpoint:

1. No `Authorization` header: 401 `AUTHENTICATION_REQUIRED`. No call to `user-service`.
2. `Authorization: Bearer <token>` present: call `GET {USER_SERVICE_BASE_URL}/api/v1/users/me` with the same header. Use the timeouts of section 3.1.
3. Result of the call:

| `user-service` result | Caller's response | Notes |
|-----------------------|-------------------|-------|
| 200, `accountStatus` = `ACTIVE` | Continue with `id` and `role` | Use only `id`, `role` and `accountStatus`. Do not store name, e-mail or any other field. |
| 200, `accountStatus` other than `ACTIVE` | 401 `AUTHENTICATION_FAILED` | Defence in depth. `user-service` already returns 401 for BLOCKED. |
| 401 | 401 `AUTHENTICATION_FAILED` | Unknown, expired or BLOCKED token. Pass the failure on; do not call again. |
| 5xx, timeout, connection refused, or any other status | 503 `SERVICE_UNAVAILABLE` | Never continue as authenticated (overview revision 2, section 3.7). |

4. The result is used for this request only. It is not cached (ADR-0003: a cache needs its own ADR). The caller never reads the `user-service` database.

### 3.1 Timeouts and retries (proposed values)

- Connect timeout 1 second. Total timeout 3 seconds (the values of overview revision 2, section 3.7).
- Retry: at most once, for `GET /users/me` and `GET /users/{userId}` only, and only after a connection failure or a 5xx. Not after a total timeout, because a timeout already used 3 seconds. Fixed delay 100 ms.
- Worst case before a 503 reaches the client: about 3 seconds (a read timeout), or about 2.1 seconds (two connect failures with the delay). These figures are from the timeout values, not from a measurement.
- Each service sets these values in configuration (section 7). They are not hard-coded.

## 4. Latency and availability impact

Latency:
- Each protected request adds one local HTTP round trip and one indexed SELECT on `user-service`. Upload and replacement add one more call when a selected user is set.
- Not measured. Expected to be a few milliseconds on one host. The architect will not state a number until the developer measures it on the target host (the measurement is a follow-up item, see section 8).
- Load on `user-service`: a request to `photo-service` or `catalog-booking-service` with a token adds one validation request to `user-service`. `user-service` runs Waitress, which defaults to 4 threads. The thread count is set in configuration and measured before release, because every protected call of all services queues on it.

Availability:
- A protected call succeeds only if both its service and `user-service` are up: availability is approximately the product of the two. Example: two services at 99.5 % each give about 99.0 % for protected calls. The owner has not set an availability target (overview revision 2, section 4), so this is an illustration.
- Public calls (anonymous package browsing, REQ-003 BR-8) need only `catalog-booking-service`.

## 5. Deployment sketch (MVP)

- Each service runs as one process with one SQLite file on local disk (ADR-0002, decision 5). The processes can run on one host. A process manager or a container setup is a later ADR.
- Ports (local development): `user-service` 8001, `photo-service` 8002, `catalog-booking-service` 8003. Each is set by `PORT`.
- Each service has its own data directory. `photo-service` also has `PHOTO_STORAGE_DIR` on the same local disk.
- Backups: each SQLite file and the photo directory are backed up together for `photo-service`, so that the rows and the files match.
- Start-up order: `user-service` first (the others call it at request time, not at start-up, so a restart order is not required, but the photo and catalog services report 503 until it is up).

## 6. When user-service is down or slow

| Request | Behaviour |
|---------|-----------|
| Any protected call to `photo-service` or `catalog-booking-service` | 503 `SERVICE_UNAVAILABLE`. No write. |
| Public package browsing without a token (REQ-003 BR-8) | Served. No call to `user-service`. |
| Public package browsing with a token | 503. The token must be validated (BLOCKED users must get 401). |
| Login, registration, profile reads at `user-service` | Not affected by the other services. Only `user-service` is down. |
| Upload with a selected user | 503 before any file is written (the selection check runs first). |
| Health (`GET /api/v1/health`) of each service | Served. Health does not call `user-service`. |

`photo-service` and `catalog-booking-service` do not queue requests for later. No circuit breaker in the MVP; a breaker or a queue would need an ADR.

## 7. Configuration (new variables, proposed)

| Variable | Service | Purpose | Default (local) |
|----------|---------|---------|-----------------|
| `PHOTO_SERVICE_DB_PATH` | photo-service | SQLite file | `./data/photo-service.sqlite3` |
| `PHOTO_STORAGE_DIR` | photo-service | Photo files, local disk, mode 0700 | `./data/photos` |
| `CATALOG_BOOKING_DB_PATH` | catalog-booking-service | SQLite file | `./data/catalog-booking-service.sqlite3` |
| `USER_SERVICE_BASE_URL` | both | Base URL of user-service | `http://127.0.0.1:8001` |
| `USER_SERVICE_CONNECT_TIMEOUT_S` | both | Connect timeout (seconds) | `1` |
| `USER_SERVICE_TIMEOUT_S` | both | Total timeout (seconds) | `3` |
| `HOST`, `PORT`, `LOG_LEVEL`, `SQLITE_BUSY_TIMEOUT_MS` | each | As in user-service | `127.0.0.1`, `8002` or `8003`, `INFO`, `5000` |

## 8. Open items

- Owner: approve the service split (ADR-0007), the photo upload format (ADR-0008) and the user-service changes (ADR-0009 to ADR-0011, `docs/architecture/services/user-service-amendments.md`).
- Owner: availability target for protected calls.
- Developer: measure the latency of `GET /users/me` on the target host and set the user-service Waitress thread count. Record the numbers in the service README.
- Architect (later ADR): gateway, container setup, events for deletion or other cross-service changes, a validation cache, circuit breaker. None is proposed for the MVP.
