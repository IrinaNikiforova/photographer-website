"""Business rules at the service layer, with real SQLite and a fake clock (no HTTP).

Covers lockout at three failures, token rules, role rules and the age rule as the service applies them.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest

from app.accounts import AccountService
from app.config import Settings
from app.context import ServiceDeps
from app.db import Database
from app.errors import ApiError, ErrorCode
from app.repository import (
    UserRecord,
    delete_user,
    find_user_by_email,
    increment_failed_login,
    replace_user_profile,
)
from app.security import PasswordHashingService
from app.seed import seed_admin_account
from app.sessions import SessionService
from tests.conftest import FakeClock
from tests.support import SEED_ADMIN_EMAIL, VALID_EMAIL, VALID_PASSWORD, user_payload


def _body(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload).encode("utf-8")


@pytest.fixture
def deps(settings: Settings, clock: FakeClock) -> ServiceDeps:
    db = Database(settings.db_path, settings.sqlite_busy_timeout_ms)
    db.initialise()
    hasher = PasswordHashingService(memory_kib=8192, time_cost=1, parallelism=1, workers=2)
    return ServiceDeps(db=db, hasher=hasher, clock=clock, token_ttl_seconds=settings.token_ttl_seconds)


@pytest.fixture
def accounts(deps: ServiceDeps) -> AccountService:
    return AccountService(deps)


@pytest.fixture
def sessions(deps: ServiceDeps) -> SessionService:
    return SessionService(deps)


@pytest.fixture
def admin(deps: ServiceDeps, settings: Settings) -> Iterator[UserRecord]:
    seed_admin_account(deps, settings)
    with deps.db.read() as conn:
        record = find_user_by_email(conn, SEED_ADMIN_EMAIL)
    assert record is not None
    yield record


def _register(accounts: AccountService, **overrides: Any) -> UserRecord:
    return accounts.create_user(None, _body(user_payload(**overrides)))


def _error_of(call: Any) -> ApiError:
    with pytest.raises(ApiError) as info:
        call()
    return info.value


# ----- lockout (BR-35) -----


@pytest.mark.ac("AC-24", "AC-25", "BR-35")
def test_account_is_blocked_on_the_third_wrong_password(
    accounts: AccountService, sessions: SessionService, deps: ServiceDeps
) -> None:
    user = _register(accounts)
    wrong = _body({"email": VALID_EMAIL, "password": "Wrong1!"})
    for _ in range(2):
        assert _error_of(lambda: sessions.login(wrong)).code is ErrorCode.AUTHENTICATION_FAILED
    with deps.db.read() as conn:
        assert find_user_by_email(conn, VALID_EMAIL).account_status == "ACTIVE"  # type: ignore[union-attr]
    _error_of(lambda: sessions.login(wrong))
    with deps.db.read() as conn:
        row = find_user_by_email(conn, VALID_EMAIL)
    assert row is not None
    assert row.account_status == "BLOCKED"
    assert row.failed_login_attempts == 3
    assert row.id == user.id


@pytest.mark.ac("AC-27", "BR-25")
def test_blocked_account_gets_no_token_even_with_the_correct_password(
    accounts: AccountService, sessions: SessionService
) -> None:
    _register(accounts)
    wrong = _body({"email": VALID_EMAIL, "password": "Wrong1!"})
    for _ in range(3):
        _error_of(lambda: sessions.login(wrong))
    error = _error_of(lambda: sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD})))
    assert error.status == 401
    assert error.code is ErrorCode.AUTHENTICATION_FAILED


@pytest.mark.ac("AC-26", "BR-35")
def test_unknown_email_does_not_change_any_counter(
    accounts: AccountService, sessions: SessionService, deps: ServiceDeps
) -> None:
    _register(accounts)
    for _ in range(5):
        _error_of(lambda: sessions.login(_body({"email": "nobody@example.com", "password": "Wrong1!"})))
    with deps.db.read() as conn:
        row = find_user_by_email(conn, VALID_EMAIL)
    assert row is not None
    assert row.failed_login_attempts == 0
    assert row.account_status == "ACTIVE"


@pytest.mark.ac("BR-35", "OI-9")
def test_successful_login_resets_the_failed_login_counter(
    accounts: AccountService, sessions: SessionService, deps: ServiceDeps
) -> None:
    _register(accounts)
    wrong = _body({"email": VALID_EMAIL, "password": "Wrong1!"})
    _error_of(lambda: sessions.login(wrong))
    _error_of(lambda: sessions.login(wrong))
    sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD}))
    with deps.db.read() as conn:
        row = find_user_by_email(conn, VALID_EMAIL)
    assert row is not None
    assert row.failed_login_attempts == 0


@pytest.mark.ac("BR-35", "BR-25")
def test_attempts_against_a_blocked_account_do_not_move_the_counter(
    accounts: AccountService, sessions: SessionService, deps: ServiceDeps
) -> None:
    _register(accounts)
    wrong = _body({"email": VALID_EMAIL, "password": "Wrong1!"})
    for _ in range(3):
        _error_of(lambda: sessions.login(wrong))
    _error_of(lambda: sessions.login(wrong))
    with deps.db.read() as conn:
        row = find_user_by_email(conn, VALID_EMAIL)
    assert row is not None
    assert row.failed_login_attempts == 3


@pytest.mark.ac("BR-35")
def test_concurrent_wrong_passwords_are_not_lost(
    accounts: AccountService, sessions: SessionService, deps: ServiceDeps
) -> None:
    """The counter is one atomic UPDATE ... RETURNING (design section 4). Ten parallel failures end BLOCKED at 3."""
    _register(accounts)
    with deps.db.read() as conn:
        user = find_user_by_email(conn, VALID_EMAIL)
    assert user is not None
    outcomes: list[tuple[int, str] | None] = []
    lock = threading.Lock()

    def worker() -> None:
        with deps.db.write() as conn:
            outcome = increment_failed_login(conn, user.id, "2026-11-11T12:00:00Z", 3)
        with lock:
            outcomes.append(outcome)

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    counted = [outcome for outcome in outcomes if outcome is not None]
    assert len(counted) == 3
    assert sorted(counter for counter, _ in counted) == [1, 2, 3]
    final_counter, final_status = max(counted, key=lambda outcome: outcome[0])
    assert (final_counter, final_status) == (3, "BLOCKED")


@pytest.mark.ac("AC-27", "BR-25", "design 4 rule 5")
def test_account_blocked_between_verification_and_the_token_write_gets_401_and_no_token(
    accounts: AccountService, sessions: SessionService, deps: ServiceDeps, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deterministic race: the hook locks the account after the password check and reports a match.

    The conditional write in complete_login must then change no row, so the login fails and no token is stored.
    """
    _register(accounts)
    with deps.db.read() as conn:
        user = find_user_by_email(conn, VALID_EMAIL)
    assert user is not None
    hook_calls: list[str] = []

    def verify_then_lock(stored_hash: str, password: str) -> bool:
        hook_calls.append(user.id)
        with deps.db.write() as conn:
            replace_user_profile(conn, replace(user, account_status="BLOCKED", updated_at="2026-11-11T12:00:00Z"))
        return True

    monkeypatch.setattr(deps.hasher, "verify", verify_then_lock)
    error = _error_of(lambda: sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD})))
    assert error.status == 401
    assert error.code is ErrorCode.AUTHENTICATION_FAILED
    assert hook_calls == [user.id]
    with deps.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM auth_tokens").fetchone()[0] == 0
        row = find_user_by_email(conn, VALID_EMAIL)
    assert row is not None
    assert row.account_status == "BLOCKED"


# ----- tokens (ADR-0003, BR-39, BR-40) -----


@pytest.mark.ac("BR-39", "ADR-0003")
def test_token_is_valid_until_eight_hours_and_then_expires(
    accounts: AccountService, sessions: SessionService, clock: FakeClock
) -> None:
    _register(accounts)
    issued = sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD}))
    assert issued.expires_in == 28800
    clock.advance(28799)
    assert sessions.authenticate(issued.access_token).email == VALID_EMAIL
    clock.advance(1)
    error = _error_of(lambda: sessions.authenticate(issued.access_token))
    assert error.status == 401


@pytest.mark.ac("AC-28", "BR-25", "ADR-0003", "ADR-0016")
def test_locking_an_account_rejects_its_existing_token_at_the_next_request(
    accounts: AccountService, sessions: SessionService, admin: UserRecord
) -> None:
    _register(accounts)
    issued = sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD}))
    target = sessions.authenticate(issued.access_token)
    accounts.update_user(admin, target.id, _body({"accountStatus": "BLOCKED"}))
    assert _error_of(lambda: sessions.authenticate(issued.access_token)).status == 401


@pytest.mark.ac("AC-29", "BR-25", "ADR-0016")
def test_unblocked_account_token_works_again_until_its_own_expiry(
    accounts: AccountService, sessions: SessionService, admin: UserRecord, clock: FakeClock
) -> None:
    """ADR-0016 option A: the earlier token is not deleted by the lock, so it works after the unblock, and its
    expiry is still the one set at issuance (eight hours, absolute)."""
    user = _register(accounts)
    issued = sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD}))
    accounts.update_user(admin, user.id, _body({"accountStatus": "BLOCKED"}))
    assert _error_of(lambda: sessions.authenticate(issued.access_token)).status == 401
    accounts.update_user(admin, user.id, _body({"accountStatus": "ACTIVE"}))
    clock.advance(28799)
    assert sessions.authenticate(issued.access_token).email == VALID_EMAIL
    clock.advance(1)
    assert _error_of(lambda: sessions.authenticate(issued.access_token)).status == 401


@pytest.mark.ac("BR-29", "AC-47", "ADR-0003")
def test_role_is_read_on_every_request_not_copied_into_the_token(
    accounts: AccountService, sessions: SessionService, admin: UserRecord
) -> None:
    user = _register(accounts)
    issued = sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD}))
    assert sessions.authenticate(issued.access_token).role == "USER"
    accounts.update_user(admin, user.id, _body({"role": "ADMIN"}))
    assert sessions.authenticate(issued.access_token).role == "ADMIN"


@pytest.mark.ac("BR-43", "AC-54", "ADR-0016")
def test_admin_password_reset_does_not_end_the_token_of_the_target(
    accounts: AccountService, sessions: SessionService, admin: UserRecord, deps: ServiceDeps
) -> None:
    # ADR-0016 decision 2: an ADMIN reset deletes no token; the target's earlier token authenticates until expiry.
    user = _register(accounts)
    issued = sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD}))
    accounts.change_password(admin, user.id, _body({"newPassword": "Xyz9!!"}))
    assert sessions.authenticate(issued.access_token).id == user.id
    with deps.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM auth_tokens").fetchone()[0] == 1


@pytest.mark.ac("BR-43", "AC-53", "ADR-0016")
def test_own_password_change_does_not_end_the_token_that_made_it_or_any_other(
    accounts: AccountService, sessions: SessionService, deps: ServiceDeps
) -> None:
    # ADR-0016 decision 1: a token issued before the change still authenticates until its own expiry.
    user = _register(accounts)
    first = sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD}))
    second = sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD}))
    accounts.change_password(user, user.id, _body({"newPassword": "Xyz9!!"}))
    assert sessions.authenticate(first.access_token).id == user.id
    assert sessions.authenticate(second.access_token).id == user.id
    with deps.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM auth_tokens").fetchone()[0] == 2


# ----- roles and creation (BR-14 to BR-18, BR-41) -----


@pytest.mark.ac("AC-11", "BR-14")
def test_user_token_cannot_create_an_account(
    accounts: AccountService, sessions: SessionService, deps: ServiceDeps
) -> None:
    _register(accounts)
    user = sessions.authenticate(sessions.login(_body({"email": VALID_EMAIL, "password": VALID_PASSWORD})).access_token)
    error = _error_of(lambda: accounts.create_user(user, _body(user_payload(email="other@example.com"))))
    assert error.status == 403
    with deps.db.read() as conn:
        assert find_user_by_email(conn, "other@example.com") is None


@pytest.mark.ac("AC-15", "BR-16", "OI-1")
def test_anonymous_request_for_admin_role_is_refused_and_creates_nothing(
    accounts: AccountService, deps: ServiceDeps
) -> None:
    error = _error_of(lambda: accounts.create_user(None, _body(user_payload(role="ADMIN"))))
    assert error.status == 401
    with deps.db.read() as conn:
        assert find_user_by_email(conn, VALID_EMAIL) is None


@pytest.mark.ac("AC-8", "BR-3", "BR-15")
def test_system_set_fields_in_the_body_are_ignored(accounts: AccountService) -> None:
    user = _register(accounts, accountStatus="BLOCKED", failedLoginAttempts=9, createdAt="2001-01-01T00:00:00Z")
    assert user.account_status == "ACTIVE"
    assert user.failed_login_attempts == 0
    assert user.created_at != "2001-01-01T00:00:00Z"


@pytest.mark.ac("AC-13", "BR-41")
def test_admin_token_can_create_an_admin_account(
    accounts: AccountService, sessions: SessionService, admin: UserRecord
) -> None:
    created = accounts.create_user(admin, _body(user_payload(role="ADMIN")))
    assert created.role == "ADMIN"


@pytest.mark.ac("AC-14", "BR-41")
def test_only_an_admin_token_may_create_admin_accounts(accounts: AccountService, deps: ServiceDeps) -> None:
    _register(accounts)
    with deps.db.read() as conn:
        user = find_user_by_email(conn, VALID_EMAIL)
    assert user is not None
    error = _error_of(lambda: accounts.create_user(user, _body(user_payload(email="x@example.com", role="ADMIN"))))
    assert error.status == 403


@pytest.mark.ac("BR-28", "AC-43")
def test_admin_cannot_change_own_role_or_status(accounts: AccountService, admin: UserRecord) -> None:
    error = _error_of(lambda: accounts.update_user(admin, admin.id, _body({"role": "USER"})))
    assert error.status == 403


@pytest.mark.ac("AC-85", "BR-54", "OI-22")
@pytest.mark.parametrize("change", [{"accountStatus": "BLOCKED"}, {"role": "USER"}])
def test_block_or_demotion_is_refused_when_the_callers_own_status_changed_before_the_save(
    accounts: AccountService, deps: ServiceDeps, admin: UserRecord, change: dict[str, str]
) -> None:
    """The caller was authenticated as ACTIVE, then blocked by another request. Another ACTIVE ADMIN (the target
    itself, here) still exists, so the shared admin-write check answers 401 and nothing changes (BR-66, AC-118;
    owner decision 6, 2026-12-01). The 403 of the last-admin rule applies only when no other ACTIVE ADMIN exists."""
    other = accounts.create_user(admin, _body(user_payload(email="second-admin@example.com", role="ADMIN")))
    with deps.db.write() as conn:
        replace_user_profile(conn, replace(admin, account_status="BLOCKED", updated_at="2026-11-11T12:00:00Z"))
    error = _error_of(lambda: accounts.update_user(admin, other.id, _body(change)))
    assert error.status == 401
    assert error.code is ErrorCode.AUTHENTICATION_FAILED
    with deps.db.read() as conn:
        stored = find_user_by_email(conn, "second-admin@example.com")
    assert stored is not None
    assert (stored.role, stored.account_status) == ("ADMIN", "ACTIVE")


@pytest.mark.ac("AC-118", "BR-66", "ADR-0011")
def test_delete_is_refused_when_the_callers_own_status_changed_before_the_delete(
    accounts: AccountService, deps: ServiceDeps, admin: UserRecord
) -> None:
    """The shared admin-write check runs first on DELETE too: a blocked caller with another ACTIVE ADMIN gets 401."""
    other = accounts.create_user(admin, _body(user_payload(email="second-admin@example.com", role="ADMIN")))
    with deps.db.write() as conn:
        replace_user_profile(conn, replace(admin, account_status="BLOCKED", updated_at="2026-11-11T12:00:00Z"))
    error = _error_of(lambda: accounts.delete_user(admin, other.id))
    assert error.status == 401
    assert error.code is ErrorCode.AUTHENTICATION_FAILED
    with deps.db.read() as conn:
        assert find_user_by_email(conn, "second-admin@example.com") is not None


@pytest.mark.ac("AC-107", "ADR-0011", "OI-17")
def test_deleted_seed_admin_is_recreated_by_the_next_start(
    accounts: AccountService, deps: ServiceDeps, settings: Settings, admin: UserRecord
) -> None:
    """ADR-0011 decision 5 and OI-17: the seed admin cannot be deleted through the API (a non-seed ADMIN gets 403,
    AC-107), so the row is removed here directly, as outside the API. The next start recreates it with the flag."""
    second = accounts.create_user(admin, _body(user_payload(email="second-admin@example.com", role="ADMIN")))
    with pytest.raises(ApiError) as refused:
        accounts.delete_user(second, admin.id)
    assert refused.value.status == 403
    with deps.db.write() as conn:
        assert delete_user(conn, admin.id) == 1
    with deps.db.read() as conn:
        assert find_user_by_email(conn, SEED_ADMIN_EMAIL) is None
    assert seed_admin_account(deps, settings) is True
    with deps.db.read() as conn:
        recreated = find_user_by_email(conn, SEED_ADMIN_EMAIL)
    assert recreated is not None
    assert recreated.id != admin.id
    assert (recreated.role, recreated.account_status) == ("ADMIN", "ACTIVE")
    assert recreated.is_seed_admin is True


@pytest.mark.ac("BR-44", "AC-9", "AC-40")
def test_update_that_makes_the_user_younger_than_eighteen_is_rejected(accounts: AccountService) -> None:
    user = _register(accounts)
    error = _error_of(lambda: accounts.update_user(user, user.id, _body({"dateOfBirth": "2030-01-01"})))
    assert error.status == 400
    assert error.details[0].code.value == "MINIMUM_AGE_NOT_MET"


@pytest.mark.ac("AC-20", "AC-21", "BR-20")
def test_seed_admin_is_created_once_and_not_reset_on_restart(
    deps: ServiceDeps, settings: Settings, accounts: AccountService
) -> None:
    assert seed_admin_account(deps, settings) is True
    assert seed_admin_account(deps, settings) is False
    with deps.db.read() as conn:
        seeded = find_user_by_email(conn, SEED_ADMIN_EMAIL)
    assert seeded is not None
    assert (seeded.role, seeded.account_status, seeded.failed_login_attempts) == ("ADMIN", "ACTIVE", 0)
