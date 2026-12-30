"""Thin HTTP client over Playwright's APIRequestContext.

The client never asserts. A 4xx or 5xx answer is a normal ApiResult. Only a transport failure (connection refused,
timeout) raises HarnessError, because it means the environment is broken, not that the product answered.
Request bodies are never included in error messages, because they can contain passwords.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from playwright.sync_api import APIRequestContext
from playwright.sync_api import Error as PlaywrightError


class HarnessError(RuntimeError):
    """The harness or its environment failed. This is not a product assertion."""


@dataclass(frozen=True, repr=False)
class ApiResult:
    """One HTTP exchange. Header names are lower case."""

    method: str
    path: str
    status: int
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes = b""

    def __repr__(self) -> str:
        return f"ApiResult({self.method} {self.path} -> {self.status})"

    def header(self, name: str) -> str | None:
        return self.headers.get(name.lower())

    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self) -> Any:
        """Parse the body as JSON. Raises AssertionError when the body is not JSON."""
        try:
            return json.loads(self.body)
        except ValueError as exc:
            raise AssertionError(f"{self.method} {self.path}: body is not JSON (HTTP {self.status})") from exc


class ApiClient:
    """Calls the service at base_url. Every call has a timeout."""

    def __init__(self, request: APIRequestContext, base_url: str, timeout_seconds: float) -> None:
        self._request = request
        self._base_url = base_url.rstrip("/")
        self._timeout_ms = timeout_seconds * 1000.0

    @property
    def base_url(self) -> str:
        return self._base_url

    def send(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        json_body: Any = None,
        raw_body: str | None = None,
        content_type: str | None = None,
    ) -> ApiResult:
        """Send one request. Pass json_body for JSON, or raw_body with content_type for any other body."""
        headers: dict[str, str] = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        data: str | None = None
        if json_body is not None:
            data = json.dumps(json_body)
            headers["Content-Type"] = "application/json"
        elif raw_body is not None:
            data = raw_body
            if content_type is not None:
                headers["Content-Type"] = content_type
        try:
            response = self._request.fetch(
                f"{self._base_url}{path}",
                method=method,
                headers=headers,
                data=data,
                timeout=self._timeout_ms,
                max_redirects=0,
                fail_on_status_code=False,
            )
            body = response.body()
            response_headers = {name.lower(): value for name, value in response.headers.items()}
            status = response.status
        except PlaywrightError as exc:
            raise HarnessError(f"{method} {path}: transport failure ({type(exc).__name__})") from exc
        return ApiResult(method=method, path=path, status=status, headers=response_headers, body=body)
