"""Map API error codes and field details to translated page messages (ADR-0014 decision 9, REQ-004 BR-4).

The API's English error.message is never used. Each function returns message keys from app/i18n.py.
Codes and field names come from the contracts in docs/architecture/openapi/ (checked by tests/contract).
"""

from __future__ import annotations

import logging
from typing import Final

from app.backends import ApiRejected

logger = logging.getLogger("web.error_map")

UNAUTHORIZED: Final = 401
CONFLICT: Final = 409
BAD_REQUEST: Final = 400
VALIDATION_FAILED: Final = "VALIDATION_FAILED"
CURSOR_FIELD: Final = "cursor"

REGISTER_GENERIC: Final = "register.error"

_DETAIL_KEYS: Final[dict[tuple[str, str], str]] = {
    ("dateOfBirth", "MINIMUM_AGE_NOT_MET"): "register.age",
    ("firstName", "TOO_LONG"): "register.name_invalid",
    ("firstName", "REQUIRED"): "register.required",
    ("firstName", "INVALID"): "register.name_invalid",
    ("lastName", "TOO_LONG"): "register.name_invalid",
    ("lastName", "REQUIRED"): "register.required",
    ("lastName", "INVALID"): "register.name_invalid",
    ("email", "INVALID"): "register.email_invalid",
    ("email", "TOO_LONG"): "register.email_invalid",
    ("email", "TOO_SHORT"): "register.email_invalid",
    ("email", "REQUIRED"): "register.required",
}

_FIELD_FALLBACK_KEYS: Final[dict[str, str]] = {
    "dateOfBirth": "register.date_invalid",
    "password": "register.password_policy",
    "email": "register.email_invalid",
    "firstName": "register.name_invalid",
    "lastName": "register.name_invalid",
}


def sign_in_message_key(error: ApiRejected) -> str:
    """One message for every failed sign-in, whatever the cause (REQ-004 BR-22, AC-17; OQ-035)."""
    if error.status == UNAUTHORIZED:
        return "sign_in.failed"
    return "error.generic"


def cursor_refused(error: ApiRejected) -> bool:
    """True when the API refused the paging cursor: 400 VALIDATION_FAILED with a detail on cursor (contract).

    Any other 400 is a failure of the page, not of the cursor. The cursor value is never logged.
    """
    refused = (
        error.status == BAD_REQUEST
        and error.error_code == VALIDATION_FAILED
        and any(field_name == CURSOR_FIELD for field_name, _ in error.details)
    )
    if refused:
        logger.warning("the API refused a paging cursor; the first page is shown instead")
    return refused


def register_message_keys(error: ApiRejected) -> list[str]:
    """Message keys for a refused registration. A conflict (the seed e-mail, BR-19) gets the generic text."""
    if error.status == CONFLICT or error.status != BAD_REQUEST:
        return [REGISTER_GENERIC]
    keys: list[str] = []
    for field_name, code in error.details:
        key = _DETAIL_KEYS.get((field_name, code)) or _FIELD_FALLBACK_KEYS.get(field_name, REGISTER_GENERIC)
        if key not in keys:
            keys.append(key)
    return keys or [REGISTER_GENERIC]
