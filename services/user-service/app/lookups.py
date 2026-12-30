"""ADMIN exact e-mail lookup (REQ-001 BR-56 to BR-61, AC-94 to AC-101; ADR-0012; design section 5.10).

The check order (401, 403, 415, 400, lookup) is in app/routes.py. This module owns the role rule, the body rule
and the query. The lookup returns at most one account and writes nothing. The e-mail value is never logged.
"""

from __future__ import annotations

import logging
from typing import Final

from app.accounts import ADMIN, forbidden
from app.context import ServiceDeps
from app.errors import DetailCode, FieldError, FieldIssue, validation_failed
from app.repository import UserRecord, find_user_by_email
from app.util import parse_json_object
from app.validation import validate_email

logger = logging.getLogger("user_service.lookups")

OUTCOME_FOUND: Final = "found"
OUTCOME_NOT_FOUND: Final = "not_found"
OUTCOME_REFUSED: Final = "refused"


def require_admin(caller: UserRecord) -> None:
    """Only an ADMIN may look up an account. Checked before the body is read (BR-59, ADR-0012 decision 4).

    A USER gets 403 for every e-mail value, so the check does not depend on the body.
    """
    if caller.role != ADMIN:
        raise forbidden()


def email_from_body(raw_body: bytes) -> str | None:
    """The trimmed e-mail of the request body, or None when the value cannot be an e-mail address.

    A missing, null or non-string `email` is 400 (no value to look up). A string that fails the registration
    rule, blank or partial values such as `ann@example` or `ann`, is None: no account can match it, and it gets
    the same 404 as an unknown address (AC-97, owner decision OQ-096 a). The error never repeats the value.
    """
    body = parse_json_object(raw_body)
    value = body.get("email")
    if value is None:
        raise validation_failed([FieldError("email", DetailCode.REQUIRED, "email is required.")])
    if not isinstance(value, str):
        raise validation_failed([FieldError("email", DetailCode.INVALID, "email must be a string.")])
    try:
        return validate_email(value)
    except FieldIssue:
        return None


class LookupService:
    def __init__(self, deps: ServiceDeps) -> None:
        self._deps = deps

    def find_by_email(self, raw_body: bytes) -> UserRecord | None:
        """The one account whose e-mail equals the trimmed value, ignoring case; None when no account matches.

        A BLOCKED account is found (BR-23). A deleted account is not found (ADR-0011). Read only.
        """
        email = email_from_body(raw_body)
        if email is None:
            return None
        with self._deps.db.read() as conn:
            return find_user_by_email(conn, email)


def log_outcome(admin_user_id: str, outcome: str, status: int, request_id: str) -> None:
    """One INFO line for an ADMIN lookup: the ADMIN's user ID, the outcome, the status and the request ID (Q6).

    The e-mail, the request body and the response body are never passed to this function.
    """
    logger.info(
        "user lookup admin_user_id=%s outcome=%s status=%d request_id=%s",
        admin_user_id,
        outcome,
        status,
        request_id,
    )
