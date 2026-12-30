"""Update another user's record, roles and account status: area G of REQ-001 (BR-28, BR-29, BR-33)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import get_user, update_me, update_user
from data.expected import (
    LOGIN_REJECTED,
    METHOD_NOT_ALLOWED,
    UPDATE_FORBIDDEN,
    UPDATE_USER_NOT_FOUND,
    USER_READ,
    USER_UPDATED,
)
from data.factories import Member
from data.identities import DEFAULT_FIRST_NAME, DEFAULT_PASSWORD
from support.contract import assert_response, assert_user_view

UNKNOWN_USER_ID = "00000000-0000-4000-8000-000000000000"


@pytest.mark.tc("TC-REQ001-57")
@pytest.mark.ac("AC-43")
@pytest.mark.p1
@pytest.mark.regression
def test_user_cannot_change_own_role(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-57, AC-43 (BR-28): a USER setting their own role gets 403; the role stays USER."""
    member = make_member("user.a")
    result = update_user(api, member.user_id, {"role": "ADMIN"}, member.token)
    assert_response(result, UPDATE_FORBIDDEN)

    own = get_user(api, member.user_id, member.token)
    assert_response(own, USER_READ)
    assert own.json()["role"] == "USER"


@pytest.mark.tc("TC-REQ001-58")
@pytest.mark.ac("AC-44")
@pytest.mark.p1
@pytest.mark.regression
def test_user_cannot_change_own_account_status(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-58, AC-44 (BR-28): a USER setting their own status to BLOCKED gets 403; the token still works."""
    member = make_member("user.a")
    result = update_user(api, member.user_id, {"accountStatus": "BLOCKED"}, member.token)
    assert_response(result, UPDATE_FORBIDDEN)

    own = get_user(api, member.user_id, member.token)
    assert_response(own, USER_READ)
    assert own.json()["accountStatus"] == "ACTIVE"


@pytest.mark.tc("TC-REQ001-61")
@pytest.mark.ac("AC-45")
@pytest.mark.p0
@pytest.mark.smoke
def test_user_cannot_update_another_users_record(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-61, AC-45 (BR-33): a USER updating another user gets 403; the other record is unchanged."""
    user_a = make_member("user.a")
    user_b = make_member("user.b")
    result = update_user(api, user_b.user_id, {"firstName": "Hacked"}, user_a.token)
    assert_response(result, UPDATE_FORBIDDEN)

    stored = get_user(api, user_b.user_id, seed_admin_token)
    assert_response(stored, USER_READ)
    assert stored.json()["firstName"] == DEFAULT_FIRST_NAME


@pytest.mark.tc("TC-REQ001-62")
@pytest.mark.ac("AC-46")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_updates_another_users_profile(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-62, AC-46 (BR-29): an ADMIN updates another user's last name; the response is the admin view."""
    member = make_member("user.a")
    result = update_user(api, member.user_id, {"lastName": "Updated"}, seed_admin_token)
    assert_response(result, USER_UPDATED)
    body = result.json()
    assert_user_view(body, "admin")
    assert body["lastName"] == "Updated"


@pytest.mark.tc("TC-REQ001-63")
@pytest.mark.ac("AC-47")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_changes_another_users_role_from_user_to_admin_and_back(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-63, AC-47 (BR-29): an ADMIN sets a USER to ADMIN and back to USER."""
    member = make_member("user.a")
    promoted = update_user(api, member.user_id, {"role": "ADMIN"}, seed_admin_token)
    assert_response(promoted, USER_UPDATED)
    assert promoted.json()["role"] == "ADMIN"

    demoted = update_user(api, member.user_id, {"role": "USER"}, seed_admin_token)
    assert_response(demoted, USER_UPDATED)
    assert demoted.json()["role"] == "USER"


@pytest.mark.tc("TC-REQ001-64")
@pytest.mark.ac("AC-48")
@pytest.mark.p0
@pytest.mark.smoke
def test_admin_sets_another_users_status_to_blocked(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-64, AC-48 (BR-29): an ADMIN blocks an ACTIVE user; the correct password then gets 401."""
    member = make_member("user.a")
    result = update_user(api, member.user_id, {"accountStatus": "BLOCKED"}, seed_admin_token)
    assert_response(result, USER_UPDATED)
    assert result.json()["accountStatus"] == "BLOCKED"

    refused = login(api, member.email, DEFAULT_PASSWORD)
    assert_response(refused, LOGIN_REJECTED)
    assert "accessToken" not in refused.json()


@pytest.mark.tc("TC-REQ001-69")
@pytest.mark.ac("AC-50")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_updates_a_user_id_that_does_not_exist(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-69, AC-50: an ADMIN updating an unknown ID gets 404 USER_NOT_FOUND."""
    result = update_user(api, UNKNOWN_USER_ID, {"firstName": "Nobody"}, seed_admin_token)
    assert_response(result, UPDATE_USER_NOT_FOUND)


@pytest.mark.tc("TC-REQ001-71")
@pytest.mark.ac("AC-66")
@pytest.mark.p1
@pytest.mark.regression
def test_malformed_user_id_on_patch_returns_404_for_both_roles(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-71, AC-66 (BR-48): a malformed ID on PATCH gets 404 USER_NOT_FOUND for an ADMIN and for a USER."""
    member = make_member("user.a")
    admin_result = update_user(api, "not-a-uuid", {"firstName": "Nobody"}, seed_admin_token)
    assert_response(admin_result, UPDATE_USER_NOT_FOUND)
    user_result = update_user(api, "not-a-uuid", {"firstName": "Nobody"}, member.token)
    assert_response(user_result, UPDATE_USER_NOT_FOUND)


@pytest.mark.tc("TC-REQ001-115")
@pytest.mark.ac("AC-68")
@pytest.mark.p1
@pytest.mark.regression
def test_patch_on_users_me_returns_405_and_changes_nothing(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-115, AC-68 (BR-50): PATCH on /api/v1/users/me gets 405 METHOD_NOT_ALLOWED; the record is unchanged."""
    member = make_member("user.a")
    result = update_me(api, {"firstName": "Anna"}, member.token)
    assert_response(result, METHOD_NOT_ALLOWED)

    own = get_user(api, member.user_id, member.token)
    assert_response(own, USER_READ)
    assert own.json()["firstName"] == DEFAULT_FIRST_NAME
