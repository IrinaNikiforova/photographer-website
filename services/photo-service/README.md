# photo-service

Photographer Website photo-service (REQ-002, Photo Sharing): photo upload by an ADMIN, one selected USER per photo, the list
and one-at-a-time viewing for the selected USER, likes, replacement, revocation and deletion.

- Requirement: [REQ-002](../../docs/requirements/REQ-002-photo-sharing.md) (Ready)
- Design: [services/photo-service.md](../../docs/architecture/services/photo-service.md) (revision 5)
- Contract: [openapi/photo-service.yaml](../../docs/architecture/openapi/photo-service.yaml) (version 1.0.2; the code must match it)
- Decisions: ADR-0007 (service split), ADR-0008 (disk storage, JSON base64 upload, metadata removal), ADR-0005 (Flask on
  Waitress), ADR-0003 (tokens are validated by user-service), ADR-0002 (one SQLite file per service)

## Requirements

- Python 3.12 or later (tested on 3.12.13).
- SQLite 3.35 or later.
- The photo directory and the database file on local disk (ADR-0002).
- Runtime dependencies, pinned in `pyproject.toml`: `flask==3.1.3`, `waitress==3.0.2` (ADR-0005). Outbound calls to
  user-service use the standard library (`http.client`); no HTTP client is added.
- Dev dependencies: `pytest`, `ruff`, `mypy`, `types-waitress`.
- user-service must be reachable for every protected call (ADR-0003). Health does not call it.

## Setup

```sh
cd services/photo-service
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Run locally

```sh
.venv/bin/python -m app
```

Listens on `http://127.0.0.1:8002`. On start it creates `./data/photo-service.sqlite3` (migrations applied from
`migrations/`), creates `./data/photos` with mode 0700 if missing, and removes orphan photo files older than 15 minutes.
A background sweep repeats every hour.

Exit codes: 0 normal stop, 1 database refused (migration failure or a newer schema), 2 invalid configuration,
3 photo directory not usable.

## Configuration (environment variables)

| Variable | Default | Purpose |
|----------|---------|---------|
| `PHOTO_SERVICE_DB_PATH` | `./data/photo-service.sqlite3` | SQLite file |
| `PHOTO_STORAGE_DIR` | `./data/photos` | Photo files (mode 0700, not served directly) |
| `USER_SERVICE_BASE_URL` | `http://127.0.0.1:8001` | user-service base URL (http, no path) |
| `USER_SERVICE_CONNECT_TIMEOUT_S` | `1` | Connect timeout for each call to user-service |
| `USER_SERVICE_TIMEOUT_S` | `3` | Total timeout for each call to user-service |
| `PHOTO_UPLOAD_WORKERS` | `2` | Bounded worker pool for decoding and file writes (ADR-0008) |
| `HOST` | `127.0.0.1` | Bind address |
| `PORT` | `8002` | Bind port |
| `LOG_LEVEL` | `INFO` | Standard logging level |
| `SQLITE_BUSY_TIMEOUT_MS` | `5000` | SQLite busy timeout |

Fixed in code: Waitress idle connection timeout 15 s, Waitress body limit 16 MiB (16,777,216 bytes), 8 Waitress threads,
and an application body limit of 14,000,000 bytes for upload (`POST /photos`) and file replacement
(`PUT /photos/{id}/file`) only (BR-27, AC-29; ADR-0008, decision 3). An upload or replacement body over 14,000,000 bytes
(up to 16,777,215 bytes) gets 400 `VALIDATION_FAILED` with detail `FILE_TOO_LARGE` on `contentBase64`, with the JSON
error body, and nothing is stored or changed. PATCH has no such limit; only the Waitress ceiling applies. A body of
16,777,216 bytes or more gets Waitress's own plain-text 413 instead (known exception, below).

## Test

```sh
.venv/bin/pytest -q          # unit and API tests; a fake user-service runs in-process
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy app
```

- `tests/unit/`: JPEG and PNG metadata removal, damaged files, media limits, validation, cursor paging, storage, the
  orphan sweep, configuration, the user-service client (timeouts, retry, mapping) and the SQL layer.
- `tests/api/`: HTTP tests against a live Waitress server, one module per area. Each acceptance criterion of REQ-002
  (AC-1 to AC-29) carries an `ac` marker.
- Test images are built in code (`tests/images.py`); no binary files are stored.

## Layout

```
app/           application code (Flask routes, service rules, SQLite access, storage, metadata removal)
migrations/    SQL migrations, applied in order with PRAGMA user_version
tests/         pytest tests (unit/ and api/), fake user-service and image builders
```

## Known gaps and open conflicts

- Upload name (BR-22, AC-23, AC-26; contract 1.0.1, design 5.1 step 2 and 5.9): `name` is used when present. If
  `fileName` is also sent and is invalid (not a string, or empty after trimming), the request is refused with 400
  `VALIDATION_FAILED` on `fileName`, even though `name` is valid; nothing is stored. When `name` is absent, the name is
  `fileName` without its directory part and without its extension. The directory part is everything up to the last `/`
  or `\` (for example `dir.v2/photo.jpg` gives `photo`, `C:\photos.v2\beach.png` gives `beach`, `holiday/beach` gives
  `beach`). The extension is the part from the last dot of the base name onwards, including the dot (`dir.v2/photo`
  gives `photo`; `dir.v2/.jpg` gives an empty name). Leading and trailing ordinary spaces (U+0020) are removed, and only those (owner decision BR-22 (m), 2026-12-15;
  no-break and ideographic spaces are kept, and tabs are refused); the result is then truncated to 128 characters,
  with no second trim after truncation. Neither
  field, or an empty result, is 400 `VALIDATION_FAILED` on `name`. This rule is decided by the owner (2026-12-14) and is
  implemented; the design and contract text still needs the architect's update. Replacement (`PUT .../file`) has no
  `fileName` field; its name rule is described in CONF-2 below.
- CONF-2 (BR-22, AC-28, design OQ-081 c): resolved by owner decision OQ-081 c (2026-12-14). A replacement without `name`
  keeps the stored name. Covered by `test_replacement_without_a_name_keeps_the_stored_name`, which passes.
- CONF-3 (design 5.1 step 5, OQ-082 b): the design allows a BLOCKED user as selected user; BR-13 and AC-13 refuse it.
  The implementation follows BR-13 and AC-13 (400 `NOT_SELECTABLE`).
- Design 5.3 step 5 (same selected user again changes nothing and keeps likes) is implemented as written; it is not in
  the contract and is not confirmed by the owner.
- Total timeout: each call to user-service has one total deadline shared by its one retry. The deadline is checked
  before connect, after connect, before each body read (8 KiB chunks), and a watchdog shuts the socket down at the
  deadline, so a server that trickles headers or body bytes cannot extend the call. Expiry is 503 and is not retried.
- Known gap (owner decision 2026-12-10): requests with a body of 16,777,216 bytes (16 MiB) or more (Content-Length, or a
  chunked body that reaches that size) are refused by Waitress with its own plain-text 413, not the JSON error body.
  Waitress has no disable value (waitress 3.0.2, `parser.py`), so a finite limit always has this case. The 16 MiB
  ceiling is above the application limit (14,000,000 bytes), so every body the application can refuse reaches Flask.
  Disk bound: Waitress spools a body up to the ceiling to a temporary file before Flask runs, so one request uses at
  most 16 MiB of disk for its body. Concurrent connections are bounded by Waitress `connection_limit` (100, the Waitress
  default, not changed here), so the worst case is 100 × 16 MiB = 1.6 GiB of body spools at the same time. The
  application reads a body into memory (`request.get_data()`), so one request holds at most 16 MiB of body in memory.
  Upload and replacement refuse a declared `Content-Length` above 14,000,000 bytes before the body is read; a body without
  `Content-Length` is read and then checked against the same limit.
- The orphan sweep removes only files whose names match the service's own pattern (UUID v4 plus `.jpg` or `.png`) in
  `PHOTO_STORAGE_DIR`, and only when no row references them.
