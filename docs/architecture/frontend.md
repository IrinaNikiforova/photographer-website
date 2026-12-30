# Frontend architecture: public site and client area

- Status: Accepted (owner answers recorded 2026-12-11). Nothing here is implemented yet.
- Date: 2026-12-11
- Owner of the design: architect
- Decision record: [ADR-0014](../adr/0014-web-frontend-and-browser-session.md) (Accepted, 2026-12-11; decision 11 amended 2026-12-11); [ADR-0015](../adr/0015-web-ci-and-harness.md) (Accepted, 2026-12-11; CI and harness, section 9)
- Inputs: the approved design mockup (six pages, EN and FR, palette "Olive and sand"), with the owner's mockup fixes listed in section 0; `docs/requirements/REQ-001-user-management.md`, `REQ-002-photo-sharing.md`, `REQ-003-offer-packages.md`; the OpenAPI files `user-service.yaml` (1.5.3), `photo-service.yaml` (1.0.1), `catalog-booking-service.yaml` (1.0.1); `docs/architecture/overview.md`.
- Requirement IDs in this document are the existing ones. New requirements are not invented here; they are listed in section 8 for the BA.
- Open-item IDs (OI-NN) start at OI-40, because OI-39 is the highest in use.

## 0. Owner decisions (2026-12-11)

| # | Topic | Decision | Resolves |
|---|-------|----------|----------|
| 1 | Stack | Flask 3.1.3 with Jinja2, server-rendered, in `services/web/`. No SPA. | OI-40; section 13.1 item 1 |
| 2 | Browser session | In-memory session store on `web`. Cookie `gn_session` (HttpOnly, SameSite=Lax, Secure by default). A restart of `web` signs everyone out. No SQLite for web sessions. | OI-42; section 13.1 items 2 and 3 |
| 3 | First delivery | The Works page is out of scope, and so is client selection. The client selection UI is removed from the first delivery. | OI-46, OI-48 (first delivery); section 13.1 items 5 and 6 |
| 4 | Sign-out | Local only: `web` forgets the session. No token revocation call to `user-service` until OQ-036 is decided. | OI-63 (local part); section 13.1 item 11 |
| 5 | Languages | Path prefixes `/en/` and `/fr/`. | OI-45 (mechanism); section 13.1 item 4 |
| 6 | Images | Full-size images with lazy loading. Derived thumbnails are a later ADR-0008 change. | OI-52; section 13.1 item 12 |
| 7 | CI and harness | Decided in ADR-0015 (Accepted, 2026-12-11): `web-lint` and `web-test` are merge-blocking; managed mode starts four processes by dependency; the UI job `ui-regression` runs after merge and is non-blocking. ADR-0013 and ADR-0006 are amended by reference, not replaced. | OI-43, OI-44, OI-66 (closed); section 9; section 13.1 item 15 |

Mockup fixes done by the owner (resolved in this design):

- Event package duration is 60 minutes at most (OI-57, Q12, REQ-003 BR-12, AC-17).
- Registration form has `firstName`, `lastName` and `dateOfBirth` in addition to e-mail and password (OI-56, G-12, REQ-001 BR-1).
- Anonymous visitors see packages, and a sign-in step comes before the time slots (OI-55, G-9, OI-64 in part).
- The client area shows no like counts (OI-49, REQ-002 BR-20).
- The photo grid uses "load more" paging (OI-51, G-7).
- The mockup has no category filters (OI-47 for the first delivery).

## 1. Scope

The frontend has two parts:

- Public site: Home, Packages with booking time slots, About, Sign in and register. The Works page is out of the first delivery (section 0, item 3).
- Client area: the signed-in USER's photos and likes. Client selection is out of the first delivery (section 0, item 3).

The mockup uses placeholders for contact details, statistics, the years of experience, and images. Those values come from the owner, not from the backend (section 7, rows marked "static").

Out of scope for this document: the admin tools (photo upload, package management, bookings for other users). ADMIN users use the API directly in the MVP.

## 2. Placement in the repository

Decided by the owner (2026-12-11): `services/web/`.

| Option | Fit with CLAUDE.md and the rules | Verdict |
|--------|----------------------------------|---------|
| `services/web/` (Python package, same layout as the other services: `pyproject.toml`, `app/`, `app/templates/`, `app/static/`, `tests/`, `README.md`) | The layout table says `services/<name>/` is owned by the developer. The stack and tooling (ruff, mypy, pytest, Waitress) are the existing ones. The component owns no SQLite file and no migrations. | Decided |
| `web/` at the repo root | Breaks the layout table, which has no root `web/` entry. Needs a CLAUDE.md change, and no benefit. | Rejected |
| `frontend/` with a Node project | A second toolchain outside the Python tooling. Needs a CLAUDE.md change and a new CI job (ADR-0013 changes). | Rejected (no SPA) |

Fit with the rules:
- "One service, one database": `web` has no database. It is recorded as a component with no data (ADR-0014, decision 1). Sessions are in process memory.
- "REST for all APIs": the browser-facing pages are HTML, not an API. `web` calls the three REST APIs and exposes no JSON API of its own, except the health route `GET /api/v1/health`, which follows the other services (overview 3.1, ASSUMPTION).
- "Each service publishes an OpenAPI file": `web` serves HTML. Recommendation: no OpenAPI file for `web`; the route table in section 6 is its reference. Owner decision still open (OI-54).
- "No gateway": `web` calls only the operations that a page needs. It does not forward arbitrary paths.
- Port: `8004` (proposed, next after 8001 to 8003). Configuration prefix `WEB_` (ADR-0014, decision 14).

## 3. Architecture

```mermaid
flowchart LR
  browser["Browser: EN or FR pages"]

  subgraph web_c["web (port 8004, proposed; no database)"]
    pages["HTML pages (Jinja2)"]
    sessions[("In-memory session store: token per session")]
    pages --- sessions
  end

  user["user-service (8001)"]
  photo["photo-service (8002)"]
  catalog["catalog-booking-service (8003)"]

  browser -->|"HTTPS; cookie gn_session only"| pages
  pages -->|"REST/JSON; Bearer token from session"| user
  pages -->|"REST/JSON; Bearer token from session"| photo
  pages -->|"REST/JSON; Bearer token, or none for packages"| catalog
  photo -.->|"GET /api/v1/users/me (existing)"| user
  catalog -.->|"GET /api/v1/users/me (existing)"| user
```

Rules:
- The browser never calls the three APIs directly and never receives an API token (ADR-0014, decisions 2 and 4).
- `web` holds the token only in memory for the life of the browser session (at most 8 hours, ADR-0003).
- Every upstream call has the timeouts of the overview, section 3.7.

## 4. Technology

Decided by the owner (2026-12-11): option A, server-rendered pages with Flask 3.1.3 and Jinja2, with a server-side browser session (ADR-0014). No single-page application. Options B and C are not chosen.

| Criterion | A. Flask and Jinja2, server-side session (chosen) | B. React and Vite SPA calling the APIs | C. SPA with a backend-for-frontend |
|-----------|-------------------------------------------|---------------------------------------|----------------------------------|
| Stack | Python only, as CLAUDE.md requires. Same pins as `user-service` (Flask 3.1.3, Waitress 3.0.2). | Node.js and npm; a second language. | Node.js and Python. |
| Tooling and CI | Existing ruff, mypy and pytest. A Python job is needed for `web` unit tests (section 9). | New build, lint and test toolchain; new CI job; ADR-0013 changes. | As B, plus the Python job. |
| Authentication | Token stays on the server. Browser holds a session cookie (HttpOnly). | Token in browser memory or storage; readable by any script (XSS). | Token on the server, as A. |
| CORS | Not needed. The browser calls only `web` (same origin). | Needed on all three services for every route, including `OPTIONS` preflight. Today all three answer `OPTIONS` with 405 (ADR-0005; `OPTIONS` is not in any contract). Changes accepted behaviour. | As B. |
| Images | `web` returns image bytes from the base64 JSON. `<img>` works with the cookie, same origin, and supports `loading="lazy"`. | Browser fetches base64 JSON and builds blob URLs. | As A or B. |
| i18n (EN and FR) | Python dictionaries, one key set per language; parity test. | A library (for example i18next) or own dictionaries. | As B. |
| Interaction | Forms, progressive enhancement, small scripts (like toggle, slot picker). Enough for the mockup. | Rich client-side interaction. The mockup does not need it. | As B. |
| Security surface | CSRF tokens, CSP, output escaping. `web` holds all active tokens (risk, ADR-0014). | XSS can steal the token; CORS widens the surface of three services. | As A, with two stacks to secure. |
| Verdict | Chosen (owner, 2026-12-11) | Not chosen | Not chosen |

### 4.1 Languages (decided)

- EN and FR are served under the path prefixes `/en/` and `/fr/` (for example `/fr/forfaits`, the same route names in both languages in the MVP).
- The URL prefix sets the language of each page. The page is rendered on the server in one language. The mockup's local-storage toggle is replaced by links to the other prefix.
- The language choice is also kept in a browser cookie. `/` opens the stored language, or `/en/` when no choice is stored (owner decision, 2026-12-11; ADR-0014, decision 11, as amended on 2026-12-11; REQ-004 BR-3 and AC-1).
- The browser's `Accept-Language` header is not used, on a first visit or otherwise. The default is English.
- Cookie name and attributes for the language choice are not decided. They are not the session cookie `gn_session` and carry no token. This is an open detail for the architect and the owner (OI-68).
- Proposed rule for a cookie that differs from the URL prefix (PROPOSAL for the owner, not decided; it matches REQ-004 BR-24, OQ-147): the URL prefix sets the language of that page view, and the stored language changes to the language of the prefix the visitor used.
- Strings are Python dictionaries with the same keys in EN and FR. A test checks that the keys match (ADR-0014, decision 11).
- Open: the translation scope is not decided. The EN and FR requirement is REQ-004 (Draft, owner approval pending). Package names and descriptions are single-language admin data (G-14; REQ-004 BR-5 shows them as entered). See section 8, G-13 and G-14, and OI-45.

### 4.2 Images (decided)

- Images are full size. `web` serves the bytes from `GET /api/v1/photos/{photoId}/content` through its own image route (section 6), with `Cache-Control: private, no-store`.
- Images use `loading="lazy"`. The image route is same-origin, so lazy loading works.
- No thumbnails in the first delivery. A derived-size decision is a later ADR-0008 change (G-6). The page does not rely on thumbnails.
- The page size is 10 photos per request, with "load more" (section 7.7, OI-51).

## 5. Browser authentication and security

Summary (the decision and its reasons are in ADR-0014):

| Topic | Design |
|-------|--------|
| Token storage | Access token in `web` process memory only, keyed by session identifier. Never written to disk, logs, HTML or URLs. |
| Session store | In-memory store on `web`. No SQLite file. A restart of `web` signs all users out (accepted for the MVP, owner decision 2026-12-11). |
| Browser credential | Cookie `gn_session` with a random 256-bit identifier. Attributes: `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` (default on; off only for local HTTP through `WEB_COOKIE_SECURE`). Rotated at login. |
| Token transport | `web` to the APIs: `Authorization: Bearer <token>`, as ADR-0003 decision 7. No token in query strings or cookies. |
| CSRF | Per-session token in every state-changing form, checked on POST. `Origin` or `Referer` must match the `web` host. |
| XSS | Jinja2 autoescaping on. No inline script (CSP `default-src 'self'`). No raw API `message` text in pages. |
| Other headers | `X-Content-Type-Options: nosniff`, `frame-ancestors 'none'`, `Referrer-Policy: same-origin`, `Cache-Control: no-store` on session pages and image responses. |
| Login | `web` forwards email and password to `POST /api/v1/sessions` and does not store or log them. The response shows one generic message for every failure (OQ-035: the API gives one 401 body for all causes). |
| Registration | `web` forwards the form (`firstName`, `lastName`, `dateOfBirth`, e-mail, password) to `POST /api/v1/users` without a token. A duplicate e-mail gets the same 201 response as a new account (ADR-0010), so the page shows the same success text and never reveals whether an account exists. |
| Expiry and lock | `401 AUTHENTICATION_FAILED` from any API removes the browser session and returns to sign-in. The expiry time comes from `expiresIn` at login. |
| Sign-out | Local only (owner decision, 2026-12-11). `web` deletes the local session and returns to sign-in. No call to `user-service`. No logout endpoint exists (OQ-036, gap G-8). The API token stays valid at `user-service` until it expires (at most 8 hours). |
| Account data on each page | `web` calls `GET /api/v1/users/me` on each page that shows account data, so a BLOCKED account loses access on its next request (ADR-0003 decision 5). `web` does not decide authorization from its own copy. |
| ADMIN role | The client area is for role USER only. An ADMIN who signs in is shown a notice that admin tools are not in this release (OI-61, open). |
| Logs | Request ID, route, status and duration only. Never the password, the token, the session identifier or e-mail addresses (overview 3.9). |

## 6. Web routes (pages, not an API)

These routes are the browser-facing reference. They are not REST resources and are not in an OpenAPI file (OI-54). Each form action is a POST with CSRF.

| Route | Purpose | Upstream calls |
|-------|---------|----------------|
| `GET /` | Redirect to `/fr/` or `/en/`: the stored language cookie, or `/en/` when no choice is stored. `Accept-Language` is not used | none |
| `GET /{lang}/` | Home | `GET /api/v1/packages` (for the card links only, optional) |
| `GET /{lang}/about` | About | none |
| `GET /{lang}/packages` | Package list. With a signed-in USER and `date` in the query: time slots | `GET /api/v1/packages`; `GET /api/v1/availability` (token) |
| `POST /{lang}/packages/bookings` | Create a booking from a package, a slot and a number of people | `POST /api/v1/bookings` (token) |
| `GET`, `POST /{lang}/sign-in` | Sign-in form and submit | `POST /api/v1/sessions` |
| `GET`, `POST /{lang}/register` | Registration form and submit (`firstName`, `lastName`, `dateOfBirth`, e-mail, password) | `POST /api/v1/users` (no token) |
| `POST /{lang}/sign-out` | Local sign-out | none |
| `GET /{lang}/client` | Client area: greeting and first page of photos (USER only) | `GET /api/v1/users/me`; `GET /api/v1/photos` |
| `GET /{lang}/client/photos?cursor=` | Next page of photos (HTML fragment for "load more") | `GET /api/v1/photos?cursor=` |
| `GET /{lang}/client/photos/{photoId}/image` | Full-size image bytes for `<img loading="lazy">` | `GET /api/v1/photos/{photoId}/content` |
| `POST /{lang}/client/photos/{photoId}/likes` | Form field `liked=true` or `false`: like or unlike | `PUT` or `DELETE /api/v1/photos/{photoId}/likes/me` |
| `GET /{lang}/works` | Works page: out of the first delivery (OI-46) | none |
| `GET /api/v1/health` | Health of `web` (ASSUMPTION, as the other services) | none |

Unknown routes return an HTML 404 page with the layout. The JSON error body of the APIs (overview 3.5) applies to the APIs, not to HTML pages.

## 7. Page-to-endpoint mapping

Status values: **Available** (an existing operation covers it), **Missing in backend** (no operation and no requirement), **Needs decision** (an operation exists, but a product or UI decision, a requirement conflict or a contract gap must be settled first), **Out of first delivery** (the owner removed the feature from the first delivery, section 0). "Static" means the content is set in code or in a static file and needs no API. Gap IDs (G-n) refer to section 8.

### 7.1 Global

| Page | Control | Endpoint (operationId) | Status | Note |
|------|---------|------------------------|--------|------|
| All | Brand link "Studio Lumière" | none (static) | Available | |
| All | Nav "Works" | none | Out of first delivery | OI-46; G-2. No nav link in the first delivery |
| All | Nav "Packages" | `GET /api/v1/packages` (listPackages), no token | Available | |
| All | Nav "About" | none (static) | Available | |
| All | "Sign in" and "Register" buttons | `POST /api/v1/sessions` (createSession); `POST /api/v1/users` (createUser) | Available | |
| All | Language toggle EN and FR | none (web only; path prefix `/en/` or `/fr/`) | Available | Mechanism decided (OI-45). The EN and FR requirement is still missing (G-13) |
| All | Footer: address, phone, copyright | none (static) | Needs decision | Owner values (OI-62) |

### 7.2 Home

| Page | Control | Endpoint | Status | Note |
|------|---------|----------|--------|------|
| Home | Hero photo | none (static image) | Needs decision | Owner supplies the image (OI-62) |
| Home | Profile card: name "Anna Kovaleva", role text, e-mail, web address | none (static) | Available | Content only |
| Home | Profile card: phone "[PHONE]", address "[ADDRESS]" | none (static) | Needs decision | Owner values (OI-62) |
| Home | "View works" button | Works page | Out of first delivery | OI-46; G-2 |
| Home | "Choose a package" button | `GET /api/v1/packages` (listPackages) | Available | |
| Home | Category tiles: Portraits, Families, Events | none; photos and packages have no category | Out of first delivery | G-3, OI-47. Category filters were removed in the mockup. The tiles are removed with them (inferred; owner to confirm) |
| Home | Recent work tiles "Work 1" to "Work 3" | none; photo list is caller-scoped | Out of first delivery | G-2, OI-46 |

### 7.3 Works (gallery): out of first delivery

The whole Works page is out of the first delivery (owner decision, OI-46). The rows are kept for the later requirement.

| Page | Control | Endpoint | Status | Note |
|------|---------|----------|--------|------|
| Works | Title "Works" | none (static) | Out of first delivery | OI-46 |
| Works | Filters All, Family, Couples, Events | none; no category | Out of first delivery | G-3, OI-47; category filters removed from the mockup |
| Works | Photo grid, 6 items | none; no public photo list (`listPhotos` shows only the caller's photos) | Out of first delivery | G-2 |
| Works | Previous and Next | none; cursor paging is forward only | Out of first delivery | G-7; the owner chose "load more" |

### 7.4 Packages

| Page | Control | Endpoint | Status | Note |
|------|---------|----------|--------|------|
| Packages | Package card: name, description | `GET /api/v1/packages` (listPackages): `name`, `description` | Available | |
| Packages | Price "[PRICE] CAD" | `Package.priceCad` (decimal string) | Available | Shown without tax (REQ-003 BR-12). Tax display is open (OQ-087, OI-60) |
| Packages | Discount "[DISCOUNT]" | `Package.discount` (`type`, `value`) | Available | Show the discount text only. The API gives no price after discount and the rounding is open (G-11) |
| Packages | Duration "60 min" | `durationHours`, `durationMinutes` | Available | |
| Packages | Duration for Events: "60 min at most" | contract maximum is 60 minutes | Available | Owner fixed the mockup (OI-57, Q12, REQ-003 BR-12, AC-17) |
| Packages | People "1–2", "2–4" | `peopleMin`, `peopleMax` | Available | Range check on booking is open (OQ-089 c) |
| Packages | People "on request" | `peopleMin`, `peopleMax` both null | Available | |
| Packages | "Choose package" button | `POST /api/v1/bookings` (createBooking) | Needs decision | The sign-in step before the time slots is decided (OI-55, OI-64). The date, people and confirmation steps are open (OI-59, OI-65) |
| Packages | Date picker | `GET /api/v1/availability?date=` (listAvailableSlots) | Needs decision | Visible to signed-in USERs only (OI-55, G-9 resolved: token kept). The date control itself is open (OI-59) |
| Packages | Time buttons 08:00 to 12:00 | `GET /api/v1/availability` (`slots[].startsAt`) | Available | Returns free slots only. Shown after sign-in (OI-55) |
| Packages | Struck-through 11:00 (taken) | derived: grid minus returned slots | Needs decision | The grid is server configuration and is not in the API (G-10, OI-58) |
| Packages | Number of people (input) | `BookingCreateRequest.numberOfPeople` (required) | Needs decision | No control in the mockup (OI-59) |
| Packages | Time zone note | `AvailabilityDay.timeZone` (America/Toronto) | Available | Show the studio time zone with each time |
| Packages | Booking confirmation | response of createBooking (`Booking`) | Available | The mockup has no confirmation page (OI-65) |

### 7.5 About

| Page | Control | Endpoint | Status | Note |
|------|---------|----------|--------|------|
| About | Portrait | none (static image) | Needs decision | Owner supplies the image (OI-62) |
| About | Bio text | none (static) | Available | "[YEARS]" in the French text needs a value (OI-62) |
| About | Statistics "[N]" sessions, years, clients | none | Needs decision | Static values from the owner; no statistics operation exists (OI-62) |
| About | "Choose a package" button | Packages page | Available | |
| About | "Client area" button | Sign-in page, then Client area | Available | |

### 7.6 Sign in and register

| Page | Control | Endpoint | Status | Note |
|------|---------|----------|--------|------|
| Sign in | Tabs "Sign in" and "Register" | none (web only) | Available | |
| Sign in | E-mail and password, "Sign in" | `POST /api/v1/sessions` (createSession) | Available | One generic message for any 401 (OQ-035) |
| Register | E-mail and password | `POST /api/v1/users` (createUser), no token | Available | |
| Register | First name, last name, date of birth | `UserCreateRequest`: `firstName`, `lastName`, `dateOfBirth` (required) | Available | Owner fixed the mockup (OI-56, G-12, REQ-001 BR-1) |
| Register | Password hint "5 to 10 characters, with letters, a digit and a special character" | `Password` schema (length 5 to 10; letter, digit, special) | Available | Matches REQ-001 BR-10, BR-11 |
| Register | Duplicate e-mail | `201` with no account stored (ADR-0010) | Available | The same success text is shown for a new and an existing address. The seed e-mail gets 409 `EMAIL_ALREADY_REGISTERED`, shown as a generic message |
| Sign in | "Forgot password? Contact the studio" | none (BR-62: no self-service recovery) | Available | Static text. The mockup links this to the Client area; it must not (section 11) |
| Sign in | Sign in as an ADMIN | `UserView.role` | Needs decision | OI-61 |

### 7.7 Client area

| Page | Control | Endpoint | Status | Note |
|------|---------|----------|--------|------|
| Client | Greeting "Hello, [NAME]" | `GET /api/v1/users/me` (getCurrentUser), `firstName` | Available | |
| Client | "Sign out" | none; local sign-out (`POST /{lang}/sign-out`) | Available | Local only, no API call (ADR-0014, decision 10; owner, 2026-12-11). Server logout waits for OQ-036 (G-8) |
| Client | Title "My photo session" and "[DATE] · Family package · 60 min" | none linking photos to a booking; no list of the caller's bookings | Out of first delivery | G-1, OI-53. The own bookings list is out of the first delivery |
| Client | Filter "All photos · 48" | none; `PhotoPage` has no total | Out of first delivery | G-7. The total count is removed with "load more" paging (OI-51; inferred, owner to confirm) |
| Client | Filter "Liked · 6" | `likedByMe` per photo only; `listLikedPhotosOfUser` is ADMIN only | Out of first delivery | G-4, OI-50 |
| Client | Filter "Selected · 3" | none | Out of first delivery | G-5, OI-48. Client selection UI removed (owner) |
| Client | "Send selection to the studio" | none; no requirement | Out of first delivery | G-5, OI-48 |
| Client | Photo grid (4 per row) | `GET /api/v1/photos` (listPhotos, USER view), 10 per page, `nextCursor`; "load more" | Available | Grid size is layout only (OI-51) |
| Client | Photo image | `GET /api/v1/photos/{photoId}/content` (getPhotoContent) through the `web` image route | Available | Full-size images with lazy loading (OI-52). No thumbnails in the first delivery (G-6) |
| Client | Like button (filled or outline) | `PUT` and `DELETE /api/v1/photos/{photoId}/likes/me` (likePhoto, unlikePhoto); state from `likedByMe` | Available | |
| Client | Like count "♥ 12" | `Photo.likeCount` is in the ADMIN view only (BR-20, AC-18) | Out of first delivery | OI-49, decided: no counts for the client. The mockup count is removed |
| Client | "Select" button per photo | none | Out of first delivery | G-5, OI-48 |
| Client | Previous and Next | `GET /api/v1/photos/{photoId}/neighbours` exists per photo; cursor is forward only | Out of first delivery | OI-51: "load more" only. The neighbours operation is not used unless the owner asks for a lightbox (inferred; owner to confirm) |
| Client | Photo accessible name | `Photo.name` | Available | Used as alt text |
| Client | Photo not visible or revoked | 403 or 404 from the API | Available | Show "not available" |

### 7.8 Count

The 60 rows above: 34 Available, 10 Needs decision, 16 Out of first delivery. Rows marked Available include static and web-only content that needs no operation. Before the owner's answers of 2026-12-11 the count was 31 Available, 17 Needs decision and 12 Missing in backend.

## 8. Missing items and contract gaps (listed, not added to any contract)

No OpenAPI file is changed. Each item below needs a requirement from the BA, an owner decision, and then an architect contract change (with the owner's approval of the contract change, CLAUDE.md user gate). The "Option" text is a direction, not a spec. The "Status" column records the owner's answers of 2026-12-11.

| ID | Gap | Affects | Needed | Status |
|----|-----|---------|--------|--------|
| G-1 | No way for a USER to list their own bookings. `GET /api/v1/bookings/{bookingId}` needs an ID the client does not have. Photos and bookings have no shared ID, so the session info cannot be linked to photos. | Client area session block | A list operation for the caller's bookings (catalog-booking-service), and a rule for linking a booking to photos (or none) | Out of first delivery (owner). No AC for listing exists in REQ-003. BA needed later |
| G-2 | No public photo listing and no public visibility rule. `listPhotos` returns only the caller's photos (REQ-002 BR-3, BR-13). | Works page; Home recent work | A requirement for public photos, then a public operation or a static portfolio decided by the owner | Out of first delivery (owner: the public works gallery is deferred). No requirement |
| G-3 | No category on photos or packages. The mockup uses Portraits, Families, Couples, Events. | Home tiles, Works filters | A requirement and a field (photo or package) | Out of first delivery (owner: no category filters). No requirement |
| G-4 | `listLikedPhotosOfUser` is ADMIN only (REQ-002 BR-20, AC-17, AC-18). A USER cannot list their own liked photos. | Liked filter | A USER operation, or a client-side filter over all pages (costly) | Out of first delivery. Requirement change needed later |
| G-5 | No client selection. "Select" and "Send selection to the studio" have no requirement and no operation. The likes feature is not the same concept. | Selected filter, select buttons, send action | A requirement (what a selection is, who receives it, how it is sent) | Out of first delivery; the UI is removed (owner). No requirement; none before a later decision |
| G-6 | No thumbnails. One stored file (ADR-0008); the content operation returns the full file as base64 in JSON. A page of 10 photos is up to 10 large responses. | Client grid performance | An ADR-0008 decision on derived sizes, later | Resolved for the first delivery: full-size images with lazy loading (owner, OI-52). Derived sizes need a later ADR-0008 change |
| G-7 | No total count and no previous cursor in `PhotoPage`, `PackagePage`, `LikedPhotoPage`. | Filter counts; Previous buttons | None for the first delivery | Resolved: "load more" only, no totals, no backward cursor (owner, OI-51) |
| G-8 | No logout operation. OQ-036 is open. The overview mentions `DELETE /api/v1/sessions/current` as a possibility. | Sign out | Owner decision on logout (OQ-036), then an operation | Partly resolved: local sign-out in the first delivery (owner). Server logout waits for OQ-036 |
| G-9 | `listAvailableSlots` needs a token. Anonymous visitors cannot see time slots, although packages are public (REQ-003 BR-8). | Packages page for anonymous visitors | None (no contract change) | Resolved: the token rule is kept, and a sign-in step comes before the time slots (owner, OI-55) |
| G-10 | `GET /api/v1/availability` returns only free slots. The UI cannot show taken slots, or know the grid, without copying the grid configuration (`SLOT_OPENING_TIME`, `SLOT_LAST_START_TIME`). | "Taken" styling; grid | Option: return every grid slot with an `available` flag (contract change), or a grid operation. Or copy the grid to the web configuration, with a test that matches the service | Open (OI-58) |
| G-11 | No price after discount, and the rounding and tax rules are open (OQ-087 a, b, c). The tax (13%) is not in any response. | Price and discount display | Owner decision on the displayed price text, or a backend-computed price (contract change). Until then, show the price and the discount text only, and never compute money in the browser | Open (OQ-087, OI-60) |
| G-12 | REQ-001 BR-1 requires first name, last name and date of birth at registration. | Register form | None (UI only) | Resolved: the mockup has `firstName`, `lastName`, `dateOfBirth` (owner, OI-56) |
| G-13 | No EN and FR requirement. The strings and the language choice are in the mockup only. | All pages | A BA requirement for EN and FR, including the scope of the translation (page text only, or package texts too) | Open. The mechanism is decided (path prefixes). The BA requirement and the translation scope are still needed (OI-45) |
| G-14 | Package names and descriptions are single-language data (admin input). A French page shows the same text as the English page. | Packages in FR | Owner decision: one language for data, or translated fields (contract change) | Open (OI-45) |
| G-15 | `OPTIONS` returns 405 in all three services (no CORS). Only relevant if the SPA option is chosen. | SPA option only | Not needed | Not applicable (no SPA, owner 2026-12-11) |

## 9. Testing approach

The approach fits the `qa/` framework, pytest and Playwright (ADR-0006). ADR-0015 (Accepted, 2026-12-11) sets the CI and harness changes; it amends ADR-0013 and ADR-0006 by reference and does not replace them. The text of those two ADRs is unchanged.

| Level | What | Where | Tooling | Status |
|-------|------|-------|---------|--------|
| Unit (web) | Session store (expiry, rotation, maximum size); CSRF check; `Origin` check; security headers; error-code to message map; EN and FR key parity; escaping of values from the API; `next` redirect targets stay on the site | `services/web/tests/` | pytest, Flask test client (ADR-0006 decision 4: the service suite keeps the in-process client for unit and API tests) | Job `web-test`, merge-blocking (ADR-0015 D4) |
| Contract (web to APIs) | Each upstream call matches its OpenAPI operation (method, path, body fields, expected status codes); each `error.code` the page handles is in the operation's enum; the `web` stub answers from the spec | `services/web/tests/` and `qa/` | pytest with a fake upstream; the OpenAPI files as the source | Job `web-test`, merge-blocking (ADR-0015 D4) |
| Integration (live) | `web` process with real `user-service`, `photo-service` and `catalog-booking-service` processes | `qa/` | Managed mode (ADR-0006 decision 3, amended by ADR-0015 D1): starts four processes by dependency, each with its own environment and a free port (ADR-0015 D2) | Harness work in `qa/`; `qa-smoke` (merge-blocking) and `qa-regression` (post-merge) |
| UI (browser) | The Playwright scenarios of the first delivery (section 10); selectors by `get_by_role`, `get_by_label`, `get_by_test_id`; no `time.sleep`; waits on responses | `qa/` | pytest-playwright, marker `ui` (ADR-0006 decisions 2 and 8) | Job `ui-regression`, after merge, non-blocking (ADR-0015 D5) |
| Security | Cookie attributes (`Secure` on, also in UI runs, ADR-0015 D3); CSRF refused without token; no token or session value in HTML, URLs, headers other than the cookie, or logs; CSP present; image route headers | `qa/` (UI and integration) and `services/web/tests/` | pytest, Playwright, HTTP checks | Cookie and header checks in `web-test`; live checks in `ui-regression` |
| Accessibility | Keyboard reach of the nav, forms and photo actions; form labels present (`get_by_label`) | `qa/` | Playwright | Job `ui-regression` |
| Exploratory and manual | Mockup against build (layout, EN and FR text, placeholders removed) | `docs/qa/` | qa-analyst test cases, TC-<ticket>-nn, each tied to a REQ and AC | After the BA requirements |

Test data: unique identities per run (`qa-<run id>-<random>@example.test`, ADR-0006 decision 5). Bookings and likes are created in the test's own identity. A test that needs a free slot picks a day from the availability call. No test uses the seed admin for a UI flow.

CI and harness changes (decided in ADR-0015, Accepted 2026-12-11):
1. Two Python jobs for `services/web`: `web-lint` (ruff, mypy) and `web-test` (unit and contract tests with a fake upstream). Both are merge-blocking (ADR-0015 D4; owner decisions 2 and 3). The `web` job names are added to the merge-blocking list, which becomes seven checks (ADR-0015 D6).
2. Managed mode for four processes, started by dependency: `user-service`, then `photo-service` and `catalog-booking-service`, then `web`. Each process has its own Python environment and a free loopback port. `WEB_PORT` 8004 is only the local and external default (ADR-0015 D1, D2; owner decisions 4 to 6).
3. The UI job `ui-regression` with browsers (ADR-0015 D5). It runs after merge and is non-blocking. It may become merge-blocking only after 14 green days without a quarantined UI test (owner decision 9; the counting rule is open, OI-69 in ADR-0015).
4. `web` serves `GET /api/v1/health` without authentication. It is the readiness check of the managed `web` process (OI-66, closed; owner decision 10).
5. `WEB_COOKIE_SECURE` stays `true` in every harness run, including UI runs (ADR-0015 D3; owner decision 7). The browser path must therefore store a `Secure` cookie on the managed origin. This is checked with Chromium before the first UI test is merged (ADR-0015, Not verified).

Until `services/web/` exists and the jobs have reported once on `main`, `web` tests run locally only. The owner adds the new check names to branch protection after their first green run (OI-37).

## 10. First delivery scope

In scope (first delivery), each item shows the open decision in brackets, if any:

- Home: static content, nav, "Choose a package" link. [Owner content, OI-62]
- About: static content. [Owner content, OI-62]
- Packages list: name, description, price text without tax, discount text, duration (60 minutes at most, resolved OI-57), people range. [Tax text, OI-60]
- Packages for anonymous visitors. Time slots only after sign-in (resolved OI-55). Booking for a signed-in USER: package, date, free time slot, number of people, confirmation. [OI-59, OI-64, OI-65 open]
- Sign in and register, with `firstName`, `lastName` and `dateOfBirth` (resolved OI-56). Duplicate e-mail gives the same success text (ADR-0010).
- Client area for a USER: greeting, photo grid (10 per page, "load more"), full-size images with lazy loading, like and unlike, local sign-out (resolved OI-49, OI-51, OI-52, OI-63 in part).
- EN and FR for all pages in scope, under `/en/` and `/fr/` (resolved OI-45 mechanism). [The BA requirement and the translation scope, OI-45, are open.]

Out of scope (first delivery; owner decisions, 2026-12-11):

- Works page, its nav link and the Home "View works" and "Recent work" tiles (G-2, OI-46). The public works gallery is deferred until a requirement exists.
- Categories: category tiles and Works filters (G-3, OI-47).
- Client selection: the "Select" buttons, the "Selected" filter and "Send selection" (G-5, OI-48). The UI is removed from the first delivery.
- Like counts in the client area (OI-49, BR-20 kept: ADMIN only).
- Liked filter and total counts (G-4, G-7, OI-50).
- Own bookings list and session info (G-1, OI-53).
- Server-side logout (G-8, OQ-036). Local sign-out only.
- Admin tools (photo upload, package and booking management for others).
- Booking change and cancellation by the client (the API has them; the mockup has no control).
- Profile and password change (no mockup control).
- Tax amounts and computed prices (G-11).
- Thumbnails and derived image sizes (G-6; a later ADR-0008 change).

## 11. Mockup items (for the design owner)

The owner fixed six items in the mockup on 2026-12-11. The other items are still to correct.

| Item | Problem | Proposed fix | Status (2026-12-11) |
|------|---------|--------------|---------------------|
| Sign in: "Forgot password? Contact the studio" | Links to the Client area | Static text with the studio's contact; no link to the Client area (BR-62) | Open: mockup to correct |
| Client area: "Sign out" | Links to the sign-in page, and no server sign-out exists | Local sign-out form (POST) that returns to sign-in | Decided (local sign-out, OI-63). Mockup to correct |
| Packages: "Events" duration "up to 3 h" | Above the 60-minute maximum (Q12) | 60 minutes at most | Resolved (owner fixed the mockup, OI-57) |
| Packages: time buttons | Unavailable time shown struck-through; the API returns free slots only | Decision on grid exposure (G-10) | Open (OI-58) |
| Packages: no date or people control | The booking needs both | Add controls (OI-59) | Open (OI-59) |
| Packages: time slots before sign-in | Slots shown to anonymous visitors | Sign-in step before the time slots | Resolved (owner fixed the mockup, OI-55) |
| Client area: like count and filter counts | Not in the requirement (BR-20) and no total in the API | No like counts; "load more" without totals | Resolved (owner fixed the mockup: no like counts, load-more paging; OI-49, OI-51) |
| Client area: "Selected" and "Send selection" | No requirement | Removed from the first delivery | Resolved (owner: client selection UI removed; OI-48) |
| Register: two fields only | First name, last name and date of birth are required | Add the three fields | Resolved (owner fixed the mockup, OI-56) |
| Works and Home: category filters and tiles | No category in the data | Remove category filters | Resolved (owner fixed the mockup; OI-47) |
| Language: local storage toggle | The server needs the language in the path | Path prefixes (section 4.1) | Resolved (owner: `/en/` and `/fr/`, OI-45) |
| Inline script in the pages | Not allowed by the CSP in ADR-0014 | Scripts in static files | Rule for implementation; mockup to correct |
| Photo grid: 4 per row in the client area, 6 in Works | Page size is 10 | Layout only; no effect on the API | Open (layout, owner to confirm) |

## 12. Conflicts and inconsistencies found

1. Event package duration: the mockup showed "up to 3 h"; REQ-003 BR-12, AC-17 and Q12 limit the total to 60 minutes. Resolved in the mockup by the owner (OI-57).
2. Like counts: the mockup showed counts to the client; REQ-002 BR-20 and AC-18 give the count to the ADMIN only. Resolved in the mockup (no client counts; OI-49).
3. Booking without a people count: `numberOfPeople` is required in the API (owner decision Q12). The mockup has no control. Not a conflict of rules, a missing control (OI-59, open).
4. Registration fields: REQ-001 BR-1 requires three more fields than the mockup had. Resolved in the mockup (G-12, OI-56).
5. Availability token: the availability operation needs a token; the mockup showed slots to anonymous visitors. Resolved: the token rule is kept, and the sign-in step comes first (G-9, OI-55).
6. `docs/architecture/overview.md` header is out of date: it says user-service "implementation pending" and contract 1.2.2, while the OpenAPI file is 1.5.3 and the service code exists. Open for the architect with the overview revision (OI-41, now unblocked by ADR-0014 Accepted).
7. CLAUDE.md status says only `user-service` is implemented. `services/photo-service/` and `services/catalog-booking-service/` contain application code, routes and migrations, and their route tables match the photo and catalog contracts (checked by reading the code, not by running tests). The orchestrator should correct the status line.

## 13. Open items and decisions

### 13.1 Decisions (owner answers, 2026-12-11)

Each item shows the owner's answer.

1. **Placement and technology.** Answer: `services/web/`, Flask 3.1.3 and Jinja2, server-rendered, no SPA (sections 2 and 4).
2. **New component and browser session (ADR-0014).** Answer: accepted. The browser calls only `web`, and the session cookie carries no token. The architect revises the overview (OI-41).
3. **Session store in memory.** Answer: in memory. A restart signs all users out. The token never reaches disk. No SQLite for web sessions (OI-42).
4. **EN and FR by path prefix.** Answer: `/en/` and `/fr/`. The BA writes the requirement and the translation scope (OI-45, open).
5. **Works page and categories.** Answer: the Works page is out of the first delivery. Categories are out (OI-46, OI-47).
6. **Client selection.** Answer: out of the first delivery, and its UI is removed (G-5, OI-48).
7. **Like counts for the client.** Answer: no counts; BR-20 kept (OI-49).
8. **Sign-in gate for the time picker.** Answer: the token rule is kept (no contract change). Anonymous visitors see packages and a sign-in step before times (OI-55; OI-64 in part).
9. **Registration fields.** Answer: `firstName`, `lastName`, `dateOfBirth` added to the Register form (OI-56).
10. **Event package duration.** Answer: 60 minutes at most. The owner corrected the mockup (OI-57).
11. **Logout.** Answer: local sign-out only. Server logout waits for OQ-036 (G-8, OI-63 in part).
12. **Image delivery.** Answer: full-size images through the `web` image route, with lazy loading. Derived sizes need a later ADR-0008 decision (G-6, OI-52).
13. **Paging.** Answer: "load more" only (OI-51).
14. **Scope of the first delivery** (section 10). Answer: as listed in section 10 (the owner's answers on items 3 to 6 and 11 above).
15. **CI and harness changes** (section 9). Answer (2026-12-11, ADR-0015, Accepted): `web-lint` and `web-test` merge-blocking (B1); managed mode for four processes by dependency, one environment per service, free ports (A1, P1); cookie `Secure` on also in UI tests (W1 changed by the owner); `ui-regression` after merge, non-blocking, with promotion after 14 green days without a quarantined UI test (C1). The readiness check is `GET /api/v1/health`. ADR-0013 and ADR-0006 are amended by reference, not replaced (OI-43, closed).

### 13.2 Open items

| ID | Item | Owner | Blocks | Status (2026-12-11) |
|----|------|-------|--------|---------------------|
| OI-40 | This design's status | user | none | Resolved: Accepted (owner approval) |
| OI-41 | Overview revision: add `web`, the browser rule, port 8004 and `WEB_` configuration, and fix the stale header (section 12, item 6) | architect | Overview accepted state | Open, unblocked: ADR-0014 is Accepted |
| OI-42 | Session store: in-memory or encrypted SQLite | user | none | Resolved: in memory (owner) |
| OI-43 | CI and harness: web job, four-process managed mode, UI job | user, then architect and qa-automation | CI change | Resolved: ADR-0015 (Accepted, 2026-12-11). ADR-0013 and ADR-0006 amended by reference |
| OI-44 | Test runner for `web` unit tests when not in CI (local only until OI-43) | developer | none | Resolved: `web-test` job (ADR-0015 D4). Developer to implement |
| OI-66 | Health route of `web` for the readiness probe (ADR-0015 decision 10) | architect, user | D1 readiness of ADR-0015 | Resolved: `GET /api/v1/health` (owner, 2026-12-11) |
| OI-68 | Language cookie: name, attributes and lifetime. Not the session cookie; holds no token | architect, user | Language switch (section 4.1) | Open. Owner to confirm the proposed rule in section 4.1 with it |
| OI-69 | Promotion rule of `ui-regression` (ADR-0015 D5, decision 9): counting definition for "14 green days" | user | Promotion to blocking | Open (in ADR-0015) |
| OI-45 | EN and FR: the mechanism (path prefixes) and the translation scope (pages only, or package data) | ba, user | Full FR delivery | Partly resolved: mechanism decided; the BA requirement and the translation scope are open |
| OI-46 | Works page | ba, user | Works page | Resolved: out of the first delivery (owner). Public works gallery deferred |
| OI-47 | Categories on photos and packages (G-3) | ba, user | Home tiles, Works filters | Resolved for the first delivery: no categories. Requirement deferred |
| OI-48 | Client selection requirement (G-5) | ba, user | Selected filter, send action | Resolved for the first delivery: out, UI removed. Requirement deferred |
| OI-49 | Like count for the client (BR-20) | user | Client area counts | Resolved: no counts for the client; BR-20 kept |
| OI-50 | Liked filter for the client across pages (G-4) | ba, architect | Liked filter | Deferred: out of the first delivery |
| OI-51 | Paging: "load more" only, or totals and backward cursor (G-7) | user, architect | Photo grid controls | Resolved: "load more" only |
| OI-52 | Image size: full size with lazy loading, or derived sizes (G-6) | architect (ADR-0008), user | Client grid performance | Resolved: full size with lazy loading. Derived sizes are a later ADR-0008 change |
| OI-53 | Caller's own bookings list (G-1) | ba, then architect | Client session info | Deferred: out of the first delivery |
| OI-54 | OpenAPI file for `web`: none (recommended), or a document of the page routes | user | Documentation | Open (owner decision) |
| OI-55 | Anonymous time slots: keep the token rule or relax it (G-9) | user | Packages page | Resolved: token rule kept; sign-in step before the time slots |
| OI-56 | Registration fields in the form (G-12) | user | Register form | Resolved: `firstName`, `lastName`, `dateOfBirth` |
| OI-57 | Event duration: 60 minutes at most (Q12) | user | Packages copy | Resolved: 60 minutes at most |
| OI-58 | Grid exposure for taken slots (G-10) | architect, user | Packages grid | Open |
| OI-59 | Date and people controls on the booking flow | user | Booking flow | Open |
| OI-60 | Price text and tax display (OQ-087) | ba, user | Price text | Open |
| OI-61 | ADMIN sign-in on the public site: notice or redirect | user | Sign-in result for ADMIN | Open |
| OI-62 | Owner content: studio contact, bio, statistics, years, images, placeholders | user | Static pages | Open |
| OI-63 | Logout (OQ-036) and the server operation (G-8) | user, then architect | Sign-out | Partly resolved: local sign-out only. Server logout waits for OQ-036 |
| OI-64 | Booking flow step order: package, sign-in gate, date, time, people, confirmation | user, architect | Booking flow | Partly resolved: sign-in gate before the time slots. The rest of the order is open |
| OI-65 | Booking confirmation page, not in the mockup | user | Booking flow | Open |

The OQ entries for missing requirements (G-1 to G-5, G-13, G-14) are for the BA to create. This document does not assign OQ numbers.

## 14. Not verified

- No service was started and no test was run for this design. The route parity of `photo-service` and `catalog-booking-service` was checked by reading `routes.py` only.
- The language, date formats and the "Olive and sand" palette were taken from the mockup files and not checked against a browser.
- The owner's mockup fixes (section 0) were taken from the owner's report and were not re-checked in the mockup files.
- Mermaid rendering is not checked in a viewer.
- ADR-0015 (2026-12-11): the cookie `Secure` attribute on the managed loopback origin in a real browser was not checked. It must be checked before the UI job depends on it (ADR-0015, Not verified). The CI jobs were not run.
