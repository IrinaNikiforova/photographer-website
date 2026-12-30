"""Small shared helpers: clock, timestamps, IDs, JSON body parsing and bearer token extraction."""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Final

from app.errors import ApiError, DetailCode, ErrorCode, FieldError

Clock = Callable[[], datetime]
TIMESTAMP_PATTERN: Final = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z")
_CANONICAL_UUID: Final = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def utc_now() -> datetime:
    return datetime.now(UTC)


def format_timestamp(moment: datetime) -> str:
    """ISO 8601 UTC timestamp with a Z suffix and millisecond precision (overview 3.2).

    Milliseconds keep the newest-first order stable for uploads made within the same second.
    """
    utc = moment.astimezone(UTC)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.") + f"{utc.microsecond // 1000:03d}Z"


def new_id() -> str:
    """A UUID version 4 string, the form used for photo IDs and stored file names."""
    return str(uuid.uuid4())


def canonical_uuid(value: str) -> str | None:
    """The lowercase form of a UUID in the canonical 36-character hyphenated form, else None.

    Braces, the urn: prefix and unhyphenated forms are not IDs (same rule as user-service).
    """
    if _CANONICAL_UUID.fullmatch(value) is None:
        return None
    return value.lower()


def parse_json_object(raw: bytes) -> dict[str, Any]:
    """Parse a request body that must be a JSON object. Malformed input is a 400, never a 500."""
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError(400, ErrorCode.VALIDATION_FAILED, "The request body is not valid JSON.") from exc
    if not isinstance(payload, dict):
        raise ApiError(
            400,
            ErrorCode.VALIDATION_FAILED,
            "The request body must be a JSON object.",
            [FieldError("body", DetailCode.INVALID, "Request body must be a JSON object.")],
        )
    return payload


def bearer_token(authorization: str | None) -> str | None:
    """Extract the token from `Authorization: Bearer <token>`.

    Returns None when the header is absent. A header that is present but is not a Bearer credential
    raises 401 AUTHENTICATION_FAILED. Tokens are never read from the query string or the body (ADR-0003).
    """
    if authorization is None:
        return None
    scheme, _, token = authorization.strip().partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token or " " in token:
        raise ApiError(401, ErrorCode.AUTHENTICATION_FAILED, "Authentication failed.")
    return token
