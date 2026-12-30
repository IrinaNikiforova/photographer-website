"""Update own profile (USER token): area G of REQ-001, profile fields and read-only fields."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import get_user, update_user
from data.expected import (
    DETAIL_MINIMUM_AGE_NOT_MET,
    LOGIN_REJECTED,
    UPDATE_VALIDATION_FAILED,
    USER_READ,
    USER_UPDATED,
)
from data.factories import Member
from data.identities import DEFAULT_PASSWORD, email_for
from support.contract import assert_login_ok, assert_response, assert_user_view


def _detail_fields(result_json: dict[str, object]) -> set[str]:
    error = result_json["error"]
    assert isinstance(error, dict)
    return {str(entry["field"]) for entry in error.get("details", [])}


@pytest.mark.tc("TC-REQ001-48")
@pytest.mark.ac("AC-37")
@pytest.mark.ac("AC-55")
@pytest.mark.p0
@pytest.mark.smoke
def test_user_updates_own_first_name(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-48, AC-37 and AC-55: a user changes their first name; other fields stay as they were."""
    member = make_member("user.a")
    result = update_user(api, member.user_id, {"firstName": "Anna"}, member.token)
    assert_response(result, USER_UPDATED)
    body = result.json()
    assert_user_view(body, "self")
    assert body["firstName"] == "Anna"
    assert body["email"] == member.email
    assert body["lastName"] == "Example"
    assert body["dateOfBirth"] == "1990-05-17"
    assert body["role"] == "USER"
    assert body["accountStatus"] == "ACTIVE"

    assert_login_ok(login(api, member.email, member.password))


@pytest.mark.tc("TC-REQ001-50")
@pytest.mark.ac("AC-42")
@pytest.mark.p1
@pytest.mark.regression
def test_user_changes_own_email_to_a_new_unique_value_at_once(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-50, AC-42: a new email takes effect at once; the old email no longer logs in."""
    member = make_member("user.a")
    new_email = email_for("user.a2", member.tag)
    result = update_user(api, member.user_id, {"email": new_email}, member.token)
    assert_response(result, USER_UPDATED)
    assert result.json()["email"] == new_email

    assert_login_ok(login(api, new_email, DEFAULT_PASSWORD))
    old = login(api, member.email, DEFAULT_PASSWORD)
    assert_response(old, LOGIN_REJECTED)


@pytest.mark.tc("TC-REQ001-51")
@pytest.mark.ac("AC-41")
@pytest.mark.p1
@pytest.mark.regression
def test_email_change_to_one_used_by_another_account_gets_the_success_response_and_changes_nothing(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-51, AC-41 (BR-52, BR-7, ADR-0010): a PATCH with an email used by another account and a firstName in
    the same body gets 200 with the stored record; the own email and firstName ("Ann") are unchanged, so no other
    field of the same request is applied. Only ADMIN creation returns 409 for a duplicate email."""
    user_a = make_member("user.a")
    user_b = make_member("user.b")
    before = get_user(api, user_a.user_id, user_a.token)
    assert_response(before, USER_READ)
    assert before.json()["firstName"] == "Ann", "precondition: User A firstName is Ann"

    result = update_user(
        api,
        user_a.user_id,
        {"email": user_b.email, "firstName": "Anna"},
        user_a.token,
    )
    assert_response(result, USER_UPDATED)
    assert_user_view(result.json(), "self")
    assert "error" not in result.json(), "a duplicate email must not produce an error code"
    assert result.json()["email"] == user_a.email, "response carries the stored email of User A"
    assert result.json()["firstName"] == "Ann", "response firstName must be the stored value Ann, not Anna"

    own = get_user(api, user_a.user_id, user_a.token)
    assert_response(own, USER_READ)
    assert own.json()["email"] == user_a.email
    assert own.json()["firstName"] == "Ann", "stored firstName must stay Ann, not Anna"
    assert own.json() == before.json(), "no field of User A may change"


@pytest.mark.tc("TC-REQ001-53")
@pytest.mark.ac("AC-39")
@pytest.mark.p1
@pytest.mark.regression
def test_user_cannot_clear_first_name_or_last_name(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-53, AC-39: clearing firstName (null) or lastName (empty) gets 400 naming the field; names are kept."""
    member = make_member("user.a")
    for body, field in (({"firstName": None}, "firstName"), ({"lastName": ""}, "lastName")):
        result = update_user(api, member.user_id, body, member.token)
        assert_response(result, UPDATE_VALIDATION_FAILED)
        assert field in _detail_fields(result.json()), f"details do not name {field}"

    own = get_user(api, member.user_id, member.token)
    assert_response(own, USER_READ)
    assert own.json()["firstName"] == "Ann"
    assert own.json()["lastName"] == "Example"


@pytest.mark.tc("TC-REQ001-56")
@pytest.mark.ac("AC-40")
@pytest.mark.p1
@pytest.mark.regression
def test_user_cannot_set_date_of_birth_that_makes_them_younger_than_18(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-56, AC-40: dateOfBirth 2010-01-01 gets 400 MINIMUM_AGE_NOT_MET; the value is unchanged."""
    member = make_member("user.a")
    result = update_user(api, member.user_id, {"dateOfBirth": "2010-01-01"}, member.token)
    assert_response(result, UPDATE_VALIDATION_FAILED)
    details = result.json()["error"]["details"]
    assert {"field": "dateOfBirth", "code": DETAIL_MINIMUM_AGE_NOT_MET} in [
        {"field": entry["field"], "code": entry["code"]} for entry in details
    ], f"details do not name dateOfBirth with MINIMUM_AGE_NOT_MET: {details}"

    own = get_user(api, member.user_id, member.token)
    assert_response(own, USER_READ)
    assert own.json()["dateOfBirth"] == "1990-05-17"


@pytest.mark.tc("TC-REQ001-65")
@pytest.mark.ac("AC-49")
@pytest.mark.ac("AC-67")
@pytest.mark.p1
@pytest.mark.regression
def test_changing_creation_date_or_failed_login_counter_has_no_effect(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-65, AC-49 and AC-67 (BR-30, BR-49): failedLoginAttempts and createdAt in the body are ignored."""
    member = make_member("user.a")
    before = get_user(api, member.user_id, seed_admin_token)
    assert_response(before, USER_READ)
    recorded = before.json()

    result = update_user(
        api,
        member.user_id,
        {"firstName": "Anna", "failedLoginAttempts": 9, "createdAt": "2000-01-01T00:00:00Z"},
        member.token,
    )
    assert_response(result, USER_UPDATED)
    assert result.json()["firstName"] == "Anna"

    after = get_user(api, member.user_id, seed_admin_token)
    assert_response(after, USER_READ)
    assert after.json()["failedLoginAttempts"] == recorded["failedLoginAttempts"]
    assert after.json()["createdAt"] == recorded["createdAt"]


@pytest.mark.tc("TC-REQ001-66")
@pytest.mark.ac("AC-51")
@pytest.mark.p1
@pytest.mark.regression
def test_password_in_a_profile_update_does_not_change_the_password(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-66, AC-51 (BR-43, BR-45): a password in a profile update is ignored; the old password still logs in."""
    member = make_member("user.a")
    result = update_user(
        api,
        member.user_id,
        {"firstName": "Anna", "password": "Zyxw9!ab"},
        member.token,
    )
    assert_response(result, USER_UPDATED)
    assert "password" not in result.json()

    assert_login_ok(login(api, member.email, DEFAULT_PASSWORD))


@pytest.mark.tc("TC-REQ001-68")
@pytest.mark.ac("AC-67")
@pytest.mark.p1
@pytest.mark.regression
def test_unknown_field_is_ignored_and_the_other_field_is_applied(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-68, AC-67 (BR-49): an unknown field is ignored; lastName is applied; no nickname in the response."""
    member = make_member("user.a")
    result = update_user(
        api,
        member.user_id,
        {"lastName": "Example-Two", "nickname": "Annie"},
        member.token,
    )
    assert_response(result, USER_UPDATED)
    body = result.json()
    assert_user_view(body, "self")
    assert body["lastName"] == "Example-Two"
    assert "nickname" not in body
