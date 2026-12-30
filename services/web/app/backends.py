"""Calls to the three REST APIs, one method per operation the web frontend uses (ADR-0014 decision 1).

Each method names its operationId and its contract file in the docstring. Methods return typed views of the
replies, or raise:
- ApiRejected when the API answered with a status that is not a success for the operation (the status and the
  error code and field details are kept, never the message text);
- ApiUnavailable when no usable reply arrived (timeout, connection failure, 5xx, or a malformed success body).
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final
from urllib.parse import quote

from app.upstream import ApiReply, UpstreamClient, UpstreamError

ERROR_CODE_FIELD: Final = "code"
ALLOWED_IMAGE_TYPES: Final = frozenset({"image/jpeg", "image/png"})


class ApiRejected(Exception):
    """The API answered, with a status the operation does not accept as success."""

    def __init__(self, status: int, error_code: str | None, details: list[tuple[str, str]]) -> None:
        super().__init__(f"API rejected the request with status {status}")
        self.status = status
        self.error_code = error_code
        self.details = details


class ApiUnavailable(Exception):
    """No usable reply: timeout, connection failure, 5xx, or a success body that does not match the contract."""


@dataclass(frozen=True)
class SignInResult:
    access_token: str
    expires_in: int


@dataclass(frozen=True)
class CurrentUser:
    id: str
    first_name: str
    role: str
    account_status: str


@dataclass(frozen=True)
class PhotoItem:
    id: str
    name: str
    liked_by_me: bool


@dataclass(frozen=True)
class PhotoPageView:
    items: list[PhotoItem]
    next_cursor: str | None


@dataclass(frozen=True)
class PhotoContentView:
    content_base64: str
    content_type: str


@dataclass(frozen=True)
class DiscountView:
    kind: str
    value: str


@dataclass(frozen=True)
class PackageItem:
    id: str
    name: str
    description: str
    price_cad: str
    discount: DiscountView | None
    duration_hours: int
    duration_minutes: int
    people_min: int | None
    people_max: int | None
    state: str


@dataclass(frozen=True)
class PackagePageView:
    items: list[PackageItem]
    next_cursor: str | None


@dataclass
class _Reply:
    """Internal: a checked reply. body is the parsed JSON object of a success reply."""

    status: int
    body: dict[str, Any] = field(default_factory=dict)


def _error_details(body: object) -> tuple[str | None, list[tuple[str, str]]]:
    """The error code and the (field, code) pairs of an error body. Messages are not read."""
    if not isinstance(body, dict):
        return None, []
    error = body.get("error")
    if not isinstance(error, dict):
        return None, []
    code = error.get(ERROR_CODE_FIELD)
    details: list[tuple[str, str]] = []
    raw_details = error.get("details")
    if isinstance(raw_details, list):
        for item in raw_details:
            if isinstance(item, dict) and isinstance(item.get("field"), str) and isinstance(item.get("code"), str):
                details.append((item["field"], item["code"]))
    return (code if isinstance(code, str) else None), details


def _check(reply: ApiReply, success: frozenset[int]) -> _Reply:
    """Return the parsed body of a success reply, or raise ApiRejected or ApiUnavailable."""
    if reply.status in success:
        body = reply.json()
        return _Reply(status=reply.status, body=body if isinstance(body, dict) else {})
    if reply.status >= 500:
        raise ApiUnavailable(f"status {reply.status}")
    code, details = _error_details(reply.json())
    raise ApiRejected(reply.status, code, details)


def _str_field(body: Mapping[str, Any], name: str) -> str:
    value = body.get(name)
    if not isinstance(value, str):
        raise ApiUnavailable(f"field {name} is missing or not a string")
    return value


def _int_field(body: Mapping[str, Any], name: str) -> int:
    value = body.get(name)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ApiUnavailable(f"field {name} is missing or not an integer")
    return value


def _optional_int(body: Mapping[str, Any], name: str) -> int | None:
    value = body.get(name)
    if value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        raise ApiUnavailable(f"field {name} is not an integer")
    return value


def _cursor_field(body: Mapping[str, Any]) -> str | None:
    value = body.get("nextCursor")
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiUnavailable("nextCursor is not a string")
    return value


def _items(body: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    raw = body.get("items")
    if not isinstance(raw, list) or not all(isinstance(item, dict) for item in raw):
        raise ApiUnavailable("items is missing or malformed")
    return raw


def _call(client: UpstreamClient, method: str, path: str, **kwargs: Any) -> ApiReply:
    """Make the call and turn a transport failure into ApiUnavailable."""
    try:
        return client.call(method, path, **kwargs)
    except UpstreamError as exc:
        raise ApiUnavailable(type(exc).__name__) from exc


class UserApi:
    """user-service (contract: docs/architecture/openapi/user-service.yaml, version 1.5.4)."""

    def __init__(self, client: UpstreamClient) -> None:
        self._client = client

    def create_session(self, email: str, password: str) -> SignInResult:
        """operationId createSession: POST /api/v1/sessions, 200."""
        reply = _call(self._client, "POST", "/api/v1/sessions", json_body={"email": email, "password": password})
        body = _check(reply, frozenset({200})).body
        token = _str_field(body, "accessToken")
        expires_in = _int_field(body, "expiresIn")
        if expires_in < 1:
            raise ApiUnavailable("expiresIn is not positive")
        return SignInResult(access_token=token, expires_in=expires_in)

    def get_current_user(self, token: str) -> CurrentUser:
        """operationId getCurrentUser: GET /api/v1/users/me, 200 with a bearer token."""
        reply = _call(self._client, "GET", "/api/v1/users/me", token=token)
        body = _check(reply, frozenset({200})).body
        return CurrentUser(
            id=_str_field(body, "id"),
            first_name=_str_field(body, "firstName"),
            role=_str_field(body, "role"),
            account_status=_str_field(body, "accountStatus"),
        )

    def create_user(self, fields: Mapping[str, str]) -> None:
        """operationId createUser: POST /api/v1/users without a token (self-registration), 201.

        A duplicate e-mail also gets 201 (ADR-0010). Only the seed e-mail gets 409 (REQ-001 BR-68).
        """
        payload = {
            "email": fields["email"],
            "password": fields["password"],
            "dateOfBirth": fields["dateOfBirth"],
            "firstName": fields["firstName"],
            "lastName": fields["lastName"],
        }
        reply = _call(self._client, "POST", "/api/v1/users", json_body=payload)
        _check(reply, frozenset({201}))


class PhotoApi:
    """photo-service (contract: docs/architecture/openapi/photo-service.yaml, version 1.0.1)."""

    def __init__(self, client: UpstreamClient) -> None:
        self._client = client

    def list_photos(self, token: str, cursor: str | None) -> PhotoPageView:
        """operationId listPhotos: GET /api/v1/photos, 200. The USER view carries likedByMe."""
        query = {"cursor": cursor} if cursor else None
        reply = _call(self._client, "GET", "/api/v1/photos", token=token, query=query)
        body = _check(reply, frozenset({200})).body
        items = [
            PhotoItem(
                id=_str_field(item, "id"),
                name=_str_field(item, "name"),
                liked_by_me=item.get("likedByMe") is True,
            )
            for item in _items(body)
        ]
        return PhotoPageView(items=items, next_cursor=_cursor_field(body))

    def get_photo_content(self, token: str, photo_id: str) -> PhotoContentView:
        """operationId getPhotoContent: GET /api/v1/photos/{photoId}/content, 200 (base64 inside JSON)."""
        path = f"/api/v1/photos/{quote(photo_id, safe='')}/content"
        reply = _call(self._client, "GET", path, token=token)
        body = _check(reply, frozenset({200})).body
        content_type = _str_field(body, "contentType")
        if content_type not in ALLOWED_IMAGE_TYPES:
            raise ApiUnavailable("contentType is not an allowed image type")
        content = _str_field(body, "contentBase64")
        try:
            base64.b64decode(content, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ApiUnavailable("contentBase64 is not valid base64") from exc
        return PhotoContentView(content_base64=content, content_type=content_type)

    def set_liked(self, token: str, photo_id: str, liked: bool) -> None:
        """operationId likePhoto (PUT, 200 or 201) or unlikePhoto (DELETE, 200), on /likes/me."""
        path = f"/api/v1/photos/{quote(photo_id, safe='')}/likes/me"
        if liked:
            reply = _call(self._client, "PUT", path, token=token)
            _check(reply, frozenset({200, 201}))
        else:
            reply = _call(self._client, "DELETE", path, token=token)
            _check(reply, frozenset({200}))


class CatalogApi:
    """catalog-booking-service (contract: docs/architecture/openapi/catalog-booking-service.yaml, version 1.0.1)."""

    def __init__(self, client: UpstreamClient) -> None:
        self._client = client

    def list_packages(self, cursor: str | None, token: str | None) -> PackagePageView:
        """operationId listPackages: GET /api/v1/packages, 200. A token is sent when the visitor is signed in.

        The caller filters the items to PUBLISHED: an ADMIN token also returns DRAFT packages.
        """
        query = {"cursor": cursor} if cursor else None
        reply = _call(self._client, "GET", "/api/v1/packages", token=token, query=query)
        body = _check(reply, frozenset({200})).body
        return PackagePageView(items=[_package(item) for item in _items(body)], next_cursor=_cursor_field(body))


def _package(item: Mapping[str, Any]) -> PackageItem:
    raw_discount = item.get("discount")
    discount: DiscountView | None = None
    if raw_discount is not None:
        if not isinstance(raw_discount, dict):
            raise ApiUnavailable("discount is malformed")
        discount = DiscountView(kind=_str_field(raw_discount, "type"), value=_str_field(raw_discount, "value"))
    return PackageItem(
        id=_str_field(item, "id"),
        name=_str_field(item, "name"),
        description=_str_field(item, "description"),
        price_cad=_str_field(item, "priceCad"),
        discount=discount,
        duration_hours=_int_field(item, "durationHours"),
        duration_minutes=_int_field(item, "durationMinutes"),
        people_min=_optional_int(item, "peopleMin"),
        people_max=_optional_int(item, "peopleMax"),
        state=_str_field(item, "state"),
    )
