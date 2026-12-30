"""Get user details and read authorization: area F of REQ-001.

Malformed and unknown IDs use the reserved-looking values from the case files. The seed admin is read-only.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.users import get_user
from data.expected import (
    READ_FORBIDDEN,
    READ_UNAUTHENTICATED,
    READ_USER_NOT_FOUND,
    USER_READ,
)
from data.factories import Member
from support.contract import assert_response, assert_user_view

UNKNOWN_USER_ID = "00000000-0000-4000-8000-000000000000"


@pytest.mark.tc("TC-REQ001-35")
@pytest.mark.ac("AC-33")
@pytest.mark.p0
@pytest.mark.smoke
def test_admin_reads_any_users_details_by_id(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-35, AC-33: an ADMIN reads any user's admin view; the body has no password."""
    member = make_member("user.a")
    result = get_user(api, member.user_id, seed_admin_token)
    assert_response(result, USER_READ)
    body = result.json()
    assert_user_view(body, "admin")
    assert body["id"] == member.user_id
    assert "password" not in body


@pytest.mark.tc("TC-REQ001-37")
@pytest.mark.ac("AC-31")
@pytest.mark.p0
@pytest.mark.smoke
def test_user_reads_own_details_without_counter_and_creation_date(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-37, AC-31: a user reads the self view of their own record (no failed-login counter, no createdAt)."""
    member = make_member("user.a")
    result = get_user(api, member.user_id, member.token)
    assert_response(result, USER_READ)
    body = result.json()
    assert_user_view(body, "self")
    assert body["accountStatus"] == "ACTIVE"
    assert "failedLoginAttempts" not in body
    assert "createdAt" not in body


@pytest.mark.tc("TC-REQ001-38")
@pytest.mark.ac("AC-32")
@pytest.mark.p0
@pytest.mark.smoke
def test_user_cannot_read_another_users_details(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-38, AC-32: a USER reading another user's record gets 403; the body has no field of that user."""
    user_a = make_member("user.a")
    user_b = make_member("user.b")
    result = get_user(api, user_b.user_id, user_a.token)
    assert_response(result, READ_FORBIDDEN)
    assert user_b.email not in result.text()
    assert user_b.user_id not in result.text()


@pytest.mark.tc("TC-REQ001-40")
@pytest.mark.ac("AC-34")
@pytest.mark.p1
@pytest.mark.regression
def test_admin_gets_404_for_an_unknown_user_id(api: ApiClient, seed_admin_token: str) -> None:
    """TC-REQ001-40, AC-34: an ADMIN reading a well-formed unknown ID gets 404 USER_NOT_FOUND."""
    result = get_user(api, UNKNOWN_USER_ID, seed_admin_token)
    assert_response(result, READ_USER_NOT_FOUND)


@pytest.mark.tc("TC-REQ001-41")
@pytest.mark.ac("AC-66")
@pytest.mark.p1
@pytest.mark.regression
def test_malformed_user_id_returns_404_for_both_admin_and_user(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-41, AC-66: a malformed ID gets 404 USER_NOT_FOUND for an ADMIN, a USER, and the value ME."""
    member = make_member("user.a")
    assert_response(get_user(api, "not-a-uuid", seed_admin_token), READ_USER_NOT_FOUND)
    assert_response(get_user(api, "not-a-uuid", member.token), READ_USER_NOT_FOUND)
    assert_response(get_user(api, "ME", member.token), READ_USER_NOT_FOUND)


@pytest.mark.tc("TC-REQ001-43")
@pytest.mark.ac("AC-36")
@pytest.mark.p1
@pytest.mark.regression
def test_anonymous_caller_cannot_read_user_details(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-43, AC-36: without a token the read gets 401 AUTHENTICATION_REQUIRED and no details."""
    member = make_member("user.a")
    result = get_user(api, member.user_id, None)
    assert_response(result, READ_UNAUTHENTICATED)
    assert member.email not in result.text()
