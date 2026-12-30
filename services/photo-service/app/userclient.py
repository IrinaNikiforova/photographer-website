"""Outbound calls to user-service (overview section 3.7 and 4; ADR-0003, decision 8; ADR-0007, decision 4).

Two calls are made, both GET, both with the caller's own Authorization header:
- GET /api/v1/users/me: validates the caller's token; returns id, role and accountStatus.
- GET /api/v1/users/{userId}: checks that a selected user exists (called with an ADMIN's token).

Rules implemented here:
- connect timeout (1 s) and total timeout (3 s) per call, shared by its attempts;
- one retry, after 100 ms, only after a connection failure or a 5xx, and only because both calls are GET;
- no retry after a timeout;
- 401 from user-service is passed on as 401; a 404 on the user lookup means "no such user"; anything else
  (timeout, 5xx, refused connection, unexpected body) is 503 and never counts as authenticated;
- results are never cached; the token is never logged.
"""

from __future__ import annotations

import http.client
import json
import logging
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Final
from urllib.parse import urlsplit

from app.errors import ApiError, ErrorCode, service_unavailable
from app.util import canonical_uuid

logger = logging.getLogger("photo_service.userclient")

RETRY_DELAY_S: Final = 0.1
MAX_RESPONSE_BYTES: Final = 64 * 1024
READ_CHUNK_BYTES: Final = 8 * 1024
ROLE_VALUES: Final = frozenset({"USER", "ADMIN"})
ME_PATH: Final = "/api/v1/users/me"
USER_PATH_PREFIX: Final = "/api/v1/users/"
ATTEMPTS: Final = 2


class ResponseTooLargeError(Exception):
    """The user-service body is above MAX_RESPONSE_BYTES. It is a fault, and it is never retried (overview 3.7)."""


@dataclass(frozen=True)
class UserSummary:
    """The three fields photo-service uses from a user-service response. Nothing else is stored."""

    id: str
    role: str
    account_status: str


class UserServiceClient:
    def __init__(
        self,
        base_url: str,
        connect_timeout_s: float,
        total_timeout_s: float,
        retry_delay_s: float = RETRY_DELAY_S,
    ) -> None:
        parts = urlsplit(base_url)
        if parts.scheme != "http" or parts.hostname is None:
            raise ValueError("user-service base URL must be an http URL with a host")
        self._host: str = parts.hostname
        self._port: int = parts.port or 80
        self._connect_timeout_s = connect_timeout_s
        self._total_timeout_s = total_timeout_s
        self._retry_delay_s = retry_delay_s

    def current_user(self, authorization: str) -> UserSummary:
        """Validate the caller's token. A BLOCKED or non-ACTIVE account is refused by the caller, not here."""
        status, body = self._get(ME_PATH, authorization, "users/me")
        if status == 200:
            return _parse_user(body, "users/me")
        if status == 401:
            raise ApiError(401, ErrorCode.AUTHENTICATION_FAILED, "Authentication failed.")
        logger.warning("user-service answered an unexpected status for users/me: %d", status)
        raise service_unavailable()

    def user_by_id(self, authorization: str, user_id: str) -> UserSummary | None:
        """The account with this ID, or None when user-service answers 404. user_id must be a canonical UUID."""
        if canonical_uuid(user_id) != user_id:
            raise ValueError("user_id must be a canonical UUID")
        status, body = self._get(f"{USER_PATH_PREFIX}{user_id}", authorization, "users/{userId}")
        if status == 200:
            return _parse_user(body, "users/{userId}")
        if status == 404:
            return None
        if status == 401:
            raise ApiError(401, ErrorCode.AUTHENTICATION_FAILED, "Authentication failed.")
        logger.warning("user-service answered an unexpected status for users/{userId}: %d", status)
        raise service_unavailable()

    def _get(self, path: str, authorization: str, route: str) -> tuple[int, bytes]:
        """GET with one shared total deadline and at most one retry. Returns (status, body) for any status below 500."""
        deadline = time.monotonic() + self._total_timeout_s
        for attempt in range(1, ATTEMPTS + 1):
            try:
                status, body = self._attempt(path, authorization, deadline)
            except TimeoutError:
                logger.warning("user-service call timed out: route=%s", route)
                raise service_unavailable() from None
            except ResponseTooLargeError:
                logger.warning("user-service response exceeded the size limit: route=%s", route)
                raise service_unavailable() from None
            except (OSError, http.client.HTTPException, ValueError) as exc:
                logger.warning("user-service call failed: route=%s reason=%s", route, type(exc).__name__)
                status = None
            if status is not None and status < 500:
                return status, body
            if attempt < ATTEMPTS:
                logger.info("Retrying user-service call once: route=%s", route)
                if self._retry_delay_s > 0:
                    time.sleep(self._retry_delay_s)
        logger.warning("user-service call failed after retry: route=%s", route)
        raise service_unavailable()

    def _attempt(self, path: str, authorization: str, deadline: float) -> tuple[int, bytes]:
        """One request. Raises TimeoutError when the shared deadline is reached, whatever the failure looked like."""
        connection = http.client.HTTPConnection(
            self._host,
            self._port,
            timeout=min(self._connect_timeout_s, _time_left(deadline)),
        )
        try:
            return self._exchange(connection, path, authorization, deadline)
        except (OSError, http.client.HTTPException) as exc:
            if time.monotonic() >= deadline:
                raise TimeoutError("user-service total deadline reached") from exc
            raise
        finally:
            connection.close()

    def _exchange(
        self,
        connection: http.client.HTTPConnection,
        path: str,
        authorization: str,
        deadline: float,
    ) -> tuple[int, bytes]:
        connection.connect()
        sock = connection.sock
        if sock is None:
            raise OSError("no socket after connect")
        # The connect may have used up the budget: the socket timeout is taken from the deadline, not from the value
        # that was left before the connect. The watchdog stops a read that is blocked past the deadline.
        with _watchdog(sock, deadline):
            sock.settimeout(_time_left(deadline))
            connection.request(
                "GET",
                path,
                headers={"Authorization": authorization, "Accept": "application/json"},
            )
            response = connection.getresponse()
            # With no length and no keep-alive, getresponse() already closed the connection, so the response must be
            # closed here; connection.close() would not reach its file object.
            try:
                body = _read_body(response, sock, deadline)
            finally:
                response.close()
        return response.status, body


def _time_left(deadline: float) -> float:
    """Seconds left until the shared deadline. Raises TimeoutError when none are left."""
    left = deadline - time.monotonic()
    if left <= 0:
        raise TimeoutError("user-service total deadline reached")
    return left


def _read_body(response: http.client.HTTPResponse, sock: socket.socket, deadline: float) -> bytes:
    """Read the body in small chunks, checking the deadline before each read, so a slow sender cannot exceed it."""
    body = bytearray()
    while True:
        sock.settimeout(_time_left(deadline))
        chunk = response.read1(READ_CHUNK_BYTES)
        if not chunk:
            break
        body.extend(chunk)
        if len(body) > MAX_RESPONSE_BYTES:
            raise ResponseTooLargeError("user-service response is too large")
    # A read that the watchdog interrupted ends early with no error; an incomplete body must not be used.
    _time_left(deadline)
    return bytes(body)


@contextmanager
def _watchdog(sock: socket.socket, deadline: float) -> Iterator[None]:
    """Shut the socket down at the deadline, so that a read blocked in the header phase returns."""
    timer = threading.Timer(max(deadline - time.monotonic(), 0.0), _shutdown_quietly, args=(sock,))
    timer.daemon = True
    timer.start()
    try:
        yield
    finally:
        timer.cancel()
        timer.join()


def _shutdown_quietly(sock: socket.socket) -> None:
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        # The socket is already closed or reset, so there is nothing left to stop.
        return


def _parse_user(body: bytes, route: str) -> UserSummary:
    """Read id, role and accountStatus from a 200 body. Any other shape is a 503 (an upstream fault)."""
    try:
        payload: Any = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        payload = None
    if not isinstance(payload, dict):
        logger.warning("user-service returned a body that is not a JSON object: route=%s", route)
        raise service_unavailable()
    user_id = payload.get("id")
    role = payload.get("role")
    status = payload.get("accountStatus")
    if not isinstance(user_id, str) or canonical_uuid(user_id) is None:
        raise _malformed(route)
    if not isinstance(role, str) or role not in ROLE_VALUES:
        raise _malformed(route)
    if not isinstance(status, str):
        raise _malformed(route)
    return UserSummary(id=user_id.lower(), role=role, account_status=status)


def _malformed(route: str) -> ApiError:
    logger.warning("user-service returned an unexpected user record: route=%s", route)
    return service_unavailable()
