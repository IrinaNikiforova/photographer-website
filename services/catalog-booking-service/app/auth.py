"""Authentication and role checks (ADR-0003; overview section 4; REQ-003 BR-6, BR-8, BR-9, BR-16, BR-21).

A request with an Authorization header is validated by user-service on every call. The result is used for this
request only and is never cached. A BLOCKED account gets 401 (AC-8, AC-31).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Final

from app.errors import (
    ApiError,
    access_denied,
    authentication_failed,
    authentication_required,
    booking_not_found,
    service_unavailable,
)
from app.models import BookingRecord
from app.user_client import UserDirectory, UserServiceUnavailable, UserTokenRejected

logger = logging.getLogger("catalog_booking_service.auth")

ROLE_ADMIN: Final = "ADMIN"
ROLE_USER: Final = "USER"
ACCOUNT_ACTIVE: Final = "ACTIVE"
_BEARER: Final = re.compile(r"Bearer [A-Za-z0-9._~+/=-]{1,512}", re.IGNORECASE)


@dataclass(frozen=True)
class Caller:
    user_id: str
    role: str
    # The raw Authorization value is a secret: it is forwarded to user-service and must not appear in repr or logs.
    authorization: str = field(repr=False)

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN


def authenticate_required(directory: UserDirectory, authorization: str | None, request_id: str) -> Caller:
    """For endpoints that need a token: no header is 401 AUTHENTICATION_REQUIRED (no call to user-service)."""
    if not authorization:
        raise authentication_required()
    return _validate(directory, authorization, request_id)


def authenticate_optional(directory: UserDirectory, authorization: str | None, request_id: str) -> Caller | None:
    """For public endpoints: no header is anonymous (no call to user-service); a header is always validated."""
    if not authorization:
        return None
    return _validate(directory, authorization, request_id)


def _validate(directory: UserDirectory, authorization: str, request_id: str) -> Caller:
    if _BEARER.fullmatch(authorization) is None:
        raise authentication_failed()
    try:
        profile = directory.current_user(authorization, request_id)
    except UserTokenRejected as exc:
        raise authentication_failed() from exc
    except UserServiceUnavailable as exc:
        logger.warning("request_id=%s token validation unavailable", request_id)
        raise service_unavailable() from exc
    if profile.account_status != ACCOUNT_ACTIVE:
        raise authentication_failed()
    return Caller(user_id=profile.id, role=profile.role, authorization=authorization)


def require_admin(caller: Caller) -> None:
    """Package create, edit and delete are ADMIN only (BR-6, AC-5, AC-25)."""
    if not caller.is_admin:
        raise access_denied()


def booking_for_caller(caller: Caller, booking_id: str, record: BookingRecord | None) -> BookingRecord:
    """Ownership rule for one booking (design section 2).

    An ADMIN may act on any booking; a missing booking is 404. A USER may act on their own booking only; any other
    well-formed ID is 403, whether or not the booking exists (contract GET /bookings/{bookingId}).
    """
    if record is None:
        if caller.is_admin:
            raise booking_not_found()
        raise access_denied()
    if caller.is_admin or record.user_id == caller.user_id:
        return record
    raise access_denied()


def map_lookup_error(exc: Exception) -> ApiError:
    """Map a failure of the ADMIN's user lookup to the contract response (401 for a rejected token, else 503)."""
    if isinstance(exc, UserTokenRejected):
        return authentication_failed()
    return service_unavailable()
