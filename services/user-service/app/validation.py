"""Field validation rules for user-service requests.

Rules come from docs/architecture/services/user-service.md, section 3.3, and the
OpenAPI schemas. Each validator raises FieldIssue with a detail code when the value is invalid.
Validators never include the submitted value in the message (passwords must not leak).
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Final

from app.errors import DetailCode, FieldIssue

MIN_AGE_YEARS: Final = 18
PASSWORD_MIN_LENGTH: Final = 5
PASSWORD_MAX_LENGTH: Final = 10
EMAIL_MIN_LENGTH: Final = 3
EMAIL_MAX_LENGTH: Final = 254
NAME_MAX_LENGTH: Final = 100

ROLES: Final = ("USER", "ADMIN")
ACCOUNT_STATUSES: Final = ("ACTIVE", "BLOCKED")

_EMAIL_PATTERN: Final = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_PHONE_PATTERN: Final = re.compile(r"\+[1-9][0-9]{7,14}")
_DATE_PATTERN: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_LETTER_PATTERN: Final = re.compile(r"[a-zA-Z]")
_DIGIT_PATTERN: Final = re.compile(r"[0-9]")

PASSWORD_POLICY_MESSAGE: Final = (
    "Password must be 5 to 10 characters and contain a letter, a digit and a special character."
)


def _is_special(char: str) -> bool:
    """A special character is one of the 32 printable ASCII punctuation characters (OQ-043, BR-13, AC-92).

    A space and any non-ASCII character are not special.
    """
    return char.isascii() and char.isprintable() and not char.isalnum() and char != " "


def check_password_policy(password: str) -> bool:
    """Return True when the password meets BR-10, BR-11 and BR-13."""
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        return False
    return (
        _LETTER_PATTERN.search(password) is not None
        and _DIGIT_PATTERN.search(password) is not None
        and any(_is_special(char) for char in password)
    )


def validate_password(value: object) -> str:
    """Validate a new password (create, password change, admin reset). Returns it unchanged."""
    if not isinstance(value, str):
        raise FieldIssue(DetailCode.INVALID, "Password must be a string.")
    if not check_password_policy(value):
        raise FieldIssue(DetailCode.POLICY_NOT_MET, PASSWORD_POLICY_MESSAGE)
    return value


def validate_email(value: object) -> str:
    """Validate and trim an email. Uniqueness is checked by the database, not here."""
    if not isinstance(value, str):
        raise FieldIssue(DetailCode.INVALID, "Email must be a string.")
    email = value.strip()
    if len(email) < EMAIL_MIN_LENGTH:
        raise FieldIssue(DetailCode.TOO_SHORT, "Email is too short.")
    if len(email) > EMAIL_MAX_LENGTH:
        raise FieldIssue(DetailCode.TOO_LONG, "Email is too long.")
    if _EMAIL_PATTERN.fullmatch(email) is None:
        raise FieldIssue(DetailCode.INVALID, "Email is not in a valid format.")
    return email


def validate_person_name(value: object, blank_code: DetailCode) -> str:
    """Validate a first or last name: trimmed, 1 to 100 characters, no control characters (OQ-010).

    `blank_code` is the detail code used when the value is blank after trimming
    (REQUIRED at creation, CANNOT_BE_CLEARED at update).
    """
    if not isinstance(value, str):
        raise FieldIssue(DetailCode.INVALID, "Name must be a string.")
    name = value.strip()
    if not name:
        raise FieldIssue(blank_code, "Name must not be blank.")
    if len(name) > NAME_MAX_LENGTH:
        raise FieldIssue(DetailCode.TOO_LONG, "Name must be at most 100 characters.")
    if any(unicodedata.category(char) == "Cc" for char in name):
        raise FieldIssue(DetailCode.INVALID, "Name must not contain control characters.")
    return name


def validate_phone_number(value: object) -> str | None:
    """Optional E.164 phone number. None (absent or null) is allowed (OQ-008)."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise FieldIssue(DetailCode.INVALID, "Phone number must be a string.")
    if _PHONE_PATTERN.fullmatch(value) is None:
        raise FieldIssue(DetailCode.INVALID, "Phone number must be in E.164 format.")
    return value


def age_on(birth_date: date, on: date) -> int:
    """Whole years between birth_date and `on`. A birthday counts on its own calendar day."""
    years = on.year - birth_date.year
    if (on.month, on.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def validate_date_of_birth(value: object, today: date) -> date:
    """Validate YYYY-MM-DD and the minimum age of 18 on `today` (BR-44). `today` is the UTC date."""
    if not isinstance(value, str) or _DATE_PATTERN.fullmatch(value) is None:
        raise FieldIssue(DetailCode.INVALID, "Date of birth must be a date in YYYY-MM-DD format.")
    try:
        birth_date = date.fromisoformat(value)
    except ValueError as exc:
        raise FieldIssue(DetailCode.INVALID, "Date of birth is not a valid calendar date.") from exc
    if age_on(birth_date, today) < MIN_AGE_YEARS:
        raise FieldIssue(DetailCode.MINIMUM_AGE_NOT_MET, "The user must be at least 18 years old.")
    return birth_date


def validate_role(value: object) -> str:
    if not isinstance(value, str) or value not in ROLES:
        raise FieldIssue(DetailCode.INVALID, "Role must be USER or ADMIN.")
    return value


def validate_account_status(value: object) -> str:
    if not isinstance(value, str) or value not in ACCOUNT_STATUSES:
        raise FieldIssue(DetailCode.INVALID, "Account status must be ACTIVE or BLOCKED.")
    return value
