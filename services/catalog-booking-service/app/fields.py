"""Primitive field parsers shared by the request validators. Each one raises FieldProblem for a bad value."""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime
from typing import Final

from app.errors import DetailCode, FieldIssue, FieldProblem, invalid, validation_failed

MAX_INT: Final = 2**63 - 1
# A DoS limit on the raw text, counted before trimming. The field limits (for example 128 characters for a name) apply
# after trimming, in the field parsers (REQ-003 BR-3, BR-4), so this bound is higher than any field limit.
MAX_RAW_TEXT_LENGTH: Final = 4096
_UUID_PATTERN: Final = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_INSTANT_PATTERN: Final = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})")
_DATE_PATTERN: Final = re.compile(r"\d{4}-\d{2}-\d{2}")


def canonical_uuid(text: str) -> str | None:
    """The lowercase canonical form of a UUID string, or None when the text is not a UUID."""
    if _UUID_PATTERN.fullmatch(text) is None:
        return None
    return text.lower()


def parse_uuid(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise invalid(field, "must be a UUID string")
    canonical = canonical_uuid(value)
    if canonical is None:
        raise invalid(field, "must be a UUID string")
    return canonical


def parse_text(value: object, field: str) -> str:
    """The raw text, unchanged. Only the raw-size DoS guard applies here; the caller trims, then checks its limit."""
    if not isinstance(value, str):
        raise invalid(field, "must be a string")
    if len(value) > MAX_RAW_TEXT_LENGTH:
        raise FieldProblem(
            FieldIssue(
                field,
                DetailCode.TOO_LONG,
                f"is too long: at most {MAX_RAW_TEXT_LENGTH} characters are read before trimming",
            )
        )
    return value


def parse_int(value: object, field: str, minimum: int, maximum: int) -> int:
    """A whole JSON number in the range. Booleans, strings and fractions are refused."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise invalid(field, "must be a whole number")
    if value < minimum or value > maximum:
        raise invalid(field, f"must be between {minimum} and {maximum}")
    return value


def parse_instant(value: object, field: str) -> datetime:
    """An ISO 8601 timestamp with a time zone designator, returned as an aware UTC datetime."""
    if not isinstance(value, str) or _INSTANT_PATTERN.fullmatch(value) is None:
        raise invalid(field, "must be an ISO 8601 timestamp with a time zone, for example 2026-12-15T13:00:00Z")
    try:
        instant = datetime.fromisoformat(value)
    except ValueError as exc:
        raise invalid(field, "must be an ISO 8601 timestamp with a time zone") from exc
    return instant.astimezone(UTC)


def parse_date_text(text: str) -> date | None:
    """A calendar date YYYY-MM-DD, or None when the text is not a real date."""
    if _DATE_PATTERN.fullmatch(text) is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def decode_json_object(raw: bytes) -> dict[str, object]:
    """Parse a request body that must be one JSON object. Anything else is a 400 on field body."""

    def refuse_constant(name: str) -> object:
        raise ValueError(f"constant {name} is not allowed")

    try:
        decoded = json.loads(raw.decode("utf-8"), parse_constant=refuse_constant)
    except (UnicodeDecodeError, ValueError) as exc:
        raise validation_failed([FieldIssue("body", DetailCode.INVALID, "The body is not valid JSON.")]) from exc
    if not isinstance(decoded, dict):
        raise validation_failed([FieldIssue("body", DetailCode.INVALID, "The body must be a JSON object.")])
    return {str(key): value for key, value in decoded.items()}
