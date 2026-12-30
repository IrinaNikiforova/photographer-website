"""Test helpers: an HTTP client for the live server, a Waitress runner, and read-only inspection of the SQLite file."""

from __future__ import annotations

import base64
import http.client
import json
import socket
import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from flask import Flask
from waitress.server import create_server

from app.server import HttpServer, create_http_server
from app.web import MAX_BODY_BYTES


@dataclass
class FakeClock:
    """Injected as the service clock so that timestamps and order are deterministic. No sleeping."""

    current: datetime

    def __call__(self) -> datetime:
        return self.current

    def advance(self, seconds: int) -> None:
        self.current += timedelta(seconds=seconds)


def new_clock() -> FakeClock:
    return FakeClock(datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC))


@dataclass(frozen=True)
class ApiResponse:
    status: int
    headers: dict[str, str]
    raw: bytes

    @property
    def json(self) -> Any:
        return json.loads(self.raw.decode("utf-8")) if self.raw else None

    @property
    def error_code(self) -> str | None:
        body = self.json
        if isinstance(body, dict) and isinstance(body.get("error"), dict):
            return body["error"].get("code")
        return None

    @property
    def error_details(self) -> list[dict[str, str]]:
        return self.json["error"].get("details", [])


class ApiClient:
    """Calls the live HTTP server on 127.0.0.1 with the standard library client."""

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port

    def call(
        self,
        method: str,
        path: str,
        *,
        body: Any = None,
        raw: bytes | None = None,
        token: str | None = None,
        headers: dict[str, str] | None = None,
        content_type: str | None = "application/json",
    ) -> ApiResponse:
        request_headers: dict[str, str] = dict(headers or {})
        payload: bytes | None = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
        elif raw is not None:
            payload = raw
        if payload is not None and content_type is not None:
            request_headers.setdefault("Content-Type", content_type)
        if token is not None:
            request_headers["Authorization"] = f"Bearer {token}"
        connection = http.client.HTTPConnection(self.host, self.port, timeout=30)
        try:
            connection.request(method, path, body=payload, headers=request_headers)
            response = connection.getresponse()
            data = response.read()
            return ApiResponse(response.status, {k.lower(): v for k, v in response.getheaders()}, data)
        finally:
            connection.close()

    def get(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.call("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.call("POST", path, **kwargs)

    def patch(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.call("PATCH", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.call("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> ApiResponse:
        return self.call("DELETE", path, **kwargs)


def raw_exchange(host: str, port: int, payload: bytes, timeout: float = 5.0) -> bytes:
    """Send raw bytes and return everything the server sends before it closes the connection."""
    chunks: list[bytes] = []
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.sendall(payload)
        sock.shutdown(socket.SHUT_WR)
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    return b"".join(chunks)


@contextmanager
def _serving(server: HttpServer | Any) -> Iterator[Any]:
    stopping = threading.Event()

    def serve() -> None:
        try:
            server.run()
        except OSError:
            if not stopping.is_set():
                raise

    thread = threading.Thread(target=serve, name="waitress-test", daemon=True)
    thread.start()
    try:
        yield server
    finally:
        stopping.set()
        server.close()
        thread.join(timeout=5)


@contextmanager
def running_server(application: Flask) -> Iterator[HttpServer]:
    """Serve the photo-service application with the production settings (Waitress) on an ephemeral port."""
    with _serving(create_http_server(application, "127.0.0.1", 0)) as server:
        yield server


@contextmanager
def running_wsgi(application: Callable[..., Any]) -> Iterator[Any]:
    """Serve any WSGI callable (the fake user-service) on an ephemeral 127.0.0.1 port."""
    server = create_server(application, host="127.0.0.1", port=0, threads=8)
    with _serving(server) as running:
        yield running


def free_closed_port() -> int:
    """A local port with nothing listening on it (connections are refused)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def body_over_application_limit() -> bytes:
    """A JSON body larger than the application's body limit (app.web.MAX_BODY_BYTES), but below the Waitress limit."""
    return b'{"name": "x", "contentBase64": "' + b"A" * (MAX_BODY_BYTES + 100) + b'"}'


def _query(db_path: Path, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    """Read-only inspection of the service's own SQLite file (tests only)."""
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        return list(connection.execute(sql, params).fetchall())
    finally:
        connection.close()


def photo_row(db_path: Path, photo_id: str) -> dict[str, Any] | None:
    rows = _query(db_path, "SELECT * FROM photos WHERE id = ?", (photo_id,))
    return dict(rows[0]) if rows else None


def photo_count(db_path: Path) -> int:
    return int(_query(db_path, "SELECT COUNT(*) FROM photos")[0][0])


def like_rows(db_path: Path, photo_id: str) -> list[str]:
    """The user IDs that liked the photo."""
    return [
        str(row["user_id"])
        for row in _query(db_path, "SELECT user_id FROM photo_likes WHERE photo_id = ?", (photo_id,))
    ]


def stored_files(storage_dir: Path) -> set[str]:
    if not storage_dir.exists():
        return set()
    return {entry.name for entry in storage_dir.iterdir() if entry.is_file()}
