"""Unit tests for field validation rules (REQ-001 BR-1, BR-2, BR-10 to BR-13, BR-44; design section 3.3)."""

from __future__ import annotations

from datetime import date

import pytest

from app.errors import DetailCode, FieldIssue
from app.validation import (
    age_on,
    check_password_policy,
    validate_account_status,
    validate_date_of_birth,
    validate_email,
    validate_password,
    validate_person_name,
    validate_phone_number,
    validate_role,
)


@pytest.mark.ac("AC-4", "BR-10")
@pytest.mark.parametrize("password", ["Ab1!", "", "Ab1!x" * 3])
def test_password_length_below_five_or_above_ten_is_rejected(password: str) -> None:
    assert check_password_policy(password) is False


@pytest.mark.ac("AC-6", "BR-10", "BR-11")
def test_password_of_five_characters_with_all_classes_is_accepted() -> None:
    assert check_password_policy("Abc1!") is True


@pytest.mark.ac("AC-56", "BR-10")
def test_password_of_ten_characters_is_accepted() -> None:
    assert check_password_policy("Abcdefg1!!") is True
    assert len("Abcdefg1!!") == 10


@pytest.mark.ac("AC-57", "BR-10")
def test_password_of_eleven_characters_is_rejected() -> None:
    assert check_password_policy("Abcdefg1!!x") is False


@pytest.mark.ac("AC-5", "BR-11")
@pytest.mark.parametrize(
    "password",
    [
        "Abcd!",  # no digit
        "1234!",  # no letter
        "Abc12",  # no special character
    ],
)
def test_password_missing_one_required_class_is_rejected(password: str) -> None:
    assert check_password_policy(password) is False


PRINTABLE_ASCII_PUNCTUATION = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"


@pytest.mark.ac("BR-13", "AC-92")
@pytest.mark.parametrize("special", list(PRINTABLE_ASCII_PUNCTUATION))
def test_each_printable_ascii_punctuation_character_is_special(special: str) -> None:
    assert len(PRINTABLE_ASCII_PUNCTUATION) == 32
    assert check_password_policy(f"Abc1{special}") is True


@pytest.mark.ac("BR-13", "AC-92", "OQ-043")
@pytest.mark.parametrize(
    "password",
    [
        "Abc1 ",  # a space is not a special character
        "Abc1é",  # a non-ASCII character is not a special character
        "Abc1€",  # a currency symbol outside ASCII is not a special character
        "Abc 12",  # AC-92: letter, digit and space only
    ],
)
def test_space_and_non_ascii_characters_are_not_special(password: str) -> None:
    assert check_password_policy(password) is False


@pytest.mark.ac("BR-13")
def test_control_character_is_not_a_special_character() -> None:
    assert check_password_policy("Abc1\t") is False


@pytest.mark.ac("BR-13")
def test_letters_are_only_ascii_letters() -> None:
    # 'é' is not an ASCII letter, so a password whose only letter is 'é' has no letter.
    assert check_password_policy("é1!23") is False


@pytest.mark.ac("AC-4", "BR-12")
def test_validate_password_reports_policy_code_and_does_not_echo_the_value() -> None:
    with pytest.raises(FieldIssue) as info:
        validate_password("Ab1!")
    assert info.value.code is DetailCode.POLICY_NOT_MET
    assert "Ab1!" not in info.value.message


@pytest.mark.ac("AC-7", "AC-58", "BR-7")
def test_email_is_trimmed() -> None:
    assert validate_email("  ann@example.com  ") == "ann@example.com"


@pytest.mark.parametrize(
    ("email", "code"),
    [
        ("a@b", DetailCode.INVALID),  # domain without a dot
        ("a@@b.com", DetailCode.INVALID),  # two @
        ("@b.com", DetailCode.INVALID),  # empty local part
        ("a@.com", DetailCode.INVALID),  # dot at the start of the domain
        ("a@b.", DetailCode.INVALID),  # dot at the end of the domain
        ("a b@c.com", DetailCode.INVALID),  # whitespace
        ("ab", DetailCode.TOO_SHORT),
        ("x" * 250 + "@b.com", DetailCode.TOO_LONG),
    ],
)
def test_invalid_email_is_rejected(email: str, code: DetailCode) -> None:
    with pytest.raises(FieldIssue) as info:
        validate_email(email)
    assert info.value.code is code


@pytest.mark.ac("BR-7", "OQ-006")
def test_email_with_dot_in_domain_is_accepted_by_shape_rule() -> None:
    # The design rule is a dot in the domain; top-level domain length is not checked (OQ-006 open).
    assert validate_email("a@b.c") == "a@b.c"


@pytest.mark.ac("BR-1", "OQ-010")
def test_name_is_trimmed_and_limited_to_one_hundred_characters() -> None:
    assert validate_person_name("  Ann  ", DetailCode.REQUIRED) == "Ann"
    assert validate_person_name("x" * 100, DetailCode.REQUIRED) == "x" * 100
    with pytest.raises(FieldIssue) as info:
        validate_person_name("x" * 101, DetailCode.REQUIRED)
    assert info.value.code is DetailCode.TOO_LONG


@pytest.mark.ac("AC-39", "BR-31")
def test_blank_name_uses_the_caller_supplied_code() -> None:
    with pytest.raises(FieldIssue) as info:
        validate_person_name("   ", DetailCode.CANNOT_BE_CLEARED)
    assert info.value.code is DetailCode.CANNOT_BE_CLEARED


@pytest.mark.ac("OQ-010")
def test_name_with_control_character_is_rejected() -> None:
    with pytest.raises(FieldIssue) as info:
        validate_person_name("An\x07n", DetailCode.REQUIRED)
    assert info.value.code is DetailCode.INVALID


@pytest.mark.ac("AC-38", "OQ-008")
@pytest.mark.parametrize("value", ["+4915112345678", "+12345678", "+123456789012345"])
def test_valid_e164_phone_numbers_are_accepted(value: str) -> None:
    assert validate_phone_number(value) == value


@pytest.mark.ac("AC-38", "OQ-008")
@pytest.mark.parametrize("value", ["4915112345678", "+0123456789", "+1234567", "+1234567890123456", "+49 151", ""])
def test_invalid_phone_numbers_are_rejected(value: str) -> None:
    with pytest.raises(FieldIssue) as info:
        validate_phone_number(value)
    assert info.value.code is DetailCode.INVALID


@pytest.mark.ac("AC-3", "BR-2")
def test_absent_phone_is_allowed() -> None:
    assert validate_phone_number(None) is None


@pytest.mark.ac("AC-10", "BR-44")
def test_person_turning_eighteen_today_is_old_enough() -> None:
    today = date(2026, 11, 11)
    assert validate_date_of_birth("2008-11-11", today) == date(2008, 11, 11)


@pytest.mark.ac("AC-9", "BR-44")
def test_person_who_turns_eighteen_tomorrow_is_too_young() -> None:
    today = date(2026, 11, 11)
    with pytest.raises(FieldIssue) as info:
        validate_date_of_birth("2008-11-12", today)
    assert info.value.code is DetailCode.MINIMUM_AGE_NOT_MET


@pytest.mark.ac("BR-44")
def test_leap_day_birthday_counts_on_march_first_in_non_leap_years() -> None:
    assert age_on(date(2008, 2, 29), date(2026, 2, 28)) == 17
    assert age_on(date(2008, 2, 29), date(2026, 3, 1)) == 18


@pytest.mark.ac("BR-44")
def test_future_date_of_birth_is_too_young_not_invalid() -> None:
    with pytest.raises(FieldIssue) as info:
        validate_date_of_birth("2030-01-01", date(2026, 11, 11))
    assert info.value.code is DetailCode.MINIMUM_AGE_NOT_MET


@pytest.mark.parametrize("value", ["1990-5-17", "17.05.1990", "1990-02-30", "19900517", 19900517, None])
def test_malformed_date_of_birth_is_invalid(value: object) -> None:
    with pytest.raises(FieldIssue) as info:
        validate_date_of_birth(value, date(2026, 11, 11))
    assert info.value.code is DetailCode.INVALID


@pytest.mark.ac("BR-5", "BR-16")
def test_role_must_be_user_or_admin() -> None:
    assert validate_role("ADMIN") == "ADMIN"
    with pytest.raises(FieldIssue):
        validate_role("SUPERUSER")


@pytest.mark.ac("BR-6")
def test_account_status_must_be_active_or_blocked() -> None:
    assert validate_account_status("BLOCKED") == "BLOCKED"
    with pytest.raises(FieldIssue):
        validate_account_status("DELETED")
