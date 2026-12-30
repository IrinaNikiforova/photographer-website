"""Calls to the user endpoints of the user-service (OpenAPI tag Users)."""

from __future__ import annotations

from typing import Any

from clients.api import ApiClient, ApiResult

USERS_PATH = "/api/v1/users"
ME_PATH = "/api/v1/users/me"


def create_user(api: ApiClient, body: Any, token: str | None = None) -> ApiResult:
    """POST /api/v1/users. No token is self-registration; an ADMIN token is administrator creation."""
    return api.send("POST", USERS_PATH, token=token, json_body=body)


def create_user_raw(api: ApiClient, raw_body: str, content_type: str, token: str | None = None) -> ApiResult:
    """POST /api/v1/users with a body that is not sent as JSON by the client (wrong type or malformed JSON)."""
    return api.send("POST", USERS_PATH, token=token, raw_body=raw_body, content_type=content_type)


def get_user(api: ApiClient, user_id: str, token: str | None) -> ApiResult:
    """GET /api/v1/users/{userId}."""
    return api.send("GET", f"{USERS_PATH}/{user_id}", token=token)


def update_user(api: ApiClient, user_id: str, body: Any, token: str | None) -> ApiResult:
    """PATCH /api/v1/users/{userId} (partial update)."""
    return api.send("PATCH", f"{USERS_PATH}/{user_id}", token=token, json_body=body)


def update_me(api: ApiClient, body: Any, token: str | None) -> ApiResult:
    """PATCH /api/v1/users/me. Not defined by the contract; the service answers 405."""
    return api.send("PATCH", ME_PATH, token=token, json_body=body)


def set_password(api: ApiClient, user_id: str, body: Any, token: str | None) -> ApiResult:
    """PUT /api/v1/users/{userId}/password."""
    return api.send("PUT", f"{USERS_PATH}/{user_id}/password", token=token, json_body=body)
