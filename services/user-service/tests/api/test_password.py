"""PUT /api/v1/users/{userId}/password (REQ-001 AC-52 to AC-54, AC-57, BR-43, BR-8, BR-9; ADR-0004).

Retired criteria (ADR-0016, decision 1): BR-55 is WITHDRAWN, so AC-90 and AC-91 (the tests of BR-55) are WITHDRAWN.
Password changes and ADMIN resets no longer end any token. These tests were removed and have no replacement:
- test_own_password_change_keeps_the_presenting_token_and_ends_the_others
- test_admin_reset_ends_all_tokens_of_the_target_and_keeps_the_admin_token
- test_admin_own_password_change_keeps_the_presenting_token_only
The no-revocation behaviour is covered by test_token_issued_before_own_password_change_still_authenticates and
test_admin_reset_does_not_end_any_token_of_the_target (AC-53, AC-54).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.api.conftest import Member, assert_no_secret_material
from tests.support import (
    SEED_ADMIN_EMAIL,
    TEST_SEED_PASSWORD,
    VALID_EMAIL,
    VALID_PASSWORD,
    ApiClient,
    count_tokens,
    login,
    read_user_row,
)

UNKNOWN_ID = "00000000-0000-4000-8000-000000000000"
NEW_PASSWORD = "Xyz9!!"


def _change(api: ApiClient, user_id: str, token: str, password: str = NEW_PASSWORD) -> Any:
    return api.put(f"/api/v1/users/{user_id}/password", body={"newPassword": password}, token=token)


@pytest.mark.ac("AC-53", "BR-43", "OQ-026")
def test_user_changes_own_password_without_the_current_password(api: ApiClient, member: Member) -> None:
    response = _change(api, member.id, member.token)
    assert response.status == 200
    assert response.json["email"] == VALID_EMAIL
    assert_no_secret_material(response.raw, NEW_PASSWORD)


@pytest.mark.ac("AC-53", "BR-43")
def test_old_password_stops_working_and_new_one_works(api: ApiClient, member: Member) -> None:
    assert _change(api, member.id, member.token).status == 200
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 401
    assert login(api, VALID_EMAIL, NEW_PASSWORD).status == 200


@pytest.mark.ac("AC-53", "BR-43", "ADR-0016")
def test_token_issued_before_own_password_change_still_authenticates(
    api: ApiClient, member: Member, db_path: Path
) -> None:
    # ADR-0016 decision 1: a password change deletes no token. Both sessions stay valid until their own expiry.
    other_session = login(api, VALID_EMAIL, VALID_PASSWORD).json["accessToken"]
    before = count_tokens(db_path)
    assert _change(api, member.id, member.token).status == 200
    assert count_tokens(db_path) == before
    assert api.get("/api/v1/users/me", token=member.token).status == 200
    assert api.get("/api/v1/users/me", token=other_session).status == 200


@pytest.mark.ac("AC-54", "BR-43", "ADR-0016")
def test_admin_reset_does_not_end_any_token_of_the_target(
    api: ApiClient, member: Member, admin_token: str, db_path: Path
) -> None:
    # ADR-0016 decision 2: an ADMIN reset deletes no token of the target, and the ADMIN's own token is unaffected.
    other_session = login(api, VALID_EMAIL, VALID_PASSWORD).json["accessToken"]
    before = count_tokens(db_path)
    assert _change(api, member.id, admin_token).status == 200
    assert count_tokens(db_path) == before
    assert api.get("/api/v1/users/me", token=member.token).status == 200
    assert api.get("/api/v1/users/me", token=other_session).status == 200
    assert api.get("/api/v1/users/me", token=admin_token).status == 200


@pytest.mark.ac("AC-52", "BR-12")
def test_weak_new_password_is_400_and_the_old_password_stays_valid(api: ApiClient, member: Member) -> None:
    response = _change(api, member.id, member.token, password="abc")
    assert response.status == 400
    assert response.error_details[0]["field"] == "newPassword"
    assert response.error_details[0]["code"] == "POLICY_NOT_MET"
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


@pytest.mark.ac("AC-57", "BR-10")
def test_eleven_character_new_password_is_400(api: ApiClient, member: Member) -> None:
    assert _change(api, member.id, member.token, password="Abcdefg1!!x").status == 400


@pytest.mark.ac("AC-92", "BR-13", "OQ-043")
@pytest.mark.parametrize("password", ["Abc 12", "Abc1é"])
def test_space_or_non_ascii_is_refused_as_the_special_character_on_change(
    api: ApiClient, member: Member, password: str
) -> None:
    response = _change(api, member.id, member.token, password=password)
    assert response.status == 400
    assert response.error_details[0]["field"] == "newPassword"
    assert response.error_details[0]["code"] == "POLICY_NOT_MET"
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


@pytest.mark.ac("AC-54", "BR-43", "BR-12")
def test_admin_forces_a_reset_without_the_current_password(api: ApiClient, member: Member, admin_token: str) -> None:
    response = _change(api, member.id, admin_token)
    assert response.status == 200
    assert response.json["id"] == member.id
    assert "failedLoginAttempts" in response.json
    assert login(api, VALID_EMAIL, NEW_PASSWORD).status == 200


@pytest.mark.ac("AC-54", "BR-12")
def test_admin_forced_reset_must_meet_the_policy(api: ApiClient, member: Member, admin_token: str) -> None:
    assert _change(api, member.id, admin_token, password="short").status == 400
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


@pytest.mark.ac("BR-43")
def test_user_cannot_change_another_users_password(api: ApiClient, member: Member, admin_token: str) -> None:
    admin_id = api.get("/api/v1/users/me", token=admin_token).json["id"]
    response = _change(api, admin_id, member.token)
    assert response.status == 403
    assert login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).status == 200


@pytest.mark.ac("BR-43")
def test_admin_reset_of_an_unknown_user_is_404(api: ApiClient, admin_token: str) -> None:
    response = _change(api, UNKNOWN_ID, admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("AC-36", "ADR-0003")
def test_password_change_without_a_token_is_401(api: ApiClient, member: Member) -> None:
    response = api.put(f"/api/v1/users/{member.id}/password", body={"newPassword": NEW_PASSWORD})
    assert response.status == 401


@pytest.mark.ac("design 3.4", "BR-43", "BR-45")
def test_unknown_fields_in_the_password_body_are_ignored(api: ApiClient, member: Member) -> None:
    # Unknown fields are ignored, never applied and never rejected (design 3.4). No current password is
    # checked: the change is applied from newPassword alone (BR-43).
    response = api.put(
        f"/api/v1/users/{member.id}/password",
        body={"newPassword": NEW_PASSWORD, "currentPassword": VALID_PASSWORD, "passwordHash": "x"},
        token=member.token,
    )
    assert response.status == 200
    assert_no_secret_material(response.raw, NEW_PASSWORD)
    assert login(api, VALID_EMAIL, NEW_PASSWORD).status == 200
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 401


@pytest.mark.ac("BR-9", "ADR-0004")
def test_stored_password_is_an_argon2_hash_and_not_the_plain_text(
    api: ApiClient, member: Member, db_path: Path
) -> None:
    assert _change(api, member.id, member.token).status == 200
    row = read_user_row(db_path, VALID_EMAIL)
    assert row["password_hash"].startswith("$argon2id$")
    assert NEW_PASSWORD not in row["password_hash"]
    assert VALID_PASSWORD not in row["password_hash"]


@pytest.mark.ac("AC-35", "BR-8")
def test_password_change_response_never_contains_the_password(api: ApiClient, member: Member) -> None:
    response = _change(api, member.id, member.token)
    assert_no_secret_material(response.raw, NEW_PASSWORD)
