"""SQL for packages and bookings. Every statement is parameterised; no value is formatted into SQL text."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import datetime
from typing import Final

from app.models import BookingRecord, Discount, PackageRecord, PackageSnapshot
from app.package_input import PackageValues
from app.timeutil import format_utc, parse_stored_utc


def _discount(kind: str | None, value: int | None) -> Discount | None:
    if kind is None or value is None:
        return None
    return Discount(kind=kind, value=value)


def _package(row: sqlite3.Row) -> PackageRecord:
    return PackageRecord(
        id=str(row["id"]),
        name=str(row["name"]),
        description=str(row["description"]),
        price_units=int(row["price_units"]),
        discount=_discount(row["discount_type"], row["discount_value"]),
        duration_minutes=int(row["duration_minutes"]),
        people_min=row["people_min"],
        people_max=row["people_max"],
        state=str(row["state"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _snapshot(row: sqlite3.Row) -> PackageSnapshot | None:
    if row["package_name"] is None:
        return None
    return PackageSnapshot(
        name=str(row["package_name"]),
        description=str(row["package_description"]),
        price_units=int(row["package_price_units"]),
        discount=_discount(row["package_discount_type"], row["package_discount_value"]),
        duration_minutes=int(row["package_duration_minutes"]),
        people_min=row["package_people_min"],
        people_max=row["package_people_max"],
    )


def _booking(row: sqlite3.Row) -> BookingRecord:
    return BookingRecord(
        id=str(row["id"]),
        user_id=str(row["user_id"]),
        package_id=row["package_id"],
        snapshot=_snapshot(row),
        number_of_people=int(row["number_of_people"]),
        starts_at=parse_stored_utc(str(row["starts_at"])),
        ends_at=parse_stored_utc(str(row["ends_at"])),
        status=str(row["status"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


# Packages


def insert_package(conn: sqlite3.Connection, package_id: str, values: PackageValues, now: str) -> None:
    discount = values.discount
    conn.execute(
        "INSERT INTO packages (id, name, description, price_units, discount_type, discount_value, "
        "duration_minutes, people_min, people_max, state, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            package_id,
            values.name,
            values.description,
            values.price_units,
            None if discount is None else discount.kind,
            None if discount is None else discount.value,
            values.duration_minutes,
            values.people_min,
            values.people_max,
            values.state,
            now,
            now,
        ),
    )


def get_package(conn: sqlite3.Connection, package_id: str) -> PackageRecord | None:
    row = conn.execute(
        "SELECT id, name, description, price_units, discount_type, discount_value, "
        "duration_minutes, people_min, people_max, state, created_at, updated_at FROM packages "
        "WHERE id = ?",
        (package_id,),
    ).fetchone()
    return None if row is None else _package(row)


# One literal statement per shape, so each one can use its index (migration 0003): the PUBLISHED list uses
# ix_packages_state (state, created_at, id), the ADMIN list uses ix_packages_created (created_at, id). A single
# statement with "? = 1 OR state = 'PUBLISHED'" cannot use either index for the state filter.
_FIRST_PUBLISHED_SQL: Final = (
    "SELECT id, name, description, price_units, discount_type, discount_value, "
    "duration_minutes, people_min, people_max, state, created_at, updated_at FROM packages "
    "WHERE state = 'PUBLISHED' ORDER BY created_at DESC, id DESC LIMIT ?"
)
_AFTER_PUBLISHED_SQL: Final = (
    "SELECT id, name, description, price_units, discount_type, discount_value, "
    "duration_minutes, people_min, people_max, state, created_at, updated_at FROM packages "
    "WHERE state = 'PUBLISHED' AND (created_at, id) < (?, ?) ORDER BY created_at DESC, id DESC LIMIT ?"
)
_FIRST_ALL_SQL: Final = (
    "SELECT id, name, description, price_units, discount_type, discount_value, "
    "duration_minutes, people_min, people_max, state, created_at, updated_at FROM packages "
    "ORDER BY created_at DESC, id DESC LIMIT ?"
)
_AFTER_ALL_SQL: Final = (
    "SELECT id, name, description, price_units, discount_type, discount_value, "
    "duration_minutes, people_min, people_max, state, created_at, updated_at FROM packages "
    "WHERE (created_at, id) < (?, ?) ORDER BY created_at DESC, id DESC LIMIT ?"
)


def list_packages(
    conn: sqlite3.Connection,
    include_drafts: bool,
    after: tuple[str, str] | None,
    limit: int,
) -> list[PackageRecord]:
    """One keyset page of at most `limit` rows, newest first: ordered by (created_at, id) descending.

    `after` is the (created_at, id) of the last row of the previous page. Anonymous and USER callers see PUBLISHED
    packages only (AC-16, AC-6). Timestamps are fixed-width UTC text, so text comparison orders them correctly.
    """
    if after is None:
        sql = _FIRST_ALL_SQL if include_drafts else _FIRST_PUBLISHED_SQL
        rows = conn.execute(sql, (limit,)).fetchall()
    else:
        sql = _AFTER_ALL_SQL if include_drafts else _AFTER_PUBLISHED_SQL
        rows = conn.execute(sql, (after[0], after[1], limit)).fetchall()
    return [_package(row) for row in rows]


def update_package(conn: sqlite3.Connection, package_id: str, values: PackageValues, now: str) -> None:
    discount = values.discount
    conn.execute(
        "UPDATE packages SET name = ?, description = ?, price_units = ?, discount_type = ?, discount_value = ?, "
        "duration_minutes = ?, people_min = ?, people_max = ?, state = ?, updated_at = ? WHERE id = ?",
        (
            values.name,
            values.description,
            values.price_units,
            None if discount is None else discount.kind,
            None if discount is None else discount.value,
            values.duration_minutes,
            values.people_min,
            values.people_max,
            values.state,
            now,
            package_id,
        ),
    )


def delete_package(conn: sqlite3.Connection, package_id: str) -> bool:
    """Deletes the package row. Bookings keep their package_id and their snapshot (BR-11, owner decision OQ-127)."""
    cursor = conn.execute("DELETE FROM packages WHERE id = ?", (package_id,))
    return cursor.rowcount == 1


# Bookings


def insert_booking(
    conn: sqlite3.Connection,
    booking_id: str,
    user_id: str,
    package: PackageRecord | None,
    number_of_people: int,
    starts_at: datetime,
    ends_at: datetime,
    now: str,
) -> None:
    discount = None if package is None else package.discount
    conn.execute(
        "INSERT INTO bookings (id, user_id, package_id, package_name, package_description, package_price_units, "
        "package_discount_type, package_discount_value, package_duration_minutes, package_people_min, "
        "package_people_max, number_of_people, starts_at, ends_at, status, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)",
        (
            booking_id,
            user_id,
            None if package is None else package.id,
            None if package is None else package.name,
            None if package is None else package.description,
            None if package is None else package.price_units,
            None if discount is None else discount.kind,
            None if discount is None else discount.value,
            None if package is None else package.duration_minutes,
            None if package is None else package.people_min,
            None if package is None else package.people_max,
            number_of_people,
            format_utc(starts_at),
            format_utc(ends_at),
            now,
            now,
        ),
    )


def get_booking(conn: sqlite3.Connection, booking_id: str) -> BookingRecord | None:
    row = conn.execute(
        "SELECT id, user_id, package_id, package_name, package_description, package_price_units, "
        "package_discount_type, package_discount_value, package_duration_minutes, "
        "package_people_min, package_people_max, number_of_people, starts_at, ends_at, status, "
        "created_at, updated_at FROM bookings WHERE id = ?",
        (booking_id,),
    ).fetchone()
    return None if row is None else _booking(row)


def list_bookings_in_range(
    conn: sqlite3.Connection, range_start: datetime, range_end: datetime
) -> Sequence[BookingRecord]:
    """ACTIVE bookings that overlap [range_start, range_end). Used by the availability calendar."""
    rows = conn.execute(
        "SELECT id, user_id, package_id, package_name, package_description, package_price_units, "
        "package_discount_type, package_discount_value, package_duration_minutes, "
        "package_people_min, package_people_max, number_of_people, starts_at, ends_at, status, "
        "created_at, updated_at FROM bookings WHERE status = 'ACTIVE' "
        "AND starts_at < ? AND ends_at > ? ORDER BY starts_at",
        (format_utc(range_end), format_utc(range_start)),
    ).fetchall()
    return [_booking(row) for row in rows]


def has_active_overlap(
    conn: sqlite3.Connection, starts_at: datetime, ends_at: datetime, excluding_booking_id: str | None
) -> bool:
    """True when an ACTIVE booking other than the excluded one overlaps [starts_at, ends_at) (BR-23)."""
    row = conn.execute(
        "SELECT 1 FROM bookings WHERE status = 'ACTIVE' AND starts_at < ? AND ends_at > ? AND id <> ? LIMIT 1",
        (format_utc(ends_at), format_utc(starts_at), excluding_booking_id or ""),
    ).fetchone()
    return row is not None


def set_booking_time(
    conn: sqlite3.Connection, booking_id: str, starts_at: datetime, ends_at: datetime, now: str
) -> None:
    conn.execute(
        "UPDATE bookings SET starts_at = ?, ends_at = ?, updated_at = ? WHERE id = ?",
        (format_utc(starts_at), format_utc(ends_at), now, booking_id),
    )


def set_booking_cancelled(conn: sqlite3.Connection, booking_id: str, now: str) -> None:
    conn.execute(
        "UPDATE bookings SET status = 'CANCELLED', updated_at = ? WHERE id = ? AND status = 'ACTIVE'",
        (now, booking_id),
    )
