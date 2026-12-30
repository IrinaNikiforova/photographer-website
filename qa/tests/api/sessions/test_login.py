"""Login with the correct password: POST /api/v1/sessions (BR-46, BR-39, AC-61)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.sessions import login
from data.factories import Member
from support.contract import assert_login_ok


@pytest.mark.tc("TC-REQ001-85")
@pytest.mark.ac("AC-61")
@pytest.mark.p0
@pytest.mark.smoke
def test_login_with_the_correct_password_returns_a_token(api: ApiClient, make_member: Callable[..., Member]) -> None:
    """TC-REQ001-85, AC-61 (BR-46, BR-39): the correct password gets 200 with an accessToken of 32+ characters."""
    member = make_member("user.a")
    token = assert_login_ok(login(api, member.email, member.password))
    assert len(token) >= 32
