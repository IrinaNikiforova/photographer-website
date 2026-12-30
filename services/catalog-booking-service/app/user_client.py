"""Calls to user-service (ADR-0003 decision 8; overview sections 3.7 and 4).

Only two calls are made: GET /api/v1/users/me (token validation, forwarding the caller's Authorization header) and
GET /api/v1/users/{userId} (an ADMIN checks that a booked user exists). Results are never cached.

Timeouts: connect 1 s and total 3 s by default. The total limit covers the whole call, including one retry. A retry
happens at most once, for GET only, after a connection failure or a 5xx, and never after a timeout (overview 3.7).
Before each blocking socket operation (the request, getresponse() and each body read) the socket timeout is set to
the time left in the total budget, and no time left is a timeout. The status line and headers are read by http.client
under the single timeout set before getresponse(); see README, known gaps.
"""

from __future__ import annotations

import json
import logging
import socket
import time
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException, HTTPResponse, HTTPSConnection
from typing import Final, Protocol
from urllib.parse import urlsplit

from app.fields import canonical_uuid

logger = logging.getLogger("catalog_booking_service.user_client")

RETRY_DELAY_S: Final = 0.1
MAX_ATTEMPTS: Final = 2
MAX_RESPONSE_BYTES: Final = 64 * 1024
_ROLES: Final = frozenset({"USER", "ADMIN"})


class UserServiceUnavailable(Exception):
    """user-service did not answer in time, could not be reached, or answered 5xx or an unusable body."""


class UserTokenRejected(Exception):
    """user-service answered 401: unknown, expired or BLOCKED token."""


@dataclass(frozen=True)
class UserProfile:
    id: str
    role: str
    account_status: str


class UserDirectory(Protocol):
    """What the service needs from user-service. Tests replace it with a fake."""

    def current_user(self, authorization: str, request_id: str) -> UserProfile:
        """GET /api/v1/users/me. Raises UserTokenRejected or UserServiceUnavailable."""

    def user_exists(self, authorization: str, user_id: str, request_id: str) -> bool:
        """GET /api/v1/users/{userId}: True for 200, False for 404. Raises the same errors as current_user."""


class UserServiceClient:
    def __init__(
        self,
        base_url: str,
        connect_timeout_s: float,
        total_timeout_s: float,
        retry_delay_s: float = RETRY_DELAY_S,
    ) -> None:
        parts = urlsplit(base_url)
        if parts.scheme not in ("http", "https") or parts.hostname is None:
            raise ValueError("USER_SERVICE_BASE_URL must be an http or https URL with a host")
        self._secure = parts.scheme == "https"
        self._host = parts.hostname
        self._port = parts.port or (443 if self._secure else 80)
        self._prefix = parts.path.rstrip("/")
        self._connect_timeout_s = connect_timeout_s
        self._total_timeout_s = total_timeout_s
        self._retry_delay_s = retry_delay_s

    def current_user(self, authorization: str, request_id: str) -> UserProfile:
        status, body = self._get(f"{self._prefix}/api/v1/users/me", authorization, request_id)
        if status == 401:
            raise UserTokenRejected()
        if status != 200:
            raise UserServiceUnavailable(f"unexpected status {status}")
        return _parse_profile(body)

    def user_exists(self, authorization: str, user_id: str, request_id: str) -> bool:
        if canonical_uuid(user_id) is None:
            raise ValueError("user_id must be a canonical UUID")
        status, _ = self._get(f"{self._prefix}/api/v1/users/{user_id}", authorization, request_id)
        if status == 200:
            return True
        if status == 404:
            return False
        if status == 401:
            raise UserTokenRejected()
        raise UserServiceUnavailable(f"unexpected status {status}")

    def _get(self, path: str, authorization: str, request_id: str) -> tuple[int, bytes]:
        """One GET with at most one retry. Returns a status below 500, or raises UserServiceUnavailable."""
        deadline = time.monotonic() + self._total_timeout_s
        for attempt in range(MAX_ATTEMPTS):
            if attempt > 0:
                if deadline - time.monotonic() <= self._retry_delay_s:
                    break
                time.sleep(self._retry_delay_s)
            try:
                status, body = self._send(path, authorization, request_id, deadline)
            except TimeoutError as exc:
                logger.warning("request_id=%s user-service timed out", request_id)
                raise UserServiceUnavailable("timed out") from exc
            except (OSError, HTTPException) as exc:
                logger.warning("request_id=%s user-service connection failed: %s", request_id, type(exc).__name__)
                continue
            if status >= 500:
                logger.warning("request_id=%s user-service answered %d", request_id, status)
                continue
            return status, body
        raise UserServiceUnavailable("no usable response from user-service")

    def _send(self, path: str, authorization: str, request_id: str, deadline: float) -> tuple[int, bytes]:
        connection: HTTPConnection
        if self._secure:
            connection = HTTPSConnection(self._host, self._port, timeout=self._connect_timeout_s)
        else:
            connection = HTTPConnection(self._host, self._port, timeout=self._connect_timeout_s)
        try:
            connection.connect()
            sock = connection.sock
            if sock is None:
                raise ConnectionError("no socket after connect")
            _arm(sock, deadline)
            connection.request(
                "GET",
                path,
                headers={"Authorization": authorization, "Accept": "application/json", "X-Request-ID": request_id},
            )
            _arm(sock, deadline)
            # Not connection.getresponse(): it closes the connection itself when the reply says Connection: close,
            # and the socket must stay usable for the budgeted body reads below.
            response = HTTPResponse(sock, method="GET")
            try:
                response.begin()
                body = _read_body(response, sock, deadline)
                return response.status, body
            finally:
                response.close()
        finally:
            connection.close()


def _arm(sock: socket.socket, deadline: float) -> None:
    """Give the next blocking socket operation the time left in the total budget (overview 3.7).

    No time left is a timeout. The caller maps TimeoutError to UserServiceUnavailable and does not retry.
    """
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("total timeout reached")
    sock.settimeout(remaining)


def _read_body(response: HTTPResponse, sock: socket.socket, deadline: float) -> bytes:
    """Read at most MAX_RESPONSE_BYTES + 1 bytes, one socket read at a time, each armed with the time left.

    HTTPResponse.read(n) may loop over several socket reads under one timeout, so a slow body could outlast the
    budget. Reading in single reads and re-arming before each one keeps the body inside the budget.
    """
    chunks: list[bytes] = []
    size = 0
    while size <= MAX_RESPONSE_BYTES:
        _arm(sock, deadline)
        chunk = response.read1(MAX_RESPONSE_BYTES + 1 - size)
        if not chunk:
            break
        chunks.append(chunk)
        size += len(chunk)
    if size > MAX_RESPONSE_BYTES:
        raise UserServiceUnavailable("response too large")
    return b"".join(chunks)


def _parse_profile(body: bytes) -> UserProfile:
    """Read id, role and accountStatus from the caller's record. Anything else is an unusable response (503)."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise UserServiceUnavailable("body is not JSON") from exc
    if not isinstance(data, dict):
        raise UserServiceUnavailable("body is not an object")
    user_id = data.get("id")
    role = data.get("role")
    status = data.get("accountStatus")
    if not isinstance(user_id, str) or canonical_uuid(user_id) is None:
        raise UserServiceUnavailable("missing id")
    if role not in _ROLES or not isinstance(status, str):
        raise UserServiceUnavailable("missing role or accountStatus")
    return UserProfile(id=user_id.lower(), role=str(role), account_status=status)
