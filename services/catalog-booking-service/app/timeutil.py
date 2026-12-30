"""UTC time helpers. Timestamps in the API and in SQLite are ISO 8601 UTC with a Z suffix (overview 3.2)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

UTC_FORMAT: Final = "%Y-%m-%dT%H:%M:%SZ"
SLOT_DURATION_MINUTES: Final = 60


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def format_utc(instant: datetime) -> str:
    """Format an aware datetime as UTC with a Z suffix. Naive datetimes are rejected."""
    if instant.tzinfo is None:
        raise ValueError("naive datetime")
    return instant.astimezone(UTC).strftime(UTC_FORMAT)


def parse_stored_utc(text: str) -> datetime:
    """Read a timestamp written by format_utc."""
    return datetime.strptime(text, UTC_FORMAT).replace(tzinfo=UTC)
