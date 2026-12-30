"""Create user with a token (administrator flow and token rules): area B of REQ-001.

The ADMIN token is the seed admin token, which is read-only for every test (BR-16 is applied through the API).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import create_user, get_user
from data.expected import (
    CREATE_EMAIL_TAKEN,
    CREATE_FORBIDDEN,
    CREATE_VALIDATION_FAILED,
    DETAIL_POLICY_NOT_MET,
    USER_CREATED,
    USER_READ,
)
from data.factories import Member, registration_body
from data.identities import DEFAULT_PASSWORD, email_for, unique_tag
from support.contract import assert_login_ok, assert_response, assert_user_view


@pytest.mark.tc("TC-REQ001-09")
@pytest.mark.ac("AC-11")
@pytest.mark.ac("AC-19")
@pytest.mark.p0
@pytest.mark.smoke
def test_user_token_cannot_create_an_account(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-09, AC-11 and AC-19: a USER token gets 403 and creates nothing; the same email then registers."""
    member = make_member("user.a")
    email = email_for("blocked.create", unique_tag())
    refused = create_user(api, registration_body(email=email), token=member.token)
    assert_response(refused, CREATE_FORBIDDEN)

    created = create_user(api, registration_body(email=email))
    assert_response(created, USER_CREATED)


@pytest.mark.tc("TC-REQ001-10")
@pytest.mark.ac("AC-14")
@pytest.mark.p0
@pytest.mark.smoke
def test_user_token_cannot_create_an_admin_account(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-10, AC-14: a USER token asking for role ADMIN gets 403; the same email then registers as USER."""
    member: Member = make_member("user.a")
    email = email_for("adminbyuser", unique_tag())
    refused = create_user(api, registration_body(email=email, role="ADMIN"), token=member.token)
    assert_response(refused, CREATE_FORBIDDEN)

    created = create_user(api, registration_body(email=email))
    assert_response(created, USER_CREATED)
    assert created.json()["role"] == "USER"


@pytest.mark.tc("TC-REQ001-11")
@pytest.mark.ac("AC-12")
@pytest.mark.p0
@pytest.mark.smoke
def test_admin_token_creates_a_user_account(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-11, AC-12: an ADMIN token creates a USER with ACTIVE status and no token or password in the body."""
    created = create_user(api, registration_body(email=email_for("adminuser", unique_tag())), token=seed_admin_token)
    assert_response(created, USER_CREATED)
    body = created.json()
    assert_user_view(body, "admin")
    assert body["role"] == "USER"
    assert body["accountStatus"] == "ACTIVE"

    stored = get_user(api, body["id"], seed_admin_token)
    assert_response(stored, USER_READ)
    assert stored.json()["failedLoginAttempts"] == 0


@pytest.mark.tc("TC-REQ001-12")
@pytest.mark.ac("AC-13")
@pytest.mark.p0
@pytest.mark.smoke
def test_admin_token_creates_an_admin_account(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-12, AC-13: an ADMIN token creates an ADMIN account, which can then log in."""
    email = email_for("newadmin", unique_tag())
    created = create_user(
        api,
        registration_body(email=email, role="ADMIN"),
        token=seed_admin_token,
    )
    assert_response(created, USER_CREATED)
    assert created.json()["role"] == "ADMIN"

    assert_login_ok(login(api, email, DEFAULT_PASSWORD))


@pytest.mark.tc("TC-REQ001-13")
@pytest.mark.ac("AC-16")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_creation_with_a_missing_mandatory_field_is_refused(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-13, AC-16: an ADMIN request without lastName gets 400 naming lastName; the full body then succeeds."""
    email = email_for("adminmissing", unique_tag())
    body = registration_body(email=email)
    del body["lastName"]
    refused = create_user(api, body, token=seed_admin_token)
    assert_response(refused, CREATE_VALIDATION_FAILED)
    detail_fields = {detail["field"] for detail in refused.json()["error"].get("details", [])}
    assert "lastName" in detail_fields, f"details do not name lastName: {sorted(detail_fields)}"

    created = create_user(api, registration_body(email=email), token=seed_admin_token)
    assert_response(created, USER_CREATED)


@pytest.mark.tc("TC-REQ001-14")
@pytest.mark.ac("AC-17")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_creation_of_a_person_younger_than_18_is_refused(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-14, AC-17: an ADMIN request with dateOfBirth 2010-01-01 gets 400 naming dateOfBirth."""
    refused = create_user(
        api,
        registration_body(email=email_for("adminminor", unique_tag()), date_of_birth="2010-01-01"),
        token=seed_admin_token,
    )
    assert_response(refused, CREATE_VALIDATION_FAILED)
    detail_fields = {detail["field"] for detail in refused.json()["error"].get("details", [])}
    assert "dateOfBirth" in detail_fields, f"details do not name dateOfBirth: {sorted(detail_fields)}"


@pytest.mark.tc("TC-REQ001-15")
@pytest.mark.ac("AC-18")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_creation_with_a_password_that_fails_the_policy_is_refused(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-15, AC-18: an ADMIN request with password abcdef gets 400 POLICY_NOT_MET on password."""
    refused = create_user(
        api,
        registration_body(email=email_for("adminweak", unique_tag()), password="abcdef"),
        token=seed_admin_token,
    )
    assert_response(refused, CREATE_VALIDATION_FAILED)
    details = refused.json()["error"].get("details", [])
    assert any(detail["field"] == "password" and detail["code"] == DETAIL_POLICY_NOT_MET for detail in details), (
        f"details do not name password with POLICY_NOT_MET: {details}"
    )


@pytest.mark.tc("TC-REQ001-16")
@pytest.mark.br("BR-7")
@pytest.mark.br("BR-17")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_creation_with_an_already_registered_email_is_refused(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-16, BR-7 and BR-17: an ADMIN request with an existing email gets 409; the original stays."""
    existing: Member = make_member("dupadmin")
    refused = create_user(
        api,
        registration_body(email=existing.email),
        token=seed_admin_token,
    )
    assert_response(refused, CREATE_EMAIL_TAKEN)

    assert_login_ok(login(api, existing.email, existing.password))
