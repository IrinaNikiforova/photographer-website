"""The HTTP contract and the failure paths of the service: overview 3.1 to 3.7, ADR-0005, ADR-0008, OpenAPI Error body.

Covers the error body and status codes of unmatched requests, the body rules, malformed identifiers, the token
validation outcomes (overview section 4), timeouts and retry (section 3.7), and the start-up dependencies.
"""

from __future__ import annotations

import dataclasses
import http.client
import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from app.config import Settings
from app.factory import build_runtime
from app.media import MAX_ENCODED_CHARS
from app.server import MAX_REQUEST_BODY_BYTES
from app.web import MAX_BODY_BYTES
from tests.fake_user_service import FakeAccount, FakeUserService
from tests.images import build_jpeg
from tests.support import ApiClient, FakeClock, b64, free_closed_port, photo_count, running_server, stored_files

UNKNOWN_ID = "00000000-0000-4000-8000-000000000000"
ME = "/api/v1/users/me"


@contextmanager
def _live_api(settings: Settings, clock: FakeClock, **changes: Any) -> Iterator[ApiClient]:
    """A live server built with changed settings (other timeouts, another user-service address)."""
    runtime = build_runtime(dataclasses.replace(settings, **changes), clock)
    try:
        with running_server(runtime.app) as server:
            yield ApiClient("127.0.0.1", int(server.effective_port))
    finally:
        runtime.workers.close()


@pytest.mark.ac("AC-3")
def test_health_is_public_and_makes_no_call_to_user_service(api: ApiClient, user_service: FakeUserService) -> None:
    response = api.get("/api/v1/health")

    assert response.status == 200
    assert response.json == {"status": "ok"}
    assert response.headers["content-type"] == "application/json; charset=utf-8"
    assert user_service.calls == []


@pytest.mark.ac("ADR-0005", "overview 3.5")
def test_unknown_path_is_404_not_found_with_the_error_body(api: ApiClient) -> None:
    response = api.get("/api/v1/unknown")

    assert response.status == 404
    assert response.error_code == "NOT_FOUND"
    assert response.json["error"]["requestId"] == response.headers["x-request-id"]


@pytest.mark.ac("ADR-0005", "overview 3.5")
@pytest.mark.parametrize(
    ("method", "path", "allow"),
    [
        ("GET", "/api/v1/photos/00000000-0000-4000-8000-000000000000/likes/me", "DELETE, PUT"),
        ("DELETE", "/api/v1/photos", "GET, HEAD, POST"),
        ("OPTIONS", "/api/v1/photos", "GET, HEAD, POST"),
        ("POST", "/api/v1/health", "GET, HEAD"),
    ],
)
def test_undefined_method_is_405_with_an_allow_header_and_the_error_body(
    api: ApiClient, method: str, path: str, allow: str
) -> None:
    response = api.call(method, path)

    assert response.status == 405
    assert response.headers["allow"] == allow
    assert response.error_code == "METHOD_NOT_ALLOWED"


@pytest.mark.ac("ADR-0005")
def test_head_is_answered_for_get_routes(api: ApiClient) -> None:
    response = api.call("HEAD", "/api/v1/health")
    assert response.status == 200
    assert response.raw == b""


@pytest.mark.ac("overview 3.5")
def test_client_request_id_is_echoed_and_a_malformed_one_is_replaced(api: ApiClient) -> None:
    echoed = api.get("/api/v1/unknown", headers={"X-Request-ID": "trace-123"})
    replaced = api.get("/api/v1/unknown", headers={"X-Request-ID": "bad id with spaces"})

    assert echoed.headers["x-request-id"] == "trace-123"
    assert echoed.json["error"]["requestId"] == "trace-123"
    assert replaced.headers["x-request-id"] != "bad id with spaces"


@pytest.mark.ac("ADR-0001")
def test_body_endpoints_refuse_a_content_type_other_than_json_before_authentication(api: ApiClient) -> None:
    response = api.post("/api/v1/photos", raw=b"name=x", content_type="text/plain")

    assert response.status == 415
    assert response.error_code == "UNSUPPORTED_MEDIA_TYPE"


@pytest.mark.ac("ADR-0001")
def test_malformed_json_and_a_json_array_are_validation_errors(api: ApiClient, admin: FakeAccount) -> None:
    malformed = api.post("/api/v1/photos", raw=b"{not json", token=admin.token)
    array = api.post("/api/v1/photos", raw=b"[1, 2]", token=admin.token)

    assert malformed.status == 400
    assert malformed.error_code == "VALIDATION_FAILED"
    assert array.status == 400
    assert [(d["field"], d["code"]) for d in array.error_details] == [("body", "INVALID")]


@pytest.mark.ac("BR-11", "overview 3.2")
def test_request_body_over_the_application_limit_is_a_400_with_file_too_large(
    api: ApiClient, admin: FakeAccount
) -> None:
    oversized = b'{"name": "x", "contentBase64": "' + b"A" * 14_000_000 + b'"}'

    response = api.post("/api/v1/photos", raw=oversized, token=admin.token)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.error_details[0]["code"] == "FILE_TOO_LARGE"


@pytest.mark.ac("BR-11", "ADR-0005", "overview 3.5")
def test_oversized_body_through_waitress_gets_the_json_file_too_large_error_and_no_plain_text_413(
    api: ApiClient, admin: FakeAccount
) -> None:
    """Through the real Waitress server: a body just above the application limit is answered by Flask, not Waitress."""
    body_size = MAX_BODY_BYTES + 1
    prefix = b'{"name": "x", "contentBase64": "'
    suffix = b'"}'
    oversized = prefix + b"A" * (body_size - len(prefix) - len(suffix)) + suffix
    assert len(oversized) == body_size

    response = api.post("/api/v1/photos", raw=oversized, token=admin.token)

    assert response.status == 400
    assert response.headers["content-type"] == "application/json; charset=utf-8"
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [("contentBase64", "FILE_TOO_LARGE")]
    assert b"Request Entity Too Large" not in response.raw
    body = json.loads(response.raw)
    assert set(body["error"]) == {"code", "message", "requestId", "details"}
    assert body["error"]["requestId"] == response.headers["x-request-id"]


@pytest.mark.ac("AC-29", "BR-27")
def test_body_at_the_waitress_ceiling_gets_waitress_plain_text_413_known_gap(api: ApiClient) -> None:
    """Documented gap (owner decision 2026-12-10): at or above MAX_REQUEST_BODY_BYTES, Waitress answers before Flask.

    Only the headers are sent. Waitress refuses on Content-Length alone (waitress 3.0.2, parser.py), so no 16 MiB body
    is transmitted. The client may read Waitress's 413 or see the connection closed; in either case no application
    JSON error body is returned. This test pins the known gap; it is not a contract guarantee.
    """
    connection = http.client.HTTPConnection(api.host, api.port, timeout=30)
    disconnected = False
    try:
        connection.putrequest("POST", "/api/v1/photos")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(MAX_REQUEST_BODY_BYTES))
        connection.endheaders()
        try:
            response = connection.getresponse()
            status = response.status
            content_type = response.getheader("Content-Type", "")
            raw = response.read()
        except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError):
            disconnected = True  # the connection was closed without a response: allowed by the known-gap decision
    finally:
        connection.close()

    if disconnected:
        # The server must still be up after the dropped connection: a fresh connection gets a normal answer.
        health = api.get("/api/v1/health")
        assert health.status == 200
        return

    assert status == 413
    assert not content_type.startswith("application/json")
    assert b'"error"' not in raw


@pytest.mark.ac("ADR-0001")
def test_unknown_fields_in_a_request_body_are_ignored(api: ApiClient, admin: FakeAccount, member: FakeAccount) -> None:
    response = api.post(
        "/api/v1/photos",
        body={
            "name": "Ignored extras",
            "contentBase64": b64(build_jpeg()),
            "uploadedByUserId": member.id,
            "caption": "not a field",
        },
        token=admin.token,
    )

    assert response.status == 201
    assert response.json["uploadedByUserId"] == admin.id
    assert "caption" not in response.json


@pytest.mark.ac("AC-3", "overview 4")
def test_request_without_a_token_is_401_and_makes_no_call_to_user_service(
    api: ApiClient, user_service: FakeUserService
) -> None:
    response = api.get("/api/v1/photos")

    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_REQUIRED"
    assert user_service.calls == []


@pytest.mark.ac("overview 4")
def test_a_header_that_is_not_a_bearer_credential_is_401_without_a_call(
    api: ApiClient, user_service: FakeUserService
) -> None:
    response = api.get("/api/v1/photos", headers={"Authorization": "Basic dXNlcjpwYXNz"})

    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert user_service.calls == []


@pytest.mark.ac("AC-11", "overview 4")
def test_unknown_token_is_401_and_the_token_is_not_echoed(api: ApiClient, user_service: FakeUserService) -> None:
    response = api.get("/api/v1/photos", token="not-a-known-token")

    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert b"not-a-known-token" not in response.raw
    assert user_service.paths_called(ME) == 1


@pytest.mark.ac("overview 4")
def test_token_is_validated_on_every_request_and_never_cached(
    api: ApiClient, member: FakeAccount, user_service: FakeUserService
) -> None:
    assert api.get("/api/v1/photos", token=member.token).status == 200
    user_service.set_status(member, "BLOCKED")

    assert api.get("/api/v1/photos", token=member.token).status == 401
    assert user_service.paths_called(ME) == 2


@pytest.mark.ac("overview 4")
def test_account_that_is_not_active_in_a_200_answer_is_refused(
    api: ApiClient, member: FakeAccount, user_service: FakeUserService
) -> None:
    user_service.set_status(member, "BLOCKED")
    user_service.me_reports_blocked_as_active = True

    response = api.get("/api/v1/photos", token=member.token)

    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"


@pytest.mark.ac("overview 3.7")
def test_user_service_5xx_is_503_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, user_service: FakeUserService, settings: Settings
) -> None:
    user_service.always_unavailable = True

    response = api.post("/api/v1/photos", body={"name": "x", "contentBase64": b64(build_jpeg())}, token=admin.token)

    assert response.status == 503
    assert response.error_code == "SERVICE_UNAVAILABLE"
    assert photo_count(settings.db_path) == 0
    assert stored_files(settings.storage_dir) == set()


@pytest.mark.ac("overview 3.7")
def test_a_single_5xx_from_user_service_is_retried_once_and_the_request_succeeds(
    api: ApiClient, member: FakeAccount, user_service: FakeUserService
) -> None:
    user_service.fail_next = 1

    response = api.get("/api/v1/photos", token=member.token)

    assert response.status == 200
    assert user_service.paths_called(ME) == 2


@pytest.mark.ac("overview 3.7", "AC-13")
def test_selection_check_that_fails_is_503_and_nothing_is_stored(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, user_service: FakeUserService, settings: Settings
) -> None:
    user_service.lookup_unavailable = True

    response = api.post(
        "/api/v1/photos",
        body={"name": "x", "contentBase64": b64(build_jpeg()), "selectedUserId": member.id},
        token=admin.token,
    )

    assert response.status == 503
    assert photo_count(settings.db_path) == 0
    assert stored_files(settings.storage_dir) == set()


@pytest.mark.ac("overview 3.7")
def test_user_service_that_hangs_is_503_within_the_total_timeout(
    settings: Settings, clock: FakeClock, member: FakeAccount, user_service: FakeUserService
) -> None:
    user_service.hang = True
    with _live_api(settings, clock, user_service_connect_timeout_s=0.3, user_service_timeout_s=0.3) as api:
        response = api.get("/api/v1/photos", token=member.token)

    assert response.status == 503
    assert response.error_code == "SERVICE_UNAVAILABLE"
    assert user_service.paths_called(ME) == 1


@pytest.mark.ac("overview 3.7")
def test_user_service_that_refuses_connections_is_503(
    settings: Settings, clock: FakeClock, member: FakeAccount
) -> None:
    unreachable = f"http://127.0.0.1:{free_closed_port()}"
    with _live_api(settings, clock, user_service_base_url=unreachable) as api:
        response = api.get("/api/v1/photos", token=member.token)

    assert response.status == 503
    assert response.error_code == "SERVICE_UNAVAILABLE"


@pytest.mark.ac("BR-12")
def test_empty_update_body_is_no_updatable_field_on_body(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)

    response = api.patch(f"/api/v1/photos/{photo['id']}", body={}, token=admin.token)

    assert response.status == 400
    assert [(d["field"], d["code"]) for d in response.error_details] == [("body", "NO_UPDATABLE_FIELD")]


@pytest.mark.ac("AC-7", "overview 3.5")
@pytest.mark.parametrize("token_role", ["admin", "member"])
def test_malformed_photo_id_is_404_for_every_role_after_authentication(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, token_role: str
) -> None:
    token = admin.token if token_role == "admin" else member.token
    response = api.get("/api/v1/photos/not-a-uuid", token=token)

    assert response.status == 404
    assert response.error_code == "PHOTO_NOT_FOUND"


@pytest.mark.ac("AC-7", "AC-18")
def test_well_formed_unknown_photo_is_404_for_an_admin_and_403_for_a_user(
    api: ApiClient, admin: FakeAccount, member: FakeAccount
) -> None:
    assert api.get(f"/api/v1/photos/{UNKNOWN_ID}", token=admin.token).error_code == "PHOTO_NOT_FOUND"
    assert api.get(f"/api/v1/photos/{UNKNOWN_ID}", token=member.token).status == 403


@pytest.mark.ac("AC-17")
def test_photo_likes_list_needs_a_well_formed_user_id(api: ApiClient, admin: FakeAccount) -> None:
    missing = api.get("/api/v1/photo-likes", token=admin.token)
    malformed = api.get("/api/v1/photo-likes?userId=nobody", token=admin.token)

    assert missing.status == 400
    assert [(d["field"], d["code"]) for d in missing.error_details] == [("userId", "REQUIRED")]
    assert malformed.status == 400
    assert [(d["field"], d["code"]) for d in malformed.error_details] == [("userId", "INVALID")]


@pytest.mark.ac("overview 3.5")
def test_internal_error_has_the_error_body_and_no_internal_details(
    api: ApiClient, admin: FakeAccount, member: FakeAccount, make_photo: Any, settings: Settings
) -> None:
    photo = make_photo(admin, build_jpeg(), selected=member)
    for name in stored_files(settings.storage_dir):
        (Path(settings.storage_dir) / name).unlink()

    response = api.get(f"/api/v1/photos/{photo['id']}/content", token=member.token)

    assert response.status == 500
    assert response.error_code == "INTERNAL_ERROR"
    assert b"Traceback" not in response.raw
    assert b"FileNotFoundError" not in response.raw
    assert json.loads(response.raw)["error"]["requestId"] == response.headers["x-request-id"]


@pytest.mark.ac("ADR-0003", "overview 3.5")
def test_logs_of_an_upload_and_a_token_checked_request_hold_no_token_base64_text_or_photo_name(
    api: ApiClient, admin: FakeAccount, caplog: pytest.LogCaptureFixture
) -> None:
    """Design section 6: log the request ID, route, status and duration only. Never the token, the file or its name."""
    content = b64(build_jpeg())
    name = "Canary name QZ-7731"
    caplog.set_level(logging.DEBUG)

    created = api.post("/api/v1/photos", body={"name": name, "contentBase64": content}, token=admin.token)
    listed = api.get("/api/v1/photos", token=admin.token)

    assert created.status == 201
    assert listed.status == 200
    logged = caplog.text
    assert "request_id=" in logged  # the request log is captured, so the absence checks below are meaningful
    assert admin.token not in logged
    assert content not in logged
    assert content[len(content) // 2 : len(content) // 2 + 64] not in logged
    assert name not in logged


REFUSED_CANARY = "Canary refused QZ-7732"


@pytest.mark.ac("ADR-0003", "AC-12", "AC-23", "BR-11", "BR-22")
@pytest.mark.parametrize(
    ("request_kwargs", "expected"),
    [
        pytest.param(
            {"raw": ('{"name": "' + REFUSED_CANARY + '\\n", "contentBase64": "QUJD"}').encode("utf-8")},
            ("name", "INVALID"),
            id="name-with-control-character",
        ),
        pytest.param(
            {"body": {"name": REFUSED_CANARY, "contentBase64": "A" * (MAX_ENCODED_CHARS + 1)}},
            ("contentBase64", "FILE_TOO_LARGE"),
            id="file-too-large",
        ),
    ],
)
def test_logs_of_a_refused_upload_hold_no_photo_name_or_file_text(
    api: ApiClient,
    admin: FakeAccount,
    settings: Any,
    caplog: pytest.LogCaptureFixture,
    request_kwargs: dict[str, Any],
    expected: tuple[str, str],
) -> None:
    """Design section 6: a refused upload is logged without its name or file text, like an accepted one."""
    caplog.set_level(logging.DEBUG)

    response = api.post("/api/v1/photos", token=admin.token, **request_kwargs)

    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert [(d["field"], d["code"]) for d in response.error_details] == [expected]
    assert photo_count(settings.db_path) == 0
    logged = caplog.text
    assert "request_id=" in logged  # the refused request is logged, so the absence check below is meaningful
    assert REFUSED_CANARY not in logged
