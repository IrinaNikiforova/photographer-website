"""Password policy on self-registration (BR-10 to BR-13): boundary and class tests.

Each row uses its own email, so a refused row never shares an account with an accepted row.
"""

from __future__ import annotations

import pytest

from clients.api import ApiClient
from clients.users import create_user
from data.expected import CREATE_VALIDATION_FAILED, DETAIL_POLICY_NOT_MET, USER_CREATED
from data.factories import registration_body
from data.identities import email_for, unique_tag
from support.contract import assert_response


def _assert_password_refused(result_body: dict[str, object]) -> None:
    details = result_body.get("error", {})
    assert isinstance(details, dict)
    entries = details.get("details", [])
    assert any(
        isinstance(entry, dict) and entry.get("field") == "password" and entry.get("code") == DETAIL_POLICY_NOT_MET
        for entry in entries
    ), f"details do not name password with POLICY_NOT_MET: {entries}"


@pytest.mark.tc("TC-REQ001-19")
@pytest.mark.ac("AC-4")
@pytest.mark.p1
@pytest.mark.regression
def test_password_of_4_characters_is_refused(api: ApiClient) -> None:
    """TC-REQ001-19, AC-4: a 4-character password gets 400 POLICY_NOT_MET; the same email then registers."""
    email = email_for("pw4", unique_tag())
    refused = create_user(api, registration_body(email=email, password="Ab1!"))
    assert_response(refused, CREATE_VALIDATION_FAILED)
    _assert_password_refused(refused.json())

    created = create_user(api, registration_body(email=email))
    assert_response(created, USER_CREATED)


@pytest.mark.tc("TC-REQ001-20")
@pytest.mark.ac("AC-5")
@pytest.mark.p1
@pytest.mark.regression
def test_password_without_letter_digit_or_special_character_is_refused(api: ApiClient) -> None:
    """TC-REQ001-20, AC-5: a password with no digit, no letter or no special character gets 400 POLICY_NOT_MET."""
    tag = unique_tag()
    for index, password in enumerate(("Abcd!", "1234!", "Abc12"), start=1):
        refused = create_user(api, registration_body(email=email_for(f"pwclass{index}", tag), password=password))
        assert_response(refused, CREATE_VALIDATION_FAILED)
        _assert_password_refused(refused.json())


@pytest.mark.tc("TC-REQ001-21")
@pytest.mark.ac("AC-6")
@pytest.mark.p1
@pytest.mark.regression
def test_password_of_exactly_5_characters_is_accepted(api: ApiClient) -> None:
    """TC-REQ001-21, AC-6: a 5-character password with a letter, a digit and a special character gets 201."""
    created = create_user(api, registration_body(email=email_for("pw5", unique_tag()), password="Abc1!"))
    assert_response(created, USER_CREATED)


@pytest.mark.tc("TC-REQ001-22")
@pytest.mark.ac("AC-56")
@pytest.mark.p1
@pytest.mark.regression
def test_password_of_exactly_10_characters_is_accepted(api: ApiClient) -> None:
    """TC-REQ001-22, AC-56: a 10-character password gets 201."""
    created = create_user(api, registration_body(email=email_for("pw10", unique_tag()), password="Abcdefg1!x"))
    assert_response(created, USER_CREATED)


@pytest.mark.tc("TC-REQ001-23")
@pytest.mark.ac("AC-57")
@pytest.mark.p1
@pytest.mark.regression
def test_password_of_11_characters_is_refused(api: ApiClient) -> None:
    """TC-REQ001-23, AC-57: an 11-character password gets 400 POLICY_NOT_MET on password."""
    refused = create_user(api, registration_body(email=email_for("pw11", unique_tag()), password="Abcdefgh1!x"))
    assert_response(refused, CREATE_VALIDATION_FAILED)
    _assert_password_refused(refused.json())


@pytest.mark.tc("TC-REQ001-112")
@pytest.mark.ac("AC-22")
@pytest.mark.p2
@pytest.mark.regression
def test_development_default_password_passes_the_password_policy(api: ApiClient) -> None:
    """TC-REQ001-112, AC-22 (second clause): the development default admin!1 passes the policy (proxy check)."""
    created = create_user(api, registration_body(email=email_for("policy", unique_tag()), password="admin!1"))
    assert_response(created, USER_CREATED)
