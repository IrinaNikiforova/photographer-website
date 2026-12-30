# web (public site and client area)

Server-rendered EN and FR pages for the Photographer Website MVP, with a server-side browser session. Design:
ADR-0014 (`docs/adr/0014-web-frontend-and-browser-session.md`), ADR-0015 (`docs/adr/0015-web-ci-and-harness.md`),
`docs/architecture/frontend.md`, and REQ-004 (`docs/requirements/REQ-004-bilingual-web-interface.md`).

- Flask 3.1.3 with Jinja2 templates, served by Waitress 3.0.2 (ADR-0005, same pins as user-service).
- **No database.** This service has no SQLite file and no migrations. Browser sessions are kept in process memory:
  the access token of each signed-in browser is held there, keyed by a random session identifier. A restart signs
  every user out (ADR-0014 decision 5). Nothing is written to disk.
- The browser talks only to this service. The token never reaches the browser (cookie `gn_session` holds only the
  identifier, `HttpOnly`, `SameSite=Lax`, `Secure` by default).
- It calls the three REST APIs (`user-service`, `photo-service`, `catalog-booking-service`) with explicit timeouts
  (connect 1 s, total 3 s; one retry for GET after a connection failure or 5xx, never after a timeout).
- No OpenAPI file: this service serves HTML (OI-54, owner decision open). Its health route is `GET /api/v1/health`.

## Run locally

Python 3.12 or later. The venv is per service (ADR-0015 D5).

```bash
cd services/web
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
WEB_APP_ENV=development .venv/bin/python -m app        # listens on 127.0.0.1:8004
```

`WEB_APP_ENV=development` lets the process generate `WEB_SECRET_KEY` for this run only. The generated key is lost on
restart, which also signs everyone out. Without it, any other `WEB_APP_ENV` value requires `WEB_SECRET_KEY`
(at least 32 characters), and the process exits with code 2 when it is missing.

The three APIs must be running for the pages that call them (default URLs below). Without them the pages show the
"service unavailable" page.

Open `http://127.0.0.1:8004/en/` (or `/fr/`). Local HTTP needs `WEB_COOKIE_SECURE=false`, otherwise the browser
does not store the `Secure` session cookie. Health: `curl http://127.0.0.1:8004/api/v1/health`.

## Configuration (environment variables, `WEB_` prefix)

| Variable | Default | Notes |
|----------|---------|-------|
| `WEB_APP_ENV` | `production` | `development` allows a generated `WEB_SECRET_KEY` (local runs only). |
| `WEB_SECRET_KEY` | none | Required outside development. Keys the CSRF tokens. At least 32 characters. Never logged. |
| `WEB_HOST` | `127.0.0.1` | Bind address. |
| `WEB_PORT` | `8004` | Port. `0` picks a free port (used by the test harness, ADR-0015 D2). |
| `WEB_COOKIE_SECURE` | `true` | `false` only for local HTTP. The harness does not change it (ADR-0015 D3). |
| `WEB_USER_SERVICE_BASE_URL` | `http://127.0.0.1:8001` | http or https, no trailing slash needed. |
| `WEB_PHOTO_SERVICE_BASE_URL` | `http://127.0.0.1:8002` | |
| `WEB_CATALOG_BOOKING_SERVICE_BASE_URL` | `http://127.0.0.1:8003` | |
| `WEB_SESSION_MAX_ENTRIES` | `10000` | When full, the record that expires first is removed (logged). |
| `WEB_LOG_LEVEL` | `INFO` | |

## Routes

Pages are under `/en/` or `/fr/` (the URL prefix is the page language, REQ-004 BR-2). `/` opens the language stored in
the `gn_lang` cookie, or `/en/` when there is none. `Accept-Language` is never read. A successful GET page view under
`/en/` or `/fr/` changes a stored cookie that differs from the prefix to that prefix (REQ-004 BR-24, AC-25). A visit
with no stored cookie does not create one.

| Route | Page |
|-------|------|
| `GET /` | Redirect to the stored or default language |
| `GET /language/<en\|fr>?page=<key>` | Stores the language cookie and returns to a page of the site |
| `GET /<lang>/` | Home |
| `GET /<lang>/about` | Placeholder, pending OQ-146 |
| `GET /<lang>/packages` | Published packages; `cursor` for the next page (a cursor the API refuses opens page one) |
| `GET, POST /<lang>/sign-in` | Sign in (`POST /api/v1/sessions`, then `GET /api/v1/users/me`); 303 to the Client area for both roles, which shows the admin notice to an ADMIN |
| `GET, POST /<lang>/register` | Registration (`POST /api/v1/users`, no token) |
| `POST /<lang>/sign-out` | Local sign-out only |
| `GET /<lang>/client` | Client area (USER only): greeting and first 10 photos; `cursor` for the next page |
| `GET /<lang>/client/photos/<id>/image` | Full-size image bytes (`private, no-store`) |
| `POST /<lang>/client/photos/<id>/likes` | Form field `liked=true` (like) or `liked=false` (unlike) |
| `GET /api/v1/health` | Readiness check, no authentication, no upstream call |

Not in this delivery: the Works page, client photo selection, like counts, the liked filter, the client's bookings,
time slots and booking, server-side logout, admin tools. The Works route returns 404 (REQ-004 AC-4).

## Tests

```bash
cd services/web
.venv/bin/python -m pytest                 # unit, API and contract tests; no network, no live services
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy                             # strict, on app/
```

- `tests/unit/`: configuration, EN and FR key parity, session store, CSRF and Origin rules, headers, upstream
  timeouts and retries, error mapping, language rules, and the `ac` marker traceability check against REQ-004.
- `tests/api/`: the routes through the Flask test client, with a scripted fake transport for the three APIs
  (`tests/support.py`). No socket is opened.
- `tests/contract/`: every upstream call is checked against the OpenAPI files in `docs/architecture/openapi/`
  (method, path, success statuses, documented statuses, request fields, error codes). Needs PyYAML (dev extra).

Markers: `ac("AC-n", "BR-n")` names the REQ-004 criteria a test covers (checked against the requirement file), and
`api` marks tests that call the routes. Run `pytest -m api` for the API tests only.

## Known limits and open items

- **Language cookie (OI-68, open):** the name `gn_lang` and its attributes (HttpOnly, SameSite=Lax, one year, Secure
  per `WEB_COOKIE_SECURE`) are a working assumption until the owner confirms them.
- **BR-24 and AC-25 (OQ-147, accepted by the owner):** implemented for GET page views (see Routes). POST responses
  and error pages do not change the stored choice.
- **Static content (OQ-146, open):** About is a placeholder. The Home page shows only the name and role from the
  design. Contact details, statistics and images are not shown.
- **Packages and time slots:** the packages page calls the catalog with the visitor's token when signed in, so a
  BLOCKED account is refused (REQ-004 BR-13). ADMIN tokens also receive DRAFT packages, and the page shows only
  `state == PUBLISHED`. Time slots and booking are not built (OI-59, OI-64, OI-65).
- **Timeouts:** the 3 second total budget starts before the connection is opened and covers connect, request,
  headers and body. It is enforced by the socket timeout (set to the time left before each socket call), a body read
  in 64 KB chunks with a budget check before each chunk, and a timer that shuts the socket down at the deadline (this
  stops headers that trickle in). A body that ends before its declared length (or before the terminating chunk) is an
  upstream error, never a reply: a timeout when the deadline has passed, otherwise a connection error (both shown as the
  unavailable page). The timer thread is cancelled and joined on every path. Known limit: the name lookup (`getaddrinfo`) has no timeout in the standard library,
  and the 1 second connect timeout applies to each address the lookup returns. A host name with several addresses can
  take longer than 1 second to connect. The 100 ms retry delay in overview 3.7 is marked ASSUMPTION and is not applied.
- **Session store:** every operation holds one lock. Only dictionary work is done under it; no API call is made.
- **Cursor and retries:** a 400 with code `VALIDATION_FAILED` and a detail on `cursor` opens the first page (a warning
  is logged without the cursor value). Any other 400 is the unavailable page. Other 4xx answers are not retried.
  The paging design of the `Load more` route (a GET link that the script fetches) is the architect's decision; it is
  not changed here.
- **Sign-in throttle:** there is no limit on failed sign-in attempts in the web frontend (MVP gap, not built).
- **Load more:** the photo and package lists append the next page with `static/js/load-more.js`. Without JavaScript the
  link opens the next page on its own. The script was syntax-checked with Node, but it has not been run in a browser.
- **Secure cookie in a browser (ADR-0015, Not verified):** whether Chromium stores a `Secure` cookie on the managed
  loopback origin is not checked here.
- **Request ID:** the request ID is passed to the APIs as `X-Request-ID`.
- Sign-in, registration and like failures in the page use the API error code only; the API's English message is never
  shown.
