"""Calls to the sessions endpoint (OpenAPI tag Sessions)."""

from __future__ import annotations

from clients.api import ApiClient, ApiResult


def login(api: ApiClient, email: str, password: str) -> ApiResult:
    """POST /api/v1/sessions. The token is only in a successful answer."""
    return api.send("POST", "/api/v1/sessions", json_body={"email": email, "password": password})
