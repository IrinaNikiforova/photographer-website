"""PATCH /api/v1/users/{userId} (REQ-001 AC-37 to AC-51, AC-55, BR-26 to BR-33, BR-44, BR-45)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tests.api.conftest import Member, assert_no_secret_material
from tests.support import (
    SEED_ADMIN_EMAIL,
    VALID_EMAIL,
    VALID_PASSWORD,
    ApiClient,
    count_accounts,
    count_tokens,
    login,
    read_user_row,
    user_payload,
)

UNKNOWN_ID = "00000000-0000-4000-8000-000000000000"


def _get(api: ApiClient, token: str, user_id: str) -> dict[str, Any]:
    response = api.get(f"/api/v1/users/{user_id}", token=token)
    assert response.status == 200, response.raw
    body: dict[str, Any] = response.json
    return body


@pytest.mark.ac("AC-37", "BR-26", "BR-27", "BR-32")
def test_user_updates_own_fields_and_others_stay_unchanged(api: ApiClient, member: Member, db_path: Path) -> None:
    before = _get(api, member.token, member.id)
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"firstName": "Anna", "phoneNumber": "+4915112345678"},
        token=member.token,
    )
    assert response.status == 200
    assert response.json["firstName"] == "Anna"
    assert response.json["phoneNumber"] == "+4915112345678"
    assert "address" not in response.json
    assert response.json["email"] == before["email"]
    assert response.json["dateOfBirth"] == before["dateOfBirth"]
    assert response.json["role"] == "USER"
    assert_no_secret_material(response.raw, VALID_PASSWORD)
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


@pytest.mark.ac("AC-38", "OQ-008")
@pytest.mark.parametrize("body", [{"phoneNumber": "12345"}, {"phoneNumber": ""}])
def test_invalid_phone_is_400_and_stores_nothing(api: ApiClient, member: Member, body: dict[str, Any]) -> None:
    before = _get(api, member.token, member.id)
    response = api.patch(f"/api/v1/users/{member.id}", body=body, token=member.token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert _get(api, member.token, member.id) == before


@pytest.mark.ac("AC-38", "OQ-009", "design 3.4")
def test_address_is_an_unknown_field_and_is_ignored_on_update(api: ApiClient, member: Member) -> None:
    # Address was removed in revision 3 (OQ-009). An update that sends only address has no updatable field.
    before = _get(api, member.token, member.id)
    only_address = api.patch(f"/api/v1/users/{member.id}", body={"address": "1 Example Street"}, token=member.token)
    assert only_address.status == 400
    assert only_address.error_code == "VALIDATION_FAILED"
    assert only_address.error_details[0]["code"] == "NO_UPDATABLE_FIELD"
    assert _get(api, member.token, member.id) == before
    # With another field in the same body, the address is ignored and the other field applies.
    mixed = api.patch(
        f"/api/v1/users/{member.id}", body={"lastName": "Mixed", "address": "1 Example Street"}, token=member.token
    )
    assert mixed.status == 200
    assert mixed.json["lastName"] == "Mixed"
    assert "address" not in mixed.json


@pytest.mark.ac("AC-39", "BR-31")
@pytest.mark.parametrize("body", [{"firstName": None}, {"lastName": ""}, {"lastName": "   "}, {"email": None}])
def test_clearing_a_mandatory_field_is_400_cannot_be_cleared(
    api: ApiClient, member: Member, body: dict[str, Any]
) -> None:
    before = _get(api, member.token, member.id)
    response = api.patch(f"/api/v1/users/{member.id}", body=body, token=member.token)
    assert response.status == 400
    assert response.error_details[0]["code"] == "CANNOT_BE_CLEARED"
    assert _get(api, member.token, member.id) == before


@pytest.mark.ac("AC-40", "BR-44")
def test_update_that_makes_the_user_younger_than_eighteen_is_400(api: ApiClient, member: Member) -> None:
    before = _get(api, member.token, member.id)
    response = api.patch(f"/api/v1/users/{member.id}", body={"dateOfBirth": "2015-01-01"}, token=member.token)
    assert response.status == 400
    assert response.error_details[0]["code"] == "MINIMUM_AGE_NOT_MET"
    assert _get(api, member.token, member.id) == before


@pytest.mark.ac("AC-41", "BR-52", "BR-7", "ADR-0010")
def test_changing_email_to_one_used_by_another_account_is_200_and_changes_nothing(
    api: ApiClient, member: Member, register_member: Any, db_path: Path
) -> None:
    # Another account's address keeps the ADR-0010 answer. The seed address is refused with 409 (BR-70).
    other: Member = register_member(email="other@example.com")
    before = _get(api, member.token, member.id)
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"email": other.email.upper(), "firstName": "Changed"},
        token=member.token,
    )
    assert response.status == 200
    # The stored record is returned: the e-mail and the other field of the same request are unchanged.
    assert response.json == before
    row = read_user_row(db_path, VALID_EMAIL)
    assert row["email"] == VALID_EMAIL
    assert row["first_name"] == "Ann"
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


@pytest.mark.ac("AC-125", "BR-70", "BR-7")
def test_user_changing_own_email_to_the_seed_email_gets_409_and_keeps_the_token(
    api: ApiClient, member: Member, db_path: Path
) -> None:
    before = _get(api, member.token, member.id)
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"email": SEED_ADMIN_EMAIL, "firstName": "Changed"},
        token=member.token,
    )
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert _get(api, member.token, member.id) == before
    row = read_user_row(db_path, VALID_EMAIL)
    assert row["email"] == VALID_EMAIL
    assert row["first_name"] == "Ann"
    assert api.get("/api/v1/users/me", token=member.token).status == 200


@pytest.mark.ac("AC-125", "BR-70", "BR-25")
def test_admin_block_with_the_seed_email_gets_409_and_the_target_keeps_its_token(
    api: ApiClient, member: Member, admin_token: str, db_path: Path
) -> None:
    # The whole PATCH is refused: the block is not applied.
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"email": SEED_ADMIN_EMAIL, "accountStatus": "BLOCKED"},
        token=admin_token,
    )
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert read_user_row(db_path, VALID_EMAIL)["account_status"] == "ACTIVE"
    assert api.get("/api/v1/users/me", token=member.token).status == 200


@pytest.mark.ac("AC-125", "BR-70", "OQ-115")
def test_non_seed_admin_changing_own_email_to_the_seed_email_gets_409_and_changes_nothing(
    api: ApiClient, make_admin: Callable[..., Member], db_path: Path
) -> None:
    # Reading of BR-70 for the own account (design OI-36, REQ-001 OQ-115): refused, as for another user.
    admin = make_admin("second-admin@example.com")
    before = _get(api, admin.token, admin.id)
    response = api.patch(
        f"/api/v1/users/{admin.id}",
        body={"email": SEED_ADMIN_EMAIL, "lastName": "Changed"},
        token=admin.token,
    )
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert _get(api, admin.token, admin.id) == before
    assert read_user_row(db_path, "second-admin@example.com")["last_name"] == "Example"
    assert api.get("/api/v1/users/me", token=admin.token).status == 200


@pytest.mark.ac("AC-125", "BR-70")
def test_seed_email_change_is_409_when_no_account_holds_the_seed_email(
    api: ApiClient, member: Member, admin_token: str, db_path: Path
) -> None:
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    moved = api.patch(f"/api/v1/users/{seed_id}", body={"email": "moved-seed@example.com"}, token=admin_token)
    assert moved.status == 200
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 0
    before = _get(api, member.token, member.id)
    response = api.patch(f"/api/v1/users/{member.id}", body={"email": SEED_ADMIN_EMAIL}, token=member.token)
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert _get(api, member.token, member.id) == before
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 0


@pytest.mark.ac("AC-125", "BR-70")
def test_seed_admin_changing_its_own_email_back_to_the_seed_email_gets_409_and_keeps_its_token(
    api: ApiClient, admin_token: str, db_path: Path
) -> None:
    """Plan 2.10 (f), OI-36: an ADMIN's own account gets 409 too, here the seed admin after it moved away."""
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    moved = api.patch(f"/api/v1/users/{seed_id}", body={"email": "moved-seed@example.com"}, token=admin_token)
    assert moved.status == 200
    before = _get(api, admin_token, seed_id)
    response = api.patch(f"/api/v1/users/{seed_id}", body={"email": SEED_ADMIN_EMAIL}, token=admin_token)
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert _get(api, admin_token, seed_id) == before
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 0


@pytest.mark.ac("AC-125", "BR-70", "OQ-006")
@pytest.mark.parametrize("email", ["ADMIN@GMAIL.COM", "  Admin@Gmail.com  "])
def test_seed_admin_sending_its_own_email_in_another_form_is_200_and_changes_nothing(
    api: ApiClient, admin_token: str, db_path: Path, email: str
) -> None:
    # The value equals the stored one (ignoring letter case and spaces): not a change, so no 409 (design 5.4).
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    before_row = read_user_row(db_path, SEED_ADMIN_EMAIL)
    before = _get(api, admin_token, seed_id)
    response = api.patch(f"/api/v1/users/{seed_id}", body={"email": email}, token=admin_token)
    assert response.status == 200
    assert response.json == before
    assert read_user_row(db_path, SEED_ADMIN_EMAIL) == before_row


@pytest.mark.ac("AC-125", "BR-70", "OQ-006")
@pytest.mark.parametrize("email", ["ADMIN@GMAIL.COM", "  Admin@Gmail.com  "])
def test_seed_admin_sending_its_own_email_with_another_field_applies_only_the_other_field(
    api: ApiClient, admin_token: str, db_path: Path, email: str
) -> None:
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    response = api.patch(f"/api/v1/users/{seed_id}", body={"email": email, "lastName": "Renamed"}, token=admin_token)
    assert response.status == 200
    assert response.json["lastName"] == "Renamed"
    assert response.json["email"] == SEED_ADMIN_EMAIL
    row = read_user_row(db_path, SEED_ADMIN_EMAIL)
    assert row["last_name"] == "Renamed"
    assert row["email"] == SEED_ADMIN_EMAIL


@pytest.mark.ac("AC-125", "BR-70", "BR-65", "AC-115")
def test_non_seed_admin_changing_another_admin_to_the_seed_email_is_403_not_409(
    api: ApiClient, make_admin: Callable[..., Member], db_path: Path
) -> None:
    # The seed-only rule for an ADMIN target is checked before the seed e-mail rule (design 5.4): 403 wins.
    caller = make_admin("caller-admin@example.com")
    target = make_admin("target-admin@example.com")
    before = _get(api, caller.token, target.id)
    response = api.patch(f"/api/v1/users/{target.id}", body={"email": SEED_ADMIN_EMAIL}, token=caller.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert _get(api, caller.token, target.id) == before
    assert read_user_row(db_path, "target-admin@example.com")["email"] == "target-admin@example.com"


@pytest.mark.ac("AC-41", "BR-52", "ADR-0010")
def test_admin_changing_a_user_email_to_another_accounts_address_gets_200_with_the_stored_record(
    api: ApiClient, member: Member, admin_token: str, register_member: Any, db_path: Path
) -> None:
    other: Member = register_member(email="other@example.com")
    before = _get(api, admin_token, member.id)
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"email": other.email, "lastName": "Changed"},
        token=admin_token,
    )
    assert response.status == 200
    assert response.json == before
    assert read_user_row(db_path, VALID_EMAIL)["last_name"] == "Example"


@pytest.mark.ac("AC-125", "BR-70")
def test_admin_changing_a_user_email_to_the_seed_email_gets_409_and_changes_nothing(
    api: ApiClient, member: Member, admin_token: str, db_path: Path
) -> None:
    before = _get(api, admin_token, member.id)
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"email": SEED_ADMIN_EMAIL, "lastName": "Changed"},
        token=admin_token,
    )
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert _get(api, admin_token, member.id) == before
    assert read_user_row(db_path, VALID_EMAIL)["last_name"] == "Example"


@pytest.mark.ac("AC-42", "BR-27", "BR-47")
def test_new_unique_email_takes_effect_at_once_without_verification(api: ApiClient, member: Member) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"email": "new@example.com"}, token=member.token)
    assert response.status == 200
    assert response.json["email"] == "new@example.com"
    assert login(api, "new@example.com", VALID_PASSWORD).status == 200
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 401


@pytest.mark.ac("BR-7", "OQ-006")
def test_user_may_change_own_email_to_another_case_of_the_same_address(api: ApiClient, member: Member) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"email": "ANN@example.com"}, token=member.token)
    assert response.status == 200
    assert response.json["email"] == "ANN@example.com"


@pytest.mark.ac("AC-43", "BR-28")
def test_user_cannot_change_own_role(api: ApiClient, member: Member, db_path: Path) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"role": "ADMIN"}, token=member.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert read_user_row(db_path, VALID_EMAIL)["role"] == "USER"


@pytest.mark.ac("AC-44", "BR-28")
def test_user_cannot_change_own_account_status(api: ApiClient, member: Member, db_path: Path) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "BLOCKED"}, token=member.token)
    assert response.status == 403
    assert read_user_row(db_path, VALID_EMAIL)["account_status"] == "ACTIVE"


@pytest.mark.ac("OI-7")
def test_sending_the_current_role_or_status_is_accepted_without_change(api: ApiClient, member: Member) -> None:
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"role": "USER", "accountStatus": "ACTIVE", "firstName": "Bo"},
        token=member.token,
    )
    assert response.status == 200
    assert response.json["role"] == "USER"
    assert response.json["firstName"] == "Bo"


@pytest.mark.ac("AC-45", "BR-33")
def test_user_cannot_update_another_user(
    api: ApiClient, member: Member, admin_token: str, register_member: Any
) -> None:
    other: Member = register_member(email="victim@example.com")
    response = api.patch(f"/api/v1/users/{other.id}", body={"firstName": "Hacked"}, token=member.token)
    assert response.status == 403
    assert _get(api, admin_token, other.id)["firstName"] == "Ann"


@pytest.mark.ac("AC-45", "BR-24")
def test_user_updating_an_unknown_id_is_403_not_404(api: ApiClient, member: Member) -> None:
    response = api.patch(f"/api/v1/users/{UNKNOWN_ID}", body={"firstName": "X"}, token=member.token)
    assert response.status == 403


@pytest.mark.ac("AC-46", "BR-29")
def test_admin_updates_another_user_and_gets_the_admin_view(api: ApiClient, member: Member, admin_token: str) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"lastName": "Smith"}, token=admin_token)
    assert response.status == 200
    assert response.json["lastName"] == "Smith"
    assert "failedLoginAttempts" in response.json
    assert "createdAt" in response.json


@pytest.mark.ac("AC-47", "BR-29")
def test_admin_changes_a_role_up_and_back(api: ApiClient, member: Member, admin_token: str) -> None:
    up = api.patch(f"/api/v1/users/{member.id}", body={"role": "ADMIN"}, token=admin_token)
    assert up.status == 200
    assert up.json["role"] == "ADMIN"
    down = api.patch(f"/api/v1/users/{member.id}", body={"role": "USER"}, token=admin_token)
    assert down.status == 200
    assert down.json["role"] == "USER"


@pytest.mark.ac("AC-48", "BR-29", "BR-25")
def test_admin_blocks_a_user_and_that_users_token_stops_working(
    api: ApiClient, member: Member, admin_token: str
) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "BLOCKED"}, token=admin_token)
    assert response.status == 200
    assert response.json["accountStatus"] == "BLOCKED"
    assert api.get("/api/v1/users/me", token=member.token).status == 401


@pytest.mark.ac("BR-25", "AC-29", "ADR-0016")
def test_block_keeps_the_token_rows_and_an_old_token_works_again_after_unblock(
    api: ApiClient, member: Member, admin_token: str, db_path: Path
) -> None:
    # ADR-0016 option A: a lock is a status change only. The token row survives, so the earlier token works again
    # after the unblock, until its own expiry. Revocation on block is no longer in the design.
    before = count_tokens(db_path)
    assert api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "BLOCKED"}, token=admin_token).status == 200
    assert count_tokens(db_path) == before
    assert api.get("/api/v1/users/me", token=member.token).status == 401
    assert api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "ACTIVE"}, token=admin_token).status == 200
    assert api.get("/api/v1/users/me", token=member.token).status == 200
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


@pytest.mark.ac("AC-49", "BR-30")
def test_counter_and_creation_date_in_the_body_are_ignored(api: ApiClient, member: Member, admin_token: str) -> None:
    before = _get(api, admin_token, member.id)
    response = api.patch(
        f"/api/v1/users/{member.id}",
        body={"firstName": "Zoe", "failedLoginAttempts": 99, "createdAt": "2001-01-01T00:00:00Z"},
        token=admin_token,
    )
    assert response.status == 200
    assert response.json["firstName"] == "Zoe"
    after = _get(api, admin_token, member.id)
    assert after["failedLoginAttempts"] == before["failedLoginAttempts"] == 0
    assert after["createdAt"] == before["createdAt"]


@pytest.mark.ac("AC-50", "BR-23")
def test_admin_updating_an_unknown_user_is_404(api: ApiClient, admin_token: str) -> None:
    response = api.patch(f"/api/v1/users/{UNKNOWN_ID}", body={"firstName": "X"}, token=admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("AC-51", "BR-43", "BR-45", "BR-8")
def test_password_in_a_profile_update_is_ignored(api: ApiClient, member: Member) -> None:
    response = api.patch(
        f"/api/v1/users/{member.id}", body={"firstName": "Ida", "password": "Other9!!"}, token=member.token
    )
    assert response.status == 200
    assert_no_secret_material(response.raw)
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200
    assert login(api, VALID_EMAIL, "Other9!!").status == 401


@pytest.mark.ac("AC-55", "BR-8")
def test_update_response_contains_no_password_field(api: ApiClient, member: Member) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"firstName": "Ola"}, token=member.token)
    assert "password" not in response.json
    assert_no_secret_material(response.raw, VALID_PASSWORD)


@pytest.mark.ac("BR-32", "BR-31")
@pytest.mark.parametrize("body", [{}, {"password": "Other9!!"}, {"failedLoginAttempts": 1}])
def test_update_without_any_updatable_field_is_400(api: ApiClient, member: Member, body: dict[str, Any]) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body=body, token=member.token)
    assert response.status == 400
    assert response.error_details[0]["code"] == "NO_UPDATABLE_FIELD"


@pytest.mark.ac("AC-85", "BR-54")
def test_admin_may_block_and_demote_an_admin_while_another_active_admin_remains(
    api: ApiClient, admin_token: str
) -> None:
    # Both readings of the last-admin guard allow this: a third active ADMIN (not the caller, not the target) remains.
    first = api.post("/api/v1/users", body=user_payload(email="admin-b@example.com", role="ADMIN"), token=admin_token)
    second = api.post("/api/v1/users", body=user_payload(email="admin-c@example.com", role="ADMIN"), token=admin_token)
    assert first.status == 201 and second.status == 201
    blocked = api.patch(f"/api/v1/users/{first.json['id']}", body={"accountStatus": "BLOCKED"}, token=admin_token)
    assert blocked.status == 200
    assert blocked.json["accountStatus"] == "BLOCKED"
    demoted = api.patch(f"/api/v1/users/{second.json['id']}", body={"role": "USER"}, token=admin_token)
    assert demoted.status == 200
    assert demoted.json["role"] == "USER"


@pytest.mark.ac("BR-28", "OI-6")
def test_admin_cannot_change_own_role_or_status(api: ApiClient, admin_token: str) -> None:
    me = api.get("/api/v1/users/me", token=admin_token).json["id"]
    assert api.patch(f"/api/v1/users/{me}", body={"role": "USER"}, token=admin_token).status == 403
    assert api.patch(f"/api/v1/users/{me}", body={"accountStatus": "BLOCKED"}, token=admin_token).status == 403


@pytest.mark.ac("BR-44", "AC-17")
def test_admin_update_of_date_of_birth_applies_the_age_rule(api: ApiClient, member: Member, admin_token: str) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", body={"dateOfBirth": "2008-11-11"}, token=admin_token)
    assert response.status == 200
    assert response.json["dateOfBirth"] == "2008-11-11"


@pytest.mark.ac("BR-35", "OI-9")
def test_admin_unblock_resets_the_counter_so_one_failure_does_not_relock(
    api: ApiClient, member: Member, admin_token: str
) -> None:
    for _ in range(3):
        assert login(api, VALID_EMAIL, "Wrong1!").status == 401
    assert api.patch(f"/api/v1/users/{member.id}", body={"accountStatus": "ACTIVE"}, token=admin_token).status == 200
    assert login(api, VALID_EMAIL, "Wrong1!").status == 401
    assert _get(api, admin_token, member.id)["accountStatus"] == "ACTIVE"


@pytest.mark.ac("overview 3.2")
def test_malformed_update_body_is_400(api: ApiClient, member: Member) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", raw=b"[1]", token=member.token)
    assert response.status == 400


@pytest.mark.ac("design 2.2", "AC-50")
@pytest.mark.parametrize("raw", [b"[1]", b"{not json", b"{}", b'{"firstName": ""}'])
def test_admin_patch_of_unknown_user_is_404_before_the_body_is_checked(
    api: ApiClient, admin_token: str, raw: bytes
) -> None:
    response = api.patch(f"/api/v1/users/{UNKNOWN_ID}", raw=raw, token=admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("design 2.2")
def test_admin_patch_with_malformed_id_is_404_before_the_body_is_checked(api: ApiClient, admin_token: str) -> None:
    response = api.patch("/api/v1/users/not-a-uuid", raw=b"{not json", token=admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("design 2.2", "BR-33")
def test_user_patch_of_another_id_is_403_before_the_body_is_checked(
    api: ApiClient, member: Member, register_member: Any
) -> None:
    other: Member = register_member(email="order@example.com")
    response = api.patch(f"/api/v1/users/{other.id}", raw=b"{not json", token=member.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"


@pytest.mark.ac("design 2.2", "BR-32")
def test_existing_user_with_a_malformed_body_is_still_400(api: ApiClient, admin_token: str, member: Member) -> None:
    response = api.patch(f"/api/v1/users/{member.id}", raw=b"{not json", token=admin_token)
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"


@pytest.mark.ac("AC-126", "BR-71", "BR-53")
@pytest.mark.parametrize(
    "body", [{"role": "USER"}, {"role": "USER", "firstName": "Bo"}], ids=["role-only", "with-name"]
)
def test_seed_admin_cannot_demote_itself_and_nothing_changes(
    api: ApiClient, admin_token: str, db_path: Path, body: dict[str, Any]
) -> None:
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    before = read_user_row(db_path, SEED_ADMIN_EMAIL)
    response = api.patch(f"/api/v1/users/{seed_id}", body=body, token=admin_token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    after = read_user_row(db_path, SEED_ADMIN_EMAIL)
    assert after == before
    assert after["role"] == "ADMIN"
    assert after["account_status"] == "ACTIVE"
    assert api.get("/api/v1/users/me", token=admin_token).status == 200


@pytest.mark.ac("AC-126", "BR-71", "BR-28")
def test_seed_admin_cannot_demote_itself_after_changing_its_email(
    api: ApiClient, admin_token: str, member: Member, db_path: Path
) -> None:
    renamed_email = "renamed-seed@example.com"
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    renamed = api.patch(f"/api/v1/users/{seed_id}", body={"email": renamed_email}, token=admin_token)
    assert renamed.status == 200
    seed_before = read_user_row(db_path, renamed_email)
    member_before = read_user_row(db_path, VALID_EMAIL)
    response = api.patch(f"/api/v1/users/{seed_id}", body={"role": "USER"}, token=admin_token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert read_user_row(db_path, renamed_email) == seed_before
    assert read_user_row(db_path, VALID_EMAIL) == member_before
    assert api.get("/api/v1/users/me", token=admin_token).status == 200


@pytest.mark.ac("AC-126", "OI-7")
def test_seed_admin_sending_its_stored_role_is_200_and_changes_nothing(
    api: ApiClient, admin_token: str, db_path: Path
) -> None:
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    before = read_user_row(db_path, SEED_ADMIN_EMAIL)
    response = api.patch(f"/api/v1/users/{seed_id}", body={"role": "ADMIN"}, token=admin_token)
    assert response.status == 200
    assert read_user_row(db_path, SEED_ADMIN_EMAIL) == before


@pytest.mark.ac("BR-28", "AC-86")
def test_non_seed_admin_cannot_demote_itself_and_nothing_changes(
    api: ApiClient, make_admin: Callable[..., Member], db_path: Path
) -> None:
    other = make_admin()
    before = read_user_row(db_path, other.email)
    response = api.patch(f"/api/v1/users/{other.id}", body={"role": "USER"}, token=other.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert read_user_row(db_path, other.email) == before
    assert api.get("/api/v1/users/me", token=other.token).status == 200
