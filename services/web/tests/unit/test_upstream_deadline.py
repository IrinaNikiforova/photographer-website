"""Total timeout of the HTTP transport: a slow or trickling upstream is cut at the budget (overview 3.7).

The tests use a local TCP server on 127.0.0.1 with a free port. The budget is injected through send(), so each test
finishes in about half a second. The default budget (1 s connect, 3 s total) is checked as a constant.
"""

from __future__ import annotations

import contextlib
import http.client
import socket
import socketserver
import threading
import time
from collections.abc import Callable, Iterator

import pytest

from app.upstream import (
    CONNECT_TIMEOUT_SECONDS,
    DEFAULT_TIMEOUTS,
    MAX_RESPONSE_BYTES,
    TOTAL_TIMEOUT_SECONDS,
    HttpClientTransport,
    Timeouts,
    UpstreamConnectionError,
    UpstreamProtocolError,
    UpstreamTimeout,
    _read_body,
)
from tests.support import FakeClock

SMALL_BUDGET = Timeouts(connect=1.0, total=0.5)
LARGE_BUDGET = Timeouts(connect=1.0, total=10.0)
DEADLINE = 10.0
CONTENT_LENGTH_HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n"
CHUNKED_HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n"
# An upper bound for scheduling on a busy machine. It is not a wait: the test fails only if the call overruns badly.
OVERRUN_ALLOWANCE_SECONDS = 1.5
TRICKLE_INTERVAL_SECONDS = 0.05
HEADERS = {"Accept": "application/json"}

Behaviour = Callable[[socket.socket, threading.Event], None]


def trickle_body(conn: socket.socket, stop: threading.Event) -> None:
    """Announces a long body and sends one byte at a time, so the body never ends within the budget."""
    conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 1000000\r\n\r\n")
    while not stop.is_set():
        conn.sendall(b"x")
        stop.wait(TRICKLE_INTERVAL_SECONDS)


def trickle_headers(conn: socket.socket, stop: threading.Event) -> None:
    """Sends header lines one at a time and never ends the header block."""
    conn.sendall(b"HTTP/1.1 200 OK\r\n")
    while not stop.is_set():
        conn.sendall(b"X-Slow: a\r\n")
        stop.wait(TRICKLE_INTERVAL_SECONDS)


def oversized_body(conn: socket.socket, stop: threading.Event) -> None:
    """Announces and sends one byte more than the response cap."""
    head = f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {MAX_RESPONSE_BYTES + 1}\r\n\r\n"
    conn.sendall(head.encode())
    conn.sendall(b"x" * (MAX_RESPONSE_BYTES + 1))


def complete_content_length(conn: socket.socket, stop: threading.Event) -> None:
    conn.sendall(CONTENT_LENGTH_HEAD % 5 + b"hello")


def complete_chunked(conn: socket.socket, stop: threading.Event) -> None:
    conn.sendall(CHUNKED_HEAD + b"5\r\nhello\r\n0\r\n\r\n")


def cut_content_length(conn: socket.socket, stop: threading.Event) -> None:
    """Declares 100 bytes, sends 10 and ends the stream (the handler returns and the socket closes)."""
    conn.sendall(CONTENT_LENGTH_HEAD % 100 + b"0123456789")


def cut_chunked(conn: socket.socket, stop: threading.Event) -> None:
    """Sends one chunk and ends the stream before the terminating chunk."""
    conn.sendall(CHUNKED_HEAD + b"5\r\nhello\r\n")


def stall_content_length(conn: socket.socket, stop: threading.Event) -> None:
    """Declares 100 bytes, sends 10 and keeps the connection open until the test ends."""
    conn.sendall(CONTENT_LENGTH_HEAD % 100 + b"0123456789")
    stop.wait()


def _read_request(conn: socket.socket) -> None:
    """Read the request head, so the server does not reply before the client has finished sending."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = conn.recv(4096)
        if not chunk:
            return
        data += chunk


@pytest.fixture
def serve() -> Iterator[Callable[[Behaviour], str]]:
    """Starts a local server for one behaviour and returns its URL. All servers are stopped when the test ends.

    The server runs in one thread and handles one connection at a time, so the thread count of a test does not change
    with the connections it makes. Each test makes one request.
    """
    stop = threading.Event()
    servers: list[tuple[socketserver.TCPServer, threading.Thread]] = []

    def start(behaviour: Behaviour) -> str:
        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                conn: socket.socket = self.request
                # A client that gives up closes the connection; the send then fails and the handler ends.
                with contextlib.suppress(OSError):
                    _read_request(conn)
                    behaviour(conn, stop)

        server = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        servers.append((server, thread))
        port = server.server_address[1]
        return f"http://127.0.0.1:{port}/api/v1/photos"

    yield start
    stop.set()
    for server, thread in servers:
        server.shutdown()
        server.server_close()
        thread.join()


def test_the_default_budget_is_one_second_to_connect_and_three_seconds_in_total() -> None:
    assert CONNECT_TIMEOUT_SECONDS == 1.0
    assert TOTAL_TIMEOUT_SECONDS == 3.0
    assert Timeouts(connect=1.0, total=3.0) == DEFAULT_TIMEOUTS


def test_a_trickling_body_is_cut_at_the_total_budget(serve: Callable[[Behaviour], str]) -> None:
    url = serve(trickle_body)
    started = time.monotonic()
    with pytest.raises(UpstreamTimeout, match="total timeout"):
        HttpClientTransport().send("GET", url, HEADERS, None, SMALL_BUDGET)
    elapsed = time.monotonic() - started
    assert elapsed >= SMALL_BUDGET.total
    assert elapsed < SMALL_BUDGET.total + OVERRUN_ALLOWANCE_SECONDS


def test_trickling_headers_are_cut_at_the_total_budget(serve: Callable[[Behaviour], str]) -> None:
    url = serve(trickle_headers)
    started = time.monotonic()
    with pytest.raises(UpstreamTimeout, match="total timeout"):
        HttpClientTransport().send("GET", url, HEADERS, None, SMALL_BUDGET)
    elapsed = time.monotonic() - started
    assert elapsed >= SMALL_BUDGET.total
    assert elapsed < SMALL_BUDGET.total + OVERRUN_ALLOWANCE_SECONDS


def test_a_body_over_the_size_cap_is_refused(serve: Callable[[Behaviour], str]) -> None:
    url = serve(oversized_body)
    with pytest.raises(UpstreamProtocolError, match="too large"):
        HttpClientTransport().send("GET", url, HEADERS, None, LARGE_BUDGET)


@contextlib.contextmanager
def response_over_socket(
    raw: bytes, *, close_server_end: bool
) -> Iterator[tuple[socket.socket, http.client.HTTPResponse]]:
    """A parsed response whose bytes come from a local socket pair. The server end is closed when close_server_end."""
    client_sock, server_sock = socket.socketpair()
    try:
        server_sock.sendall(raw)
        if close_server_end:
            server_sock.close()
        response = http.client.HTTPResponse(client_sock)
        response.begin()
        try:
            yield client_sock, response
        finally:
            response.close()
    finally:
        client_sock.close()
        server_sock.close()


def move_clock_on_read(
    response: http.client.HTTPResponse, clock: FakeClock, moment: float, *, at_end_only: bool
) -> None:
    """Moves the fake clock during a read: on every read, or only on the read that returns the end of the stream."""
    original_read1 = response.read1

    def read1(n: int = -1) -> bytes:
        data = original_read1(n)
        if not at_end_only or not data:
            clock.now = moment
        return data

    response.read1 = read1


def test_a_shutdown_from_another_thread_during_a_body_read_is_an_upstream_error_not_a_reply() -> None:
    raw = CONTENT_LENGTH_HEAD % 100 + b"0123456789"
    with response_over_socket(raw, close_server_end=False) as (sock, response):
        cutter = threading.Thread(target=sock.shutdown, args=(socket.SHUT_RDWR,))
        cutter.start()
        try:
            with pytest.raises(UpstreamConnectionError, match="incomplete"):
                _read_body(response, sock, time.monotonic() + LARGE_BUDGET.total)
        finally:
            cutter.join()


def test_a_content_length_body_that_ends_exactly_at_the_deadline_succeeds() -> None:
    clock = FakeClock(now=0.0)
    with response_over_socket(CONTENT_LENGTH_HEAD % 5 + b"hello", close_server_end=False) as (sock, response):
        move_clock_on_read(response, clock, DEADLINE, at_end_only=False)
        assert _read_body(response, sock, DEADLINE, clock) == b"hello"


def test_a_content_length_body_cut_when_the_deadline_passes_is_a_timeout_not_a_reply() -> None:
    clock = FakeClock(now=0.0)
    with response_over_socket(CONTENT_LENGTH_HEAD % 100 + b"abc", close_server_end=True) as (sock, response):
        move_clock_on_read(response, clock, DEADLINE, at_end_only=True)
        with pytest.raises(UpstreamTimeout, match="total timeout"):
            _read_body(response, sock, DEADLINE, clock)


def test_a_body_cut_by_the_server_is_an_upstream_error_not_a_reply(serve: Callable[[Behaviour], str]) -> None:
    url = serve(cut_content_length)
    with pytest.raises(UpstreamConnectionError, match="incomplete"):
        HttpClientTransport().send("GET", url, HEADERS, None, LARGE_BUDGET)


def test_a_chunked_body_cut_before_its_terminator_is_an_upstream_error_not_a_reply(
    serve: Callable[[Behaviour], str],
) -> None:
    url = serve(cut_chunked)
    with pytest.raises(UpstreamConnectionError):
        HttpClientTransport().send("GET", url, HEADERS, None, LARGE_BUDGET)


def test_a_stalled_body_ends_at_the_budget_as_a_timeout_not_a_reply(serve: Callable[[Behaviour], str]) -> None:
    url = serve(stall_content_length)
    with pytest.raises(UpstreamTimeout, match="total timeout"):
        HttpClientTransport().send("GET", url, HEADERS, None, SMALL_BUDGET)


def test_a_complete_content_length_body_is_returned(serve: Callable[[Behaviour], str]) -> None:
    url = serve(complete_content_length)
    reply = HttpClientTransport().send("GET", url, HEADERS, None, LARGE_BUDGET)
    assert reply.status == 200
    assert reply.body == b"hello"


def test_a_complete_chunked_body_is_returned(serve: Callable[[Behaviour], str]) -> None:
    url = serve(complete_chunked)
    reply = HttpClientTransport().send("GET", url, HEADERS, None, LARGE_BUDGET)
    assert reply.status == 200
    assert reply.body == b"hello"


def _timer_threads() -> list[threading.Thread]:
    return [thread for thread in threading.enumerate() if isinstance(thread, threading.Timer)]


def test_a_successful_call_leaves_no_watchdog_thread_behind(serve: Callable[[Behaviour], str]) -> None:
    url = serve(complete_content_length)
    baseline = threading.active_count()
    reply = HttpClientTransport().send("GET", url, HEADERS, None, LARGE_BUDGET)
    assert reply.body == b"hello"
    assert threading.active_count() == baseline
    assert _timer_threads() == []


@pytest.mark.parametrize(
    ("behaviour", "budget", "error"),
    [
        (cut_content_length, LARGE_BUDGET, UpstreamConnectionError),
        (stall_content_length, SMALL_BUDGET, UpstreamTimeout),
    ],
)
def test_an_error_call_leaves_no_watchdog_thread_behind(
    serve: Callable[[Behaviour], str],
    behaviour: Behaviour,
    budget: Timeouts,
    error: type[Exception],
) -> None:
    url = serve(behaviour)
    baseline = threading.active_count()
    with pytest.raises(error):
        HttpClientTransport().send("GET", url, HEADERS, None, budget)
    assert threading.active_count() == baseline
    assert _timer_threads() == []
