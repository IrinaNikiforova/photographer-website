"""API errors become translated message keys; the API's English message is never used (ADR-0014 decision 9)."""

from __future__ import annotations

import pytest

from app.backends import ApiRejected
from app.error_map import cursor_refused, register_message_keys, sign_in_message_key


@pytest.mark.ac("AC-17", "BR-22")
@pytest.mark.parametrize("status", [401])
def test_every_failed_sign_in_gets_the_same_message(status: int) -> None:
    assert sign_in_message_key(ApiRejected(status, "AUTHENTICATION_FAILED", [])) == "sign_in.failed"


def test_sign_in_server_error_gets_the_generic_message() -> None:
    assert sign_in_message_key(ApiRejected(400, "VALIDATION_FAILED", [])) == "error.generic"


@pytest.mark.ac("AC-15", "BR-19")
def test_conflict_on_registration_gets_the_generic_error_not_a_success() -> None:
    assert register_message_keys(ApiRejected(409, "EMAIL_ALREADY_REGISTERED", [])) == ["register.error"]


@pytest.mark.ac("AC-12")
def test_under_age_gets_the_age_message() -> None:
    error = ApiRejected(400, "VALIDATION_FAILED", [("dateOfBirth", "MINIMUM_AGE_NOT_MET")])
    assert register_message_keys(error) == ["register.age"]


@pytest.mark.ac("AC-12")
def test_several_field_errors_give_each_message_once() -> None:
    error = ApiRejected(
        400,
        "VALIDATION_FAILED",
        [("password", "POLICY_NOT_MET"), ("password", "TOO_SHORT"), ("email", "INVALID")],
    )
    assert register_message_keys(error) == ["register.password_policy", "register.email_invalid"]


def test_unknown_field_gets_the_generic_registration_error() -> None:
    assert register_message_keys(ApiRejected(400, "VALIDATION_FAILED", [("role", "INVALID")])) == ["register.error"]


@pytest.mark.ac("AC-5", "AC-20")
def test_a_400_validation_failure_on_the_cursor_is_a_refused_cursor(caplog: pytest.LogCaptureFixture) -> None:
    error = ApiRejected(400, "VALIDATION_FAILED", [("cursor", "INVALID")])
    with caplog.at_level("WARNING", logger="web.error_map"):
        assert cursor_refused(error) is True
    assert "refused a paging cursor" in caplog.text


@pytest.mark.ac("AC-5", "AC-20")
@pytest.mark.parametrize(
    "error",
    [
        ApiRejected(400, "VALIDATION_FAILED", [("name", "INVALID")]),
        ApiRejected(400, "VALIDATION_FAILED", []),
        ApiRejected(400, "OTHER_CODE", [("cursor", "INVALID")]),
        ApiRejected(401, "VALIDATION_FAILED", [("cursor", "INVALID")]),
        ApiRejected(500, "VALIDATION_FAILED", [("cursor", "INVALID")]),
    ],
)
def test_any_other_failure_is_not_a_refused_cursor(error: ApiRejected) -> None:
    assert cursor_refused(error) is False
