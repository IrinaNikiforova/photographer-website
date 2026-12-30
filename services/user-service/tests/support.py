"""Test helpers: an HTTP client for the live server and database inspection."""

from __future__ import annotations

import http.client
import json
import socket
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from flask import Flask

from app.server import HttpServer, create_http_server

VALID_EMAIL = "ann@example.com"
VALID_PASSWORD = "Abc1!"
VALID_DOB = "1990-05-17"
TEST_SEED_PASSWORD = "admin!1"
SEED_ADMIN_EMAIL = "admin@gmail.com"

_MISSING = object()


def user_payload(**overrides: Any) -> dict[str, Any]:
    """A valid self-registration body. Pass a key with value MISSING to omit it."""
    body: dict[str, Any] = {
        "email": VALID_EMAIL,
        "password": VALID_PASSWORD,
        "dateOfBirth": VALID_DOB,
        "firstName": "Ann",
        "lastName": "Example",
    }
    body.update(overrides)
    return {key: value for key, value in body.items() if value is not _MISSING}


MISSING: Any = _MISSING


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
        self._host = host
        self._port = port

    @property
    def host(self) -> str:
        return self._host

    @property
    def port(self) -> int:
        return self._port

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
        connection = http.client.HTTPConnection(self._host, self._port, timeout=20)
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


def login(api: ApiClient, email: str, password: str) -> ApiResponse:
    return api.post("/api/v1/sessions", body={"email": email, "password": password})


def token_for(api: ApiClient, email: str, password: str) -> str:
    response = login(api, email, password)
    assert response.status == 200, response.raw
    token: str = response.json["accessToken"]
    return token


def count_accounts(db_path: Path, email: str | None = None) -> int:
    """Read-only inspection of the service's own SQLite file (tests only)."""
    connection = sqlite3.connect(db_path)
    try:
        if email is None:
            row = connection.execute("SELECT COUNT(*) FROM users").fetchone()
        else:
            row = connection.execute("SELECT COUNT(*) FROM users WHERE email = ? COLLATE NOCASE", (email,)).fetchone()
        return int(row[0])
    finally:
        connection.close()


def read_user_row(db_path: Path, email: str) -> dict[str, Any]:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute("SELECT * FROM users WHERE email = ? COLLATE NOCASE", (email,)).fetchone()
        assert row is not None, f"no account for {email}"
        return dict(row)
    finally:
        connection.close()


def count_tokens(db_path: Path) -> int:
    connection = sqlite3.connect(db_path)
    try:
        row = connection.execute("SELECT COUNT(*) FROM auth_tokens").fetchone()
        return int(row[0])
    finally:
        connection.close()


def raw_exchange(host: str, port: int, payload: bytes, timeout: float = 5.0) -> bytes:
    """Send raw bytes and return everything the server sends before it closes the connection.

    Used where http.client cannot show the result, for example a HEAD response body, which http.client
    never reads, or malformed request lines.
    """
    chunks: list[bytes] = []
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.sendall(payload)
        sock.shutdown(socket.SHUT_WR)  # end of request: the server answers and closes
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    return b"".join(chunks)


def set_password_hash(db_path: Path, email: str, password_hash: str) -> None:
    """Replace a stored password hash directly in the database (tests only; simulates an older hash)."""
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "UPDATE users SET password_hash = ? WHERE email = ? COLLATE NOCASE",
            (password_hash, email),
        )
        connection.commit()
    finally:
        connection.close()


@contextmanager
def running_server(application: Flask, **options: int) -> Iterator[HttpServer]:
    """Serve the application with the production server (Waitress) on an ephemeral 127.0.0.1 port.

    Waitress's close() may leave an already-closed client channel in its poll map; the next poll then fails
    with EBADF. That is expected once shutdown has been requested, so only that case is swallowed.
    """
    server = create_http_server(application, "127.0.0.1", 0, **options)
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
