# ADR-0014: Server-rendered web frontend with a server-side browser session

- Status: Accepted (owner approval, 2026-12-11)
- Date: 2026-12-11
- Related requirements: REQ-001 BR-25, BR-40, BR-46, BR-62; AC-28, AC-61. REQ-002 BR-9 to BR-21; AC-7 to AC-11, AC-18, AC-20. REQ-003 BR-8, BR-15, BR-16, BR-22; AC-6, AC-16, AC-27, AC-35. Open: REQ-001 OQ-034, OQ-035, OQ-036 (logout, refresh). No requirement yet for EN and FR (BA to write; see `docs/architecture/frontend.md`, section 8). The public works gallery and client selection are deferred and out of the first delivery (owner, 2026-12-11).
- Related ADRs: ADR-0001 (REST/JSON), ADR-0003 (opaque tokens, transport), ADR-0005 (Flask on Waitress), ADR-0002 (one process, one SQLite file per service), ADR-0006 and ADR-0013 (tests and CI; not changed here).
- Design: `docs/architecture/frontend.md`.

## Context

The owner approved a design mockup for a photographer's public site and client area (Home, Works, Packages with booking slots, About, Sign in and register, Client area with photos and likes). The next step is a real frontend connected to the implemented REST APIs: `user-service` (REQ-001), `photo-service` (REQ-002) and `catalog-booking-service` (REQ-003).

The browser needs a way to hold the caller's identity. ADR-0003 fixes the rules that matter here:

- The token is opaque, 256 bits, valid 8 hours (`AUTH_TOKEN_TTL_SECONDS`, `expiresIn` in the login response), and it is returned once by `POST /api/v1/sessions`.
- It is sent as `Authorization: Bearer <token>`. Services never accept it in a query string, a cookie or a body.
- Locks and role changes must take effect on the next request, so each protected call is validated by `user-service`.

Three further facts shape the choice:

- No service sends CORS headers. Every service answers `OPTIONS` with 405 (ADR-0005; `OPTIONS` is not in any contract). A browser that calls the APIs directly therefore cannot send the `Authorization` header cross-origin until CORS and preflight handling are added, which changes accepted behaviour.
- `GET /api/v1/photos/{photoId}/content` returns the image as base64 inside JSON (ADR-0008). An `<img>` tag cannot send a bearer header, so the browser would have to fetch the JSON and build blob URLs.
- The repo's tooling is Python (CLAUDE.md). A Node toolchain would be a second stack and a new CI job.

## Decision

1. **Component.** A new component `services/web/` (Python 3.12 or later, Flask 3.1.3 with Jinja2 templates, served by Waitress, the same pins as `user-service`). It serves server-rendered HTML pages to the browser. No single-page application is used. It owns no business data and has no SQLite file. It is a client of the three REST APIs, not a gateway: it calls only the operations it needs, one upstream per page, and it does not forward arbitrary paths.
2. **Browser contact.** The browser talks only to `web`. The browser never receives the API access token and never calls `user-service`, `photo-service` or `catalog-booking-service` directly.
3. **Upstream calls.** `web` calls the APIs over HTTP with the timeouts of the overview, section 3.7 (connect 1 second, total 3 seconds, one retry for GET after a connection failure or 5xx). The caller's token is sent in the `Authorization` header only.
4. **Browser session.** After a successful login, `web` stores the access token in its own process memory, keyed by a random session identifier (256 bits). The browser receives only that identifier, in cookie `gn_session` with `HttpOnly`, `SameSite=Lax`, `Path=/`, and `Secure` by default (`WEB_COOKIE_SECURE` defaults to true; it is set to false only for local HTTP). The cookie is not the API token. The session identifier is rotated at login. Entries expire with the token (`expiresIn`), and a configured maximum number of entries is enforced.
5. **Session store and restart behaviour.** The session store is in process memory. No SQLite file is used for web sessions. A restart of `web` signs all users out. This is accepted for the MVP, because the token is not written to disk and the MVP runs one process per service (ADR-0002). A shared or persistent store needs a new ADR.
6. **Forms and CSRF.** Every state-changing form carries a per-session CSRF token that `web` checks. `web` also rejects a POST whose `Origin` (or `Referer`, when `Origin` is absent) does not match its own host.
7. **Browser headers.** Pages send `Content-Security-Policy` with `default-src 'self'` and no inline script, `X-Content-Type-Options: nosniff`, `frame-ancestors 'none'`, and `Cache-Control: no-store` on any page that depends on the session. Image bytes served by `web` are sent with `Cache-Control: private, no-store`.
8. **Authorization is not decided by `web`.** `web` does not trust its own copy of a caller's role or status. It calls `GET /api/v1/users/me` on each page that shows account data, so a BLOCKED account is cut off on its next request (ADR-0003 decision 5). A `401 AUTHENTICATION_FAILED` from any API removes the browser session and returns the caller to sign-in.
9. **Errors.** `web` maps each API `error.code` to a translated message. It never shows the API's English `error.message` to the user.
10. **Sign-out is local only.** Sign-out deletes the local session in `web` and makes no call to `user-service`. No logout endpoint exists (OQ-036). The API token stays valid at `user-service` until it expires. No token revocation call is made until OQ-036 is decided and a later decision adds a logout operation.
11. **Languages.** EN and FR are served under the path prefixes `/en/` and `/fr/`. The URL prefix sets the language of each page. The language choice is also kept in a browser cookie. `/` opens the stored language, or `/en/` when no choice is stored. The browser's `Accept-Language` header is not used, on a first visit or otherwise. English is the default. The strings are Python dictionaries with the same keys in both languages. A test checks that the keys match. The requirement is REQ-004 (Draft; owner approval pending). Its BR-3 and AC-1 follow this decision.

    **Amendment, 2026-12-11 (owner decision).** This item replaces the earlier text, which read: "`/` redirects to one of them from `Accept-Language` (default EN)." The owner decided that language is chosen by URL prefix and cookie, and that `Accept-Language` is not used on a first visit. This amendment resolves the conflict recorded as OQ-139 in REQ-004. The rule for a cookie that differs from the URL prefix is not part of this amendment. It is a proposal in `docs/architecture/frontend.md`, section 4.1, for the owner to decide (OQ-147 in REQ-004, BR-24).
12. **Images.** Images are full size, served through the `web` image route, and loaded with `loading="lazy"`. Derived thumbnails are not part of the first delivery. They need a later ADR-0008 change.
13. **First-delivery scope.** The Works page (and its navigation link), client selection (the "Select" buttons, the "Selected" filter and "Send selection", including their UI), like counts for the client, the liked filter and total counts, the caller's own bookings list, server-side logout, and category tiles and filters are out of the first delivery. Paging is "load more" only.
14. **Configuration.** Environment variables with local defaults, prefixed `WEB_` (for example `WEB_PORT`, default `8004`; `WEB_USER_SERVICE_BASE_URL`, `WEB_PHOTO_SERVICE_BASE_URL`, `WEB_CATALOG_BOOKING_SERVICE_BASE_URL`; `WEB_SECRET_KEY`, with no production default; `WEB_COOKIE_SECURE`, default `true`). Secrets are never logged.
15. **CI and harness are not changed here.** Running `web` in tests, a Python job for `web`, four-process managed mode and a UI job need a separate ADR, written after the owner agrees. ADR-0013 and ADR-0006 are not changed by this ADR.
16. **No change to accepted decisions.** This ADR does not change ADR-0001, ADR-0003, ADR-0004, ADR-0005 or any OpenAPI file. The browser never sends a token in a cookie or a URL, and the APIs still accept tokens only in the `Authorization` header. The new component is recorded here and must be added to `docs/architecture/overview.md` by an overview revision (architect, OI-41).

## Alternatives considered

**A. Server-rendered Flask and Jinja, with a server-side browser session (chosen by the owner, 2026-12-11).**
- Pros: reuses the stack and pins of `user-service` and ADR-0005; no Node toolchain; no CORS and no change to the OPTIONS rule; the token never reaches the browser, so an XSS flaw in a page cannot read it; images can be served through `web` as normal image responses; Jinja escapes output by default; progressive enhancement with forms, and small scripts only where needed (like toggle, slot picker).
- Cons: `web` holds every active token, so a compromise of `web` gives access to all active sessions for up to 8 hours; a new component to deploy and monitor; richer client-side interaction (live updates, drag and drop) is harder; a restart signs everyone out; the browser calls only `web`, which the overview must describe.

**B. Single-page app (for example React and Vite) that calls the three APIs directly (not chosen).**
- Pros: rich client-side interaction; clear split between UI and APIs.
- Cons: needs CORS on all three services, including `OPTIONS` preflight, which all three currently refuse with 405. That changes ADR-0005 and the overview, so it needs a superseding ADR. The token must live in browser memory or storage, where any XSS can read it for its whole lifetime. A Node toolchain and a new CI job are needed, which changes the CI definition in ADR-0013. Two stacks (JavaScript and Python) for a small MVP. Images need blob URLs built from base64 JSON.

**C. SPA on top of a backend-for-frontend (not chosen).**
- Pros: the token stays on the server, as in A, with richer client-side code.
- Cons: all of the costs of B, plus the costs of A. Two stacks and the most moving parts for an MVP of this size.

**D. Token in browser local storage, pages rendered by Flask, data loaded by JavaScript from the APIs (rejected).**
- Pros: no new server-side session.
- Cons: the token is readable by any script on the page; CORS is still needed on all three services; the page is split between server and browser rendering.

**E. A session cookie issued by `user-service`, which the browser sends to each API (not proposed).**
- Pros: familiar; no new component.
- Cons: ADR-0003 decided against cookies for the APIs (alternative D there): CSRF and CORS concerns and no fit for scripts and service calls. It would need an ADR-0003 change.

## Consequences

Positive:
- No accepted ADR changes. The API contracts are unchanged, and no CORS is added.
- The browser never holds an API token and never calls an API directly.
- The UI can follow the mockup and the EN and FR text without a second toolchain.
- Images and error messages are handled on the server, where the token is.

Negative:
- `web` is a high-value target. Its code, its dependencies and its configuration need the same security review as a service, and its process holds all active tokens. Mitigations: no token on disk, no token in logs, strict headers, short token lifetime (8 hours, ADR-0003).
- A restart signs everyone out, and the store is per process. Horizontal scaling of `web` needs a shared store and a new ADR.
- Every page that shows account data makes one extra call to `user-service`. The cost is accepted to keep the BLOCKED rule immediate (ADR-0003 decision 5). The overview's rule against caching validation results (section 4) applies to `web` too.
- A new component means a new port (8004, proposed), new configuration, and new CI and test work.
- Full-size images cost more bandwidth per page than thumbnails. Accepted for the first delivery; a derived-size decision needs an ADR-0008 change.
- Local sign-out leaves the API token valid until it expires (at most 8 hours) after a sign-out.

Follow-up work:
- Owner: approval given on 2026-12-11 (this ADR is Accepted).
- Architect: revise `docs/architecture/overview.md` to add the `web` component, the rule that the browser calls only `web`, and the port and configuration rows (OI-41). This is now unblocked.
- Architect and owner: decide whether `web` gets an OpenAPI file. The recommendation in the design is no file, because `web` serves HTML pages and no JSON API (OI-54). CLAUDE.md asks for one spec per service, so the owner must decide.
- BA: write the EN and FR requirement, including the translation scope (OI-45). The public works gallery is deferred, so it is not needed now. Client selection is out of the first delivery, so its requirement is not needed now either. ADR-0014 rule: no page is built on a missing requirement, so the translated pages need the EN and FR requirement first, or an owner decision to proceed without it.
- Owner: a new ADR for the CI and harness changes (web job, four-process managed mode, UI job) after the owner agrees (OI-43). ADR-0013 and ADR-0006 are not changed until then.
- Developer: implement `services/web/` according to the design, section 9. The start depends on the owner's go-ahead (see the BA item above). Until the CI change is approved, the `web` tests run locally only.
