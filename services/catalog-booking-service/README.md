# catalog-booking-service

Packages (draft and published), availability slots and bookings for the Photographer Website MVP (REQ-003).

- Contract: `docs/architecture/openapi/catalog-booking-service.yaml` (version 1.0.0). The contract is the source of truth.
- Design: `docs/architecture/services/catalog-booking-service.md` (revision 2).
- Decisions: ADR-0001 (REST/JSON), ADR-0002 (one SQLite file per service), ADR-0003 and ADR-0009 (tokens),
  ADR-0005 (Flask on Waitress), ADR-0007 (service split).

## Requirements

- Python 3.12 or later (verified on 3.12.16). The IANA time zone database must be available to `zoneinfo`
  (macOS and most Linux distributions include it).
- Dependencies are pinned in `pyproject.toml`: Flask 3.1.3 and Waitress 3.0.2 (ADR-0005). The HTTP client to
  user-service uses the standard library; no extra HTTP library is added.

## Set up and run

```sh
cd services/catalog-booking-service
python3.12 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m app
```

The service starts on `127.0.0.1:8003`, creates `./data/catalog-booking-service.sqlite3` on first start, and applies
the migrations in `migrations/` in order (`PRAGMA user_version`).

## Configuration (environment variables)

| Variable | Default | Purpose |
|----------|---------|---------|
| `CATALOG_BOOKING_DB_PATH` | `./data/catalog-booking-service.sqlite3` | SQLite file |
| `USER_SERVICE_BASE_URL` | `http://127.0.0.1:8001` | user-service base URL |
| `USER_SERVICE_CONNECT_TIMEOUT_S` | `1` | Connect timeout to user-service (seconds) |
| `USER_SERVICE_TIMEOUT_S` | `3` | Total timeout of one user-service call (seconds) |
| `SLOT_TIME_ZONE` | `America/Toronto` | Calendar time zone of the slot grid |
| `SLOT_OPENING_TIME` | `08:00` | First slot start (whole hour) |
| `SLOT_LAST_START_TIME` | `15:00` | Last slot start (whole hour); the last slot runs to 16:00 |
| `HOST`, `PORT` | `127.0.0.1`, `8003` | Listen address |
| `LOG_LEVEL` | `INFO` | Standard logging level |
| `SQLITE_BUSY_TIMEOUT_MS` | `5000` | SQLite busy timeout |

The slot length (60 minutes) is fixed in code. Secrets: none. Tokens are never logged.

## Tests and checks

```sh
cd services/catalog-booking-service
.venv/bin/pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy app
```

- `tests/unit/`: money and HST rounding, discount rules, duration and people rules, slot grid and daylight saving,
  configuration, migrations, start-up, and the user-service client against a local WSGI server.
- `tests/api/`: every REQ-003 acceptance criterion marked with `@pytest.mark.ac("AC-n")` (AC-12 is superseded and has
  no test), the HTTP contract (error body, 404/405/415, request IDs, 401 and 503 paths).
- The user-service is replaced by `tests/support.py:FakeUserDirectory`. No test calls the real user-service.
- Each test uses its own SQLite file under `tmp_path`.

## Behaviour notes

- Anonymous calls to `GET /api/v1/packages` and `GET /api/v1/packages/{id}` do not call user-service. Any request with
  an `Authorization` header is validated by `GET /api/v1/users/me` on user-service, with the same header. Results are
  not cached.
- Slots are computed, not stored. A booking occupies one whole 60-minute slot. The overlap check and the insert run
  in one `BEGIN IMMEDIATE` transaction.
- A booking keeps a snapshot of its package. Deleting or editing a package does not change existing bookings.
  A deleted package leaves the booking's `packageId` in place (migration 0002, owner decision of 2026-12-10).
- `GET /api/v1/packages` returns 10 packages per page, newest first (createdAt descending, then id descending), with
  a keyset `cursor`. Unknown query parameters such as `limit` are ignored (contract 1.0.1, owner decision of 2026-12-10).
- Choosing a DRAFT package for a booking (AC-35, contract 1.0.1): 404 `PACKAGE_NOT_FOUND` for a USER, 409
  `PACKAGE_NOT_PUBLISHED` for an ADMIN. A package that does not exist is 404 `PACKAGE_NOT_FOUND` for every caller
  (owner decision of 2026-12-10, contract 1.0.1). `NOT_CHOOSABLE` is no longer returned.

## Known gaps

- The total timeout (`USER_SERVICE_TIMEOUT_S`) is enforced on the connect, on the request, on the start of the reply
  and on every body read: each socket operation gets the time left in the budget. Still open: the status line and the
  header block are read by `http.client` under one timeout set before `getresponse()`, so a header block that trickles
  in byte by byte can exceed the budget. Closing this needs a deadline-aware reader for the header lines (or an HTTP
  client library, which needs a new ADR). The body case is tested in `tests/unit/test_user_client.py`.
- The 13% HST helper (`app/money.py: hst_cents`) is tested but not used in any response. The contract says tax is not
  shown until OQ-087 is answered.
- The migration runner is a minimal in-house runner. The migration tool is to be chosen in a later ADR (overview 3.8).
- Python 3.13 and later are not verified.
