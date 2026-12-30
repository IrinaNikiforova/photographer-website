"""Changes to an ADMIN account by another ADMIN: the seed-only rules over HTTP (REQ-001 AC-110 to AC-117, BR-29,
BR-43, BR-64, BR-65; ADR-0011 amendments; design sections 5.4 and 5.5).

A USER target is not covered here: any ADMIN may change its status, role and profile (AC-112). The stored-value
reading (AC-117, owner decision 4): a value equal to the stored one is accepted with no change; a differing one is
refused with 403 for a non-seed ADMIN, and nothing in the request is applied.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tests.api.conftest import Member
from tests.support import (
    SEED_ADMIN_EMAIL,
    TEST_SEED_PASSWORD,
    VALID_EMAIL,
    ApiClient,
    login,
    read_user_row,
    token_for,
)

ADMIN_X_EMAIL = "admin-x@example.com"
ADMIN_Y_EMAIL = "admin-y@example.com"
TRACKED_COLUMNS = ("email", "role", "account_status", "first_name", "last_name", "phone_number", "date_of_birth")


def _stored(db_path: Path, email: str) -> dict[str, Any]:
    row = read_user_row(db_path, email)
    return {column: row[column] for column in TRACKED_COLUMNS}


def _login_ok(api: ApiClient, email: str, password: str) -> bool:
    return login(api, email, password).status == 200


@pytest.fixture
def actor(make_admin: Callable[..., Member]) -> Member:
    """A non-seed ADMIN that acts on other ADMIN accounts."""
    return make_admin(email="actor@example.com")


@pytest.fixture
def target(make_admin: Callable[..., Member]) -> Member:
    """Another non-seed ADMIN, the account the actor tries to change. Created with the default profile."""
    return make_admin(email=ADMIN_X_EMAIL)


# ----- AC-110, AC-111: block, unblock and role of another ADMIN -----


@pytest.mark.ac("AC-110", "BR-29", "BR-53")
def test_non_seed_admin_cannot_block_another_admin_and_nothing_changes(
    api: ApiClient, actor: Member, target: Member, db_path: Path
) -> None:
    before = _stored(db_path, target.email)
    response = api.patch(f"/api/v1/users/{target.id}", body={"accountStatus": "BLOCKED"}, token=actor.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert _stored(db_path, target.email) == before


@pytest.mark.ac("AC-110", "BR-29")
def test_non_seed_admin_cannot_unblock_a_blocked_admin(
    api: ApiClient, admin_token: str, actor: Member, target: Member, db_path: Path
) -> None:
    assert api.patch(f"/api/v1/users/{target.id}", body={"accountStatus": "BLOCKED"}, token=admin_token).status == 200
    response = api.patch(f"/api/v1/users/{target.id}", body={"accountStatus": "ACTIVE"}, token=actor.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert read_user_row(db_path, target.email)["account_status"] == "BLOCKED"


@pytest.mark.ac("AC-110", "BR-29")
def test_non_seed_admin_cannot_demote_another_admin_to_user(
    api: ApiClient, actor: Member, target: Member, db_path: Path
) -> None:
    before = _stored(db_path, target.email)
    response = api.patch(f"/api/v1/users/{target.id}", body={"role": "USER"}, token=actor.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert _stored(db_path, target.email) == before


@pytest.mark.ac("AC-110", "AC-117", "BR-65")
def test_non_seed_admin_sending_the_current_role_and_status_of_an_admin_gets_200_and_no_change(
    api: ApiClient, actor: Member, target: Member, db_path: Path
) -> None:
    before = _stored(db_path, target.email)
    response = api.patch(
        f"/api/v1/users/{target.id}", body={"role": "ADMIN", "accountStatus": "ACTIVE"}, token=actor.token
    )
    assert response.status == 200, response.raw
    assert _stored(db_path, target.email) == before


@pytest.mark.ac("AC-117", "BR-65")
def test_non_seed_admin_sending_the_stored_blocked_status_of_a_blocked_admin_gets_200_and_no_change(
    api: ApiClient, admin_token: str, actor: Member, target: Member, db_path: Path
) -> None:
    assert api.patch(f"/api/v1/users/{target.id}", body={"accountStatus": "BLOCKED"}, token=admin_token).status == 200
    before = _stored(db_path, target.email)
    response = api.patch(f"/api/v1/users/{target.id}", body={"accountStatus": "BLOCKED"}, token=actor.token)
    assert response.status == 200, response.raw
    assert _stored(db_path, target.email) == before


@pytest.mark.ac("AC-110", "AC-115", "BR-29")
def test_a_refused_admin_change_applies_none_of_the_other_fields_of_the_request(
    api: ApiClient, actor: Member, target: Member, db_path: Path
) -> None:
    before = _stored(db_path, target.email)
    response = api.patch(
        f"/api/v1/users/{target.id}",
        body={"accountStatus": "BLOCKED", "firstName": "Bea"},
        token=actor.token,
    )
    assert response.status == 403
    assert _stored(db_path, target.email) == before


@pytest.mark.ac("AC-111", "BR-29", "BR-54")
def test_seed_admin_blocks_unblocks_and_demotes_another_admin(
    api: ApiClient, admin_token: str, target: Member, db_path: Path
) -> None:
    blocked = api.patch(f"/api/v1/users/{target.id}", body={"accountStatus": "BLOCKED"}, token=admin_token)
    assert blocked.status == 200
    assert blocked.json["accountStatus"] == "BLOCKED"
    unblocked = api.patch(f"/api/v1/users/{target.id}", body={"accountStatus": "ACTIVE"}, token=admin_token)
    assert unblocked.status == 200
    demoted = api.patch(f"/api/v1/users/{target.id}", body={"role": "USER"}, token=admin_token)
    assert demoted.status == 200
    assert demoted.json["role"] == "USER"
    assert read_user_row(db_path, target.email)["role"] == "USER"


@pytest.mark.ac("AC-112", "BR-29")
def test_any_admin_blocks_unblocks_and_changes_the_role_of_a_user_account(
    api: ApiClient, actor: Member, member: Member, db_path: Path
) -> None:
    for body in ({"accountStatus": "BLOCKED"}, {"accountStatus": "ACTIVE"}, {"role": "ADMIN"}):
        response = api.patch(f"/api/v1/users/{member.id}", body=body, token=actor.token)
        assert response.status == 200, response.raw
    assert read_user_row(db_path, VALID_EMAIL)["role"] == "ADMIN"


# ----- AC-114: the seed admin cannot be blocked -----


@pytest.mark.ac("AC-114", "BR-64", "BR-28")
def test_seed_admin_cannot_block_itself(api: ApiClient, admin_token: str, db_path: Path) -> None:
    before = _stored(db_path, SEED_ADMIN_EMAIL)
    response = api.patch(
        f"/api/v1/users/{api.get('/api/v1/users/me', token=admin_token).json['id']}",
        body={"accountStatus": "BLOCKED"},
        token=admin_token,
    )
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert _stored(db_path, SEED_ADMIN_EMAIL) == before
    assert _login_ok(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD)


@pytest.mark.ac("AC-114", "BR-64")
def test_another_admin_cannot_block_the_seed_admin_and_nothing_changes(
    api: ApiClient, admin_token: str, actor: Member, db_path: Path
) -> None:
    seed_id = api.get("/api/v1/users/me", token=admin_token).json["id"]
    before_seed = _stored(db_path, SEED_ADMIN_EMAIL)
    before_actor = _stored(db_path, actor.email)
    response = api.patch(f"/api/v1/users/{seed_id}", body={"accountStatus": "BLOCKED"}, token=actor.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert _stored(db_path, SEED_ADMIN_EMAIL) == before_seed
    assert _stored(db_path, actor.email) == before_actor


@pytest.mark.ac("AC-114", "BR-64")
def test_seed_block_refusal_applies_nothing_else_of_the_request(
    api: ApiClient, admin_token: str, actor: Member, db_path: Path
) -> None:
    seed_id = api.get("/api/v1/users/me", token=admin_token).json["id"]
    response = api.patch(
        f"/api/v1/users/{seed_id}",
        body={"accountStatus": "BLOCKED", "firstName": "Bea"},
        token=actor.token,
    )
    assert response.status == 403
    assert read_user_row(db_path, SEED_ADMIN_EMAIL)["first_name"] == "Admin"


# ----- AC-115, AC-116: profile fields and forced password reset of another ADMIN -----

PROFILE_CHANGES: list[dict[str, Any]] = [
    {"firstName": "Bea"},
    {"lastName": "Changed"},
    {"phoneNumber": "+4915112345678"},
    {"email": "changed@example.com"},
    {"dateOfBirth": "1985-03-03"},
]


@pytest.mark.ac("AC-115", "BR-29", "OQ-102")
@pytest.mark.parametrize("change", PROFILE_CHANGES, ids=[next(iter(item)) for item in PROFILE_CHANGES])
def test_non_seed_admin_cannot_change_a_profile_field_of_another_admin(
    api: ApiClient, actor: Member, target: Member, db_path: Path, change: dict[str, Any]
) -> None:
    before = _stored(db_path, target.email)
    response = api.patch(f"/api/v1/users/{target.id}", body=change, token=actor.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert _stored(db_path, target.email) == before


@pytest.mark.ac("AC-115", "BR-29")
def test_non_seed_admin_cannot_change_the_profile_of_the_seed_admin(
    api: ApiClient, actor: Member, db_path: Path
) -> None:
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    before = _stored(db_path, SEED_ADMIN_EMAIL)
    response = api.patch(f"/api/v1/users/{seed_id}", body={"lastName": "Changed"}, token=actor.token)
    assert response.status == 403
    assert _stored(db_path, SEED_ADMIN_EMAIL) == before


@pytest.mark.ac("AC-116", "BR-29")
def test_seed_admin_changes_the_profile_of_another_admin(api: ApiClient, admin_token: str, target: Member) -> None:
    response = api.patch(f"/api/v1/users/{target.id}", body={"firstName": "Bea"}, token=admin_token)
    assert response.status == 200, response.raw
    assert response.json["firstName"] == "Bea"


@pytest.mark.ac("AC-115", "AC-117", "OI-27")
def test_non_seed_admin_sending_the_stored_profile_values_of_an_admin_gets_200_and_no_change(
    api: ApiClient, actor: Member, target: Member, db_path: Path
) -> None:
    """Owner decision 4 for the profile fields (OI-27, to be confirmed): equal values are not a change."""
    before = _stored(db_path, target.email)
    response = api.patch(
        f"/api/v1/users/{target.id}",
        body={
            "firstName": before["first_name"],
            "lastName": before["last_name"],
            "dateOfBirth": before["date_of_birth"],
            "phoneNumber": None,
            "email": before["email"],
        },
        token=actor.token,
    )
    assert response.status == 200, response.raw
    assert _stored(db_path, target.email) == before


@pytest.mark.ac("AC-115", "AC-117", "OI-27")
def test_non_seed_admin_sending_one_differing_profile_value_gets_403_for_the_whole_request(
    api: ApiClient, actor: Member, target: Member, db_path: Path
) -> None:
    before = _stored(db_path, target.email)
    response = api.patch(
        f"/api/v1/users/{target.id}",
        body={"firstName": before["first_name"], "lastName": "Changed"},
        token=actor.token,
    )
    assert response.status == 403
    assert _stored(db_path, target.email) == before


@pytest.mark.ac("AC-115", "BR-43")
def test_non_seed_admin_cannot_force_a_password_reset_of_another_admin(
    api: ApiClient, actor: Member, target: Member, db_path: Path
) -> None:
    target_token = token_for(api, target.email, target.password)
    response = api.put(
        f"/api/v1/users/{target.id}/password",
        body={"newPassword": "Xyz9!!"},
        token=actor.token,
    )
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert _login_ok(api, target.email, target.password)
    assert not _login_ok(api, target.email, "Xyz9!!")
    assert api.get("/api/v1/users/me", token=target_token).status == 200


@pytest.mark.ac("AC-115", "BR-43")
def test_non_seed_admin_cannot_force_a_password_reset_of_the_seed_admin(
    api: ApiClient, actor: Member, db_path: Path
) -> None:
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    response = api.put(f"/api/v1/users/{seed_id}/password", body={"newPassword": "Xyz9!!"}, token=actor.token)
    assert response.status == 403
    assert _login_ok(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD)


@pytest.mark.ac("AC-116", "BR-43", "AC-54")
def test_seed_admin_forces_a_password_reset_of_another_admin(api: ApiClient, admin_token: str, target: Member) -> None:
    response = api.put(f"/api/v1/users/{target.id}/password", body={"newPassword": "Xyz9!!"}, token=admin_token)
    assert response.status == 200, response.raw
    assert _login_ok(api, target.email, "Xyz9!!")
    assert not _login_ok(api, target.email, target.password)


@pytest.mark.ac("AC-115", "BR-10", "AC-52")
def test_invalid_new_password_for_another_admin_is_400_before_the_seed_rule(
    api: ApiClient, actor: Member, target: Member
) -> None:
    """Design 2.2 and 5.5: a body that fails the policy gets 400 first; the seed-only 403 comes after it."""
    response = api.put(f"/api/v1/users/{target.id}/password", body={"newPassword": "abc"}, token=actor.token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.error_details[0]["code"] == "POLICY_NOT_MET"


@pytest.mark.ac("AC-120", "OQ-106", "BR-65")
def test_non_seed_admin_sending_the_stored_e_mail_in_another_letter_case_gets_200_and_no_change(
    api: ApiClient, actor: Member, target: Member, db_path: Path
) -> None:
    """OQ-106: letter case is ignored for an e-mail in the stored-value check, so nothing is stored."""
    response = api.patch(f"/api/v1/users/{target.id}", body={"email": ADMIN_X_EMAIL.upper()}, token=actor.token)
    assert response.status == 200, response.raw
    assert read_user_row(db_path, ADMIN_X_EMAIL)["email"] == ADMIN_X_EMAIL


@pytest.mark.ac("AC-116", "OQ-106")
def test_seed_admin_may_change_only_the_letter_case_of_another_admins_e_mail(
    api: ApiClient, admin_token: str, target: Member, db_path: Path
) -> None:
    response = api.patch(f"/api/v1/users/{target.id}", body={"email": ADMIN_X_EMAIL.upper()}, token=admin_token)
    assert response.status == 200, response.raw
    assert response.json["email"] == ADMIN_X_EMAIL.upper()
    assert read_user_row(db_path, ADMIN_X_EMAIL)["email"] == ADMIN_X_EMAIL.upper()
