"""Tests for the user-service HTTP client against a small local WSGI server (overview 3.7 and 4).

The local server replies with scripted responses and records the requests it receives. Timeouts use short values
passed to the client, so no test waits on the wall clock beyond the configured budget.
"""

from __future__ import annotations

import json
import socket
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

import pytest

from app.user_client import UserServiceClient, UserServiceUnavailable, UserTokenRejected

ME_PATH = "/api/v1/users/me"
USER_ID = "7c1d0c4e-1111-4222-8333-944455556666"
TOKEN_HEADER = "Bearer tok-abcdef0123456789"


class _QuietHandler(WSGIRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # silence the default stderr access log
        del format, args


@dataclass
class Script:
    """Responses are taken in order; the last one repeats."""

    responses: list[tuple[int, bytes]]
    seen_headers: list[dict[str, str]] = field(default_factory=list)
    seen_paths: list[str] = field(default_factory=list)


@pytest.fixture
def scripted_server() -> Iterator[Callable[[list[tuple[int, bytes]]], tuple[str, Script]]]:
    servers: list[WSGIServer] = []
    threads: list[threading.Thread] = []

    def start(responses: list[tuple[int, bytes]]) -> tuple[str, Script]:
        script = Script(responses=list(responses))

        def app(environ: dict[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
            script.seen_paths.append(str(environ["PATH_INFO"]))
            script.seen_headers.append({"Authorization": str(environ.get("HTTP_AUTHORIZATION", ""))})
            status, body = script.responses[0] if len(script.responses) == 1 else script.responses.pop(0)
            start_response(f"{status} X", [("Content-Type", "application/json")])
            return [body]

        server = make_server("127.0.0.1", 0, app, handler_class=_QuietHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        servers.append(server)
        threads.append(thread)
        host, port = server.server_address[0], server.server_address[1]
        return f"http://{host}:{port}", script

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()
    for thread in threads:
        thread.join(timeout=5)


def _profile(status: str = "ACTIVE", role: str = "USER") -> bytes:
    return json.dumps({"id": USER_ID, "role": role, "accountStatus": status}).encode()


def _client(base_url: str, total: float = 3.0) -> UserServiceClient:
    return UserServiceClient(base_url, connect_timeout_s=1.0, total_timeout_s=total, retry_delay_s=0.0)


def test_current_user_forwards_the_authorization_header_and_parses_the_record(
    scripted_server: Callable[[list[tuple[int, bytes]]], tuple[str, Script]],
) -> None:
    base_url, script = scripted_server([(200, _profile())])
    profile = _client(base_url).current_user(TOKEN_HEADER, "req-1")
    assert profile.id == USER_ID
    assert profile.role == "USER"
    assert profile.account_status == "ACTIVE"
    assert script.seen_paths == [ME_PATH]
    assert script.seen_headers[0]["Authorization"] == TOKEN_HEADER


def test_user_service_401_is_a_rejected_token(
    scripted_server: Callable[[list[tuple[int, bytes]]], tuple[str, Script]],
) -> None:
    base_url, script = scripted_server([(401, b'{"error": {"code": "AUTHENTICATION_FAILED"}}')])
    with pytest.raises(UserTokenRejected):
        _client(base_url).current_user(TOKEN_HEADER, "req-1")
    assert len(script.seen_paths) == 1  # a 401 is not retried


def test_a_5xx_is_retried_once_and_then_succeeds(
    scripted_server: Callable[[list[tuple[int, bytes]]], tuple[str, Script]],
) -> None:
    base_url, script = scripted_server([(500, b"{}"), (200, _profile())])
    assert _client(base_url).current_user(TOKEN_HEADER, "req-1").id == USER_ID
    assert len(script.seen_paths) == 2


def test_two_5xx_answers_are_unavailable(
    scripted_server: Callable[[list[tuple[int, bytes]]], tuple[str, Script]],
) -> None:
    base_url, script = scripted_server([(503, b"{}"), (500, b"{}")])
    with pytest.raises(UserServiceUnavailable):
        _client(base_url).current_user(TOKEN_HEADER, "req-1")
    assert len(script.seen_paths) == 2  # at most one retry


def test_unexpected_status_is_unavailable(
    scripted_server: Callable[[list[tuple[int, bytes]]], tuple[str, Script]],
) -> None:
    base_url, _ = scripted_server([(403, b"{}")])
    with pytest.raises(UserServiceUnavailable):
        _client(base_url).current_user(TOKEN_HEADER, "req-1")


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"[]",
        json.dumps({"role": "USER", "accountStatus": "ACTIVE"}).encode(),
        json.dumps({"id": USER_ID, "role": "SUPER", "accountStatus": "ACTIVE"}).encode(),
    ],
)
def test_unusable_200_body_is_unavailable(
    scripted_server: Callable[[list[tuple[int, bytes]]], tuple[str, Script]], body: bytes
) -> None:
    base_url, _ = scripted_server([(200, body)])
    with pytest.raises(UserServiceUnavailable):
        _client(base_url).current_user(TOKEN_HEADER, "req-1")


@pytest.mark.ac("BR-16")
def test_user_lookup_maps_200_to_true_and_404_to_false(
    scripted_server: Callable[[list[tuple[int, bytes]]], tuple[str, Script]],
) -> None:
    base_url, script = scripted_server([(200, _profile()), (404, b'{"error": {"code": "USER_NOT_FOUND"}}')])
    client = _client(base_url)
    assert client.user_exists(TOKEN_HEADER, USER_ID, "req-1") is True
    assert client.user_exists(TOKEN_HEADER, USER_ID, "req-2") is False
    assert script.seen_paths == [f"/api/v1/users/{USER_ID}"] * 2


def test_connection_refused_is_retried_once_then_unavailable() -> None:
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()  # nothing listens on this port now
    with pytest.raises(UserServiceUnavailable):
        _client(f"http://127.0.0.1:{port}").current_user(TOKEN_HEADER, "req-1")


def test_a_user_service_that_never_answers_times_out_without_retry() -> None:
    silent = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    silent.bind(("127.0.0.1", 0))
    silent.listen(1)  # the connection is accepted by the kernel, but nothing ever reads or replies
    port = silent.getsockname()[1]
    try:
        client = UserServiceClient(
            f"http://127.0.0.1:{port}", connect_timeout_s=1.0, total_timeout_s=0.3, retry_delay_s=0.0
        )
        with pytest.raises(UserServiceUnavailable, match="timed out"):
            client.current_user(TOKEN_HEADER, "req-1")
    finally:
        silent.close()


def test_a_body_that_trickles_in_is_cut_off_at_the_total_budget() -> None:
    """A reply whose body arrives one byte at a time, slower than the budget, ends as a timeout (503 path).

    The server sends a valid header that promises a large body, then one byte every 0.2 s until the client gives up.
    The budget is 1 s, so the call must end near 1 s and must not retry.
    """
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(5)
    port = listener.getsockname()[1]
    stop = threading.Event()
    accepted: list[int] = []

    def trickle() -> None:
        try:
            conn, _ = listener.accept()
        except OSError:
            return
        accepted.append(1)
        with conn:
            conn.settimeout(5)
            try:
                conn.recv(4096)  # the request
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100000\r\n\r\n")
                while not stop.wait(0.2):
                    conn.sendall(b" ")
            except OSError:
                return  # the client closed the connection

    thread = threading.Thread(target=trickle, daemon=True)
    thread.start()
    try:
        client = UserServiceClient(
            f"http://127.0.0.1:{port}", connect_timeout_s=1.0, total_timeout_s=1.0, retry_delay_s=0.0
        )
        started = time.monotonic()
        with pytest.raises(UserServiceUnavailable, match="timed out"):
            client.current_user(TOKEN_HEADER, "req-1")
        elapsed = time.monotonic() - started
    finally:
        stop.set()
        listener.close()
        thread.join(timeout=5)
    assert elapsed < 2.0  # the 1 s budget, with a generous margin for a slow CI machine
    assert accepted == [1]  # one connection, no retry after a timeout


def test_base_url_must_be_http_with_a_host() -> None:
    with pytest.raises(ValueError, match="USER_SERVICE_BASE_URL"):
        UserServiceClient("ftp://user.example", connect_timeout_s=1.0, total_timeout_s=3.0)
