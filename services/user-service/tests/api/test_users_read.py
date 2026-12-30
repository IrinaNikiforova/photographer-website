"""GET /api/v1/users/{userId} and GET /api/v1/users/me (REQ-001 AC-31 to AC-36, BR-21 to BR-25, BR-40)."""

from __future__ import annotations

import pytest

from tests.api.conftest import Member, assert_no_secret_material
from tests.support import SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD, VALID_PASSWORD, ApiClient, token_for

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
UNKNOWN_ID = "00000000-0000-4000-8000-000000000000"


@pytest.mark.ac("AC-31", "BR-22", "BR-25")
def test_user_reads_own_record_with_the_self_view(api: ApiClient, member: Member) -> None:
    response = api.get(f"/api/v1/users/{member.id}", token=member.token)
    assert response.status == 200
    assert set(response.json) == SELF_VIEW_KEYS
    assert response.json["accountStatus"] == "ACTIVE"
    assert "failedLoginAttempts" not in response.json
    assert "createdAt" not in response.json
    assert_no_secret_material(response.raw, VALID_PASSWORD)


@pytest.mark.ac("AC-32", "BR-24")
def test_user_reading_another_record_gets_403_even_for_an_unknown_id(
    api: ApiClient, member: Member, admin_token: str
) -> None:
    admin_id = api.get("/api/v1/users/me", token=admin_token).json["id"]
    existing = api.get(f"/api/v1/users/{admin_id}", token=member.token)
    unknown = api.get(f"/api/v1/users/{UNKNOWN_ID}", token=member.token)
    assert existing.status == unknown.status == 403
    assert existing.error_code == unknown.error_code == "ACCESS_DENIED"
    assert "email" not in existing.json


@pytest.mark.ac("AC-33", "BR-23", "BR-25")
def test_admin_reads_any_user_with_the_admin_view(api: ApiClient, member: Member, admin_token: str) -> None:
    response = api.get(f"/api/v1/users/{member.id}", token=admin_token)
    assert response.status == 200
    assert set(response.json) == ADMIN_VIEW_KEYS
    assert response.json["failedLoginAttempts"] == 0
    assert response.json["createdAt"].endswith("Z")
    assert_no_secret_material(response.raw, VALID_PASSWORD)


@pytest.mark.ac("AC-34", "BR-23")
def test_admin_reading_an_unknown_id_is_404(api: ApiClient, admin_token: str) -> None:
    response = api.get(f"/api/v1/users/{UNKNOWN_ID}", token=admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("design 5.8", "AC-34")
@pytest.mark.parametrize(
    "malformed",
    ["not-a-uuid", "0F8FAD5B-D9CB-469F-A165-70867728950", "{0f8fad5b-d9cb-469f-a165-70867728950e}", "ME", "a.b"],
)
def test_malformed_id_is_404_user_not_found_for_an_admin(api: ApiClient, admin_token: str, malformed: str) -> None:
    response = api.get(f"/api/v1/users/{malformed}", token=admin_token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("design 5.8", "AC-31")
def test_malformed_id_is_404_user_not_found_for_a_user_too(api: ApiClient, member: Member) -> None:
    # Checked before the ownership rule, so a USER does not get 403 for a value that is not a user ID.
    response = api.get("/api/v1/users/not-a-uuid", token=member.token)
    assert response.status == 404
    assert response.error_code == "USER_NOT_FOUND"


@pytest.mark.ac("design 5.8", "AC-36")
def test_malformed_id_without_a_token_is_still_401(api: ApiClient) -> None:
    assert api.get("/api/v1/users/not-a-uuid").status == 401


@pytest.mark.ac("AC-35", "BR-8")
def test_no_read_response_contains_the_password_or_its_hash(api: ApiClient, member: Member, admin_token: str) -> None:
    for token, path in (
        (member.token, "/api/v1/users/me"),
        (member.token, f"/api/v1/users/{member.id}"),
        (admin_token, f"/api/v1/users/{member.id}"),
        (admin_token, "/api/v1/users/me"),
    ):
        response = api.get(path, token=token)
        assert response.status == 200
        assert_no_secret_material(response.raw, VALID_PASSWORD)


@pytest.mark.ac("AC-36", "ADR-0003")
def test_read_without_a_token_is_401(api: ApiClient, member: Member) -> None:
    response = api.get(f"/api/v1/users/{member.id}")
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_REQUIRED"


@pytest.mark.ac("ADR-0003")
def test_read_with_an_unknown_token_is_401_authentication_failed(api: ApiClient, member: Member) -> None:
    response = api.get(f"/api/v1/users/{member.id}", token="unknown-token-value")
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"


@pytest.mark.ac("AC-36", "ADR-0003")
def test_non_bearer_authorization_scheme_is_401(api: ApiClient, member: Member) -> None:
    response = api.get(f"/api/v1/users/{member.id}", headers={"Authorization": "Basic dXNlcjpwYXNz"})
    assert response.status == 401
    assert response.error_code == "AUTHENTICATION_FAILED"


@pytest.mark.ac("BR-40", "ADR-0003")
def test_me_returns_the_self_view_for_a_user(api: ApiClient, member: Member) -> None:
    response = api.get("/api/v1/users/me", token=member.token)
    assert response.status == 200
    assert set(response.json) == SELF_VIEW_KEYS
    assert response.json["id"] == member.id


@pytest.mark.ac("BR-40", "overview 2")
def test_me_returns_the_admin_view_for_an_admin(api: ApiClient, admin_token: str) -> None:
    response = api.get("/api/v1/users/me", token=admin_token)
    assert response.status == 200
    assert set(response.json) == ADMIN_VIEW_KEYS
    assert response.json["email"] == SEED_ADMIN_EMAIL
    assert response.json["role"] == "ADMIN"


@pytest.mark.ac("BR-40")
def test_seed_admin_login_and_me_round_trip(api: ApiClient) -> None:
    token = token_for(api, SEED_ADMIN_EMAIL, TEST_SEED_PASSWORD)
    assert api.get("/api/v1/users/me", token=token).json["role"] == "ADMIN"


@pytest.mark.ac("overview 3.1")
def test_me_path_is_not_treated_as_a_user_id_for_plain_reads(api: ApiClient, admin_token: str) -> None:
    response = api.get("/api/v1/users/me", token=admin_token)
    assert response.json["email"] == SEED_ADMIN_EMAIL
