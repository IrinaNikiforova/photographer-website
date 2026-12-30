"""Unit tests for the user-service client: token validation, timeouts, retry and mapping (overview 3.7 and 4).

Calls go to the fake user-service over real sockets, so the timeouts and the connection handling are the real ones.
The budget tests at the end use a raw TCP server that sends bytes slower than the budget (a dribbling peer).
"""

from __future__ import annotations

import http.client
import socket
import threading
import time
from collections.abc import Callable

import pytest

from app.errors import ApiError
from app.userclient import UserServiceClient, UserSummary
from tests.fake_user_service import FakeAccount, FakeUserService
from tests.support import free_closed_port

ME = "/api/v1/users/me"


@pytest.fixture
def client(user_service: FakeUserService) -> UserServiceClient:
    return UserServiceClient(user_service.base_url, connect_timeout_s=1.0, total_timeout_s=3.0, retry_delay_s=0.0)


def _bearer(account: FakeAccount) -> str:
    return f"Bearer {account.token}"


@pytest.mark.ac("AC-3")
def test_valid_token_returns_only_id_role_and_status(client: UserServiceClient, member: FakeAccount) -> None:
    assert client.current_user(_bearer(member)) == UserSummary(id=member.id, role="USER", account_status="ACTIVE")


@pytest.mark.ac("AC-11")
def test_unknown_or_blocked_token_is_an_authentication_failure(
    client: UserServiceClient, user_service: FakeUserService, member: FakeAccount
) -> None:
    with pytest.raises(ApiError) as unknown:
        client.current_user("Bearer not-a-real-token")
    assert unknown.value.status == 401
    user_service.set_status(member, "BLOCKED")
    with pytest.raises(ApiError) as blocked:
        client.current_user(_bearer(member))
    assert blocked.value.status == 401


def test_a_200_with_a_status_other_than_active_is_refused_by_the_caller(
    client: UserServiceClient, user_service: FakeUserService, member: FakeAccount
) -> None:
    user_service.set_status(member, "BLOCKED")
    user_service.me_reports_blocked_as_active = True
    summary = client.current_user(_bearer(member))
    assert summary.account_status == "BLOCKED"


@pytest.mark.ac("AC-13")
def test_user_lookup_returns_the_account_or_none_for_an_unknown_id(
    client: UserServiceClient, admin: FakeAccount, member: FakeAccount
) -> None:
    found = client.user_by_id(_bearer(admin), member.id)
    assert found == UserSummary(id=member.id, role="USER", account_status="ACTIVE")
    assert client.user_by_id(_bearer(admin), "00000000-0000-4000-8000-000000000000") is None


def test_a_5xx_is_retried_once_and_a_second_answer_is_used(
    client: UserServiceClient, user_service: FakeUserService, member: FakeAccount
) -> None:
    user_service.fail_next = 1
    assert client.current_user(_bearer(member)).id == member.id
    assert user_service.paths_called(ME) == 2


def test_two_5xx_answers_end_as_service_unavailable(
    client: UserServiceClient, user_service: FakeUserService, member: FakeAccount
) -> None:
    user_service.always_unavailable = True
    with pytest.raises(ApiError) as caught:
        client.current_user(_bearer(member))
    assert caught.value.status == 503
    assert user_service.paths_called(ME) == 2


def test_a_total_timeout_is_service_unavailable_and_is_not_retried(
    user_service: FakeUserService, member: FakeAccount
) -> None:
    slow = UserServiceClient(user_service.base_url, connect_timeout_s=0.3, total_timeout_s=0.3, retry_delay_s=0.0)
    user_service.hang = True
    with pytest.raises(ApiError) as caught:
        slow.current_user(_bearer(member))
    assert caught.value.status == 503
    assert caught.value.code == "SERVICE_UNAVAILABLE"
    assert user_service.paths_called(ME) == 1


def test_a_refused_connection_is_service_unavailable(member: FakeAccount) -> None:
    unreachable = UserServiceClient(
        f"http://127.0.0.1:{free_closed_port()}", connect_timeout_s=1.0, total_timeout_s=3.0, retry_delay_s=0.0
    )
    with pytest.raises(ApiError) as caught:
        unreachable.current_user(_bearer(member))
    assert caught.value.status == 503


@pytest.mark.ac("overview 3.7")
def test_a_200_body_above_the_size_limit_is_service_unavailable_and_is_not_retried(
    client: UserServiceClient, user_service: FakeUserService, member: FakeAccount
) -> None:
    user_service.oversized_200 = True
    with pytest.raises(ApiError) as caught:
        client.current_user(_bearer(member))
    assert caught.value.status == 503
    assert caught.value.code == "SERVICE_UNAVAILABLE"
    assert user_service.paths_called(ME) == 1


def test_a_body_that_is_not_a_user_record_is_service_unavailable(
    client: UserServiceClient, user_service: FakeUserService, member: FakeAccount
) -> None:
    user_service.malformed_200 = True
    with pytest.raises(ApiError) as caught:
        client.current_user(_bearer(member))
    assert caught.value.status == 503


def test_results_are_never_cached(
    client: UserServiceClient, user_service: FakeUserService, member: FakeAccount
) -> None:
    client.current_user(_bearer(member))
    user_service.set_status(member, "BLOCKED")
    with pytest.raises(ApiError) as caught:
        client.current_user(_bearer(member))
    assert caught.value.status == 401
    assert user_service.paths_called(ME) == 2


def test_the_user_lookup_rejects_a_value_that_is_not_a_canonical_uuid(client: UserServiceClient) -> None:
    with pytest.raises(ValueError, match="canonical UUID"):
        client.user_by_id("Bearer x", "../../users/me")


def test_only_http_base_urls_are_accepted() -> None:
    with pytest.raises(ValueError, match="http URL"):
        UserServiceClient("https://user.internal", connect_timeout_s=1.0, total_timeout_s=3.0)


# ----- total budget: a slow peer must not extend the call beyond total_timeout_s -----

BUDGET_S = 0.5
CONNECT_DELAY_S = 0.3
# The budget plus scheduling slack. Without the fix the calls below end only when the scripted server gives up (5 s).
ELAPSED_LIMIT_S = 1.5
DRIP_INTERVAL_S = 0.1
SERVER_LIFETIME_S = 5.0

Script = Callable[[socket.socket, threading.Event], None]


class ScriptedServer:
    """A raw TCP server on 127.0.0.1 that runs one script on its first connection, then closes it.

    The script is stopped by the test (stop event) or by the client closing the connection, and never runs longer than
    SERVER_LIFETIME_S, so a failing test ends instead of hanging.
    """

    def __init__(self, script: Script) -> None:
        self._listener = socket.create_server(("127.0.0.1", 0))
        self._listener.settimeout(SERVER_LIFETIME_S)
        self._script = script
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, name="scripted-user-service", daemon=True)
        port = int(self._listener.getsockname()[1])
        self.base_url = f"http://127.0.0.1:{port}"

    def _serve(self) -> None:
        try:
            conn, _ = self._listener.accept()
        except TimeoutError:
            return  # no client connected within the server lifetime
        with conn:
            conn.settimeout(SERVER_LIFETIME_S)
            try:
                self._script(conn, self._stop)
            except OSError:
                # The client closed the connection first, which is how the client ends a refused call.
                return

    def __enter__(self) -> ScriptedServer:
        self._thread.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._stop.set()
        self._thread.join(timeout=SERVER_LIFETIME_S + 1)
        self._listener.close()


def _read_request(conn: socket.socket) -> None:
    received = b""
    while b"\r\n\r\n" not in received:
        chunk = conn.recv(4096)
        if not chunk:
            return
        received += chunk


def _drip(conn: socket.socket, unit: bytes, stop: threading.Event) -> None:
    """Send one unit at a time, slower than the budget, until the client goes away, the test stops or time runs out."""
    limit = time.monotonic() + SERVER_LIFETIME_S
    while not stop.is_set() and time.monotonic() < limit:
        conn.sendall(unit)
        stop.wait(DRIP_INTERVAL_S)


def _headers_then_a_dribbling_body(conn: socket.socket, stop: threading.Event) -> None:
    _read_request(conn)
    conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 1000\r\n\r\n")
    _drip(conn, b"{", stop)


def _a_dribbling_header_block(conn: socket.socket, stop: threading.Event) -> None:
    _read_request(conn)
    conn.sendall(b"HTTP/1.1 200 OK\r\n")
    _drip(conn, b"X", stop)  # header bytes that never end the header block


def _delay_connect(monkeypatch: pytest.MonkeyPatch, delay_s: float) -> None:
    """Make each connect wait delay_s before it runs.

    Localhost handshakes complete in the kernel without accept(), so a slow connect cannot be produced reliably here
    (a full listen backlog is platform-dependent). The delay is injected instead; nothing waits for a condition.
    """
    original = http.client.HTTPConnection.connect
    never_set = threading.Event()

    def delayed_connect(self: http.client.HTTPConnection) -> None:
        never_set.wait(delay_s)
        original(self)

    monkeypatch.setattr(http.client.HTTPConnection, "connect", delayed_connect)


def _timed_refusal(client: UserServiceClient, member: FakeAccount) -> tuple[ApiError, float]:
    started = time.monotonic()
    with pytest.raises(ApiError) as caught:
        client.current_user(_bearer(member))
    return caught.value, time.monotonic() - started


def _budgeted_client(server: ScriptedServer) -> UserServiceClient:
    return UserServiceClient(server.base_url, connect_timeout_s=1.0, total_timeout_s=BUDGET_S, retry_delay_s=0.0)


@pytest.mark.ac("overview 3.7")
def test_a_body_that_dribbles_in_small_pieces_ends_within_the_total_budget_as_503(member: FakeAccount) -> None:
    with ScriptedServer(_headers_then_a_dribbling_body) as server:
        error, elapsed = _timed_refusal(_budgeted_client(server), member)

    assert error.status == 503
    assert error.code == "SERVICE_UNAVAILABLE"
    assert elapsed < ELAPSED_LIMIT_S


@pytest.mark.ac("overview 3.7")
def test_a_slow_connect_leaves_only_the_rest_of_the_budget_for_a_dribbling_body(
    monkeypatch: pytest.MonkeyPatch, member: FakeAccount
) -> None:
    _delay_connect(monkeypatch, CONNECT_DELAY_S)
    with ScriptedServer(_headers_then_a_dribbling_body) as server:
        error, elapsed = _timed_refusal(_budgeted_client(server), member)

    assert error.status == 503
    assert error.code == "SERVICE_UNAVAILABLE"
    assert elapsed < ELAPSED_LIMIT_S


@pytest.mark.ac("overview 3.7")
def test_a_connect_that_uses_up_the_budget_is_503_and_no_request_is_sent(
    monkeypatch: pytest.MonkeyPatch, member: FakeAccount
) -> None:
    _delay_connect(monkeypatch, BUDGET_S + 0.3)
    received: list[bytes] = []

    def read_what_the_client_sends(conn: socket.socket, stop: threading.Event) -> None:
        received.append(conn.recv(4096))  # b"" when the client closes without having sent a request

    with ScriptedServer(read_what_the_client_sends) as server:
        error, elapsed = _timed_refusal(_budgeted_client(server), member)

    assert error.status == 503
    assert elapsed < ELAPSED_LIMIT_S
    assert received == [b""]


@pytest.mark.ac("overview 3.7")
def test_header_bytes_that_never_end_the_header_block_end_within_the_total_budget(member: FakeAccount) -> None:
    with ScriptedServer(_a_dribbling_header_block) as server:
        error, elapsed = _timed_refusal(_budgeted_client(server), member)

    assert error.status == 503
    assert error.code == "SERVICE_UNAVAILABLE"
    assert elapsed < ELAPSED_LIMIT_S
