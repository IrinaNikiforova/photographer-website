"""Self-registration (no token): create user, area A of REQ-001.

Each test creates its own accounts with unique emails. The seed admin is only read.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import create_user, get_user
from data.expected import (
    CREATE_UNAUTHENTICATED,
    CREATE_VALIDATION_FAILED,
    USER_CREATED,
    USER_READ,
)
from data.factories import registration_body
from data.identities import ADULT_DATE_OF_BIRTH, DEFAULT_PASSWORD, email_for, unique_tag
from support.contract import assert_login_ok, assert_response, assert_user_view


@pytest.mark.tc("TC-REQ001-01")
@pytest.mark.ac("AC-1")
@pytest.mark.p0
@pytest.mark.smoke
def test_self_registration_returns_201_and_self_view(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-01, AC-1: self-registration returns 201 with the self view; the admin view shows the stored record."""
    email = email_for("user.a", unique_tag())
    created = create_user(api, registration_body(email=email))
    assert_response(created, USER_CREATED)
    body = created.json()
    assert_user_view(body, "self")
    assert body["email"] == email
    assert body["firstName"] == "Ann"
    assert body["lastName"] == "Example"
    assert body["dateOfBirth"] == ADULT_DATE_OF_BIRTH
    assert body["role"] == "USER"
    assert body["accountStatus"] == "ACTIVE"

    stored = get_user(api, body["id"], seed_admin_token)
    assert_response(stored, USER_READ)
    stored_body = stored.json()
    assert_user_view(stored_body, "admin")
    assert stored_body["failedLoginAttempts"] == 0
    assert stored_body["createdAt"].endswith("Z")
    assert stored_body["role"] == "USER"
    assert stored_body["accountStatus"] == "ACTIVE"


@pytest.mark.tc("TC-REQ001-02")
@pytest.mark.ac("AC-60")
@pytest.mark.p0
@pytest.mark.smoke
def test_new_account_can_log_in_at_once(api: ApiClient) -> None:
    """TC-REQ001-02, AC-60: a new account can log in at once, with no verification step."""
    email = email_for("usable", unique_tag())
    created = create_user(api, registration_body(email=email, first_name="Ben"))
    assert_response(created, USER_CREATED)
    token = assert_login_ok(login(api, email, DEFAULT_PASSWORD))
    assert token


@pytest.mark.tc("TC-REQ001-03")
@pytest.mark.ac("AC-2")
@pytest.mark.p1
@pytest.mark.regression
def test_self_registration_with_a_missing_mandatory_field_is_refused(api: ApiClient) -> None:
    """TC-REQ001-03, AC-2: each of the five mandatory fields, when missing, is refused with 400; no record is stored."""
    email = email_for("missing", unique_tag())
    for field in ("email", "password", "dateOfBirth", "firstName", "lastName"):
        body = registration_body(email=email)
        del body[field]
        refused = create_user(api, body)
        assert_response(refused, CREATE_VALIDATION_FAILED)
        detail_fields = {detail["field"] for detail in refused.json()["error"].get("details", [])}
        assert field in detail_fields, f"details do not name the missing field {field}: {sorted(detail_fields)}"

    created = create_user(api, registration_body(email=email))
    assert_response(created, USER_CREATED)


@pytest.mark.tc("TC-REQ001-04")
@pytest.mark.ac("AC-3")
@pytest.mark.p1
@pytest.mark.regression
def test_self_registration_without_phone_and_address_is_accepted(api: ApiClient) -> None:
    """TC-REQ001-04, AC-3: self-registration with the mandatory fields only returns 201 without phone and address."""
    created = create_user(api, registration_body(email=email_for("nophone", unique_tag()), first_name="Cara"))
    assert_response(created, USER_CREATED)
    body = created.json()
    assert_user_view(body, "self")
    assert body.get("phoneNumber") is None
    assert body.get("address") is None


@pytest.mark.tc("TC-REQ001-06")
@pytest.mark.ac("AC-1")
@pytest.mark.ac("AC-67")
@pytest.mark.p1
@pytest.mark.regression
def test_system_set_fields_in_self_registration_are_ignored(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-06, AC-1 and AC-67: accountStatus, failedLoginAttempts and createdAt in the body are ignored."""
    email = email_for("sysfields", unique_tag())
    body = registration_body(
        email=email,
        accountStatus="BLOCKED",
        failedLoginAttempts=5,
        createdAt="2000-01-01T00:00:00Z",
        role="USER",
    )
    # createdAt is stored at second precision in UTC, so the window starts at the truncated time.
    before = datetime.now(UTC).replace(microsecond=0)
    created = create_user(api, body)
    after = datetime.now(UTC)
    assert_response(created, USER_CREATED)
    created_body = created.json()
    assert created_body["accountStatus"] == "ACTIVE"

    stored = get_user(api, created_body["id"], seed_admin_token)
    assert_response(stored, USER_READ)
    stored_body = stored.json()
    assert stored_body["failedLoginAttempts"] == 0
    created_at = datetime.strptime(stored_body["createdAt"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    window = f"{before.isoformat()} to {after.isoformat()}"
    assert before <= created_at <= after, f"createdAt {stored_body['createdAt']} is outside the request window {window}"


@pytest.mark.tc("TC-REQ001-07")
@pytest.mark.ac("AC-8")
@pytest.mark.ac("AC-15")
@pytest.mark.p0
@pytest.mark.smoke
def test_anonymous_self_registration_with_role_admin_is_refused_and_never_downgraded(api: ApiClient) -> None:
    """TC-REQ001-07, AC-8 and AC-15: anonymous role ADMIN is refused with 401; no ADMIN account is left behind."""
    email = email_for("adminreg", unique_tag())
    refused = create_user(api, registration_body(email=email, role="ADMIN"))
    assert_response(refused, CREATE_UNAUTHENTICATED)
    assert "accessToken" not in refused.json()

    created = create_user(api, registration_body(email=email))
    assert_response(created, USER_CREATED)
    assert created.json()["role"] == "USER"


@pytest.mark.tc("TC-REQ001-08")
@pytest.mark.br("BR-14")
@pytest.mark.p2
@pytest.mark.regression
def test_self_registration_with_explicit_role_user_creates_a_user_account(api: ApiClient) -> None:
    """TC-REQ001-08, BR-14: an explicit role USER without a token gives a USER."""
    created = create_user(api, registration_body(email=email_for("roleuser", unique_tag()), role="USER"))
    assert_response(created, USER_CREATED)
    assert created.json()["role"] == "USER"
