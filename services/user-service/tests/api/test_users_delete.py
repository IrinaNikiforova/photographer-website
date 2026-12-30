"""DELETE /api/v1/users/{userId}: ADMIN hard delete (REQ-001 AC-80 to AC-83, BR-53, BR-54; ADR-0011; design 5.9)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.api.conftest import Member
from tests.support import (
    SEED_ADMIN_EMAIL,
    VALID_EMAIL,
    VALID_PASSWORD,
    ApiClient,
    count_accounts,
    count_tokens,
    login,
    token_for,
    user_payload,
)

UNKNOWN_ID = "00000000-0000-4000-8000-000000000000"


@pytest.mark.ac("AC-80", "BR-53", "ADR-0011")
def test_admin_deletes_a_user_and_receives_a_json_body(
    api: ApiClient, admin_token: str, member: Member, db_path: Path
) -> None:
    response = api.call("DELETE", f"/api/v1/users/{member.id}", token=admin_token)
    assert response.status == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json == {"id": member.id, "deleted": True}
    assert count_accounts(db_path, VALID_EMAIL) == 0


@pytest.mark.ac("AC-80", "BR-53", "AC-34", "AC-36")
def test_deleted_user_cannot_be_read_logged_in_or_used_with_an_old_token(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    assert api.call("DELETE", f"/api/v1/users/{member.id}", token=admin_token).status == 200
    assert api.get(f"/api/v1/users/{member.id}", token=admin_token).status == 404
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 401
    assert api.get("/api/v1/users/me", token=member.token).status == 401


@pytest.mark.ac("ADR-0011", "BR-53")
def test_deleting_a_user_removes_its_tokens_by_cascade(
    api: ApiClient, admin_token: str, member: Member, db_path: Path
) -> None:
    login(api, VALID_EMAIL, VALID_PASSWORD)  # a second session of the same user
    before = count_tokens(db_path)
    assert api.call("DELETE", f"/api/v1/users/{member.id}", token=admin_token).status == 200
    # The admin's token stays; the member's two tokens are removed with the account.
    assert count_tokens(db_path) == before - 2


@pytest.mark.ac("ADR-0011", "BR-53", "OQ-078")
def test_a_deleted_email_can_be_registered_again_under_a_new_id(
    api: ApiClient, admin_token: str, member: Member
) -> None:
    assert api.call("DELETE", f"/api/v1/users/{member.id}", token=admin_token).status == 200
    again = api.post("/api/v1/users", body=user_payload())
    assert again.status == 201
    assert again.json["id"] != member.id


@pytest.mark.ac("AC-81", "BR-53", "BR-24")
def test_user_cannot_delete_their_own_account_or_another_one(
    api: ApiClient, member: Member, register_member: Callable[..., Member], db_path: Path
) -> None:
    other = register_member(email="other@example.com")
    own = api.call("DELETE", f"/api/v1/users/{member.id}", token=member.token)
    assert own.status == 403
    assert own.error_code == "ACCESS_DENIED"
    foreign = api.call("DELETE", f"/api/v1/users/{other.id}", token=member.token)
    assert foreign.status == 403
    assert foreign.error_code == "ACCESS_DENIED"
    assert count_accounts(db_path, VALID_EMAIL) == 1
    assert count_accounts(db_path, "other@example.com") == 1


@pytest.mark.ac("AC-81", "AC-83", "design 5.9")
def test_user_deleting_an_unknown_id_is_403_before_the_existence_check(api: ApiClient, member: Member) -> None:
    response = api.call("DELETE", f"/api/v1/users/{UNKNOWN_ID}", token=member.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"


@pytest.mark.ac("AC-82", "BR-53", "AC-36")
def test_delete_without_a_token_is_401_and_changes_nothing(api: ApiClient, member: Member, db_path: Path) -> None:
    response = api.call("DELETE", f"/api/v1/users/{member.id}")
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_REQUIRED"
    assert count_accounts(db_path, VALID_EMAIL) == 1


@pytest.mark.ac("AC-82", "ADR-0003")
def test_delete_with_an_invalid_token_is_401_and_changes_nothing(api: ApiClient, member: Member, db_path: Path) -> None:
    response = api.call("DELETE", f"/api/v1/users/{member.id}", token="not-a-real-token")
    assert response.status == 401
    assert count_accounts(db_path, VALID_EMAIL) == 1


@pytest.mark.ac("AC-83", "AC-34")
def test_admin_deleting_an_unknown_id_is_404(api: ApiClient, admin_token: str) -> None:
    response = api.call("DELETE", f"/api/v1/users/{UNKNOWN_ID}", token=admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("design 5.8", "design 5.9")
def test_malformed_id_is_404_for_an_admin_before_any_other_check(api: ApiClient, admin_token: str) -> None:
    response = api.call("DELETE", "/api/v1/users/not-a-uuid", token=admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("design 5.8", "design 5.9")
def test_malformed_id_is_404_for_a_user_not_403(api: ApiClient, member: Member) -> None:
    response = api.call("DELETE", "/api/v1/users/ME", token=member.token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("AC-113", "BR-53", "ADR-0011", "OQ-078")
def test_seed_admin_cannot_delete_their_own_account_and_gets_400(
    api: ApiClient, admin_token: str, db_path: Path
) -> None:
    own_id = api.get("/api/v1/users/me", token=admin_token).json["id"]
    response = api.call("DELETE", f"/api/v1/users/{own_id}", token=admin_token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.error_details == [
        {"field": "userId", "code": "VALUE_NOT_ALLOWED", "message": "An ADMIN cannot delete their own account."}
    ]
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 1
    assert api.get("/api/v1/users/me", token=admin_token).status == 200


@pytest.mark.ac("AC-113", "BR-53", "ADR-0011")
def test_non_seed_admin_cannot_delete_their_own_account_and_gets_400(
    api: ApiClient, make_admin: Callable[..., Member], db_path: Path
) -> None:
    admin = make_admin()
    response = api.call("DELETE", f"/api/v1/users/{admin.id}", token=admin.token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.error_details[0]["code"] == "VALUE_NOT_ALLOWED"
    assert count_accounts(db_path, admin.email) == 1
    assert api.get("/api/v1/users/me", token=admin.token).status == 200


@pytest.mark.ac("AC-80", "BR-53")
def test_admin_deletes_a_blocked_user_account(api: ApiClient, admin_token: str, member: Member, db_path: Path) -> None:
    assert api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "BLOCKED"}, token=admin_token).status == 200
    response = api.call("DELETE", f"/api/v1/users/{member.id}", token=admin_token)
    assert response.status == 200
    assert response.json == {"id": member.id, "deleted": True}
    assert count_accounts(db_path, VALID_EMAIL) == 0


@pytest.mark.ac("AC-80", "ADR-0011", "ADR-0016")
def test_deleting_an_account_removes_its_token_rows_and_its_token_stops_working(
    api: ApiClient, admin_token: str, member: Member, db_path: Path
) -> None:
    # Account removal is not revocation (ADR-0016 decision 6): the cascade of ADR-0011 removes the account's rows.
    before = count_tokens(db_path)
    response = api.call("DELETE", f"/api/v1/users/{member.id}", token=admin_token)
    assert response.status == 200
    assert count_tokens(db_path) == before - 1
    assert api.get("/api/v1/users/me", token=member.token).status == 401


@pytest.mark.ac("AC-80", "BR-53")
def test_non_seed_admin_deletes_a_user_account(
    api: ApiClient, make_admin: Callable[..., Member], member: Member, db_path: Path
) -> None:
    admin = make_admin()
    response = api.call("DELETE", f"/api/v1/users/{member.id}", token=admin.token)
    assert response.status == 200
    assert response.json == {"id": member.id, "deleted": True}
    assert count_accounts(db_path, VALID_EMAIL) == 0


@pytest.mark.ac("AC-107", "BR-53", "ADR-0011")
def test_non_seed_admin_cannot_delete_the_seed_admin(
    api: ApiClient, make_admin: Callable[..., Member], admin_token: str, db_path: Path
) -> None:
    seed_id = api.get("/api/v1/users/me", token=admin_token).json["id"]
    admin = make_admin()
    response = api.call("DELETE", f"/api/v1/users/{seed_id}", token=admin.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 1


@pytest.mark.ac("AC-107", "BR-53", "ADR-0011")
def test_non_seed_admin_cannot_delete_another_admin_in_either_status(
    api: ApiClient, make_admin: Callable[..., Member], admin_token: str, db_path: Path
) -> None:
    deleter = make_admin(email="deleter@example.com")
    active = make_admin(email="active-x@example.com")
    blocked = make_admin(email="blocked-x@example.com")
    assert api.patch(f"/api/v1/users/{blocked.id}", body={"accountStatus": "BLOCKED"}, token=admin_token).status == 200
    for target in (active, blocked):
        response = api.call("DELETE", f"/api/v1/users/{target.id}", token=deleter.token)
        assert response.status == 403
        assert response.error_code == "ACCESS_DENIED"
        assert count_accounts(db_path, target.email) == 1
    assert count_accounts(db_path, deleter.email) == 1


@pytest.mark.ac("AC-108", "BR-53", "BR-54")
def test_seed_admin_deletes_the_only_other_active_admin_and_stays_active(
    api: ApiClient, make_admin: Callable[..., Member], admin_token: str, db_path: Path
) -> None:
    other = make_admin()
    response = api.call("DELETE", f"/api/v1/users/{other.id}", token=admin_token)
    assert response.status == 200
    assert response.json == {"id": other.id, "deleted": True}
    assert count_accounts(db_path, other.email) == 0
    me = api.get("/api/v1/users/me", token=admin_token)
    assert me.status == 200
    assert me.json["accountStatus"] == "ACTIVE"
    assert api.get(f"/api/v1/users/{other.id}", token=admin_token).status == 404


@pytest.mark.ac("BR-54", "ADR-0011", "AC-80")
def test_admin_may_delete_another_admin_while_a_third_active_admin_remains(
    api: ApiClient, admin_token: str, db_path: Path
) -> None:
    created = api.post("/api/v1/users", body=user_payload(email="admin-b@example.com", role="ADMIN"), token=admin_token)
    assert created.status == 201
    api.post("/api/v1/users", body=user_payload(email="admin-c@example.com", role="ADMIN"), token=admin_token)
    doomed_token = token_for(api, "admin-b@example.com", VALID_PASSWORD)
    response = api.call("DELETE", f"/api/v1/users/{created.json['id']}", token=admin_token)
    assert response.status == 200
    assert response.json == {"id": created.json["id"], "deleted": True}
    assert count_accounts(db_path, "admin-b@example.com") == 0
    assert api.get("/api/v1/users/me", token=doomed_token).status == 401
