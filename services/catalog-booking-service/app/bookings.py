"""Booking and availability use cases (design 6.2 to 6.5; REQ-003 BR-15 to BR-26).

Each write checks the slot and writes in one BEGIN IMMEDIATE transaction, so two requests for the same slot are
serialised: one gets 201 and the other 409 SLOT_UNAVAILABLE (AC-27).
"""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime

from app import repository
from app.booking_input import BookingRequest
from app.db import write_transaction
from app.errors import (
    ApiError,
    booking_not_changeable,
    booking_not_found,
    package_not_found,
    package_not_published,
    slot_unavailable,
)
from app.models import (
    BOOKING_ACTIVE,
    BOOKING_CANCELLED,
    PACKAGE_PUBLISHED,
    BookingRecord,
    PackageRecord,
    PackageSnapshot,
)
from app.slots import SlotGrid, intervals_overlap, slot_end
from app.timeutil import format_utc, utc_now


@dataclass(frozen=True)
class FreeSlot:
    starts_at: datetime
    ends_at: datetime


def _now() -> str:
    return format_utc(utc_now())


def _snapshot_of(package: PackageRecord) -> PackageSnapshot:
    """The package as it is now, copied into the booking (BR-11)."""
    return PackageSnapshot(
        name=package.name,
        description=package.description,
        price_units=package.price_units,
        discount=package.discount,
        duration_minutes=package.duration_minutes,
        people_min=package.people_min,
        people_max=package.people_max,
    )


def _draft_refusal(chooser_is_admin: bool) -> ApiError:
    """AC-35: a draft is hidden from a USER, so it is 404 for a USER; an ADMIN sees it and gets 409."""
    return package_not_published() if chooser_is_admin else package_not_found()


def create_booking(
    conn: sqlite3.Connection, user_id: str, request: BookingRequest, chooser_is_admin: bool
) -> BookingRecord:
    """Create a booking for the user. The package must be PUBLISHED (BR-26) and the slot free (BR-23)."""
    starts_at = request.starts_at
    ends_at = slot_end(starts_at)
    booking_id = str(uuid.uuid4())
    now = _now()
    with write_transaction(conn):
        package: PackageRecord | None = None
        if request.package_id is not None:
            package = repository.get_package(conn, request.package_id)
            if package is None:
                raise package_not_found()
            if package.state != PACKAGE_PUBLISHED:
                raise _draft_refusal(chooser_is_admin)
        if repository.has_active_overlap(conn, starts_at, ends_at, None):
            raise slot_unavailable()
        repository.insert_booking(conn, booking_id, user_id, package, request.number_of_people, starts_at, ends_at, now)
    return BookingRecord(
        id=booking_id,
        user_id=user_id,
        package_id=None if package is None else package.id,
        snapshot=None if package is None else _snapshot_of(package),
        number_of_people=request.number_of_people,
        starts_at=starts_at,
        ends_at=ends_at,
        status=BOOKING_ACTIVE,
        created_at=now,
        updated_at=now,
    )


def get_booking(conn: sqlite3.Connection, booking_id: str) -> BookingRecord | None:
    return repository.get_booking(conn, booking_id)


def change_booking_time(conn: sqlite3.Connection, booking_id: str, starts_at: datetime) -> BookingRecord:
    """Move an ACTIVE booking to another slot. The booking itself is ignored in the overlap check (AC-22)."""
    ends_at = slot_end(starts_at)
    now = _now()
    with write_transaction(conn):
        current = repository.get_booking(conn, booking_id)
        if current is None:
            raise booking_not_found()
        if current.status == BOOKING_CANCELLED:
            raise booking_not_changeable()
        if repository.has_active_overlap(conn, starts_at, ends_at, booking_id):
            raise slot_unavailable()
        repository.set_booking_time(conn, booking_id, starts_at, ends_at, now)
    return replace(current, starts_at=starts_at, ends_at=ends_at, updated_at=now)


def cancel_booking(conn: sqlite3.Connection, booking_id: str) -> BookingRecord:
    """Set status CANCELLED. Idempotent: a cancelled booking is returned unchanged (design 6.5)."""
    now = _now()
    with write_transaction(conn):
        current = repository.get_booking(conn, booking_id)
        if current is None:
            raise booking_not_found()
        if current.status == BOOKING_CANCELLED:
            return current
        repository.set_booking_cancelled(conn, booking_id, now)
    return replace(current, status=BOOKING_CANCELLED, updated_at=now)


def free_slots(conn: sqlite3.Connection, grid: SlotGrid, day: date) -> list[FreeSlot]:
    """The slots of one local day that no ACTIVE booking overlaps (BR-15, design 6.3). Slots are not stored."""
    starts = grid.day_starts(day)
    busy = repository.list_bookings_in_range(conn, starts[0], slot_end(starts[-1]))
    free: list[FreeSlot] = []
    for start in starts:
        end = slot_end(start)
        if any(intervals_overlap(item.starts_at, item.ends_at, start, end) for item in busy):
            continue
        free.append(FreeSlot(starts_at=start, ends_at=end))
    return free
