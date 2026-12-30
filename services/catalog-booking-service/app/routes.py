"""Routes of the contract (docs/architecture/openapi/catalog-booking-service.yaml, version 1.0.0, with the owner
decisions of 2026-12-10 that the 1.0.1 contract records: AC-35, OQ-127, OQ-130).

Order of checks in each handler: authentication, then role or ownership, then the Content-Type, then the body,
then the resource rules. Handlers stay thin; the rules live in app.packages, app.bookings and app.package_input.
"""

from __future__ import annotations

import sqlite3
from typing import Any, cast

from flask import Flask, Response, current_app, g, request

from app import bookings, packages
from app.auth import (
    Caller,
    authenticate_optional,
    authenticate_required,
    booking_for_caller,
    map_lookup_error,
    require_admin,
)
from app.booking_input import parse_booking_create, parse_booking_time_change
from app.context import SERVICES_KEY, Services
from app.errors import (
    DetailCode,
    FieldIssue,
    access_denied,
    booking_not_changeable,
    booking_not_found,
    package_not_found,
    validation_failed,
)
from app.fields import canonical_uuid, decode_json_object, parse_date_text
from app.models import BOOKING_CANCELLED
from app.package_input import create_values
from app.timeutil import format_utc
from app.user_client import UserServiceUnavailable, UserTokenRejected
from app.views import booking_view, package_view
from app.web import current_request_id, json_response, require_json_body


def _services() -> Services:
    return cast(Services, current_app.extensions[SERVICES_KEY])


def _db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = _services().database.connect()
    return cast(sqlite3.Connection, g.db)


def close_db(_exc: BaseException | None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def _authorization() -> str | None:
    return request.headers.get("Authorization")


def _required_caller() -> Caller:
    return authenticate_required(_services().directory, _authorization(), current_request_id())


def _optional_caller() -> Caller | None:
    return authenticate_optional(_services().directory, _authorization(), current_request_id())


def _json_body() -> dict[str, object]:
    return decode_json_object(request.get_data(cache=False))


# System


def health() -> Response:
    return json_response({"status": "ok"})


# Packages


def list_packages() -> Response:
    caller = _optional_caller()
    page = packages.list_packages(
        _db(),
        include_drafts=caller is not None and caller.is_admin,
        cursor=request.args.get("cursor"),
    )
    return json_response({"items": [package_view(item) for item in page.items], "nextCursor": page.next_cursor})


def create_package() -> Response:
    caller = _required_caller()
    require_admin(caller)
    require_json_body()
    values = create_values(_json_body())
    record = packages.create_package(_db(), values)
    return json_response(package_view(record), 201)


def get_package(package_id: str) -> Response:
    caller = _optional_caller()
    package_uuid = canonical_uuid(package_id)
    if package_uuid is None:
        raise package_not_found()
    record = packages.get_package_for_viewer(_db(), package_uuid, include_drafts=caller is not None and caller.is_admin)
    if record is None:
        raise package_not_found()
    return json_response(package_view(record))


def update_package(package_id: str) -> Response:
    caller = _required_caller()
    require_admin(caller)
    package_uuid = canonical_uuid(package_id)
    if package_uuid is None:
        raise package_not_found()
    require_json_body()
    record = packages.update_package(_db(), package_uuid, _json_body())
    return json_response(package_view(record))


def delete_package(package_id: str) -> Response:
    caller = _required_caller()
    require_admin(caller)
    package_uuid = canonical_uuid(package_id)
    if package_uuid is None:
        raise package_not_found()
    packages.delete_package(_db(), package_uuid)
    return json_response({"id": package_uuid, "deleted": True})


# Availability


def list_availability() -> Response:
    _required_caller()
    raw = request.args.get("date")
    if raw is None:
        raise validation_failed([FieldIssue("date", DetailCode.REQUIRED, "is required")])
    day = parse_date_text(raw)
    if day is None:
        raise validation_failed([FieldIssue("date", DetailCode.INVALID, "must be a date in YYYY-MM-DD form")])
    grid = _services().grid
    free = bookings.free_slots(_db(), grid, day)
    return json_response(
        {
            "date": day.isoformat(),
            "timeZone": grid.time_zone_name,
            "slots": [{"startsAt": format_utc(slot.starts_at), "endsAt": format_utc(slot.ends_at)} for slot in free],
        }
    )


# Bookings


def _lookup_user(caller: Caller, user_id: str) -> bool:
    try:
        return _services().directory.user_exists(caller.authorization, user_id, current_request_id())
    except (UserTokenRejected, UserServiceUnavailable) as exc:
        raise map_lookup_error(exc) from exc


def create_booking() -> Response:
    caller = _required_caller()
    require_json_body()
    request_body = parse_booking_create(_json_body())
    target_is_self = request_body.user_id is None or request_body.user_id == caller.user_id
    if not target_is_self and not caller.is_admin:
        raise access_denied()
    grid = _services().grid
    if not grid.is_grid_start(request_body.starts_at):
        raise validation_failed(
            [
                FieldIssue(
                    "startsAt",
                    DetailCode.NOT_A_SLOT,
                    "must be a slot start: an hour from 08:00 to 15:00 in the calendar time zone",
                )
            ]
        )
    target_user_id = caller.user_id
    if not target_is_self and request_body.user_id is not None:
        if not _lookup_user(caller, request_body.user_id):
            raise validation_failed([FieldIssue("userId", DetailCode.UNKNOWN_USER, "the user does not exist")])
        target_user_id = request_body.user_id
    record = bookings.create_booking(_db(), target_user_id, request_body, chooser_is_admin=caller.is_admin)
    return json_response(booking_view(record), 201)


def _booking_uuid(booking_id: str) -> str:
    booking_uuid = canonical_uuid(booking_id)
    if booking_uuid is None:
        raise booking_not_found()
    return booking_uuid


def get_booking(booking_id: str) -> Response:
    caller = _required_caller()
    booking_uuid = _booking_uuid(booking_id)
    record = booking_for_caller(caller, booking_uuid, bookings.get_booking(_db(), booking_uuid))
    return json_response(booking_view(record))


def update_booking(booking_id: str) -> Response:
    caller = _required_caller()
    booking_uuid = _booking_uuid(booking_id)
    current = booking_for_caller(caller, booking_uuid, bookings.get_booking(_db(), booking_uuid))
    require_json_body()
    starts_at = parse_booking_time_change(_json_body())
    if current.status == BOOKING_CANCELLED:
        raise booking_not_changeable()
    if not _services().grid.is_grid_start(starts_at):
        raise validation_failed(
            [FieldIssue("startsAt", DetailCode.NOT_A_SLOT, "must be a slot start on the hourly grid")]
        )
    record = bookings.change_booking_time(_db(), booking_uuid, starts_at)
    return json_response(booking_view(record))


def cancel_booking(booking_id: str) -> Response:
    caller = _required_caller()
    booking_uuid = _booking_uuid(booking_id)
    booking_for_caller(caller, booking_uuid, bookings.get_booking(_db(), booking_uuid))
    record = bookings.cancel_booking(_db(), booking_uuid)
    return json_response(booking_view(record))


def register_routes(app: Flask) -> None:
    """Declare every operation. OPTIONS is not part of the contract, so Flask's automatic OPTIONS is disabled."""
    routes: list[tuple[str, str, object, list[str]]] = [
        ("/api/v1/health", "health", health, ["GET"]),
        ("/api/v1/packages", "list_packages", list_packages, ["GET"]),
        ("/api/v1/packages", "create_package", create_package, ["POST"]),
        ("/api/v1/packages/<string:package_id>", "get_package", get_package, ["GET"]),
        ("/api/v1/packages/<string:package_id>", "update_package", update_package, ["PATCH"]),
        ("/api/v1/packages/<string:package_id>", "delete_package", delete_package, ["DELETE"]),
        ("/api/v1/availability", "list_availability", list_availability, ["GET"]),
        ("/api/v1/bookings", "create_booking", create_booking, ["POST"]),
        ("/api/v1/bookings/<string:booking_id>", "get_booking", get_booking, ["GET"]),
        ("/api/v1/bookings/<string:booking_id>", "update_booking", update_booking, ["PATCH"]),
        (
            "/api/v1/bookings/<string:booking_id>/cancellation",
            "cancel_booking",
            cancel_booking,
            ["POST"],
        ),
    ]
    for rule, endpoint, view, methods in routes:
        app.add_url_rule(
            rule,
            endpoint=endpoint,
            view_func=cast(Any, view),
            methods=methods,
            provide_automatic_options=False,
        )
