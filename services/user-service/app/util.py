"""Small shared helpers: clock, timestamps, JSON body parsing and bearer token extraction."""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Final

from app.errors import ApiError, DetailCode, ErrorCode, FieldError

Clock = Callable[[], datetime]
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
# Responses that carry a bearer token, personal data or a login refusal must not be cached (BR-63, ADR-0003).
NO_STORE_HEADERS: Final[dict[str, str]] = {"Cache-Control": "no-store"}


def utc_now() -> datetime:
    return datetime.now(UTC)


def format_timestamp(moment: datetime) -> str:
    """ISO 8601 UTC timestamp with a Z suffix, second precision (overview section 3.2)."""
    return moment.astimezone(UTC).strftime(TIMESTAMP_FORMAT)


def new_id() -> str:
    """A UUID version 4 string, the form used for user IDs."""
    return str(uuid.uuid4())


_CANONICAL_UUID: Final = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def canonical_user_id(value: str) -> str | None:
    """Return the lowercase form of a UUID in the canonical 36-character hyphenated form, else None.

    Braces, the urn: prefix and unhyphenated forms are not user IDs (design 5.8).
    """
    if _CANONICAL_UUID.fullmatch(value) is None:
        return None
    return value.lower()


def parse_json_object(raw: bytes) -> dict[str, Any]:
    """Parse a request body that must be a JSON object. Malformed input is a 400 (never a 500)."""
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

    Returns None when the header is absent. A header that is present but not a Bearer credential
    raises 401 AUTHENTICATION_FAILED. Tokens are never read from the query string or the body (ADR-0003).
    """
    if authorization is None:
        return None
    scheme, _, token = authorization.strip().partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token or " " in token:
        raise ApiError(401, ErrorCode.AUTHENTICATION_FAILED, "Authentication failed.")
    return token
