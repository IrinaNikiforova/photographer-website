"""Contract checks: every call the web makes matches its OpenAPI operation (ADR-0015 D4).

The files in docs/architecture/openapi/ are the source. The tests do not start the APIs. They check the method and
path, the success statuses, the error statuses and codes the web handles, and the request and response fields the
web uses.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.error_map import _DETAIL_KEYS

REPO_ROOT = Path(__file__).resolve().parents[4]
OPENAPI = REPO_ROOT / "docs" / "architecture" / "openapi"

# (spec file, method, path, operationId, success statuses, statuses the web handles, body fields it sends)
UPSTREAM_CALLS: list[tuple[str, str, str, str, set[int], set[int], set[str]]] = [
    ("user-service.yaml", "POST", "/api/v1/sessions", "createSession", {200}, {200, 400, 401}, {"email", "password"}),
    ("user-service.yaml", "GET", "/api/v1/users/me", "getCurrentUser", {200}, {200, 401}, set()),
    (
        "user-service.yaml",
        "POST",
        "/api/v1/users",
        "createUser",
        {201},
        {201, 400, 409},
        {"email", "password", "dateOfBirth", "firstName", "lastName"},
    ),
    ("photo-service.yaml", "GET", "/api/v1/photos", "listPhotos", {200}, {200, 401}, set()),
    (
        "photo-service.yaml",
        "GET",
        "/api/v1/photos/{photoId}/content",
        "getPhotoContent",
        {200},
        {200, 401, 403, 404},
        set(),
    ),
    (
        "photo-service.yaml",
        "PUT",
        "/api/v1/photos/{photoId}/likes/me",
        "likePhoto",
        {200, 201},
        {200, 201, 401, 403, 404},
        set(),
    ),
    (
        "photo-service.yaml",
        "DELETE",
        "/api/v1/photos/{photoId}/likes/me",
        "unlikePhoto",
        {200},
        {200, 401, 403, 404},
        set(),
    ),
    ("catalog-booking-service.yaml", "GET", "/api/v1/packages", "listPackages", {200}, {200, 400, 401}, set()),
]

# Error codes the web maps to text (app/error_map.py and app/client.py). Each must be in the spec's Error.code enum.
ERROR_CODES_USED: dict[str, set[str]] = {
    "user-service.yaml": {"AUTHENTICATION_FAILED", "VALIDATION_FAILED", "EMAIL_ALREADY_REGISTERED"},
    "photo-service.yaml": {"AUTHENTICATION_FAILED", "ACCESS_DENIED", "PHOTO_NOT_FOUND"},
    "catalog-booking-service.yaml": {"AUTHENTICATION_FAILED", "VALIDATION_FAILED"},
}


def _load(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((OPENAPI / name).read_text(encoding="utf-8"))
    return loaded


def _operation(spec: dict[str, Any], method: str, path: str) -> dict[str, Any]:
    operations = spec["paths"][path]
    return dict(operations[method.lower()])


def _resolve(spec: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    """Follow a local $ref of the form '#/components/schemas/Name'."""
    ref = node.get("$ref")
    if ref is None:
        return node
    target: dict[str, Any] = spec
    for part in str(ref).removeprefix("#/").split("/"):
        target = target[part]
    return dict(target)


def _properties(spec: dict[str, Any], schema: dict[str, Any]) -> set[str]:
    resolved = _resolve(spec, schema)
    names = set(resolved.get("properties", {}))
    for part in resolved.get("allOf", []):
        names |= _properties(spec, part)
    return names


@pytest.mark.parametrize(("file", "method", "path", "operation_id", "success", "handled", "body"), UPSTREAM_CALLS)
def test_web_call_exists_in_the_contract(
    file: str,
    method: str,
    path: str,
    operation_id: str,
    success: set[int],
    handled: set[int],
    body: set[str],
) -> None:
    spec = _load(file)
    operation = _operation(spec, method, path)
    assert operation["operationId"] == operation_id
    documented = {int(code) for code in operation["responses"]}
    assert success <= documented, f"{operation_id} does not document {success - documented}"
    assert handled <= documented, f"{operation_id} handles undocumented statuses {handled - documented}"
    assert success <= handled


@pytest.mark.parametrize(("file", "method", "path", "operation_id", "success", "handled", "body"), UPSTREAM_CALLS)
def test_web_sends_only_fields_the_request_schema_allows(
    file: str,
    method: str,
    path: str,
    operation_id: str,
    success: set[int],
    handled: set[int],
    body: set[str],
) -> None:
    spec = _load(file)
    operation = _operation(spec, method, path)
    request_body = operation.get("requestBody")
    if not body:
        assert request_body is None, f"{operation_id} has a request body the web does not send"
        return
    schema = request_body["content"]["application/json"]["schema"]
    allowed = _properties(spec, schema)
    assert body <= allowed, f"{operation_id} does not accept {body - allowed}"
    resolved = _resolve(spec, schema)
    assert set(resolved.get("required", [])) <= body, f"{operation_id} requires fields the web does not send"


def test_login_response_has_the_fields_the_web_reads() -> None:
    schemas = _load("user-service.yaml")["components"]["schemas"]
    properties = set(schemas["LoginResponse"]["properties"])
    assert {"accessToken", "expiresIn"} <= properties


def test_user_view_has_the_fields_the_web_reads() -> None:
    schemas = _load("user-service.yaml")["components"]["schemas"]
    assert {"id", "firstName", "role", "accountStatus"} <= set(schemas["UserView"]["properties"])


def test_photo_views_have_the_fields_the_web_reads() -> None:
    schemas = _load("photo-service.yaml")["components"]["schemas"]
    assert {"id", "name"} <= set(schemas["PhotoBase"]["properties"])
    assert "likedByMe" in schemas["Photo"]["allOf"][1]["properties"]
    assert {"contentBase64", "contentType"} <= set(schemas["PhotoContent"]["properties"])
    assert {"items", "nextCursor"} <= set(schemas["PhotoPage"]["required"])


def test_package_view_has_the_fields_the_web_reads() -> None:
    schemas = _load("catalog-booking-service.yaml")["components"]["schemas"]
    package_fields = set(schemas["Package"]["properties"])
    assert {
        "id",
        "name",
        "description",
        "priceCad",
        "discount",
        "durationHours",
        "durationMinutes",
        "peopleMin",
        "peopleMax",
        "state",
    } <= package_fields
    assert set(schemas["Package"]["properties"]["state"]["enum"]) == {"DRAFT", "PUBLISHED"}


@pytest.mark.parametrize(("file", "codes"), sorted(ERROR_CODES_USED.items()))
def test_error_codes_the_web_handles_are_in_the_contract_enum(file: str, codes: set[str]) -> None:
    spec = _load(file)
    enum = set(spec["components"]["schemas"]["Error"]["properties"]["error"]["properties"]["code"]["enum"])
    assert codes <= enum, f"{file} does not define {codes - enum}"


def test_field_error_pairs_used_by_the_registration_map_are_in_the_contract() -> None:
    spec = _load("user-service.yaml")
    schemas = spec["components"]["schemas"]
    detail_codes = set(schemas["ErrorDetail"]["properties"]["code"]["enum"])
    request_fields = _properties(spec, {"$ref": "#/components/schemas/UserCreateRequest"})
    for field_name, code in _DETAIL_KEYS:
        assert field_name in request_fields, f"{field_name} is not a registration field"
        assert code in detail_codes, f"{code} is not a detail code"
