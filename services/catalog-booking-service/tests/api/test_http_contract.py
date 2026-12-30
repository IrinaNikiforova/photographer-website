"""HTTP-level contract tests: error body, status codes for framework errors, headers, authentication failures and
user-service outages (overview sections 3.4, 3.5, 3.7 and 4; api-conventions skill).
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from flask.testing import FlaskClient

from tests.support import Actor, FakeUserDirectory, package_body

ERROR_KEYS = {"code", "message", "requestId"}


def _assert_error_body(response: Any, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status
    assert response.headers["Content-Type"].startswith("application/json")
    error = response.get_json()["error"]
    assert error["code"] == code
    assert set(error) <= ERROR_KEYS | {"details"}
    assert error["requestId"]
    return dict(error)


def test_unknown_path_is_404_with_the_error_body(client: FlaskClient) -> None:
    _assert_error_body(client.get("/api/v1/unknown"), 404, "NOT_FOUND")


def test_path_with_an_extra_segment_is_404(client: FlaskClient, admin: Actor) -> None:
    _assert_error_body(client.get("/api/v1/packages/x/y/z", headers=admin.headers), 404, "NOT_FOUND")


def test_wrong_method_is_405_with_an_allow_header(client: FlaskClient) -> None:
    response = client.put("/api/v1/packages", json={})
    _assert_error_body(response, 405, "METHOD_NOT_ALLOWED")
    assert set(response.headers["Allow"].split(", ")) == {"GET", "HEAD", "POST"}


def test_options_is_not_part_of_the_contract(client: FlaskClient) -> None:
    response = client.options("/api/v1/packages")
    _assert_error_body(response, 405, "METHOD_NOT_ALLOWED")


def test_head_is_answered_for_get_routes_without_a_body(client: FlaskClient) -> None:
    response = client.head("/api/v1/health")
    assert response.status_code == 200
    assert response.data == b""


def test_health_is_served_without_calling_user_service(client: FlaskClient, directory: FakeUserDirectory) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}
    assert directory.me_calls == []


def test_write_with_a_non_json_content_type_is_415(client: FlaskClient, admin: Actor) -> None:
    response = client.post(
        "/api/v1/packages",
        data="name=x",
        content_type="text/plain",
        headers=admin.headers,
    )
    _assert_error_body(response, 415, "UNSUPPORTED_MEDIA_TYPE")


def test_malformed_json_is_400_with_a_body_detail(client: FlaskClient, admin: Actor) -> None:
    response = client.post("/api/v1/packages", data="{not json", content_type="application/json", headers=admin.headers)
    error = _assert_error_body(response, 400, "VALIDATION_FAILED")
    assert error["details"] == [{"field": "body", "code": "INVALID", "message": "The body is not valid JSON."}]


@pytest.mark.parametrize("payload", ["[1, 2]", '"text"', "null", "NaN"])
def test_json_that_is_not_an_object_is_400(client: FlaskClient, admin: Actor, payload: str) -> None:
    response = client.post("/api/v1/packages", data=payload, content_type="application/json", headers=admin.headers)
    _assert_error_body(response, 400, "VALIDATION_FAILED")


def test_oversized_body_is_400_with_the_error_body(client: FlaskClient, admin: Actor) -> None:
    padding = "x" * (65 * 1024)
    response = client.post(
        "/api/v1/packages",
        data=json.dumps(package_body(description=padding)),
        content_type="application/json",
        headers=admin.headers,
    )
    _assert_error_body(response, 400, "VALIDATION_FAILED")


def test_valid_request_id_is_echoed_and_an_invalid_one_is_replaced(client: FlaskClient) -> None:
    echoed = client.get("/api/v1/health", headers={"X-Request-ID": "trace-123"})
    assert echoed.headers["X-Request-ID"] == "trace-123"
    replaced = client.get("/api/v1/health", headers={"X-Request-ID": "bad value with spaces"})
    assert replaced.headers["X-Request-ID"] != "bad value with spaces"
    assert replaced.headers["X-Request-ID"]


def test_error_body_carries_the_request_id(client: FlaskClient) -> None:
    response = client.get("/api/v1/unknown", headers={"X-Request-ID": "req-42"})
    assert response.get_json()["error"]["requestId"] == "req-42"


def test_missing_token_on_a_protected_route_is_401_without_calling_user_service(
    client: FlaskClient, directory: FakeUserDirectory
) -> None:
    _assert_error_body(client.get("/api/v1/availability?date=2027-01-18"), 401, "AUTHENTICATION_REQUIRED")
    assert directory.me_calls == []


@pytest.mark.parametrize("header", ["Basic dXNlcjpwYXNz", "Bearer", "Bearer two words", "Bearer tok\x7f"])
def test_malformed_authorization_header_is_401_without_calling_user_service(
    client: FlaskClient, directory: FakeUserDirectory, header: str
) -> None:
    response = client.get("/api/v1/availability?date=2027-01-18", headers={"Authorization": header})
    _assert_error_body(response, 401, "AUTHENTICATION_FAILED")
    assert directory.me_calls == []


def test_unknown_token_is_401(client: FlaskClient) -> None:
    response = client.get("/api/v1/availability?date=2027-01-18", headers={"Authorization": "Bearer tok-not-issued"})
    _assert_error_body(response, 401, "AUTHENTICATION_FAILED")


# Every route that takes a token: method, path (with {package} and {booking} filled in by the test) and body.
TOKEN_ROUTES: list[tuple[str, str, dict[str, Any] | None]] = [
    ("GET", "/api/v1/packages", None),
    ("GET", "/api/v1/packages/{package}", None),
    ("POST", "/api/v1/packages", package_body()),
    ("PATCH", "/api/v1/packages/{package}", {"name": "Changed"}),
    ("DELETE", "/api/v1/packages/{package}", None),
    ("GET", "/api/v1/availability?date=2027-01-18", None),
    ("POST", "/api/v1/bookings", {"startsAt": "2027-01-18T14:00:00Z", "numberOfPeople": 2}),
    ("GET", "/api/v1/bookings/{booking}", None),
    ("PATCH", "/api/v1/bookings/{booking}", {"startsAt": "2027-01-18T14:00:00Z"}),
    ("POST", "/api/v1/bookings/{booking}/cancellation", None),
]


@pytest.mark.ac("AC-8", "AC-31", "BR-9")
@pytest.mark.parametrize(
    ("method", "path", "body"), TOKEN_ROUTES, ids=[f"{method} {path}" for method, path, _ in TOKEN_ROUTES]
)
def test_blocked_users_token_is_401_on_every_route_that_takes_a_token(
    client: FlaskClient,
    admin: Actor,
    user: Actor,
    directory: FakeUserDirectory,
    method: str,
    path: str,
    body: dict[str, Any] | None,
) -> None:
    package = client.post("/api/v1/packages", json=package_body(state="PUBLISHED"), headers=admin.headers)
    assert package.status_code == 201
    booking = client.post(
        "/api/v1/bookings",
        json={"startsAt": "2027-01-18T13:00:00Z", "numberOfPeople": 2, "packageId": package.get_json()["id"]},
        headers=user.headers,
    )
    assert booking.status_code == 201
    directory.block(user)
    url = path.format(package=package.get_json()["id"], booking=booking.get_json()["id"])
    response = client.open(url, method=method, json=body, headers=user.headers)
    _assert_error_body(response, 401, "AUTHENTICATION_FAILED")


def test_user_service_outage_is_503_and_never_authenticates(
    client: FlaskClient, user: Actor, directory: FakeUserDirectory
) -> None:
    directory.unavailable = True
    _assert_error_body(
        client.get("/api/v1/availability?date=2027-01-18", headers=user.headers), 503, "SERVICE_UNAVAILABLE"
    )
    _assert_error_body(
        client.post(
            "/api/v1/bookings",
            json={"startsAt": "2027-01-18T13:00:00Z", "numberOfPeople": 1},
            headers=user.headers,
        ),
        503,
        "SERVICE_UNAVAILABLE",
    )


def test_user_service_outage_does_not_block_anonymous_package_browsing(
    client: FlaskClient, directory: FakeUserDirectory
) -> None:
    directory.unavailable = True
    assert client.get("/api/v1/packages").status_code == 200


def test_user_service_outage_is_503_for_a_public_request_that_carries_a_token(
    client: FlaskClient, user: Actor, directory: FakeUserDirectory
) -> None:
    directory.unavailable = True
    _assert_error_body(client.get("/api/v1/packages", headers=user.headers), 503, "SERVICE_UNAVAILABLE")


def test_unexpected_failure_is_500_without_internal_details(
    client: FlaskClient, user: Actor, directory: FakeUserDirectory, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(authorization: str, request_id: str) -> None:
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(directory, "current_user", broken)
    response = client.get("/api/v1/availability?date=2027-01-18", headers=user.headers)
    error = _assert_error_body(response, 500, "INTERNAL_ERROR")
    assert "secret" not in json.dumps(error)
