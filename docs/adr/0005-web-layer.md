# ADR-0005: Web layer for user-service

- Status: Accepted (owner, 2026-11-11)
- Date: 2026-11-11
- Related requirements: no REQ-001 item covers the HTTP layer. Contract rules it must follow: ADR-0001, overview sections 3.4 (status codes) and 3.5 (error body). Review findings: `services/user-service/README.md`, Open issues 3, 7.

## Context

The user-service uses the Python standard library HTTP server (`http.server`) with a hand-written router. The code review found:

- no socket timeouts, so an idle or slow client holds a worker thread;
- HEAD and OPTIONS error responses have HTML bodies, not the contract error body;
- the `Allow` header on 405 responses is wrong;
- HTTP/1.0 only, no chunked request bodies, request bodies over 64 KiB refused with 400.

Each of these is HTTP plumbing that the service would own. Fixing them in our own code means owning request framing, header limits and slow-client handling, which is the part of a web service where small bugs have security effects.

Constraints from the accepted decisions:
- Python 3.12 or later (`services/user-service/pyproject.toml`).
- One process per service and one SQLite writer per file (ADR-0002). Synchronous database access.
- Password hashing runs in a bounded worker pool outside transactions (ADR-0004).
- The OpenAPI file is the contract. Every error, including framework-generated ones (404, 405, 500), must use the contract error body and status (overview 3.5).
- The same HTTP conventions will apply to later services (overview 1).

## Options

**(a) Keep the standard library server and harden it.**
Use `ThreadingHTTPServer` with a socket timeout per connection, add HTTP/1.1 handling, body and header size limits, and our own HEAD, OPTIONS and 405 logic.
- Security and hardening effort: highest. We own request framing, header limits and slow-client behaviour. The Python documentation states that `http.server` is not recommended for production and implements only basic checks.
- Dependencies: none added.
- Testability: good. The current tests already run a live server on an ephemeral port.
- Fit with SQLite and a single process: good.
- Team familiarity: the code already exists; no new tool to learn.
- Maintenance: every fix is ours, for every service.

**(b) Flask (WSGI) served by Waitress (pure-Python WSGI server).**
Flask handles routing, HEAD for GET routes, the 405 `Allow` header and error hooks. Waitress handles HTTP parsing, idle connection timeouts and request body limits. Validation stays in our code (`validation.py`); Flask-level validation and Pydantic are not used, because their 422 responses and error shapes conflict with the contract.
- Security and hardening effort: low. The HTTP parser and timeouts are maintained by others.
- Dependencies: Flask with about six transitive packages (Werkzeug, Jinja2, click, itsdangerous, MarkupSafe, blinker) plus Waitress. Roughly seven new packages.
- Testability: good. Flask's test client runs without sockets; the live-server tests remain.
- Fit with SQLite and a single process: good. Waitress runs a thread pool; the hash worker limit and per-request connections are unchanged.
- Team familiarity: Flask is among the most widely known Python web frameworks. The project records do not state the team's experience; the owner to confirm.
- Maintenance: routing and HTTP details are shared with a community; our code keeps the contract mapping, error body and business rules.

**(c) Our own router on Waitress (no framework).**
Keep `web.py` and `routes.py` and replace only `server.py` with Waitress.
- Security and hardening effort: low for the HTTP layer; the server is Waitress's. The 405, HEAD, OPTIONS and error handling stay ours.
- Dependencies: Waitress only (no transitive packages).
- Testability: good; the existing tests are reused.
- Fit: good.
- Team familiarity: no new framework.
- Maintenance: we keep routing and framework-style behaviour. Each new service repeats it, which is the cost the review flagged.

**(d) ASGI framework (Starlette or FastAPI) with uvicorn.**
Rejected. Async code adds a second concurrency model next to synchronous SQLite and the hash worker pool. FastAPI's default validation returns 422 with its own error shape, which the contract does not allow; overriding it touches every route. More dependencies (Pydantic, Starlette, anyio, uvicorn and others).

## Decision

**Accepted by the owner (2026-11-11): option (b), Flask served by Waitress.**

- Flask declares the routes from the endpoint table, which mirrors the OpenAPI paths and methods.
- Every error raised by the framework (404, 405, 500) is converted to the contract error body. No HTML error pages.
- Waitress runs in the single service process. Its idle connection timeout is set to a short value (proposed 15 seconds). Its own body limit is set above the application limit, so that the application's JSON 400 is always the response for an oversized body. Waitress's protocol-level error responses (malformed request line) remain plain text; this is accepted.
- Validation, business rules, password hashing and the SQLite layer stay in our code and are unchanged.
- Versions are pinned in `pyproject.toml`.

If the owner prefers the fewest dependencies, option (c) is the fallback. It is a smaller change to the existing code.

## Consequences

Positive:
- Timeouts, request framing and 405 `Allow` handling come from maintained components.
- HEAD for GET routes is handled by the framework; OPTIONS and HEAD behaviour is set in one place.
- One convention for routing and errors for all future services.

Negative:
- About seven new packages to review, pin and update.
- Flask's default error pages and the automatic OPTIONS response must be disabled or overridden, so that behaviour matches the contract.

Follow-up work (developer, after acceptance):
- Add the dependencies and pin them; update the README "Requirements" and "Layout" sections and remove Open issue 7.
- Tests: 404 unknown path, 405 with `Allow`, HEAD and OPTIONS responses, and a 500 response, each with the contract error body.
- No new configuration variable is required; the timeout and body-limit values are constants in code and are listed in the service README.
