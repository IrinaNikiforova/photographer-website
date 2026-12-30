"""Failed-login counter and account lockout: BR-35, AC-24, AC-25, AC-27, AC-29, AC-30, AC-62.

Each test uses its own member, so no test depends on another test's failed attempts. The wrong password is
"Wrong1!zz". The seed admin is never sent a wrong password.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import get_user, update_user
from data.expected import (
    LOGIN_REJECTED,
    UPDATE_FORBIDDEN,
    USER_READ,
    USER_UPDATED,
)
from data.factories import Member
from data.identities import DEFAULT_PASSWORD
from support.contract import assert_login_ok, assert_response

WRONG_PASSWORD = "Wrong1!zz"


@pytest.mark.tc("TC-REQ001-86")
@pytest.mark.ac("AC-62")
@pytest.mark.p0
@pytest.mark.smoke
def test_wrong_password_is_refused_issues_no_token_and_counts_one_failed_attempt(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-86, AC-62 (BR-35): a wrong password gets 401 with no token; the counter is 1 and the account ACTIVE."""
    member = make_member("user.a")
    refused = login(api, member.email, WRONG_PASSWORD)
    assert_response(refused, LOGIN_REJECTED)
    assert "accessToken" not in refused.json()

    stored = get_user(api, member.user_id, seed_admin_token)
    assert_response(stored, USER_READ)
    assert stored.json()["failedLoginAttempts"] == 1
    assert stored.json()["accountStatus"] == "ACTIVE"


@pytest.mark.tc("TC-REQ001-87")
@pytest.mark.ac("AC-24")
@pytest.mark.p1
@pytest.mark.regression
def test_two_failed_attempts_keep_the_account_active(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-87, AC-24 (BR-35): two wrong passwords keep the account ACTIVE with a counter of 2."""
    member = make_member("user.a")
    assert_response(login(api, member.email, WRONG_PASSWORD), LOGIN_REJECTED)
    assert_response(login(api, member.email, WRONG_PASSWORD), LOGIN_REJECTED)

    stored = get_user(api, member.user_id, seed_admin_token)
    assert_response(stored, USER_READ)
    assert stored.json()["accountStatus"] == "ACTIVE"
    assert stored.json()["failedLoginAttempts"] == 2


@pytest.mark.tc("TC-REQ001-88")
@pytest.mark.ac("AC-25")
@pytest.mark.p0
@pytest.mark.smoke
def test_the_third_failed_attempt_blocks_the_account(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-88, AC-25 (BR-35): the third wrong password blocks the account with a counter of 3."""
    member = make_member("user.a")
    for _ in range(3):
        rejected = login(api, member.email, WRONG_PASSWORD)
        assert_response(rejected, LOGIN_REJECTED)
        assert "accessToken" not in rejected.text(), "a rejected login returned an access token"

    stored = get_user(api, member.user_id, seed_admin_token)
    assert_response(stored, USER_READ)
    assert stored.json()["accountStatus"] == "BLOCKED"
    assert stored.json()["failedLoginAttempts"] == 3


@pytest.mark.tc("TC-REQ001-89")
@pytest.mark.ac("AC-27")
@pytest.mark.p0
@pytest.mark.smoke
def test_correct_password_on_a_blocked_account_is_refused(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-89, AC-27 (BR-25): a BLOCKED account gets 401 with the correct password and no token."""
    member = make_member("user.a")
    blocked = update_user(api, member.user_id, {"accountStatus": "BLOCKED"}, seed_admin_token)
    assert_response(blocked, USER_UPDATED)

    refused = login(api, member.email, DEFAULT_PASSWORD)
    assert_response(refused, LOGIN_REJECTED)
    assert "accessToken" not in refused.json()


@pytest.mark.tc("TC-REQ001-91")
@pytest.mark.ac("AC-29")
@pytest.mark.p0
@pytest.mark.smoke
def test_admin_unblocks_an_account_and_the_user_can_log_in_again(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-91, AC-29 (BR-35, ADR-0016 Q1 option A): an ADMIN sets a BLOCKED account to ACTIVE. A token issued
    while ACTIVE, before the block, gets 200 again (it was not deleted and has not expired); the user logs in again."""
    member = make_member("user.a")
    token_before_block = assert_login_ok(login(api, member.email, DEFAULT_PASSWORD))
    for _ in range(3):
        assert_response(login(api, member.email, WRONG_PASSWORD), LOGIN_REJECTED)
    blocked = get_user(api, member.user_id, seed_admin_token)
    assert_response(blocked, USER_READ)
    assert blocked.json()["accountStatus"] == "BLOCKED"

    unblocked = update_user(api, member.user_id, {"accountStatus": "ACTIVE"}, seed_admin_token)
    assert_response(unblocked, USER_UPDATED)
    assert unblocked.json()["accountStatus"] == "ACTIVE"

    restored = get_user(api, member.user_id, token_before_block)
    assert_response(restored, USER_READ)
    assert restored.json()["id"] == member.user_id

    assert_login_ok(login(api, member.email, DEFAULT_PASSWORD))


@pytest.mark.tc("TC-REQ001-92")
@pytest.mark.ac("AC-30")
@pytest.mark.p1
@pytest.mark.regression
def test_user_cannot_unblock_another_users_account(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-92, AC-30 (BR-28, BR-29): a USER unblocking another user gets 403; the account stays BLOCKED."""
    blocked_user = make_member("user.a")
    other_user = make_member("user.b")
    assert_response(
        update_user(api, blocked_user.user_id, {"accountStatus": "BLOCKED"}, seed_admin_token),
        USER_UPDATED,
    )

    refused = update_user(api, blocked_user.user_id, {"accountStatus": "ACTIVE"}, other_user.token)
    assert_response(refused, UPDATE_FORBIDDEN)

    stored = get_user(api, blocked_user.user_id, seed_admin_token)
    assert_response(stored, USER_READ)
    assert stored.json()["accountStatus"] == "BLOCKED"
