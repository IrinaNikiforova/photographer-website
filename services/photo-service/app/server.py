"""Production HTTP server: Waitress serves the Flask application (ADR-0005).

Connection timeouts and the request body limit are set here, in Waitress configuration:
- channel_timeout: an idle connection (for example, a client that stops sending) is closed after this many seconds.
- max_request_body_size (MAX_REQUEST_BODY_BYTES): 16 MiB (16,777,216 bytes). The application limit of 14,000,000
  bytes (app.web.MAX_BODY_BYTES, BR-27, AC-29) applies to upload and replacement only, and is checked by their body
  readers (app.routes), which answer with the JSON 400 FILE_TOO_LARGE. PATCH is limited by the Waitress ceiling only.
  At or above 16,777,216 bytes (the ceiling), Waitress sends its own plain-text 413 before the application runs
  (known exception, BR-27 and OQ-153; owner decision 2026-12-10).

Waitress behaviour (waitress 3.0.2, parser.py): a request whose Content-Length is at or above max_request_body_size,
or a chunked body that reaches it, gets Waitress's plain-text 413 before the application runs. There is no disable
value: 0 refuses every body, and None is not an int. So a finite ceiling is unavoidable, and the 16 MiB value is the
ceiling of this service.

Memory and disk: Waitress keeps at most inbuf_overflow (512 KiB) of a request body in memory and spools the rest to a
temporary file on disk. Waitress does not dispatch a request to Flask until its whole body has been received, so the
spool holds the full upload before the application can refuse it. Per request, the spool is bounded by the ceiling
(16 MiB). Concurrent uploads are bounded by Waitress connection_limit (100, the Waitress default, not changed here).
The application reads an upload or replacement body only after its role and ownership checks. Waitress has already
received the whole body (at most the 16 MiB ceiling); the application refuses one above 14,000,000 bytes before any
JSON parsing, so the parser never sees a larger body of those two endpoints.
"""

from __future__ import annotations

from typing import Final, Protocol, cast

from flask import Flask
from waitress.server import create_server

CHANNEL_TIMEOUT_SECONDS: Final = 15
CLEANUP_INTERVAL_SECONDS: Final = 5
MAX_REQUEST_BODY_BYTES: Final = 16_777_216  # 16 MiB: owner decision 2026-12-10; above app.web.MAX_BODY_BYTES
THREADS: Final = 8


class HttpServer(Protocol):
    """The part of a Waitress server that the service uses.

    effective_port is set by Waitress at runtime for a TCP server, but the bundled type stubs omit it.
    """

    effective_port: int

    def run(self) -> None: ...

    def close(self) -> None: ...


def create_http_server(
    application: Flask,
    host: str,
    port: int,
    *,
    channel_timeout: int = CHANNEL_TIMEOUT_SECONDS,
    cleanup_interval: int = CLEANUP_INTERVAL_SECONDS,
) -> HttpServer:
    """Bind the socket and return a server. Call run() to serve; close() stops it."""
    server = create_server(
        application,
        host=host,
        port=port,
        channel_timeout=channel_timeout,
        cleanup_interval=cleanup_interval,
        max_request_body_size=MAX_REQUEST_BODY_BYTES,
        threads=THREADS,
        ident="photo-service",
    )
    return cast(HttpServer, server)
