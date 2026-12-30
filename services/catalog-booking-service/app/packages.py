"""Package use cases: create, list, read, update, delete (REQ-003 BR-1 to BR-6, BR-8, BR-11, BR-19)."""

from __future__ import annotations

import base64
import binascii
import json
import sqlite3
import uuid
from dataclasses import dataclass, replace
from typing import Final

from app import repository
from app.db import write_transaction
from app.errors import DetailCode, FieldIssue, package_not_found, validation_failed
from app.fields import canonical_uuid
from app.models import PACKAGE_PUBLISHED, PackageRecord
from app.package_input import PackageValues, update_values
from app.timeutil import format_utc, parse_stored_utc, utc_now

MAX_CURSOR_LENGTH: Final = 200
# Fixed page size (owner decision of 2026-12-10, same convention as the photo list: no limit parameter).
PACKAGE_PAGE_SIZE: Final = 10


@dataclass(frozen=True)
class PackagePage:
    items: list[PackageRecord]
    next_cursor: str | None


def _now() -> str:
    return format_utc(utc_now())


def create_package(conn: sqlite3.Connection, values: PackageValues) -> PackageRecord:
    package_id = str(uuid.uuid4())
    now = _now()
    with write_transaction(conn):
        repository.insert_package(conn, package_id, values, now)
    return PackageRecord(
        id=package_id,
        name=values.name,
        description=values.description,
        price_units=values.price_units,
        discount=values.discount,
        duration_minutes=values.duration_minutes,
        people_min=values.people_min,
        people_max=values.people_max,
        state=values.state,
        created_at=now,
        updated_at=now,
    )


def get_package_for_viewer(conn: sqlite3.Connection, package_id: str, include_drafts: bool) -> PackageRecord | None:
    """A package the viewer may see. A DRAFT is hidden (None) unless the viewer is an ADMIN (BR-8, Q11)."""
    record = repository.get_package(conn, package_id)
    if record is None:
        return None
    if record.state != PACKAGE_PUBLISHED and not include_drafts:
        return None
    return record


def list_packages(conn: sqlite3.Connection, include_drafts: bool, cursor: str | None) -> PackagePage:
    """One page of at most PACKAGE_PAGE_SIZE packages, newest first. nextCursor is None on the last page."""
    after = None if cursor is None else decode_cursor(cursor)
    records = repository.list_packages(conn, include_drafts, after, PACKAGE_PAGE_SIZE + 1)
    if len(records) <= PACKAGE_PAGE_SIZE:
        return PackagePage(items=records, next_cursor=None)
    page = records[:PACKAGE_PAGE_SIZE]
    last = page[-1]
    return PackagePage(items=page, next_cursor=encode_cursor(last.created_at, last.id))


def update_package(conn: sqlite3.Connection, package_id: str, body: dict[str, object]) -> PackageRecord:
    """Apply a partial update in one short write transaction. Existing bookings are not touched (BR-11)."""
    with write_transaction(conn):
        current = repository.get_package(conn, package_id)
        if current is None:
            raise package_not_found()
        values = update_values(current, body)
        now = _now()
        repository.update_package(conn, package_id, values, now)
    return replace(
        current,
        name=values.name,
        description=values.description,
        price_units=values.price_units,
        discount=values.discount,
        duration_minutes=values.duration_minutes,
        people_min=values.people_min,
        people_max=values.people_max,
        state=values.state,
        updated_at=now,
    )


def delete_package(conn: sqlite3.Connection, package_id: str) -> None:
    """Delete the package. Existing bookings keep packageId and their snapshot (BR-11, AC-11)."""
    with write_transaction(conn):
        if not repository.delete_package(conn, package_id):
            raise package_not_found()


def encode_cursor(created_at: str, package_id: str) -> str:
    """An opaque URL-safe cursor for the (createdAt, id) of the last package of a page."""
    payload = json.dumps([created_at, package_id], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


_BAD_CURSOR: Final = FieldIssue("cursor", DetailCode.INVALID, "is not a valid cursor")


def decode_cursor(cursor: str) -> tuple[str, str]:
    """Read a cursor from GET /packages. A malformed cursor is 400 on field cursor (contract)."""
    if len(cursor) > MAX_CURSOR_LENGTH:
        raise validation_failed([_BAD_CURSOR])
    padded = cursor + "=" * (-len(cursor) % 4)
    try:
        decoded = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except (binascii.Error, UnicodeError, ValueError) as exc:
        raise validation_failed([_BAD_CURSOR]) from exc
    if not (isinstance(decoded, list) and len(decoded) == 2 and all(isinstance(part, str) for part in decoded)):
        raise validation_failed([_BAD_CURSOR])
    created_at, package_id = decoded
    # The timestamp must be exactly the form the service writes: a value such as "2027-1-1T12:00:00Z" parses, but
    # compares wrongly as text against the stored values, so it is refused rather than normalised.
    try:
        canonical_created_at = format_utc(parse_stored_utc(created_at))
    except ValueError as exc:
        raise validation_failed([_BAD_CURSOR]) from exc
    if canonical_created_at != created_at:
        raise validation_failed([_BAD_CURSOR])
    canonical_id = canonical_uuid(package_id)
    if canonical_id is None:
        raise validation_failed([_BAD_CURSOR])
    return canonical_created_at, canonical_id
