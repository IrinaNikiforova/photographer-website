"""Production HTTP server: Waitress serves the Flask application (ADR-0005).

- channel_timeout: an idle connection is closed after this many seconds (slow-client protection).
- max_request_body_size: above the application limit (app.web.MAX_BODY_BYTES), so the application's 400 answers
  bodies between the two limits.
"""

from __future__ import annotations

from typing import Final, Protocol, cast

from flask import Flask
from waitress.server import create_server

CHANNEL_TIMEOUT_SECONDS: Final = 15
CLEANUP_INTERVAL_SECONDS: Final = 5
MAX_REQUEST_BODY_BYTES: Final = 1024 * 1024


class HttpServer(Protocol):
    """The part of a Waitress server that the service uses. effective_port is set at run time."""

    effective_port: int

    def run(self) -> None: ...

    def close(self) -> None: ...


def create_http_server(application: Flask, host: str, port: int) -> HttpServer:
    """Bind the socket and return a server. Call run() to serve and close() to stop."""
    server = create_server(
        application,
        host=host,
        port=port,
        channel_timeout=CHANNEL_TIMEOUT_SECONDS,
        cleanup_interval=CLEANUP_INTERVAL_SECONDS,
        max_request_body_size=MAX_REQUEST_BODY_BYTES,
        ident="catalog-booking-service",
    )
    return cast(HttpServer, server)
