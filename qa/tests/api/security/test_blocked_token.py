"""A token that was valid before the account was blocked: AC-28 (BR-25)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import get_user
from data.expected import LOGIN_REJECTED, READ_TOKEN_REJECTED, USER_READ
from data.factories import Member
from support.contract import assert_response

WRONG_PASSWORD = "Wrong1!zz"


@pytest.mark.tc("TC-REQ001-90")
@pytest.mark.ac("AC-28")
@pytest.mark.p1
@pytest.mark.regression
def test_blocked_users_own_token_cannot_read_their_own_details(
    api: ApiClient, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-90, AC-28 (BR-25, ADR-0016 Q1 option A): a token issued while ACTIVE gets 401 at the next request
    after three wrong passwords block the account. The token is rejected by the status check, not deleted.

    The positive control reads the account with the same token while ACTIVE, so the 401 after the block is
    attributable to the block and not to a token that never worked.
    """
    member = make_member("user.a")
    token_before_block = member.token
    before_block = get_user(api, member.user_id, token_before_block)
    assert_response(before_block, USER_READ)

    for _ in range(3):
        assert_response(login(api, member.email, WRONG_PASSWORD), LOGIN_REJECTED)

    result = get_user(api, member.user_id, token_before_block)
    assert_response(result, READ_TOKEN_REJECTED)
    error_code = result.json()["error"]["code"]
    assert error_code == READ_TOKEN_REJECTED.error_code, f"error code is {error_code!r}"
