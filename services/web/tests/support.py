"""Helpers for the tests: a fake transport for the three APIs (no network), reply builders and form helpers."""

from __future__ import annotations

import html
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from app.upstream import RawReply, Timeouts, UpstreamError


@dataclass
class FakeClock:
    """A clock the tests move by hand. Used for session expiry without any sleep."""

    now: float = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


Handler = Callable[["SentRequest"], RawReply]

CSRF_FIELD_PATTERN = re.compile(r'name="csrf_token" value="([^"]+)"')
TEST_ORIGIN = "http://localhost"
ENGLISH_API_MESSAGE = "English message from the API that must never reach a page"


@dataclass(frozen=True)
class SentRequest:
    method: str
    url: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: Any
    timeouts: Timeouts

    @property
    def token(self) -> str | None:
        value = self.headers.get("Authorization")
        return value.removeprefix("Bearer ") if value is not None else None


@dataclass
class FakeTransport:
    """Routes each (method, path) to a queue of handlers. A queue is consumed in order, the last item repeats."""

    handlers: dict[tuple[str, str], list[Handler]] = field(default_factory=dict)
    sent: list[SentRequest] = field(default_factory=list)

    def on(self, method: str, path: str, *handlers: Handler) -> None:
        self.handlers[(method, path)] = list(handlers)

    def send(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeouts: Timeouts,
    ) -> RawReply:
        parts = urlsplit(url)
        request = SentRequest(
            method=method,
            url=url,
            path=parts.path,
            query=dict(parse_qsl(parts.query)),
            headers=dict(headers),
            body=json.loads(body.decode("utf-8")) if body else None,
            timeouts=timeouts,
        )
        self.sent.append(request)
        queue = self.handlers.get((method, parts.path))
        if not queue:
            raise AssertionError(f"unexpected upstream call: {method} {parts.path}")
        handler = queue.pop(0) if len(queue) > 1 else queue[0]
        return handler(request)

    def calls(self, method: str, path: str) -> list[SentRequest]:
        return [item for item in self.sent if item.method == method and item.path == path]


def json_reply(status: int, payload: object) -> RawReply:
    return RawReply(status=status, content_type="application/json; charset=utf-8", body=json.dumps(payload).encode())


def error_reply(status: int, code: str, details: list[dict[str, str]] | None = None) -> RawReply:
    error: dict[str, Any] = {"code": code, "message": ENGLISH_API_MESSAGE, "requestId": "req-test"}
    if details is not None:
        error["details"] = details
    return json_reply(status, {"error": error})


def raising(exc: UpstreamError) -> Handler:
    def _raise(_: SentRequest) -> RawReply:
        raise exc

    return _raise


def replying(reply: RawReply) -> Handler:
    def _reply(_: SentRequest) -> RawReply:
        return reply

    return _reply


def csrf_from(html: str) -> str:
    match = CSRF_FIELD_PATTERN.search(html)
    if match is None:
        raise AssertionError("no csrf_token field in the page")
    return match.group(1)


def user_view(role: str = "USER", status: str = "ACTIVE", first_name: str = "Ann") -> dict[str, str]:
    return {
        "id": "2c7e0a8e-7f4b-4c5e-9d2a-1b2c3d4e5f60",
        "email": "ann@example.com",
        "firstName": first_name,
        "lastName": "Example",
        "dateOfBirth": "1990-05-17",
        "role": role,
        "accountStatus": status,
    }


def photo_view(photo_id: str, name: str, liked: bool = False) -> dict[str, Any]:
    return {
        "id": photo_id,
        "name": name,
        "contentType": "image/jpeg",
        "sizeBytes": 10,
        "uploadedAt": "2026-12-10T10:00:00Z",
        "selectedUserId": "2c7e0a8e-7f4b-4c5e-9d2a-1b2c3d4e5f60",
        "likedByMe": liked,
    }


def package_view(name: str, state: str = "PUBLISHED", discount: Any = None) -> dict[str, Any]:
    return {
        "id": "7d1c5b2a-0e9f-4a3b-8c7d-6e5f4a3b2c1d",
        "name": name,
        "description": "Individual studio session.",
        "priceCad": "120.00",
        "discount": discount,
        "durationHours": 0,
        "durationMinutes": 60,
        "peopleMin": 1,
        "peopleMax": 2,
        "state": state,
        "createdAt": "2026-12-10T10:00:00Z",
        "updatedAt": "2026-12-10T10:00:00Z",
    }


def login_reply(token: str = "t" * 43, expires_in: int = 28800) -> RawReply:
    return json_reply(200, {"accessToken": token, "tokenType": "Bearer", "expiresIn": expires_in})


def body_text(response: Any) -> str:
    """The page text with HTML entities decoded (Jinja escapes apostrophes as &#39;)."""
    return html.unescape(response.get_data(as_text=True))


def form_token(client: Any, page_path: str) -> str:
    """The CSRF token of a page that has a form. Also sets the browser identifier cookie when there is none."""
    return csrf_from(client.get(page_path).get_data(as_text=True))


def sign_in(
    client: Any,
    fake: FakeTransport,
    *,
    role: str = "USER",
    token: str = "t" * 43,
    lang: str = "en",
    email: str = "ann@example.com",
    password: str = "Abc1!",  # noqa: S107 - test fixture value, not a credential
) -> Any:
    """Sign in through the sign-in form with a scripted user-service. Returns the response of the POST."""
    fake.on("POST", "/api/v1/sessions", replying(login_reply(token)))
    fake.on("GET", "/api/v1/users/me", replying(json_reply(200, user_view(role))))
    csrf = form_token(client, f"/{lang}/sign-in")
    return client.post(
        f"/{lang}/sign-in",
        data={"csrf_token": csrf, "email": email, "password": password},
        headers={"Origin": TEST_ORIGIN},
    )
