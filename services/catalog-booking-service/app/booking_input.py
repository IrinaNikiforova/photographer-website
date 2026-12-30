"""Booking request parsing (REQ-003 BR-16, BR-18, BR-20, BR-25; AC-20, AC-28, AC-36, AC-39, AC-40).

Parsing checks shape only. Grid, ownership, package and slot rules are applied by the route and the booking service.
Every problem found in one body is reported together.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from app.errors import DetailCode, FieldIssue, FieldProblem, validation_failed
from app.fields import MAX_INT, parse_instant, parse_int, parse_uuid

_STARTS_AT: Final = "startsAt"


@dataclass(frozen=True)
class BookingRequest:
    starts_at: datetime
    number_of_people: int
    package_id: str | None
    user_id: str | None


def _starts_at(body: dict[str, object], issues: list[FieldIssue]) -> datetime | None:
    if _STARTS_AT not in body:
        issues.append(FieldIssue(_STARTS_AT, DetailCode.REQUIRED, "is required"))
        return None
    try:
        return parse_instant(body[_STARTS_AT], _STARTS_AT)
    except FieldProblem as problem:
        issues.append(problem.issue)
        return None


def _optional_uuid(body: dict[str, object], field: str, issues: list[FieldIssue]) -> str | None:
    if field not in body:
        return None
    if body[field] is None:
        if field == "userId":
            issues.append(FieldIssue(field, DetailCode.INVALID, "must not be null"))
        return None
    try:
        return parse_uuid(body[field], field)
    except FieldProblem as problem:
        issues.append(problem.issue)
        return None


def parse_booking_create(body: dict[str, object]) -> BookingRequest:
    """Body of POST /bookings: startsAt and numberOfPeople are required; packageId and userId are optional."""
    issues: list[FieldIssue] = []
    starts_at = _starts_at(body, issues)

    number: int | None = None
    if "numberOfPeople" not in body:
        issues.append(FieldIssue("numberOfPeople", DetailCode.REQUIRED, "is required"))
    else:
        try:
            number = parse_int(body["numberOfPeople"], "numberOfPeople", 1, MAX_INT)
        except FieldProblem as problem:
            issues.append(problem.issue)

    package_id = _optional_uuid(body, "packageId", issues)
    user_id = _optional_uuid(body, "userId", issues)

    if issues or starts_at is None or number is None:
        raise validation_failed(issues)
    return BookingRequest(starts_at=starts_at, number_of_people=number, package_id=package_id, user_id=user_id)


def parse_booking_time_change(body: dict[str, object]) -> datetime:
    """Body of PATCH /bookings/{id}: only startsAt is read (contract BookingUpdateRequest)."""
    issues: list[FieldIssue] = []
    starts_at = _starts_at(body, issues)
    if issues or starts_at is None:
        raise validation_failed(issues)
    return starts_at
