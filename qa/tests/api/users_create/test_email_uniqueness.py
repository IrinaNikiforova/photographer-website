"""Email uniqueness on self-registration (BR-7, BR-52, ADR-0010): a registration with a used email gets the success
response and stores nothing. Only ADMIN creation with a used email gets 409 (AC-93)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import create_user, get_user
from data.expected import READ_USER_NOT_FOUND, USER_CREATED
from data.factories import Member, registration_body
from support.contract import assert_login_ok, assert_response, assert_user_view


@pytest.mark.tc("TC-REQ001-27")
@pytest.mark.ac("AC-7")
@pytest.mark.p0
@pytest.mark.smoke
def test_registration_with_a_used_email_gets_the_success_response_and_stores_nothing(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-27, AC-7 (BR-52, BR-7): a second registration with a used email gets 201, the success shape, with an
    id that is not a stored account; the original login still works."""
    existing = make_member("dup")
    answered = create_user(
        api,
        registration_body(email=existing.email, password="Zyxw9!ab"),
    )
    assert_response(answered, USER_CREATED)
    assert_user_view(answered.json(), "self")
    assert "password" not in answered.json()

    not_stored = get_user(api, answered.json()["id"], seed_admin_token)
    assert_response(not_stored, READ_USER_NOT_FOUND)

    assert_login_ok(login(api, existing.email, existing.password))
