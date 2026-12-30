"""JSON shapes of the contract schemas Package, PackageSnapshot, Booking and AvailabilityDay."""

from __future__ import annotations

from typing import Any

from app.models import BookingRecord, Discount, PackageRecord, PackageSnapshot
from app.money import format_money
from app.package_input import discount_value_text
from app.timeutil import format_utc


def _discount_view(discount: Discount | None) -> dict[str, str] | None:
    if discount is None:
        return None
    return {"type": discount.kind, "value": discount_value_text(discount)}


def package_view(package: PackageRecord) -> dict[str, Any]:
    return {
        "id": package.id,
        "name": package.name,
        "description": package.description,
        "priceCad": format_money(package.price_units),
        "discount": _discount_view(package.discount),
        "durationHours": package.duration_minutes // 60,
        "durationMinutes": package.duration_minutes % 60,
        "peopleMin": package.people_min,
        "peopleMax": package.people_max,
        "state": package.state,
        "createdAt": package.created_at,
        "updatedAt": package.updated_at,
    }


def _snapshot_view(snapshot: PackageSnapshot) -> dict[str, Any]:
    return {
        "name": snapshot.name,
        "description": snapshot.description,
        "priceCad": format_money(snapshot.price_units),
        "discount": _discount_view(snapshot.discount),
        "durationMinutes": snapshot.duration_minutes,
        "peopleMin": snapshot.people_min,
        "peopleMax": snapshot.people_max,
    }


def booking_view(booking: BookingRecord) -> dict[str, Any]:
    return {
        "id": booking.id,
        "userId": booking.user_id,
        "packageId": booking.package_id,
        "package": None if booking.snapshot is None else _snapshot_view(booking.snapshot),
        "startsAt": format_utc(booking.starts_at),
        "endsAt": format_utc(booking.ends_at),
        "numberOfPeople": booking.number_of_people,
        "status": booking.status,
        "createdAt": booking.created_at,
        "updatedAt": booking.updated_at,
    }
