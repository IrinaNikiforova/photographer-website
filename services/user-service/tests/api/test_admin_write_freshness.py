"""Admin writes over HTTP when the calling ADMIN is blocked after authentication (owner decision 2026-12-01).

The window between authentication and the save is simulated: the token check also blocks the ADMIN row in SQLite
and leaves the token row in place, as a concurrent request would. The second group checks the order of results
(404, then 400, then the caller check) and that parsing does not wait for the write lock.
"""

from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Callable
from pathlib import Path

import pytest

from app.repository import UserRecord
from app.sessions import SessionService
from tests.api.conftest import Member
from tests.support import (
    SEED_ADMIN_EMAIL,
    VALID_PASSWORD,
    ApiClient,
    count_accounts,
    login,
    read_user_row,
    token_for,
    user_payload,
)

SECOND_ADMIN_EMAIL = "second-admin@example.com"
NEW_ADMIN_EMAIL = "new-admin@example.com"
INVALID_BODY = {"phoneNumber": "12"}  # not E.164: a body error (400) on any update


def _set_status(db_path: Path, email: str, status: str) -> None:
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("UPDATE users SET account_status = ? WHERE email = ? COLLATE NOCASE", (status, email))
        connection.commit()
    finally:
        connection.close()


@pytest.fixture
def block_admin_after_authentication(monkeypatch: pytest.MonkeyPatch, db_path: Path) -> Callable[[str], None]:
    """After the next token check of the given ADMIN, block that ADMIN in the database (token row kept)."""

    def arm(email: str) -> None:
        original = SessionService.authenticate

        def authenticate_then_block(self: SessionService, token: str) -> UserRecord:
            result = original(self, token)
            _set_status(db_path, email, "BLOCKED")
            return result

        monkeypatch.setattr(SessionService, "authenticate", authenticate_then_block)

    return arm


def _second_active_admin(api: ApiClient, admin_token: str) -> None:
    """Another ACTIVE ADMIN, so that a blocked caller gets 401 rather than 403 (BR-66, AC-118)."""
    second = api.post("/api/v1/users", body=user_payload(email=SECOND_ADMIN_EMAIL, role="ADMIN"), token=admin_token)
    assert second.status == 201, second.raw


@pytest.mark.ac("BR-25", "BR-29", "BR-66", "AC-118", "owner decision 2026-12-01")
def test_patch_of_another_user_by_a_blocked_admin_is_401_and_changes_nothing(
    api: ApiClient,
    db_path: Path,
    admin_token: str,
    member: Member,
    block_admin_after_authentication: Callable[[str], None],
) -> None:
    _second_active_admin(api, admin_token)
    block_admin_after_authentication(SEED_ADMIN_EMAIL)
    response = api.patch(f"/api/v1/users/{member.id}", body={"firstName": "Bea"}, token=admin_token)
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert read_user_row(db_path, member.email)["first_name"] == "Ann"


@pytest.mark.ac("BR-25", "BR-54", "BR-66", "AC-118", "AC-85")
def test_patch_by_a_blocked_admin_with_no_other_active_admin_is_403_and_changes_nothing(
    api: ApiClient,
    db_path: Path,
    admin_token: str,
    member: Member,
    block_admin_after_authentication: Callable[[str], None],
) -> None:
    """The seed admin is the only ACTIVE ADMIN, so the last-admin rule (BR-54) gives 403, not 401 (AC-118)."""
    block_admin_after_authentication(SEED_ADMIN_EMAIL)
    response = api.patch(f"/api/v1/users/{member.id}", body={"firstName": "Bea"}, token=admin_token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert read_user_row(db_path, member.email)["first_name"] == "Ann"


@pytest.mark.ac("BR-25", "BR-43", "BR-66", "AC-118", "owner decision 2026-12-01")
def test_password_reset_by_a_blocked_admin_is_401_and_the_old_password_still_works(
    api: ApiClient,
    admin_token: str,
    member: Member,
    block_admin_after_authentication: Callable[[str], None],
) -> None:
    _second_active_admin(api, admin_token)
    block_admin_after_authentication(SEED_ADMIN_EMAIL)
    response = api.put(f"/api/v1/users/{member.id}/password", body={"newPassword": "Xyz9!!"}, token=admin_token)
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert login(api, member.email, member.password).status == 200


@pytest.mark.ac("BR-25", "BR-16", "BR-66", "AC-118", "owner decision 2026-12-01")
def test_admin_creation_by_a_blocked_admin_is_401_and_creates_nothing(
    api: ApiClient,
    db_path: Path,
    admin_token: str,
    block_admin_after_authentication: Callable[[str], None],
) -> None:
    _second_active_admin(api, admin_token)
    block_admin_after_authentication(SEED_ADMIN_EMAIL)
    response = api.post("/api/v1/users", body=user_payload(email=NEW_ADMIN_EMAIL, role="ADMIN"), token=admin_token)
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert count_accounts(db_path, NEW_ADMIN_EMAIL) == 0


@pytest.mark.ac("BR-25", "BR-66", "AC-118", "BR-29")
def test_blocked_non_seed_admin_is_401_on_every_write_while_the_seed_admin_is_active(
    api: ApiClient,
    db_path: Path,
    admin_token: str,
    member: Member,
    block_admin_after_authentication: Callable[[str], None],
) -> None:
    """A non-seed ADMIN blocked after authentication: the seed admin is another ACTIVE ADMIN, so 401 (AC-118)."""
    created = api.post("/api/v1/users", body=user_payload(email=SECOND_ADMIN_EMAIL, role="ADMIN"), token=admin_token)
    assert created.status == 201, created.raw
    second_token = token_for(api, SECOND_ADMIN_EMAIL, VALID_PASSWORD)
    block_admin_after_authentication(SECOND_ADMIN_EMAIL)
    response = api.patch(f"/api/v1/users/{member.id}", body={"firstName": "Bea"}, token=second_token)
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert read_user_row(db_path, member.email)["first_name"] == "Ann"


@pytest.mark.ac("BR-25", "BR-53", "owner decision 2026-12-01")
def test_delete_by_a_blocked_admin_is_401_and_keeps_the_account(
    api: ApiClient,
    db_path: Path,
    admin_token: str,
    member: Member,
    block_admin_after_authentication: Callable[[str], None],
) -> None:
    # A second ACTIVE ADMIN keeps the last-admin count above zero, so the caller check is what refuses.
    second = api.post("/api/v1/users", body=user_payload(email=SECOND_ADMIN_EMAIL, role="ADMIN"), token=admin_token)
    assert second.status == 201, second.raw
    block_admin_after_authentication(SEED_ADMIN_EMAIL)
    response = api.call("DELETE", f"/api/v1/users/{member.id}", token=admin_token)
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert count_accounts(db_path, member.email) == 1


@pytest.mark.ac("BR-29", "AC-46", "owner decision 2026-12-01")
def test_patch_by_an_active_admin_is_still_allowed(
    api: ApiClient, db_path: Path, admin_token: str, member: Member
) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"firstName": "Bea"}, token=admin_token)
    assert response.status == 200, response.raw
    assert read_user_row(db_path, member.email)["first_name"] == "Bea"


@pytest.mark.ac("BR-29", "owner decision 2026-12-01")
def test_invalid_body_is_400_without_waiting_for_the_write_lock(
    api: ApiClient, db_path: Path, admin_token: str, member: Member
) -> None:
    """Parsing and validation run before BEGIN IMMEDIATE. Another writer holds the lock here, so the old order
    would wait for the busy timeout and answer 503. The new order answers 400 at once."""
    holder = sqlite3.connect(db_path, isolation_level=None)
    holder.execute("BEGIN IMMEDIATE")
    try:
        response = api.patch(f"/api/v1/users/{member.id}", body=INVALID_BODY, token=admin_token)
    finally:
        holder.execute("ROLLBACK")
        holder.close()
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"


@pytest.mark.ac("design 2.2", "design 5.8", "owner decision 2026-12-01")
def test_unknown_target_is_404_before_the_body_is_checked(api: ApiClient, admin_token: str) -> None:
    response = api.patch(f"/api/v1/users/{uuid.uuid4()}", body=INVALID_BODY, token=admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("design 2.2", "owner decision 2026-12-01")
def test_body_error_is_reported_before_the_blocked_caller_check(
    api: ApiClient,
    admin_token: str,
    member: Member,
    block_admin_after_authentication: Callable[[str], None],
) -> None:
    block_admin_after_authentication(SEED_ADMIN_EMAIL)
    response = api.patch(f"/api/v1/users/{member.id}", body=INVALID_BODY, token=admin_token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
