"""Password change and forced reset: area H of REQ-001 (BR-43, BR-12, BR-10, OQ-026)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import get_user, set_password
from data.expected import (
    DETAIL_POLICY_NOT_MET,
    LOGIN_REJECTED,
    PASSWORD_CHANGED,
    PASSWORD_VALIDATION_FAILED,
    USER_READ,
)
from data.factories import Member
from data.identities import DEFAULT_PASSWORD
from support.contract import assert_login_ok, assert_response, assert_user_view

NEW_PASSWORD = "Wxyz5@qr"


def _details_contain(result_json: dict[str, object], field: str, code: str) -> bool:
    error = result_json["error"]
    assert isinstance(error, dict)
    return any(entry["field"] == field and entry["code"] == code for entry in error.get("details", []))


@pytest.mark.tc("TC-REQ001-72")
@pytest.mark.ac("AC-53")
@pytest.mark.p0
@pytest.mark.smoke
def test_user_changes_own_password_without_the_current_password(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-72, AC-53 (BR-43, ADR-0016 decision 1): after a password change without the current one, a token
    issued before the change still gets 200 (no revocation); the old password is refused and the new one logs in."""
    member = make_member("user.a")
    token_before_change = assert_login_ok(login(api, member.email, DEFAULT_PASSWORD))

    changed = set_password(api, member.user_id, {"newPassword": NEW_PASSWORD}, token_before_change)
    assert_response(changed, PASSWORD_CHANGED)
    assert_user_view(changed.json(), "self")
    assert "password" not in changed.json()

    still_valid = get_user(api, member.user_id, token_before_change)
    assert_response(still_valid, USER_READ)
    assert still_valid.json()["id"] == member.user_id

    assert_response(login(api, member.email, DEFAULT_PASSWORD), LOGIN_REJECTED)
    assert_login_ok(login(api, member.email, NEW_PASSWORD))


@pytest.mark.tc("TC-REQ001-73")
@pytest.mark.ac("AC-67")
@pytest.mark.p2
@pytest.mark.regression
def test_password_change_ignores_an_unknown_current_password_field(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-73, AC-67 (BR-43, BR-49): an unknown currentPassword field does not cause a refusal."""
    member = make_member("user.a")
    changed = set_password(
        api,
        member.user_id,
        {"newPassword": NEW_PASSWORD, "currentPassword": "not-checked-value"},
        member.token,
    )
    assert_response(changed, PASSWORD_CHANGED)
    assert_login_ok(login(api, member.email, NEW_PASSWORD))


@pytest.mark.tc("TC-REQ001-75")
@pytest.mark.ac("AC-54")
@pytest.mark.p0
@pytest.mark.smoke
def test_admin_forces_a_password_reset_without_the_current_password(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-75, AC-54 (BR-43, ADR-0016 decision 2): after an ADMIN reset, a token issued before the reset still
    gets 200 (no revocation); the old password is refused and the new one logs in."""
    member = make_member("user.a")
    token_before_reset = assert_login_ok(login(api, member.email, DEFAULT_PASSWORD))

    reset = set_password(api, member.user_id, {"newPassword": NEW_PASSWORD}, seed_admin_token)
    assert_response(reset, PASSWORD_CHANGED)
    assert_user_view(reset.json(), "admin")
    assert "password" not in reset.json()

    still_valid = get_user(api, member.user_id, token_before_reset)
    assert_response(still_valid, USER_READ)
    assert still_valid.json()["id"] == member.user_id

    assert_response(login(api, member.email, DEFAULT_PASSWORD), LOGIN_REJECTED)
    assert_login_ok(login(api, member.email, NEW_PASSWORD))


@pytest.mark.tc("TC-REQ001-76")
@pytest.mark.ac("AC-54")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_reset_with_a_password_that_fails_the_policy_is_refused(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-76, AC-54 (BR-12): an ADMIN reset with abcdefgh gets 400 POLICY_NOT_MET; the old password stays."""
    member = make_member("user.a")
    refused = set_password(api, member.user_id, {"newPassword": "abcdefgh"}, seed_admin_token)
    assert_response(refused, PASSWORD_VALIDATION_FAILED)
    assert _details_contain(refused.json(), "newPassword", DETAIL_POLICY_NOT_MET)

    assert_login_ok(login(api, member.email, DEFAULT_PASSWORD))


@pytest.mark.tc("TC-REQ001-77")
@pytest.mark.ac("AC-52")
@pytest.mark.p1
@pytest.mark.regression
def test_password_change_that_fails_the_policy_keeps_the_old_password(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-77, AC-52 (BR-12): a change to abcdefgh gets 400 POLICY_NOT_MET; the old password still logs in."""
    member = make_member("user.a")
    refused = set_password(api, member.user_id, {"newPassword": "abcdefgh"}, member.token)
    assert_response(refused, PASSWORD_VALIDATION_FAILED)
    assert _details_contain(refused.json(), "newPassword", DETAIL_POLICY_NOT_MET)

    assert_login_ok(login(api, member.email, DEFAULT_PASSWORD))


@pytest.mark.tc("TC-REQ001-78")
@pytest.mark.ac("AC-57")
@pytest.mark.p1
@pytest.mark.regression
def test_password_change_to_11_characters_is_refused(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-78, AC-57 (BR-10): an 11-character password change gets 400 POLICY_NOT_MET; the old one stays."""
    member = make_member("user.a")
    refused = set_password(api, member.user_id, {"newPassword": "Abcdefgh1!x"}, member.token)
    assert_response(refused, PASSWORD_VALIDATION_FAILED)
    assert _details_contain(refused.json(), "newPassword", DETAIL_POLICY_NOT_MET)

    assert_login_ok(login(api, member.email, DEFAULT_PASSWORD))


@pytest.mark.tc("TC-REQ001-79")
@pytest.mark.ac("AC-56")
@pytest.mark.p1
@pytest.mark.regression
def test_password_change_to_10_characters_is_accepted(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-79, AC-56 (BR-10): a change to a 10-character password gets 200."""
    member = make_member("user.a")
    changed = set_password(api, member.user_id, {"newPassword": "Abcdefg1!x"}, member.token)
    assert_response(changed, PASSWORD_CHANGED)
