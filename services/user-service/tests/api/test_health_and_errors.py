"""Health endpoint, the common error body, request IDs, unmatched requests and HEAD/OPTIONS.

Covers overview 3.1 and 3.5, the OpenAPI Error schema, and design 5.8 (reserved segment "me", unmatched
requests). Responses are checked on a live server (Waitress, as in production).
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

import pytest
from flask import Flask

from app.config import Settings
from app.factory import create_application
from tests.conftest import FakeClock
from tests.support import ApiClient, raw_exchange, running_server, user_payload

UNKNOWN_ID = "00000000-0000-4000-8000-000000000000"


def _raw_response(api: ApiClient, request_line: str, extra_headers: str = "") -> tuple[bytes, dict[str, str], bytes]:
    """Send a raw request and split the response into (status line, lower-case headers, body)."""
    payload = f"{request_line}\r\nHost: test\r\n{extra_headers}\r\n".encode("ascii")
    raw = raw_exchange(api.host, api.port, payload)
    head, separator, body = raw.partition(b"\r\n\r\n")
    assert separator, raw
    lines = head.decode("iso-8859-1").split("\r\n")
    headers = {line.split(":", 1)[0].strip().lower(): line.split(":", 1)[1].strip() for line in lines[1:]}
    return lines[0].encode("iso-8859-1"), headers, body


def _assert_common_error(api: ApiClient, request_line: str, status: int, code: str) -> dict[str, str]:
    status_line, headers, body = _raw_response(api, request_line)
    assert status_line.split(b" ", 2)[1] == str(status).encode("ascii"), status_line
    assert headers["content-type"] == "application/json; charset=utf-8"
    assert "x-request-id" in headers
    parsed: dict[str, Any] = json.loads(body.decode("utf-8"))
    assert set(parsed) == {"error"}
    assert parsed["error"]["code"] == code
    assert parsed["error"]["requestId"] == headers["x-request-id"]
    return headers


@pytest.mark.ac("overview 3.1")
def test_health_is_public_and_returns_ok(api: ApiClient) -> None:
    response = api.get("/api/v1/health")
    assert response.status == 200
    assert response.json == {"status": "ok"}
    assert response.headers["content-type"] == "application/json; charset=utf-8"


@pytest.mark.ac("overview 3.5")
def test_error_body_has_code_message_and_request_id(api: ApiClient) -> None:
    response = api.get("/api/v1/users/me")
    assert response.status == 401
    assert set(response.json) == {"error"}
    error = response.json["error"]
    assert error["code"] == "AUTHENTICATION_REQUIRED"
    assert isinstance(error["message"], str) and error["message"]
    assert error["requestId"] == response.headers["x-request-id"]


@pytest.mark.ac("overview 3.5")
def test_client_request_id_is_echoed_and_malformed_one_is_replaced(api: ApiClient) -> None:
    echoed = api.get("/api/v1/users/me", headers={"X-Request-ID": "trace-123"})
    assert echoed.headers["x-request-id"] == "trace-123"
    assert echoed.json["error"]["requestId"] == "trace-123"
    replaced = api.get("/api/v1/users/me", headers={"X-Request-ID": "bad id with spaces"})
    assert replaced.headers["x-request-id"] != "bad id with spaces"


# ----- unmatched requests: 404 and 405 with the common body (design 5.8) -----


@pytest.mark.ac("ADR-0001", "overview 3.5")
def test_unknown_path_is_404_not_found_with_error_body(api: ApiClient) -> None:
    response = api.get("/api/v1/unknown")
    assert response.status == 404
    assert response.error_code == "NOT_FOUND"
    assert response.json["error"]["requestId"] == response.headers["x-request-id"]


@pytest.mark.ac("ADR-0001")
def test_wrong_method_is_405_with_allow_header_for_health(api: ApiClient) -> None:
    response = api.call("DELETE", "/api/v1/health")
    assert response.status == 405
    assert response.error_code == "METHOD_NOT_ALLOWED"
    assert response.headers["allow"] == "GET, HEAD"


@pytest.mark.ac("ADR-0001", "overview 3.5")
def test_post_to_health_is_405_and_allows_get_and_head(api: ApiClient) -> None:
    response = api.post("/api/v1/health", body={})
    assert response.status == 405
    assert response.headers["allow"] == "GET, HEAD"
    assert response.headers["x-request-id"] == response.json["error"]["requestId"]


@pytest.mark.ac("ADR-0001")
def test_allow_header_is_per_path_for_parameterised_routes(api: ApiClient) -> None:
    response = api.post(f"/api/v1/users/{UNKNOWN_ID}", body={})
    assert response.status == 405
    # DELETE was added to this path by the approved contract 1.1.0 (ADR-0011); it was "GET, HEAD, PATCH" before.
    assert response.headers["allow"] == "DELETE, GET, HEAD, PATCH"


@pytest.mark.ac("design 5.6", "design 5.8")
@pytest.mark.parametrize("method", ["PATCH", "PUT", "POST", "DELETE"])
def test_me_is_reserved_and_only_get_and_head_are_allowed_on_it(api: ApiClient, method: str) -> None:
    response = api.call(method, "/api/v1/users/me", body={} if method != "DELETE" else None)
    assert response.status == 405
    assert response.error_code == "METHOD_NOT_ALLOWED"
    assert response.headers["allow"] == "GET, HEAD"


@pytest.mark.ac("design 5.8")
@pytest.mark.parametrize("method", ["GET", "PUT", "PATCH", "DELETE", "POST"])
def test_me_password_path_does_not_exist(api: ApiClient, method: str) -> None:
    response = api.call(method, "/api/v1/users/me/password", body={} if method != "GET" else None)
    assert response.status == 404
    assert response.error_code == "NOT_FOUND"


@pytest.mark.ac("ADR-0001")
def test_unsupported_content_type_on_a_body_endpoint_is_415(api: ApiClient) -> None:
    response = api.post("/api/v1/users", raw=b"email=a", content_type="text/plain")
    assert response.status == 415
    assert response.error_code == "UNSUPPORTED_MEDIA_TYPE"


@pytest.mark.ac("overview 3.2")
def test_missing_content_type_on_body_endpoint_is_415(api: ApiClient) -> None:
    response = api.post("/api/v1/sessions", raw=b"{}", content_type=None)
    assert response.status == 415


@pytest.mark.ac("AC-2", "overview 3.4")
def test_malformed_json_is_400_validation_failed(api: ApiClient) -> None:
    response = api.post("/api/v1/users", raw=b"{not json")
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"


# ----- HEAD and OPTIONS (overview 3.5; design 5.8; OpenAPI description) -----


@pytest.mark.ac("design 5.8")
def test_head_on_a_get_operation_returns_the_status_and_headers_with_no_body(api: ApiClient) -> None:
    status_line, headers, body = _raw_response(api, "HEAD /api/v1/health HTTP/1.1")
    assert status_line.split(b" ", 2)[1] == b"200"
    assert headers["content-type"] == "application/json; charset=utf-8"
    assert "x-request-id" in headers
    assert body == b""


@pytest.mark.ac("design 5.8", "overview 3.5")
def test_head_error_response_has_the_status_and_request_id_and_no_body(api: ApiClient) -> None:
    status_line, headers, body = _raw_response(api, "HEAD /api/v1/users/me HTTP/1.1")
    assert status_line.split(b" ", 2)[1] == b"401"
    assert "x-request-id" in headers
    assert body == b""


@pytest.mark.ac("design 5.8", "overview 3.5")
def test_head_on_an_unknown_path_is_404_with_no_body(api: ApiClient) -> None:
    status_line, headers, body = _raw_response(api, "HEAD /api/v1/nothing HTTP/1.1")
    assert status_line.split(b" ", 2)[1] == b"404"
    assert "x-request-id" in headers
    assert body == b""


@pytest.mark.ac("design 5.8", "overview 3.5")
def test_head_on_a_post_only_path_is_405_with_allow_and_no_body(api: ApiClient) -> None:
    status_line, headers, body = _raw_response(api, "HEAD /api/v1/sessions HTTP/1.1")
    assert status_line.split(b" ", 2)[1] == b"405"
    assert headers["allow"] == "POST"
    assert body == b""


@pytest.mark.ac("design 5.8", "overview 3.5")
@pytest.mark.parametrize(
    ("request_line", "status", "allow"),
    [
        ("OPTIONS /api/v1/users/me HTTP/1.1", 405, "GET, HEAD"),
        ("OPTIONS /api/v1/health HTTP/1.1", 405, "GET, HEAD"),
        ("OPTIONS /api/v1/sessions HTTP/1.1", 405, "POST"),
    ],
)
def test_options_is_405_with_the_common_error_body(api: ApiClient, request_line: str, status: int, allow: str) -> None:
    headers = _assert_common_error(api, request_line, status, "METHOD_NOT_ALLOWED")
    assert headers["allow"] == allow


@pytest.mark.ac("ADR-0001", "overview 3.5")
@pytest.mark.parametrize(
    ("request_line", "status", "code"),
    [
        ("BREW /api/v1/health HTTP/1.1", 405, "METHOD_NOT_ALLOWED"),
        ("TRACE /api/v1/users/me HTTP/1.1", 405, "METHOD_NOT_ALLOWED"),
        ("PROPFIND /api/v1/nothing HTTP/1.1", 404, "NOT_FOUND"),
    ],
)
def test_unknown_methods_get_the_common_error_body(api: ApiClient, request_line: str, status: int, code: str) -> None:
    _assert_common_error(api, request_line, status, code)


@pytest.mark.ac("overview 3.5")
def test_malformed_request_line_is_refused_by_the_server_with_400(api: ApiClient) -> None:
    # Waitress answers protocol-level errors itself, in plain text (ADR-0005, accepted limitation).
    raw = raw_exchange(api.host, api.port, b"NONSENSE\r\n\r\n")
    assert raw.split(b" ", 2)[1] == b"400"


# ----- framework-level 500 and database busy (design 4 rule 7) -----


@pytest.mark.ac("overview 3.5")
def test_unexpected_error_is_500_with_the_common_body_and_no_internal_text(application: Flask) -> None:
    def boom() -> str:
        raise RuntimeError("internal detail that must not leak")

    application.add_url_rule("/api/v1/boom", endpoint="boom", view_func=boom, methods=["GET"])
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        response = api.get("/api/v1/boom", headers={"X-Request-ID": "trace-500"})
    assert response.status == 500
    assert response.error_code == "INTERNAL_ERROR"
    assert response.headers["x-request-id"] == "trace-500"
    assert response.json["error"]["requestId"] == "trace-500"
    assert "internal detail" not in response.raw.decode("utf-8")


@pytest.mark.ac("overview 3.7", "ADR-0001")
def test_database_lock_beyond_busy_timeout_returns_503(settings: Settings, clock: FakeClock) -> None:
    """Design section 4, rule 7: busy timeout exceeded gives 503 SERVICE_UNAVAILABLE and no partial write."""
    short = Settings(**{**settings.__dict__, "sqlite_busy_timeout_ms": 100})
    application = create_application(short, clock)
    holder = sqlite3.connect(short.db_path, isolation_level=None, timeout=0.1)
    try:
        with running_server(application) as server:
            holder.execute("BEGIN IMMEDIATE")
            client = ApiClient("127.0.0.1", server.effective_port)
            response = client.post("/api/v1/users", body=user_payload())
            holder.execute("ROLLBACK")
    finally:
        holder.close()
    assert response.status == 503
    assert response.error_code == "SERVICE_UNAVAILABLE"
    check = sqlite3.connect(short.db_path)
    try:
        assert check.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1  # seed admin only
    finally:
        check.close()
