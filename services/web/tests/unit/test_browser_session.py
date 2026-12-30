"""In-memory browser sessions: identifiers, expiry on the store clock, rotation, size limit, threads (ADR-0014 4, 5)."""

from __future__ import annotations

import threading
from collections.abc import Callable

import pytest

from app.browser_session import SESSION_COOKIE, SessionStore, is_well_formed_session_id, new_session_id
from tests.support import FakeClock

THREADS = 4
ROUNDS = 300
CAP = 5
THREAD_TIMEOUT_SECONDS = 30.0


def test_session_identifier_is_43_url_safe_characters_and_unique() -> None:
    first, second = new_session_id(), new_session_id()
    assert is_well_formed_session_id(first)
    assert first != second
    assert SESSION_COOKIE == "gn_session"


@pytest.mark.parametrize("value", [None, "", "short", "x" * 42 + "!", "x" * 44])
def test_malformed_identifiers_are_rejected(value: str | None) -> None:
    assert is_well_formed_session_id(value) is False


@pytest.mark.ac("AC-16")
def test_started_session_returns_its_token_and_role_until_it_expires() -> None:
    clock = FakeClock()
    store = SessionStore(max_entries=10, clock=clock)
    session_id = store.start("token-value", expires_in=60, role="USER")
    record = store.get(session_id)
    assert record is not None
    assert record.access_token == "token-value"
    assert record.role == "USER"
    clock.advance(59)
    assert store.get(session_id) is not None
    clock.advance(1)
    assert store.get(session_id) is None
    assert len(store) == 0


def test_rotation_gives_a_new_identifier_and_removal_forgets_the_record() -> None:
    store = SessionStore(max_entries=10, clock=FakeClock())
    first = store.start("token-a", expires_in=60, role="USER")
    second = store.start("token-b", expires_in=60, role="USER")
    assert first != second
    store.remove(first)
    assert store.get(first) is None
    record = store.get(second)
    assert record is not None and record.access_token == "token-b"


def test_unknown_or_missing_identifier_has_no_record() -> None:
    store = SessionStore(max_entries=10, clock=FakeClock())
    assert store.get(None) is None
    assert store.get(new_session_id()) is None
    store.remove(None)  # must not fail
    store.remove(new_session_id())  # removing an unknown identifier must not fail either


def test_full_store_drops_the_record_that_expires_first() -> None:
    clock = FakeClock()
    store = SessionStore(max_entries=2, clock=clock)
    early = store.start("early", expires_in=10, role="USER")
    late = store.start("late", expires_in=1000, role="USER")
    newest = store.start("newest", expires_in=1000, role="USER")
    assert store.get(early) is None
    assert store.get(late) is not None
    assert store.get(newest) is not None
    assert len(store) == 2


def test_max_entries_must_be_positive() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        SessionStore(max_entries=0, clock=FakeClock())


def run_concurrently(targets: list[Callable[[], None]]) -> list[BaseException]:
    """Run each target in its own thread, all released at once. Returns the exceptions the threads raised."""
    barrier = threading.Barrier(len(targets))
    errors: list[BaseException] = []
    errors_lock = threading.Lock()

    def wrap(target: Callable[[], None]) -> Callable[[], None]:
        def run() -> None:
            try:
                barrier.wait(timeout=THREAD_TIMEOUT_SECONDS)
                target()
            except BaseException as exc:  # collected and asserted by the test, never hidden
                with errors_lock:
                    errors.append(exc)

        return run

    threads = [threading.Thread(target=wrap(target), daemon=True) for target in targets]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=THREAD_TIMEOUT_SECONDS)
        assert not thread.is_alive(), "a store thread did not finish"
    return errors


def test_concurrent_start_get_and_len_raise_nothing_and_respect_the_cap() -> None:
    clock = FakeClock()
    store = SessionStore(max_entries=CAP, clock=clock)
    observed_sizes: list[int] = []

    def worker(index: int) -> Callable[[], None]:
        def work() -> None:
            previous = None
            for number in range(ROUNDS):
                session_id = store.start(f"token-{index}-{number}", expires_in=5, role="USER")
                store.get(session_id)  # may be None when another thread evicted it; both results are valid
                store.get(previous)
                observed_sizes.append(len(store))
                previous = session_id

        return work

    def advance_clock() -> None:
        for _ in range(ROUNDS):
            clock.advance(1)

    targets: list[Callable[[], None]] = [worker(index) for index in range(THREADS)]
    targets.append(advance_clock)
    errors = run_concurrently(targets)

    assert errors == []
    assert observed_sizes, "the workers recorded no sizes"
    assert max(observed_sizes) <= CAP
    assert len(store) <= CAP


def test_concurrent_reads_of_one_expired_identifier_do_not_fail() -> None:
    clock = FakeClock()
    store = SessionStore(max_entries=CAP, clock=clock)
    session_id = store.start("token", expires_in=1, role="USER")
    clock.advance(2)

    def read_expired() -> None:
        for _ in range(ROUNDS):
            assert store.get(session_id) is None

    errors = run_concurrently([read_expired for _ in range(THREADS)])
    assert errors == []
    assert len(store) == 0
