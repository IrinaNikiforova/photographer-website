"""A small WSGI stand-in for user-service, served by Waitress in tests.

It answers the two calls photo-service makes, with the status rules of the user-service contract:
- GET /api/v1/users/me: 200 with id, role and accountStatus; 401 for an unknown token or a BLOCKED account.
- GET /api/v1/users/{userId}: only an ADMIN token may read; 200 for a known account, 404 for an unknown one.
Failure modes for tests: answer 5xx for the next N calls, answer 503 always, or hang until released (no sleeping).
It records the method and path of every call, never the token.
"""

from __future__ import annotations

import json
import secrets
import threading
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

_ME_PATH = "/api/v1/users/me"
_USERS_PREFIX = "/api/v1/users/"
OVERSIZED_BODY_BYTES = 64 * 1024 + 1  # one byte above the client's MAX_RESPONSE_BYTES


@dataclass
class FakeAccount:
    id: str
    role: str
    status: str
    token: str


@dataclass
class FakeUserService:
    accounts: list[FakeAccount] = field(default_factory=list)
    calls: list[tuple[str, str]] = field(default_factory=list)
    fail_next: int = 0
    always_unavailable: bool = False
    hang: bool = False
    me_reports_blocked_as_active: bool = False
    malformed_200: bool = False
    oversized_200: bool = False
    lookup_unavailable: bool = False
    release: threading.Event = field(default_factory=threading.Event)
    port: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def add_account(self, role: str, status: str = "ACTIVE") -> FakeAccount:
        account = FakeAccount(id=str(uuid.uuid4()), role=role, status=status, token=secrets.token_urlsafe(24))
        with self._lock:
            self.accounts.append(account)
        return account

    def set_status(self, account: FakeAccount, status: str) -> None:
        with self._lock:
            account.status = status

    def paths_called(self, path: str) -> int:
        return sum(1 for _, called in self.calls if called == path)

    def __call__(
        self,
        environ: dict[str, Any],
        start_response: Callable[[str, list[tuple[str, str]]], object],
    ) -> Iterable[bytes]:
        method = str(environ.get("REQUEST_METHOD", ""))
        path = str(environ.get("PATH_INFO", ""))
        with self._lock:
            self.calls.append((method, path))
            fail_now = self.fail_next > 0
            if fail_now:
                self.fail_next -= 1
        if self.hang:
            self.release.wait(timeout=10)
            return _respond(start_response, 503, {"error": {"code": "SERVICE_UNAVAILABLE"}})
        if self.always_unavailable or fail_now:
            return _respond(start_response, 503, {"error": {"code": "SERVICE_UNAVAILABLE"}})
        if self.malformed_200:
            body = b"[]"
            start_response("200 OK", [("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
            return [body]
        if self.oversized_200:
            body = b" " * (OVERSIZED_BODY_BYTES)
            start_response("200 OK", [("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
            return [body]
        token = _bearer(environ.get("HTTP_AUTHORIZATION"))
        caller = self._account_for_token(token)
        if path == _ME_PATH and method == "GET":
            return self._me(start_response, caller)
        if path.startswith(_USERS_PREFIX) and method == "GET":
            return self._user_by_id(start_response, caller, path[len(_USERS_PREFIX) :])
        return _respond(start_response, 404, {"error": {"code": "NOT_FOUND"}})

    def _account_for_token(self, token: str | None) -> FakeAccount | None:
        if token is None:
            return None
        with self._lock:
            for account in self.accounts:
                if secrets.compare_digest(account.token, token):
                    return account
        return None

    def _me(self, start_response: Callable[..., object], caller: FakeAccount | None) -> Iterable[bytes]:
        if caller is None:
            return _respond(start_response, 401, {"error": {"code": "AUTHENTICATION_FAILED"}})
        if caller.status != "ACTIVE" and not self.me_reports_blocked_as_active:
            return _respond(start_response, 401, {"error": {"code": "AUTHENTICATION_FAILED"}})
        return _respond(start_response, 200, _record(caller))

    def _user_by_id(
        self, start_response: Callable[..., object], caller: FakeAccount | None, user_id: str
    ) -> Iterable[bytes]:
        if self.lookup_unavailable:
            return _respond(start_response, 503, {"error": {"code": "SERVICE_UNAVAILABLE"}})
        if caller is None or caller.status != "ACTIVE":
            return _respond(start_response, 401, {"error": {"code": "AUTHENTICATION_FAILED"}})
        if caller.role != "ADMIN":
            return _respond(start_response, 403, {"error": {"code": "ACCESS_DENIED"}})
        with self._lock:
            target = next((account for account in self.accounts if account.id == user_id), None)
        if target is None:
            return _respond(start_response, 404, {"error": {"code": "USER_NOT_FOUND"}})
        return _respond(start_response, 200, _record(target))


def _record(account: FakeAccount) -> dict[str, str]:
    return {"id": account.id, "role": account.role, "accountStatus": account.status}


def _bearer(header: str | None) -> str | None:
    if header is None:
        return None
    scheme, _, token = header.partition(" ")
    return token if scheme == "Bearer" and token else None


def _respond(start_response: Callable[..., object], status: int, payload: dict[str, Any]) -> Iterable[bytes]:
    body = json.dumps(payload).encode("utf-8")
    start_response(
        f"{status} X",
        [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(body)))],
    )
    return [body]
