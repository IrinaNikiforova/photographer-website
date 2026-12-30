"""POST /api/v1/users: self-registration and administrator creation (REQ-001 AC-1 to AC-18, AC-60)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.api.conftest import assert_no_secret_material
from tests.support import (
    MISSING,
    SEED_ADMIN_EMAIL,
    TEST_SEED_PASSWORD,
    VALID_EMAIL,
    VALID_PASSWORD,
    ApiClient,
    count_accounts,
    login,
    read_user_row,
    user_payload,
)

SELF_VIEW_KEYS = {
    "id",
    "email",
    "firstName",
    "lastName",
    "dateOfBirth",
    "phoneNumber",
    "role",
    "accountStatus",
}
ADMIN_VIEW_KEYS = SELF_VIEW_KEYS | {"failedLoginAttempts", "createdAt"}


def _detail_fields(response: Any) -> set[str]:
    return {detail["field"] for detail in response.error_details}


@pytest.mark.ac("AC-1", "AC-8", "AC-60", "BR-4", "BR-8", "BR-39")
def test_self_registration_creates_an_active_user_with_the_self_view(api: ApiClient, db_path: Path) -> None:
    response = api.post("/api/v1/users", body=user_payload())
    assert response.status == 201
    assert set(response.json) == SELF_VIEW_KEYS
    assert response.json["role"] == "USER"
    assert response.json["accountStatus"] == "ACTIVE"
    assert response.json["email"] == VALID_EMAIL
    assert "accessToken" not in response.json
    assert_no_secret_material(response.raw, VALID_PASSWORD)
    row = read_user_row(db_path, VALID_EMAIL)
    assert row["role"] == "USER"
    assert row["account_status"] == "ACTIVE"
    assert row["failed_login_attempts"] == 0
    assert row["password_hash"].startswith("$argon2id$")
    assert row["password_hash"] != VALID_PASSWORD


@pytest.mark.ac("AC-60", "BR-47")
def test_new_account_can_log_in_at_once(api: ApiClient) -> None:
    api.post("/api/v1/users", body=user_payload())
    assert login(api, VALID_EMAIL, VALID_PASSWORD).status == 200


@pytest.mark.ac("AC-2")
@pytest.mark.parametrize("missing", ["email", "password", "dateOfBirth", "firstName", "lastName"])
def test_each_mandatory_field_is_required(api: ApiClient, db_path: Path, missing: str) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(**{missing: MISSING}))
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert {"field": missing, "code": "REQUIRED"} in [
        {"field": d["field"], "code": d["code"]} for d in response.error_details
    ]
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-3", "BR-2")
def test_phone_is_optional(api: ApiClient) -> None:
    response = api.post("/api/v1/users", body=user_payload())
    assert response.status == 201
    assert response.json["phoneNumber"] is None


@pytest.mark.ac("BR-2", "AC-38")
def test_phone_is_stored_when_given(api: ApiClient) -> None:
    response = api.post("/api/v1/users", body=user_payload(phoneNumber="+4915112345678"))
    assert response.status == 201
    assert response.json["phoneNumber"] == "+4915112345678"


@pytest.mark.ac("AC-38", "OQ-009", "design 3.4")
def test_address_in_the_body_is_ignored_and_not_stored(api: ApiClient, db_path: Path) -> None:
    # Address was removed in revision 3 (OQ-009). Old clients that still send it are not rejected.
    response = api.post("/api/v1/users", body=user_payload(address="  1 Example Street  "))
    assert response.status == 201
    assert set(response.json) == SELF_VIEW_KEYS
    assert "address" not in response.json
    assert "address" not in read_user_row(db_path, VALID_EMAIL)


@pytest.mark.ac("AC-4", "BR-10")
def test_password_of_four_characters_is_rejected(api: ApiClient, db_path: Path) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(password="Ab1!"))
    assert response.status == 400
    assert response.error_details == [
        {"field": "password", "code": "POLICY_NOT_MET", "message": response.error_details[0]["message"]}
    ]
    assert "Ab1!" not in response.raw.decode("utf-8")
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-5", "BR-11")
@pytest.mark.parametrize("password", ["Abcd!", "1234!", "Abc12"])
def test_password_missing_a_character_class_is_rejected(api: ApiClient, db_path: Path, password: str) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(password=password))
    assert response.status == 400
    assert "password" in _detail_fields(response)
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-92", "BR-13", "OQ-043")
@pytest.mark.parametrize("password", ["Abc 12", "Abc1é"])
def test_space_or_non_ascii_is_not_a_special_character_at_registration(
    api: ApiClient, db_path: Path, password: str
) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(password=password))
    assert response.status == 400
    assert response.error_code == "VALIDATION_FAILED"
    assert response.error_details[0]["field"] == "password"
    assert response.error_details[0]["code"] == "POLICY_NOT_MET"
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-6", "BR-10", "BR-11")
def test_five_character_password_with_all_classes_is_accepted(api: ApiClient) -> None:
    assert api.post("/api/v1/users", body=user_payload(password="Abc1!")).status == 201


@pytest.mark.ac("AC-56", "BR-10")
def test_ten_character_password_is_accepted(api: ApiClient) -> None:
    assert api.post("/api/v1/users", body=user_payload(password="Abcdefg1!!")).status == 201


@pytest.mark.ac("AC-57", "BR-10")
def test_eleven_character_password_is_rejected(api: ApiClient, db_path: Path) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(password="Abcdefg1!!x"))
    assert response.status == 400
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-7", "BR-52", "BR-7", "ADR-0010")
def test_self_registration_with_a_used_email_gets_the_success_response_and_stores_nothing(
    api: ApiClient, admin_token: str, db_path: Path
) -> None:
    first = api.post("/api/v1/users", body=user_payload(firstName="Ann"))
    assert first.status == 201
    before = count_accounts(db_path)
    original = read_user_row(db_path, VALID_EMAIL)
    response = api.post("/api/v1/users", body=user_payload(password="Other1!", firstName="Bob"))
    assert response.status == 201
    assert set(response.json) == SELF_VIEW_KEYS
    assert set(response.json) == set(first.json)
    assert response.json["email"] == VALID_EMAIL
    assert response.json["firstName"] == "Bob"  # the submitted value is echoed; nothing is stored
    assert response.json["id"] != first.json["id"]
    assert "accessToken" not in response.json
    assert_no_secret_material(response.raw, "Other1!")
    # No row was written, and the returned ID is not stored.
    assert count_accounts(db_path) == before
    assert read_user_row(db_path, VALID_EMAIL) == original
    assert api.get(f"/api/v1/users/{response.json['id']}", token=admin_token).status == 404


@pytest.mark.ac("AC-58", "BR-52", "BR-7", "OQ-006")
def test_self_registration_with_the_same_email_in_another_case_gets_the_success_response(
    api: ApiClient, db_path: Path
) -> None:
    assert api.post("/api/v1/users", body=user_payload(email="Ann@Example.com")).status == 201
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(email="ann@example.com"))
    assert response.status == 201
    assert set(response.json) == SELF_VIEW_KEYS
    assert count_accounts(db_path) == before


@pytest.mark.ac("BR-19", "BR-52", "ADR-0010")
@pytest.mark.parametrize("email", [SEED_ADMIN_EMAIL, " Admin@Gmail.COM ", "ADMIN@GMAIL.COM"])
def test_self_registration_with_the_seed_email_is_refused_with_409_and_stores_nothing(
    api: ApiClient, db_path: Path, email: str
) -> None:
    """Owner decision, 2026-12-01: the seed e-mail is refused for self-registration (case-insensitive, trimmed)."""
    before_count = count_accounts(db_path)
    before_seed = read_user_row(db_path, SEED_ADMIN_EMAIL)
    response = api.post("/api/v1/users", body=user_payload(email=email))
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert count_accounts(db_path) == before_count
    assert read_user_row(db_path, SEED_ADMIN_EMAIL) == before_seed
    assert login(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD).status == 200  # the seed admin is unaffected


@pytest.mark.ac("BR-19", "BR-52", "ADR-0010")
def test_self_registration_with_the_seed_email_is_refused_once_the_seed_admin_has_another_email(
    api: ApiClient, admin_token: str, db_path: Path
) -> None:
    """The seed e-mail is free after the seed admin changed its own e-mail. The owner's rule still forbids it."""
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    changed = api.patch(f"/api/v1/users/{seed_id}", body={"email": "moved-seed@example.com"}, token=admin_token)
    assert changed.status == 200
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 0
    before_count = count_accounts(db_path)

    response = api.post("/api/v1/users", body=user_payload(email=SEED_ADMIN_EMAIL))

    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert count_accounts(db_path) == before_count
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 0


@pytest.mark.ac("BR-52", "BR-19", "AC-7")
@pytest.mark.parametrize("email", [VALID_EMAIL, "admin@gmail.co", "xadmin@gmail.com", "admin2@gmail.com"])
def test_self_registration_with_another_email_is_unchanged_and_creates_the_account(
    api: ApiClient, db_path: Path, email: str
) -> None:
    before_count = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(email=email))
    assert response.status == 201
    assert set(response.json) == SELF_VIEW_KEYS
    assert response.json["email"] == email
    assert count_accounts(db_path) == before_count + 1
    assert read_user_row(db_path, email)["role"] == "USER"


@pytest.mark.ac("BR-19", "AC-1")
def test_the_seed_admin_account_is_unaffected_by_the_seed_email_refusal(api: ApiClient, db_path: Path) -> None:
    before = read_user_row(db_path, SEED_ADMIN_EMAIL)
    assert api.post("/api/v1/users", body=user_payload(email=SEED_ADMIN_EMAIL)).status == 409
    after = read_user_row(db_path, SEED_ADMIN_EMAIL)
    assert after == before
    assert after["role"] == "ADMIN"
    assert after["is_seed_admin"] == 1


@pytest.mark.ac("AC-8", "BR-3", "BR-15", "OQ-020")
def test_system_set_fields_in_a_self_registration_are_ignored(api: ApiClient) -> None:
    response = api.post(
        "/api/v1/users",
        body=user_payload(accountStatus="BLOCKED", failedLoginAttempts=9, createdAt="2001-01-01T00:00:00Z"),
    )
    assert response.status == 201
    assert response.json["accountStatus"] == "ACTIVE"
    assert response.json["role"] == "USER"


@pytest.mark.ac("AC-8", "AC-15", "BR-16", "OI-1")
def test_self_registration_with_role_admin_is_refused_with_401_and_creates_nothing(
    api: ApiClient, db_path: Path
) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(role="ADMIN"))
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_REQUIRED"
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-9", "BR-44")
def test_person_younger_than_eighteen_is_rejected(api: ApiClient, db_path: Path) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(dateOfBirth="2008-11-12"))
    assert response.status == 400
    assert response.error_details[0]["code"] == "MINIMUM_AGE_NOT_MET"
    assert response.error_details[0]["field"] == "dateOfBirth"
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-10", "BR-44")
def test_person_who_turns_eighteen_on_the_registration_date_is_accepted(api: ApiClient) -> None:
    # The fake clock is 2026-11-11 (UTC).
    assert api.post("/api/v1/users", body=user_payload(dateOfBirth="2008-11-11")).status == 201


@pytest.mark.ac("AC-11", "AC-19", "BR-14", "BR-38", "OQ-032")
def test_user_token_cannot_create_an_account(api: ApiClient, member: Any, db_path: Path) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(email="other@example.com"), token=member.token)
    assert response.status == 403
    assert response.error_code == "ACCESS_DENIED"
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-12", "BR-17", "BR-39")
def test_admin_token_creates_a_user_account_with_the_admin_view(api: ApiClient, admin_token: str) -> None:
    response = api.post("/api/v1/users", body=user_payload(email="bob@example.com"), token=admin_token)
    assert response.status == 201
    assert set(response.json) == ADMIN_VIEW_KEYS
    assert response.json["role"] == "USER"
    assert response.json["accountStatus"] == "ACTIVE"
    assert response.json["failedLoginAttempts"] == 0
    assert "accessToken" not in response.json
    assert_no_secret_material(response.raw, VALID_PASSWORD)


@pytest.mark.ac("AC-13", "BR-16", "BR-41")
def test_admin_token_can_create_an_admin_account(api: ApiClient, admin_token: str, db_path: Path) -> None:
    response = api.post("/api/v1/users", body=user_payload(email="root@example.com", role="ADMIN"), token=admin_token)
    assert response.status == 201
    assert response.json["role"] == "ADMIN"
    assert read_user_row(db_path, "root@example.com")["role"] == "ADMIN"


@pytest.mark.ac("AC-14", "BR-16", "BR-41")
def test_user_token_cannot_create_an_admin_account(api: ApiClient, member: Any, db_path: Path) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(email="x@example.com", role="ADMIN"), token=member.token)
    assert response.status == 403
    assert count_accounts(db_path) == before


@pytest.mark.ac("AC-15", "BR-38", "OI-1")
def test_anonymous_admin_creation_attempt_is_401(api: ApiClient) -> None:
    response = api.post("/api/v1/users", body=user_payload(email="x@example.com", role="ADMIN"))
    assert response.status == 401


@pytest.mark.ac("AC-16", "BR-1")
def test_admin_creation_with_a_missing_mandatory_field_is_400(api: ApiClient, admin_token: str) -> None:
    response = api.post("/api/v1/users", body=user_payload(lastName=MISSING), token=admin_token)
    assert response.status == 400
    assert "lastName" in _detail_fields(response)


@pytest.mark.ac("AC-17", "BR-44")
def test_admin_creation_of_an_underage_user_is_400(api: ApiClient, admin_token: str) -> None:
    response = api.post("/api/v1/users", body=user_payload(dateOfBirth="2015-01-01"), token=admin_token)
    assert response.status == 400
    assert response.error_details[0]["code"] == "MINIMUM_AGE_NOT_MET"


@pytest.mark.ac("AC-18", "BR-12")
def test_admin_creation_with_a_weak_password_is_400(api: ApiClient, admin_token: str) -> None:
    response = api.post("/api/v1/users", body=user_payload(password="abcdef"), token=admin_token)
    assert response.status == 400
    assert "password" in _detail_fields(response)


@pytest.mark.ac("AC-93", "BR-52", "BR-18", "ADR-0010")
def test_admin_creation_with_a_used_email_is_409_and_creates_nothing(
    api: ApiClient, admin_token: str, db_path: Path
) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(email=SEED_ADMIN_EMAIL), token=admin_token)
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert count_accounts(db_path) == before
    assert read_user_row(db_path, SEED_ADMIN_EMAIL)["role"] == "ADMIN"


@pytest.mark.ac("BR-69", "AC-124", "BR-18")
@pytest.mark.parametrize("role", ["USER", "ADMIN"])
def test_admin_creation_with_the_seed_email_is_409_while_the_seed_admin_holds_it(
    api: ApiClient, admin_token: str, db_path: Path, role: str
) -> None:
    before_count = count_accounts(db_path)
    before_seed = read_user_row(db_path, SEED_ADMIN_EMAIL)
    response = api.post("/api/v1/users", body=user_payload(email=SEED_ADMIN_EMAIL, role=role), token=admin_token)
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert count_accounts(db_path) == before_count
    assert read_user_row(db_path, SEED_ADMIN_EMAIL) == before_seed


@pytest.mark.ac("BR-69", "AC-124", "BR-7")
@pytest.mark.parametrize("role", ["USER", "ADMIN"])
@pytest.mark.parametrize("email", [SEED_ADMIN_EMAIL, " Admin@Gmail.COM "])
def test_admin_creation_with_the_seed_email_is_409_when_no_account_holds_it(
    api: ApiClient, admin_token: str, db_path: Path, email: str, role: str
) -> None:
    """The seed admin moves to another address, so no account holds the seed e-mail. The refusal still applies."""
    seed_id = read_user_row(db_path, SEED_ADMIN_EMAIL)["id"]
    moved = api.patch(f"/api/v1/users/{seed_id}", body={"email": "moved-seed@example.com"}, token=admin_token)
    assert moved.status == 200
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 0
    before_count = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(email=email, role=role), token=admin_token)
    assert response.status == 409
    assert response.error_code == "EMAIL_ALREADY_REGISTERED"
    assert count_accounts(db_path) == before_count
    assert count_accounts(db_path, SEED_ADMIN_EMAIL) == 0


@pytest.mark.ac("BR-69", "BR-52", "BR-7")
@pytest.mark.parametrize("email", ["admin2@gmail.com", "admin@gmail.co", "xadmin@gmail.com"])
def test_admin_creation_with_another_email_while_the_seed_admin_holds_the_seed_email_is_201(
    api: ApiClient, admin_token: str, db_path: Path, email: str
) -> None:
    """Near misses of the seed e-mail are ordinary addresses (BR-69 is exact after trimming and case folding)."""
    before_count = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(email=email), token=admin_token)
    assert response.status == 201
    assert response.json["email"] == email
    assert count_accounts(db_path) == before_count + 1


@pytest.mark.ac("AC-36", "BR-37", "ADR-0003")
def test_invalid_token_on_create_is_401_and_creates_nothing(api: ApiClient, db_path: Path) -> None:
    before = count_accounts(db_path)
    response = api.post("/api/v1/users", body=user_payload(), token="not-a-real-token")
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"
    assert count_accounts(db_path) == before
