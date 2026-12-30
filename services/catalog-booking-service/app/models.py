"""Records read from the SQLite file. Money is in units (see app.money); timestamps are aware UTC datetimes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

PACKAGE_DRAFT: str = "DRAFT"
PACKAGE_PUBLISHED: str = "PUBLISHED"
BOOKING_ACTIVE: str = "ACTIVE"
BOOKING_CANCELLED: str = "CANCELLED"


@dataclass(frozen=True)
class Discount:
    """kind is PERCENT (value: whole percent 0 to 100) or FIXED (value: amount deducted, in units)."""

    kind: str
    value: int


@dataclass(frozen=True)
class PackageRecord:
    id: str
    name: str
    description: str
    price_units: int
    discount: Discount | None
    duration_minutes: int
    people_min: int | None
    people_max: int | None
    state: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class PackageSnapshot:
    """The package as it was when the booking was made (BR-11). Kept when the package is later edited or deleted."""

    name: str
    description: str
    price_units: int
    discount: Discount | None
    duration_minutes: int
    people_min: int | None
    people_max: int | None


@dataclass(frozen=True)
class BookingRecord:
    id: str
    user_id: str
    package_id: str | None
    snapshot: PackageSnapshot | None
    number_of_people: int
    starts_at: datetime
    ends_at: datetime
    status: str
    created_at: str
    updated_at: str
