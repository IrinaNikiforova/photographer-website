"""Request size, Content-Length, chunked bodies and connection timeouts (overview 3.2; ADR-0001, ADR-0005).

Timeouts come from Waitress configuration (channel_timeout, cleanup_interval). The tests pass short values for
their own server; the production values are in app/server.py and are not changed for tests.
"""

from __future__ import annotations

import json
import socket
import time

import pytest
from flask import Flask

from app.web import MAX_BODY_BYTES
from tests.support import ApiClient, raw_exchange, running_server, user_payload


@pytest.mark.ac("overview 3.2")
def test_body_of_64_KiB_plus_one_byte_is_400_in_the_common_error_format(api: ApiClient) -> None:
    response = api.post("/api/v1/users", raw=b"x" * (MAX_BODY_BYTES + 1))
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.json["error"]["message"] == "The request body is too large."
    assert response.json["error"]["requestId"] == response.headers["x-request-id"]


@pytest.mark.ac("overview 3.2")
def test_body_of_exactly_64_KiB_is_read_and_not_refused_as_too_large(api: ApiClient) -> None:
    response = api.post("/api/v1/users", raw=b"x" * MAX_BODY_BYTES)
    assert response.status == 400
    assert response.json["error"]["message"] != "The request body is too large."


@pytest.mark.ac("overview 3.2")
def test_a_body_above_the_server_limit_is_refused_by_the_server(api: ApiClient) -> None:
    # Waitress decides from the Content-Length header alone (app/server.py limit) and answers before the
    # application runs. It sends plain text and closes, so only the headers are sent here.
    raw = raw_exchange(
        api.host,
        api.port,
        b"POST /api/v1/users HTTP/1.1\r\nHost: test\r\nContent-Type: application/json\r\n"
        b"Content-Length: 2097152\r\n\r\n",
    )
    assert raw.split(b" ", 2)[1] == b"413", raw[:80]


@pytest.mark.ac("ADR-0001", "overview 3.2")
def test_chunked_json_body_is_decoded_and_accepted(api: ApiClient) -> None:
    body = b'{"email":"admin@gmail.com","password":"admin!1"}'
    payload = (
        b"POST /api/v1/sessions HTTP/1.1\r\nHost: test\r\nContent-Type: application/json\r\n"
        b"Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n"
        + f"{len(body):x}\r\n".encode("ascii")
        + body
        + b"\r\n0\r\n\r\n"
    )
    raw = raw_exchange(api.host, api.port, payload)
    assert raw.split(b" ", 2)[1] == b"200", raw[:200]
    token_body = json.loads(raw.partition(b"\r\n\r\n")[2].decode("utf-8"))
    assert token_body["tokenType"] == "Bearer"


@pytest.mark.ac("ADR-0001", "overview 3.2")
def test_stalled_request_body_is_closed_by_the_server_within_the_timeout(application: Flask) -> None:
    """The client promises 100 body bytes, sends 8 and waits. Waitress must close the idle connection."""
    payload = (
        b"POST /api/v1/sessions HTTP/1.1\r\nHost: test\r\nContent-Type: application/json\r\n"
        b"Content-Length: 100\r\n\r\n"
        b'{"email"'
    )
    with (
        running_server(application, channel_timeout=1, cleanup_interval=1) as server,
        socket.create_connection(("127.0.0.1", server.effective_port), timeout=10) as sock,
    ):
        sock.sendall(payload)
        started = time.monotonic()
        received = sock.recv(65536)  # b"" once the server closes; a socket timeout here would raise
        elapsed = time.monotonic() - started
    assert received == b""
    assert elapsed < 10


@pytest.mark.ac("overview 3.2")
def test_a_stalled_client_does_not_prevent_other_requests(application: Flask) -> None:
    with running_server(application, channel_timeout=1, cleanup_interval=1) as server:
        host, port = "127.0.0.1", server.effective_port
        stalled = socket.create_connection((host, port), timeout=10)
        try:
            stalled.sendall(b"POST /api/v1/sessions HTTP/1.1\r\nHost: test\r\nContent-Length: 50\r\n\r\n")
            response = ApiClient(host, port).get("/api/v1/health")
            assert response.status == 200
        finally:
            stalled.close()


@pytest.mark.ac("overview 3.2")
@pytest.mark.parametrize("length", ["+2", "-1", "2 2", "0x2", "2.0", "1e3"])
def test_content_length_must_be_ascii_digits(api: ApiClient, length: str) -> None:
    """Waitress validates Content-Length (digits only) and refuses anything else with 400 before the application."""
    raw = raw_exchange(
        api.host,
        api.port,
        (
            "POST /api/v1/sessions HTTP/1.1\r\nHost: test\r\nContent-Type: application/json\r\n"
            f"Content-Length: {length}\r\n\r\n"
        ).encode("ascii"),
    )
    assert raw.split(b" ", 2)[1] == b"400", raw[:80]
    assert b"VALIDATION_FAILED" not in raw  # the application did not run


@pytest.mark.ac("overview 3.2")
def test_duplicate_content_length_headers_are_refused(api: ApiClient) -> None:
    raw = raw_exchange(
        api.host,
        api.port,
        (
            "POST /api/v1/sessions HTTP/1.1\r\nHost: test\r\nContent-Type: application/json\r\n"
            "Content-Length: 2\r\nContent-Length: 2\r\n\r\n{}"
        ).encode("ascii"),
    )
    assert raw.split(b" ", 2)[1] == b"400", raw[:80]


@pytest.mark.ac("overview 3.2")
def test_valid_user_payload_is_created_through_the_live_server(api: ApiClient) -> None:
    response = api.post("/api/v1/users", body=user_payload(email="limits@example.com"))
    assert response.status == 201
