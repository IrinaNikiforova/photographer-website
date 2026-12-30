"""POST /api/v1/sessions and token use: login, lockout, unblock, token rules (REQ-001 AC-23 to AC-30, AC-61, AC-62)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from argon2 import PasswordHasher

from app.config import Settings
from app.factory import create_application
from app.security import hash_token
from tests.api.conftest import Member, assert_no_secret_material
from tests.conftest import FakeClock
from tests.support import (
    SEED_ADMIN_EMAIL,
    TEST_SEED_PASSWORD,
    VALID_EMAIL,
    VALID_PASSWORD,
    ApiClient,
    count_accounts,
    count_tokens,
    login,
    read_user_row,
    running_server,
    set_password_hash,
    token_for,
    user_payload,
)

WRONG = "Wrong1!"


def _admin_view(api: ApiClient, admin_token: str, user_id: str) -> dict[str, Any]:
    response = api.get(f"/api/v1/users/{user_id}", token=admin_token)
    assert response.status == 200, response.raw
    body: dict[str, Any] = response.json
    return body


def _fail_login(api: ApiClient, email: str, times: int) -> None:
    for _ in range(times):
        assert login(api, email, WRONG).status == 401


@pytest.mark.ac("AC-23", "BR-46", "AC-61")
def test_seeded_admin_can_log_in_and_receives_a_bearer_token(api: ApiClient) -> None:
    response = login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD)
    assert response.status == 200
    assert set(response.json) == {"accessToken", "tokenType", "expiresIn"}
    assert response.json["tokenType"] == "Bearer"
    assert response.json["expiresIn"] == 28800
    assert len(response.json["accessToken"]) >= 32
    assert_no_secret_material(response.raw, TEST_SEED_PASSWORD)


@pytest.mark.ac("AC-61", "BR-46")
def test_login_token_works_on_protected_endpoints(api: ApiClient, member: Member) -> None:
    response = api.get("/api/v1/users/me", token=member.token)
    assert response.status == 200
    assert response.json["email"] == VALID_EMAIL


@pytest.mark.ac("AC-61", "OQ-006")
def test_login_email_is_case_insensitive(api: ApiClient, member: Member) -> None:
    assert login(api, "ANN@EXAMPLE.COM", VALID_PASSWORD).status == 200


@pytest.mark.ac("AC-62", "BR-35")
def test_wrong_password_is_401_without_token_and_counts_one_failure(
    api: ApiClient, member: Member, admin_token: str
) -> None:
    response = login(api, VALID_EMAIL, WRONG)
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert "accessToken" not in response.json.get("error", {})
    assert _admin_view(api, admin_token, member.id)["failedLoginAttempts"] == 1


@pytest.mark.ac("AC-24", "AC-25", "BR-35")
def test_account_is_active_after_two_failures_and_blocked_after_three(
    api: ApiClient, member: Member, admin_token: str
) -> None:
    _fail_login(api, VALID_EMAIL, 2)
    view = _admin_view(api, admin_token, member.id)
    assert view["accountStatus"] == "ACTIVE"
    assert view["failedLoginAttempts"] == 2
    _fail_login(api, VALID_EMAIL, 1)
    view = _admin_view(api, admin_token, member.id)
    assert view["accountStatus"] == "BLOCKED"
    assert view["failedLoginAttempts"] == 3


@pytest.mark.ac("AC-26", "BR-35", "OQ-012")
def test_unknown_email_failures_do_not_block_any_account(api: ApiClient, member: Member, admin_token: str) -> None:
    _fail_login(api, "nobody@example.com", 5)
    view = _admin_view(api, admin_token, member.id)
    assert view["accountStatus"] == "ACTIVE"
    assert view["failedLoginAttempts"] == 0


@pytest.mark.ac("AC-27", "BR-25")
def test_blocked_account_gets_401_even_with_the_correct_password(
    api: ApiClient, member: Member, admin_token: str
) -> None:
    _fail_login(api, VALID_EMAIL, 3)
    response = login(api, VALID_EMAIL, VALID_PASSWORD)
    assert response.status == 401
    assert "accessToken" not in response.json.get("error", {})


@pytest.mark.ac("AC-28", "BR-25", "ADR-0003")
def test_token_held_before_a_lockout_stops_working_at_once(api: ApiClient, member: Member) -> None:
    assert api.get(f"/api/v1/users/{member.id}", token=member.token).status == 200
    # Lock through the admin path. No token row is deleted; the status check on every request rejects the token
    # (ADR-0016, option A).
    admin = token_for(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD)
    assert api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "BLOCKED"}, token=admin).status == 200
    response = api.get(f"/api/v1/users/{member.id}", token=member.token)
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert api.get("/api/v1/users/me", token=member.token).status == 401


@pytest.mark.ac("AC-28", "BR-25", "ADR-0016")
def test_token_held_before_a_failed_login_lockout_stops_working_and_works_again_after_unblock(
    api: ApiClient, register_member: Any, admin_token: str, db_path: Path
) -> None:
    """ADR-0016 option A on the failed-login path: the lockout deletes no token row, the status check rejects the
    held token, and after an ADMIN unblock the same token works again until its own expiry."""
    holder: Member = register_member(email="lock@example.com")
    _fail_login(api, "lock@example.com", 2)
    before = count_tokens(db_path)
    _fail_login(api, "lock@example.com", 1)
    assert count_tokens(db_path) == before
    blocked = api.get("/api/v1/users/me", token=holder.token)
    assert blocked.status == 401
    assert blocked.error_code == "AUTHENTICATION_FAILED"
    assert _admin_view(api, admin_token, holder.id)["accountStatus"] == "BLOCKED"
    unblocked = api.patch(f"/api/v1/users/{holder.id}", body={"accountStatus": "ACTIVE"}, token=admin_token)
    assert unblocked.status == 200
    assert api.get("/api/v1/users/me", token=holder.token).status == 200


@pytest.mark.ac("AC-28", "BR-25", "ADR-0016")
def test_blocked_token_fails_at_the_next_request_and_works_again_after_unblock(
    api: ApiClient, member: Member, admin_token: str, db_path: Path
) -> None:
    # ADR-0016 option A: the lock deletes no token row. The token fails while BLOCKED and works again after the
    # unblock, until its own expiry (the expiry is checked in tests/unit/test_business_rules.py).
    before = count_tokens(db_path)
    assert api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "BLOCKED"}, token=admin_token).status == 200
    blocked = api.get("/api/v1/users/me", token=member.token)
    assert blocked.status == 401
    assert blocked.error_code == "AUTHENTICATION_FAILED"
    assert count_tokens(db_path) == before
    unblocked = api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "ACTIVE"}, token=admin_token)
    assert unblocked.status == 200
    assert api.get("/api/v1/users/me", token=member.token).status == 200


@pytest.mark.ac("AC-29", "BR-35", "OI-9")
def test_admin_unblock_restores_access_and_resets_the_counter(api: ApiClient, member: Member, admin_token: str) -> None:
    _fail_login(api, VALID_EMAIL, 3)
    response = api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "ACTIVE"}, token=admin_token)
    assert response.status == 200
    assert response.json["accountStatus"] == "ACTIVE"
    view = _admin_view(api, admin_token, member.id)
    assert view["failedLoginAttempts"] == 0
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


@pytest.mark.ac("AC-30", "BR-28", "BR-29")
def test_user_token_cannot_unblock_another_account(api: ApiClient, register_member: Any, admin_token: str) -> None:
    other: Member = register_member(email="other@example.com")
    blocked: Member = register_member(email="blocked@example.com")
    _fail_login(api, "blocked@example.com", 3)
    response = api.patch(f"/api/v1/users/{blocked.id}", body={"accountStatus": "ACTIVE"}, token=other.token)
    assert response.status == 403
    assert _admin_view(api, admin_token, blocked.id)["accountStatus"] == "BLOCKED"


@pytest.mark.ac("AC-26", "BR-46", "OQ-035")
def test_login_errors_have_the_same_body_for_unknown_email_and_wrong_password(api: ApiClient, member: Member) -> None:
    unknown = login(api, "nobody@example.com", WRONG)
    wrong = login(api, VALID_EMAIL, WRONG)
    assert unknown.status == wrong.status == 401
    assert unknown.json["error"]["code"] == wrong.json["error"]["code"]
    assert unknown.json["error"]["message"] == wrong.json["error"]["message"]


@pytest.mark.ac("BR-46", "AC-61")
def test_password_policy_is_not_checked_at_login(api: ApiClient, member: Member) -> None:
    response = login(api, VALID_EMAIL, "x")
    assert response.status == 401


@pytest.mark.ac("AC-88", "BR-35", "BR-36")
def test_correct_login_after_two_failures_sets_the_counter_to_zero_and_two_more_failures_do_not_block(
    api: ApiClient, member: Member, admin_token: str
) -> None:
    _fail_login(api, VALID_EMAIL, 2)
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200
    assert _admin_view(api, admin_token, member.id)["failedLoginAttempts"] == 0
    _fail_login(api, VALID_EMAIL, 2)
    view = _admin_view(api, admin_token, member.id)
    assert view["accountStatus"] == "ACTIVE"
    assert view["failedLoginAttempts"] == 2


@pytest.mark.ac("OI-9", "BR-35")
def test_successful_login_resets_the_failure_counter(api: ApiClient, member: Member, admin_token: str) -> None:
    _fail_login(api, VALID_EMAIL, 2)
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200
    _fail_login(api, VALID_EMAIL, 2)
    view = _admin_view(api, admin_token, member.id)
    assert view["accountStatus"] == "ACTIVE"
    assert view["failedLoginAttempts"] == 2


@pytest.mark.ac("overview 3.3", "ADR-0003")
def test_token_in_query_string_is_not_accepted(api: ApiClient, member: Member) -> None:
    response = api.get(f"/api/v1/users/me?access_token={member.token}")
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_REQUIRED"


@pytest.mark.ac("ADR-0003")
def test_token_in_body_is_not_accepted_for_protected_calls(api: ApiClient, member: Member) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"accessToken": member.token, "firstName": "X"})
    assert response.status == 401


@pytest.mark.ac("design 3.4", "AC-61")
def test_unknown_fields_in_the_login_body_are_ignored(api: ApiClient, member: Member) -> None:
    response = api.post(
        "/api/v1/sessions",
        body={"email": VALID_EMAIL, "password": VALID_PASSWORD, "remember": True, "role": "ADMIN"},
    )
    assert response.status == 200
    assert response.json["tokenType"] == "Bearer"


@pytest.mark.ac("AC-61", "overview 3.2")
@pytest.mark.parametrize(
    "body",
    [
        {"email": VALID_EMAIL},
        {"password": VALID_PASSWORD},
        {"email": "", "password": VALID_PASSWORD},
        {"email": VALID_EMAIL, "password": ""},
        {"email": 5, "password": VALID_PASSWORD},
        [VALID_EMAIL],
    ],
)
def test_invalid_login_bodies_are_400(api: ApiClient, body: Any) -> None:
    response = api.post("/api/v1/sessions", body=body)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"


@pytest.mark.ac("ADR-0003", "BR-39")
def test_token_is_stored_only_as_a_hash(api: ApiClient, member: Member, db_path: Path) -> None:
    import sqlite3

    connection = sqlite3.connect(db_path)
    try:
        hashes = [row[0] for row in connection.execute("SELECT token_hash FROM auth_tokens")]
    finally:
        connection.close()
    # The only session is the one from the member fixture: its stored value is exactly the SHA-256 of the token.
    assert hashes == [hash_token(member.token)]
    assert member.token not in hashes
    assert read_user_row(db_path, VALID_EMAIL)["password_hash"] != VALID_PASSWORD


@pytest.mark.ac("BR-35", "AC-24")
def test_user_created_by_admin_can_be_locked_by_wrong_passwords(api: ApiClient, admin_token: str) -> None:
    created = api.post("/api/v1/users", body=user_payload(email="carl@example.com"), token=admin_token)
    assert created.status == 201
    _fail_login(api, "carl@example.com", 3)
    assert login(api, "carl@example.com", VALID_PASSWORD).status == 401


@pytest.mark.ac("BR-39", "ADR-0003")
def test_login_response_with_a_token_is_not_cacheable(api: ApiClient, member: Member) -> None:
    response = login(api, VALID_EMAIL, VALID_PASSWORD)
    assert response.status == 200
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.ac("ADR-0004", "BR-9")
def test_login_rehashes_a_password_stored_with_older_argon2_parameters(
    api: ApiClient, member: Member, db_path: Path
) -> None:
    # The fixture hashes with memory 8192 KiB and time cost 1. This hash uses older, weaker parameters.
    older_hash = PasswordHasher(time_cost=1, memory_cost=4096, parallelism=1).hash(VALID_PASSWORD)
    set_password_hash(db_path, VALID_EMAIL, older_hash)

    response = login(api, VALID_EMAIL, VALID_PASSWORD)

    assert response.status == 200
    stored = read_user_row(db_path, VALID_EMAIL)["password_hash"]
    assert stored != older_hash
    assert "m=8192,t=1,p=1" in stored
    PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).verify(stored, VALID_PASSWORD)
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


# ----- Cache-Control on login refusals (BR-63; AC-62, AC-87, AC-27, AC-104, AC-109) -----


@pytest.mark.ac("BR-63", "AC-62", "AC-104")
def test_wrong_password_401_carries_cache_control_no_store(api: ApiClient, member: Member) -> None:
    response = login(api, VALID_EMAIL, WRONG)
    assert response.status == 401
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.ac("BR-63", "AC-87", "AC-104")
def test_wrong_password_on_a_blocked_account_is_401_no_store_and_the_counter_stays(
    api: ApiClient, member: Member, admin_token: str
) -> None:
    _fail_login(api, VALID_EMAIL, 3)
    response = login(api, VALID_EMAIL, WRONG)
    assert response.status == 401
    assert response.headers["cache-control"] == "no-store"
    assert _admin_view(api, admin_token, member.id)["failedLoginAttempts"] == 3


@pytest.mark.ac("BR-63", "AC-27", "BR-25")
def test_correct_password_on_a_blocked_account_is_401_with_no_token_and_no_store(
    api: ApiClient, member: Member
) -> None:
    _fail_login(api, VALID_EMAIL, 3)
    response = login(api, VALID_EMAIL, VALID_PASSWORD)
    assert response.status == 401
    assert response.headers["cache-control"] == "no-store"
    assert "accessToken" not in response.json.get("error", {})


@pytest.mark.ac("BR-63", "AC-26", "OQ-035")
def test_unknown_email_401_has_the_same_headers_as_a_wrong_password(api: ApiClient, member: Member) -> None:
    unknown = login(api, "nobody@example.com", WRONG)
    wrong = login(api, VALID_EMAIL, WRONG)
    assert unknown.status == wrong.status == 401
    assert unknown.headers["cache-control"] == wrong.headers["cache-control"] == "no-store"
    assert unknown.error_code == wrong.error_code == "AUTHENTICATION_FAILED"


@pytest.mark.ac("AC-109", "BR-63", "AC-61")
def test_successful_login_carries_cache_control_no_store_and_the_token(api: ApiClient, member: Member) -> None:
    response = login(api, VALID_EMAIL, VALID_PASSWORD)
    assert response.status == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json["tokenType"] == "Bearer"
    assert response.json["accessToken"]


@pytest.mark.ac("OQ-104", "BR-35", "BR-64")
def test_seed_admin_is_not_locked_by_three_failed_logins(api: ApiClient, admin_token: str) -> None:
    """Owner answer to OQ-104: the automatic lockout does not block the seed admin. Its counter still moves."""
    _fail_login(api, SEED_ADMIN_EMAIL, 3)
    seed_id = api.get("/api/v1/users/me", token=admin_token).json["id"]
    view = _admin_view(api, admin_token, seed_id)
    assert view["accountStatus"] == "ACTIVE"
    assert view["failedLoginAttempts"] == 3
    assert login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).status == 200


@pytest.mark.ac("AC-23", "BR-19", "BR-53", "BR-20")
def test_flagged_seed_admin_with_a_changed_email_logs_in_with_its_stored_password_not_the_seed_value(
    settings: Settings, clock: FakeClock
) -> None:
    """Plan 2.7 (n), owner rule 4: the flagged account logs in by its current e-mail and its stored password.

    SEED_ADMIN_PASSWORD is never compared with the stored password, so a restart with another seed value starts,
    creates nothing and changes nothing.
    """
    application = create_application(settings, clock)
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        token = token_for(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD)
        admin_id = api.get("/api/v1/users/me", token=token).json["id"]
        changed = api.patch(f"/api/v1/users/{admin_id}", body={"email": "renamed@example.com"}, token=token)
        assert changed.status == 200, changed.raw

    restarted = Settings(**{**settings.__dict__, "seed_admin_password": "Other9!!"})
    application = create_application(restarted, clock)  # must not raise: the flagged account is the seed admin

    assert count_accounts(settings.db_path) == 1
    with running_server(application) as server:
        api = ApiClient("127.0.0.1", server.effective_port)
        assert login(api, "renamed@example.com", TEST_SEED_PASSWORD).status == 200
        assert login(api, "renamed@example.com", "Other9!!").status == 401
        assert login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).status == 401
