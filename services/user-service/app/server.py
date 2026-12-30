"""Production HTTP server: Waitress serves the Flask application (ADR-0005).

Connection timeouts and the request body limit are set here, in Waitress configuration:
- channel_timeout: an idle connection (for example, a client that stops sending) is closed after this many seconds.
  Waitress checks idle connections every cleanup_interval seconds, so a stalled client is closed within
  channel_timeout plus cleanup_interval.
- max_request_body_size: above the application limit (app.web.MAX_BODY_BYTES), so the application's JSON 400 is
  the answer for bodies between the two limits. Larger bodies are refused by Waitress with its own plain-text 413
  (see README, Open issues).
"""

from __future__ import annotations

from typing import Final, Protocol, cast

from flask import Flask
from waitress.server import create_server

CHANNEL_TIMEOUT_SECONDS: Final = 15
CLEANUP_INTERVAL_SECONDS: Final = 5
MAX_REQUEST_BODY_BYTES: Final = 1024 * 1024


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
        ident="user-service",
    )
    return cast(HttpServer, server)
