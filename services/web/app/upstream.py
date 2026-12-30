"""Outbound HTTP calls from the web frontend to the three REST APIs (overview 3.7, ADR-0014 decision 3).

- Every call has an explicit connect timeout (1 second) and a total timeout (3 seconds).
- The total budget starts before the connection is opened. It counts the time spent connecting, sending the request,
  and receiving the response headers and body. The connect step itself is bounded by the connect timeout, which applies
  to each address separately; the name lookup is not bounded (see the known limit below). The budget is enforced in
  three ways: the socket timeout is set to the time left before each socket operation; the body is read in chunks and
  the time left is checked before each chunk; and a timer shuts the socket down at the deadline, which stops a response
  whose headers trickle in. A body that ends early is an error, never a reply (see _require_complete).
- Known limit: the name lookup (getaddrinfo) has no timeout in the standard library, and the connect timeout applies to
  each address the lookup returns. A host name with several addresses can therefore take longer than 1 second to
  connect. This is documented in services/web/README.md.
- A retry happens at most once, and only for GET, and only after a connection failure or a 5xx.
  No retry follows a timeout, and no retry is made for POST, PUT or DELETE.
- The standard library is used (http.client). Proxy environment variables are not read.
"""

from __future__ import annotations

import http.client
import json
import logging
import socket
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final, Protocol
from urllib.parse import urlencode, urlsplit

from app.request_context import current_request_id

logger = logging.getLogger("web.upstream")

CONNECT_TIMEOUT_SECONDS: Final = 1.0
TOTAL_TIMEOUT_SECONDS: Final = 3.0
MAX_ATTEMPTS_GET: Final = 2
MAX_RESPONSE_BYTES: Final = 32 * 1024 * 1024  # a photo travels as base64 inside JSON (ADR-0008)
READ_CHUNK_BYTES: Final = 64 * 1024


class UpstreamError(Exception):
    """Base class for a failed outbound call. The caller maps it to a service-unavailable page."""


class UpstreamTimeout(UpstreamError):
    """The connect or the total timeout elapsed. Never retried (overview 3.7)."""


class UpstreamConnectionError(UpstreamError):
    """The connection failed or was reset before a response. Retried once for GET."""


class UpstreamProtocolError(UpstreamError):
    """The response is not usable, for example it is larger than MAX_RESPONSE_BYTES."""


@dataclass(frozen=True)
class Timeouts:
    connect: float
    total: float


DEFAULT_TIMEOUTS: Final = Timeouts(connect=CONNECT_TIMEOUT_SECONDS, total=TOTAL_TIMEOUT_SECONDS)


@dataclass(frozen=True)
class RawReply:
    status: int
    content_type: str
    body: bytes


class Transport(Protocol):
    """Sends one HTTP request and returns the reply. Raises an UpstreamError subclass on failure."""

    def send(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeouts: Timeouts,
    ) -> RawReply: ...


class _DeadlineTimer:
    """Shuts the socket down when the total budget runs out. This wakes a blocked read with an end of stream."""

    def __init__(self, sock: socket.socket, seconds: float) -> None:
        self._sock = sock
        self._timer = threading.Timer(max(0.0, seconds), self._expire)
        self._timer.daemon = True
        self._started = False

    def start(self) -> None:
        self._started = True
        self._timer.start()

    def stop(self) -> None:
        """Cancel the timer and wait for its thread to end, so that no thread outlives the call."""
        self._timer.cancel()
        if self._started:
            self._timer.join()

    def _expire(self) -> None:
        try:
            self._sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            # The exchange already ended and closed the socket. Nothing is left to stop.
            logger.debug("total timeout reached after the socket was closed")


def _time_left(deadline: float, clock: Callable[[], float] = time.monotonic) -> float:
    """Seconds left before the total deadline. Raises UpstreamTimeout when none are left."""
    left = deadline - clock()
    if left <= 0:
        raise UpstreamTimeout("total timeout")
    return left


def _read_body(
    response: http.client.HTTPResponse,
    sock: socket.socket,
    deadline: float,
    clock: Callable[[], float] = time.monotonic,
) -> bytes:
    """Read the body in chunks until it is complete. Each chunk waits at most the time left; the size is capped.

    A Content-Length body stops as soon as its last byte is read, so a body that ends exactly at the deadline succeeds.
    Any other end of stream goes through _require_complete.
    """
    chunks: list[bytes] = []
    size = 0
    while response.length != 0:
        sock.settimeout(_time_left(deadline, clock))
        chunk = response.read1(READ_CHUNK_BYTES)
        if not chunk:
            _require_complete(response, deadline, clock)
            break
        size += len(chunk)
        if size > MAX_RESPONSE_BYTES:
            raise UpstreamProtocolError("response too large")
        chunks.append(chunk)
    return b"".join(chunks)


def _require_complete(
    response: http.client.HTTPResponse,
    deadline: float,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Called when the stream ends. Returns only if the body is complete; otherwise raises an upstream error.

    The deadline timer also ends the stream, so an end of stream is never taken as proof of completeness by itself:
    - Content-Length: complete when every declared byte was read.
    - chunked: complete when the terminating chunk was read, which closes the response.
    - no length (close-delimited): the end of stream is the only end marker, so it counts only before the deadline.
    An incomplete body is a timeout when the deadline has passed, and a connection error otherwise.
    """
    if response.chunked:
        complete = response.isclosed()
    elif response.length is not None:
        complete = response.length == 0
    else:
        complete = clock() < deadline
    if complete:
        return
    if clock() >= deadline:
        raise UpstreamTimeout("total timeout")
    raise UpstreamConnectionError("response body is incomplete")


def _failure(exc: BaseException, deadline: float) -> UpstreamError:
    """Map a socket or http.client failure to the upstream error. A failure at or after the deadline is a timeout."""
    if isinstance(exc, TimeoutError) or time.monotonic() >= deadline:
        return UpstreamTimeout("total timeout")
    return UpstreamConnectionError("request failed")


class HttpClientTransport:
    """The production transport, on http.client. Opens one connection per call and closes it."""

    def send(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeouts: Timeouts,
    ) -> RawReply:
        deadline = time.monotonic() + timeouts.total
        parts = urlsplit(url)
        if parts.hostname is None:
            raise UpstreamProtocolError("URL has no host")
        target = parts.path + (f"?{parts.query}" if parts.query else "")
        connection_class = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
        connection = connection_class(parts.hostname, parts.port, timeout=timeouts.connect)
        response: http.client.HTTPResponse | None = None
        watchdog: _DeadlineTimer | None = None
        try:
            connection.connect()
            sock = connection.sock
            if sock is None:
                raise UpstreamConnectionError("connection failed")
            watchdog = _DeadlineTimer(sock, deadline - time.monotonic())
            watchdog.start()
            sock.settimeout(_time_left(deadline))
            connection.request(method, target, body=body, headers=dict(headers))
            response = connection.getresponse()
            data = _read_body(response, sock, deadline)
            return RawReply(
                status=response.status,
                content_type=response.getheader("Content-Type", ""),
                body=data,
            )
        except UpstreamError:
            raise
        except (OSError, http.client.HTTPException) as exc:
            raise _failure(exc, deadline) from exc
        finally:
            if response is not None:
                response.close()
            if watchdog is not None:
                watchdog.stop()
            connection.close()


@dataclass(frozen=True)
class ApiReply:
    """A reply from an API. The body is kept as bytes; json() parses it on demand."""

    status: int
    content_type: str
    body: bytes

    def json(self) -> Any:
        """The parsed JSON body, or None when the body is not JSON."""
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return None


class UpstreamClient:
    """Calls one API. The base URL comes from configuration; paths are the operation paths of the contract."""

    def __init__(self, service_name: str, base_url: str, transport: Transport) -> None:
        self._service_name = service_name
        self._base_url = base_url.rstrip("/")
        self._transport = transport

    @property
    def service_name(self) -> str:
        return self._service_name

    def call(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        json_body: Mapping[str, object] | None = None,
        query: Mapping[str, str] | None = None,
    ) -> ApiReply:
        """Send one request. Returns the reply for any HTTP status; raises UpstreamError when no reply arrives."""
        url = self._base_url + path
        if query:
            url += "?" + urlencode(query)
        headers = self._headers(token, json_body is not None)
        payload = None if json_body is None else json.dumps(json_body).encode("utf-8")
        attempts = MAX_ATTEMPTS_GET if method == "GET" else 1
        for attempt in range(1, attempts + 1):
            is_last = attempt == attempts
            try:
                raw = self._transport.send(method, url, headers, payload, DEFAULT_TIMEOUTS)
            except UpstreamConnectionError:
                logger.warning(
                    "service=%s method=%s path=%s attempt=%d connection failed",
                    self._service_name,
                    method,
                    path,
                    attempt,
                )
                if is_last:
                    raise
                continue
            except UpstreamTimeout:
                logger.warning("service=%s method=%s path=%s timeout", self._service_name, method, path)
                raise
            if raw.status >= 500 and not is_last:
                logger.warning(
                    "service=%s method=%s path=%s status=%d attempt=%d",
                    self._service_name,
                    method,
                    path,
                    raw.status,
                    attempt,
                )
                continue
            return ApiReply(status=raw.status, content_type=raw.content_type, body=raw.body)
        raise UpstreamConnectionError("no attempt was made")  # unreachable: the loop returns or raises

    @staticmethod
    def _headers(token: str | None, has_body: bool) -> dict[str, str]:
        headers = {"Accept": "application/json", "X-Request-ID": current_request_id()}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if has_body:
            headers["Content-Type"] = "application/json"
        return headers
