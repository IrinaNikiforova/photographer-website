---
name: api-conventions
description: Use when designing, implementing, reviewing or testing a REST endpoint in any Photographer Website MVP service. Covers URI design, HTTP methods and status codes, JSON bodies, the common error format, versioning, headers, and the rules for unknown fields, malformed IDs and reserved paths.
---

# API conventions

Source of truth: [ADR-0001](../../../docs/adr/0001-rest-api-style.md) (REST over HTTP with JSON), [ADR-0005](../../../docs/adr/0005-web-layer.md) (Flask on Waitress), [overview](../../../docs/architecture/overview.md), and each service's OpenAPI file in `docs/architecture/openapi/`. If this skill and an accepted ADR disagree, the ADR wins; report the conflict.

## URIs

- Prefix every path with `/api/v1`.
- Use plural nouns for collections and resources: `/api/v1/users`, `/api/v1/users/{userId}`.
- No verbs in paths. Actions that are not CRUD use a sub-resource noun: `PUT /api/v1/users/{userId}/password`, `POST /api/v1/sessions` for login.
- Use lowercase, hyphens if needed, and no trailing slash.
- Identifiers in paths are UUIDs in the MVP.

## Methods and status codes

| Method | Use | Success | Notes |
|--------|-----|---------|-------|
| GET | read | 200 | No body in the response to HEAD. |
| POST | create, or a non-idempotent action | 201 for create, 200 for a session or action that returns data | Returns the created resource or the action result. |
| PUT | replace a sub-resource | 200 or 204 | Idempotent. |
| PATCH | partial update | 200 with the updated resource | Only fields present in the body change. |
| DELETE | remove | 204 | No body. |

Error codes used across services:

| Status | When |
|--------|------|
| 400 | Request is malformed or a field fails validation (`VALIDATION_FAILED`). |
| 401 | No token, invalid token, expired token, wrong credentials, or the account is BLOCKED. |
| 403 | Authenticated, but not allowed for this role or ownership. |
| 404 | Resource not found, including a malformed or unknown ID, and unknown paths (`NOT_FOUND`). |
| 405 | Method not allowed for the path. Always send an `Allow` header. |
| 409 | Conflict with existing state, such as a duplicate unique value. |
| 413 | Body larger than the configured limit. |
| 415 | Wrong `Content-Type`. |
| 500 | Unexpected server error. Never expose the stack trace. |
| 503 | Temporary unavailability, such as a SQLite lock timeout. |

Status codes that the requirements leave open are marked `ASSUMPTION` in the spec until the owner confirms them (OQ-037).

## Error body

Every error response, including framework-generated ones, is JSON:

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Request validation failed.",
    "details": [
      { "field": "email", "code": "INVALID_FORMAT", "message": "..." }
    ],
    "requestId": "7c1d0c4e-..."
  }
}
```

- `code` must be a value from the `Error.code` enum in the service's OpenAPI file. Do not invent new codes in code; add them to the spec first.
- `details` is an array, empty when there is nothing field-specific.
- `requestId` echoes the `X-Request-ID` header, or is generated when the header is absent.
- Never include a password, hash, token, or stack trace in any error body.

## Headers

- `Content-Type: application/json` on every JSON response. Accept only `application/json` for request bodies that have one.
- `X-Request-ID` on every response. Accept a client value only if it matches the allowed pattern (`fullmatch`); otherwise generate one.
- `Cache-Control: no-store` on every response that carries a token.
- `Authorization: Bearer <token>` for authentication. Tokens never go in query strings, cookies, or bodies (ADR-0003).

## Request bodies

- Only JSON objects are accepted for write endpoints.
- Unknown fields are ignored in every request body, never rejected and never applied (owner decision, OQ-020c). Only the allow-listed fields are read.
- System-set fields (`role`, `accountStatus`, `failedLoginAttempts`, `createdAt`) are ignored when sent by a client that is not allowed to change them. Requests that try to change a privileged field the caller may not change return 403 `ACCESS_DENIED` only where the requirements say so (for example, a user changing their own role).
- An empty update body returns 400 `VALIDATION_FAILED` with a detail `NO_UPDATABLE_FIELD` on field `body`.
- Bodies over the configured limit (64 KiB in the user service) return 413 or 400 with the common error body, as the spec states.

## Identifiers and reserved paths

- A malformed identifier (not a UUID) returns 404 `USER_NOT_FOUND` for every caller, after authentication and before the ownership check (owner decision).
- Literal path segments that look like identifiers but are reserved, such as `me`, are not matched as identifiers. `/users/me` supports `GET` (and `HEAD`) only; other methods return 405 with `Allow: GET, HEAD`.
- `/users/me/password` is not a route; any method returns 404 `NOT_FOUND`.

## Versioning and pagination

- Version lives in the path. A breaking change needs a new version prefix and an ADR.
- The MVP has no list endpoints, so there is no pagination. When a list endpoint is added, use cursor-based pagination and document it in the spec.

## Security rules

- No response contains password material. Passwords are never returned (owner decision).
- Ownership checks happen after authentication and before any read or write.
- Timing: login failures for unknown email and wrong password return the same status and body (OQ-035).
- Use timeouts on every outbound call between services.

## Checklist for a new endpoint

1. The path, method and status codes are in the OpenAPI file, with request and response schemas.
2. Every error response uses the common body and a code from the enum.
3. Auth and ownership rules are stated, with the BR and AC IDs they come from.
4. No response schema has a password, hash, or token field, except the login response's `accessToken`.
5. The endpoint has API tests for success, validation failure, auth failure, forbidden access, and not-found.
