"""Admin writes re-check the calling ADMIN at save time (owner decision 2026-12-01). Real SQLite, no HTTP.

The `admin` record stands for a token authenticated while the ADMIN was ACTIVE. The account is then blocked or
demoted (or deleted) in the database by another request. Every admin write must be refused, and nothing may change.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest

from app.accounts import AccountService
from app.config import Settings
from app.context import ServiceDeps
from app.db import Database
from app.errors import ApiError, ErrorCode
from app.repository import UserRecord, delete_user, find_user_by_email, replace_user_profile
from app.security import PasswordHashingService
from app.seed import seed_admin_account
from tests.conftest import FakeClock
from tests.support import SEED_ADMIN_EMAIL, VALID_EMAIL, user_payload

SECOND_ADMIN_EMAIL = "second-admin@example.com"
BLOCKED_EMAIL = "blocked@example.com"
NEW_EMAIL = "new@example.com"
NEW_ADMIN_EMAIL = "new-admin@example.com"
CHANGED_AT = "2026-12-01T00:00:00Z"

WriteCall = Callable[[AccountService, UserRecord, "Targets"], object]


def _body(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload).encode("utf-8")


def _error_of(call: Callable[[], object]) -> ApiError:
    with pytest.raises(ApiError) as info:
        call()
    return info.value


@dataclass(frozen=True)
class Targets:
    user_id: str  # an ACTIVE USER
    blocked_id: str  # a BLOCKED USER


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
def admin(deps: ServiceDeps, settings: Settings) -> Iterator[UserRecord]:
    seed_admin_account(deps, settings)
    with deps.db.read() as conn:
        record = find_user_by_email(conn, SEED_ADMIN_EMAIL)
    assert record is not None
    yield record


def _rows(db_path: Path) -> list[tuple[str, ...]]:
    """Every account's id, e-mail, name, role, status and password hash, for an exact before and after check."""
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute(
            "SELECT id, email, first_name, role, account_status, password_hash FROM users ORDER BY id"
        ).fetchall()
    finally:
        connection.close()
    return [tuple(str(value) for value in row) for row in rows]


def _prepare(accounts: AccountService, admin: UserRecord) -> Targets:
    """Accounts the admin writes act on. A second ACTIVE ADMIN keeps the DELETE last-admin count above zero."""
    accounts.create_user(admin, _body(user_payload(email=SECOND_ADMIN_EMAIL, role="ADMIN")))
    user = accounts.create_user(admin, _body(user_payload(email=VALID_EMAIL)))
    blocked = accounts.create_user(admin, _body(user_payload(email=BLOCKED_EMAIL)))
    accounts.update_user(admin, blocked.id, _body({"accountStatus": "BLOCKED"}))
    return Targets(user_id=user.id, blocked_id=blocked.id)


def _change_caller(deps: ServiceDeps, admin: UserRecord, **changes: str) -> None:
    """Change the admin's stored row, as another request would after this caller was authenticated."""
    with deps.db.write() as conn:
        replace_user_profile(conn, replace(admin, updated_at=CHANGED_AT, **changes))


ADMIN_WRITES: list[tuple[str, WriteCall]] = [
    ("patch-other-user", lambda a, c, t: a.update_user(c, t.user_id, _body({"firstName": "Bea"}))),
    ("unblock-user", lambda a, c, t: a.update_user(c, t.blocked_id, _body({"accountStatus": "ACTIVE"}))),
    ("promote-to-admin", lambda a, c, t: a.update_user(c, t.user_id, _body({"role": "ADMIN"}))),
    ("reset-password", lambda a, c, t: a.change_password(c, t.user_id, _body({"newPassword": "Xyz9!!"}))),
    ("create-user", lambda a, c, t: a.create_user(c, _body(user_payload(email=NEW_EMAIL)))),
    ("create-admin", lambda a, c, t: a.create_user(c, _body(user_payload(email=NEW_ADMIN_EMAIL, role="ADMIN")))),
    ("delete-user", lambda a, c, t: a.delete_user(c, t.user_id)),
]
WRITE_IDS = [name for name, _ in ADMIN_WRITES]


@pytest.mark.ac("BR-25", "BR-29", "owner decision 2026-12-01")
@pytest.mark.parametrize(("name", "call"), ADMIN_WRITES, ids=WRITE_IDS)
def test_admin_write_is_refused_when_the_caller_was_blocked_after_authentication(
    name: str,
    call: WriteCall,
    accounts: AccountService,
    deps: ServiceDeps,
    settings: Settings,
    admin: UserRecord,
) -> None:
    targets = _prepare(accounts, admin)
    _change_caller(deps, admin, account_status="BLOCKED")
    before = _rows(settings.db_path)
    error = _error_of(lambda: call(accounts, admin, targets))
    assert error.status == 401
    assert error.code is ErrorCode.AUTHENTICATION_FAILED
    assert _rows(settings.db_path) == before


@pytest.mark.ac("BR-29", "BR-53", "owner decision 2026-12-01")
@pytest.mark.parametrize(("name", "call"), ADMIN_WRITES, ids=WRITE_IDS)
def test_admin_write_is_refused_when_the_caller_was_demoted_after_authentication(
    name: str,
    call: WriteCall,
    accounts: AccountService,
    deps: ServiceDeps,
    settings: Settings,
    admin: UserRecord,
) -> None:
    targets = _prepare(accounts, admin)
    _change_caller(deps, admin, role="USER")
    before = _rows(settings.db_path)
    error = _error_of(lambda: call(accounts, admin, targets))
    assert error.status == 403
    assert error.code is ErrorCode.ACCESS_DENIED
    assert _rows(settings.db_path) == before


@pytest.mark.ac("BR-29", "BR-41", "owner decision 2026-12-01")
@pytest.mark.parametrize(("name", "call"), ADMIN_WRITES, ids=WRITE_IDS)
def test_admin_write_is_allowed_while_the_caller_is_still_an_active_admin(
    name: str,
    call: WriteCall,
    accounts: AccountService,
    settings: Settings,
    admin: UserRecord,
) -> None:
    targets = _prepare(accounts, admin)
    before = _rows(settings.db_path)
    call(accounts, admin, targets)
    assert _rows(settings.db_path) != before, f"{name} did not change the store"


@pytest.mark.ac("BR-53", "BR-25", "AC-107", "owner decision 2026-12-01")
def test_admin_write_is_refused_when_the_caller_was_deleted_by_another_admin(
    accounts: AccountService, deps: ServiceDeps, settings: Settings, admin: UserRecord
) -> None:
    """The seed admin cannot be deleted by another ADMIN through the API (AC-107), so the caller's row is removed
    here directly, as a concurrent deletion would leave it. The next write by the old token is refused with 401."""
    targets = _prepare(accounts, admin)
    with deps.db.write() as conn:
        assert delete_user(conn, admin.id) == 1
    before = _rows(settings.db_path)
    error = _error_of(lambda: accounts.update_user(admin, targets.user_id, _body({"firstName": "Bea"})))
    assert error.status == 401
    assert error.code is ErrorCode.AUTHENTICATION_FAILED
    assert _rows(settings.db_path) == before


@pytest.mark.ac("BR-54", "BR-66", "AC-118", "owner decision 2026-12-01")
def test_blocked_caller_with_no_other_active_admin_is_403_on_delete(
    accounts: AccountService, deps: ServiceDeps, settings: Settings, admin: UserRecord
) -> None:
    """With no other ACTIVE ADMIN, a blocked caller gets 403 from the last-admin rule (BR-54, AC-118), not 401. The
    count of design 5.9 is no longer taken on delete; the shared check (design 5.4, step 3b) gives this answer."""
    user = accounts.create_user(admin, _body(user_payload(email=VALID_EMAIL)))
    _change_caller(deps, admin, account_status="BLOCKED")
    before = _rows(settings.db_path)
    error = _error_of(lambda: accounts.delete_user(admin, user.id))
    assert error.status == 403
    assert error.code is ErrorCode.ACCESS_DENIED
    assert _rows(settings.db_path) == before
