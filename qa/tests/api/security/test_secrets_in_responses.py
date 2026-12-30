"""No response contains a password or a password hash: AC-35 (BR-8, BR-9).

The bodies of the create, read, update, password, and login responses are collected in one flow and searched for the
password values and for any key named like a password field.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from clients.api import ApiClient
from clients.sessions import login
from clients.users import create_user, get_user, set_password, update_user
from data.expected import PASSWORD_CHANGED, USER_CREATED, USER_READ, USER_UPDATED
from data.factories import Member, registration_body
from data.identities import DEFAULT_PASSWORD, email_for, unique_tag
from support.contract import assert_login_ok, assert_response

NEW_PASSWORD = "Wxyz5@qr"
PASSWORD_KEYS = frozenset({"password", "passwordHash", "password_hash"})


def _keys(value: Any) -> set[str]:
    """Every object key in a parsed JSON value, at any depth."""
    found: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            found.add(str(key))
            found |= _keys(child)
    elif isinstance(value, list):
        for child in value:
            found |= _keys(child)
    return found


@pytest.mark.tc("TC-REQ001-45")
@pytest.mark.ac("AC-35")
@pytest.mark.p1
@pytest.mark.regression
def test_no_response_contains_the_password_or_a_password_hash(
    api: ApiClient, seed_admin_token: str, make_member: Callable[..., Member]
) -> None:
    """TC-REQ001-45, AC-35 (BR-8, BR-9): no collected body has a password value or a password key."""
    member = make_member("user.a")
    responses = []

    registered = create_user(api, registration_body(email=email_for("secrets", unique_tag())))
    assert_response(registered, USER_CREATED)
    responses.append(registered)

    own = get_user(api, member.user_id, member.token)
    assert_response(own, USER_READ)
    responses.append(own)

    other_as_admin = get_user(api, member.user_id, seed_admin_token)
    assert_response(other_as_admin, USER_READ)
    responses.append(other_as_admin)

    patched = update_user(api, member.user_id, {"firstName": "Anna"}, member.token)
    assert_response(patched, USER_UPDATED)
    responses.append(patched)

    changed = set_password(api, member.user_id, {"newPassword": NEW_PASSWORD}, member.token)
    assert_response(changed, PASSWORD_CHANGED)
    responses.append(changed)

    logged_in = login(api, member.email, NEW_PASSWORD)
    assert_login_ok(logged_in)
    responses.append(logged_in)

    secrets_seen = (DEFAULT_PASSWORD, NEW_PASSWORD)
    for response in responses:
        for secret in secrets_seen:
            assert secret not in response.text(), f"{response!r} contains a password value"
        keys = _keys(response.json())
        assert not (keys & PASSWORD_KEYS), f"{response!r} has a password key: {sorted(keys & PASSWORD_KEYS)}"
