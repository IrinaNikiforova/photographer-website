"""Dependencies shared by the service classes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from app.db import Database
from app.security import PasswordHashingService
from app.util import Clock, format_timestamp


@dataclass(frozen=True)
class ServiceDeps:
    db: Database
    hasher: PasswordHashingService
    clock: Clock
    token_ttl_seconds: int

    def moment(self) -> datetime:
        return self.clock().astimezone(UTC)

    def now(self) -> str:
        """The current UTC time as stored in the database."""
        return format_timestamp(self.moment())

    def expires_at(self) -> str:
        return format_timestamp(self.moment() + timedelta(seconds=self.token_ttl_seconds))

    def today(self) -> date:
        """The UTC calendar date, used for the age rule (design section 3.3)."""
        return self.moment().date()


def unwrap[T](value: T | None) -> T:
    """Return a validated value. Called only after the field collector reported no errors."""
    if value is None:
        raise RuntimeError("validated value is missing")
    return value
