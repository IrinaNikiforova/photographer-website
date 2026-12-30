"""Error model of catalog-booking-service: the contract error codes, detail codes and the ApiError exception.

Codes come from components/schemas/Error and ErrorDetail of docs/architecture/openapi/catalog-booking-service.yaml.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum


class ErrorCode(StrEnum):
    VALIDATION_FAILED = "VALIDATION_FAILED"
    AUTHENTICATION_REQUIRED = "AUTHENTICATION_REQUIRED"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    ACCESS_DENIED = "ACCESS_DENIED"
    PACKAGE_NOT_FOUND = "PACKAGE_NOT_FOUND"
    PACKAGE_NOT_PUBLISHED = "PACKAGE_NOT_PUBLISHED"
    BOOKING_NOT_FOUND = "BOOKING_NOT_FOUND"
    SLOT_UNAVAILABLE = "SLOT_UNAVAILABLE"
    BOOKING_NOT_CHANGEABLE = "BOOKING_NOT_CHANGEABLE"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class DetailCode(StrEnum):
    REQUIRED = "REQUIRED"
    INVALID = "INVALID"
    TOO_LONG = "TOO_LONG"
    TOO_SHORT = "TOO_SHORT"
    NOT_A_SLOT = "NOT_A_SLOT"
    NOT_CHOOSABLE = "NOT_CHOOSABLE"
    UNKNOWN_USER = "UNKNOWN_USER"
    NO_UPDATABLE_FIELD = "NO_UPDATABLE_FIELD"


@dataclass(frozen=True)
class FieldIssue:
    """One entry of error.details: the field, a detail code and a short English message."""

    field: str
    code: DetailCode
    message: str


class FieldProblem(Exception):
    """Raised by a field parser; collected into a VALIDATION_FAILED response with the other field issues."""

    def __init__(self, issue: FieldIssue) -> None:
        super().__init__(issue.message)
        self.issue = issue


def invalid(field: str, message: str, code: DetailCode = DetailCode.INVALID) -> FieldProblem:
    return FieldProblem(FieldIssue(field=field, code=code, message=message))


class ApiError(Exception):
    """A request failure that maps to exactly one contract error response."""

    def __init__(
        self,
        status: int,
        code: ErrorCode,
        message: str,
        details: Sequence[FieldIssue] = (),
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details: tuple[FieldIssue, ...] = tuple(details)
        self.headers: dict[str, str] = dict(headers or {})


def validation_failed(issues: Sequence[FieldIssue], message: str = "The request is not valid.") -> ApiError:
    return ApiError(400, ErrorCode.VALIDATION_FAILED, message, issues)


def authentication_required() -> ApiError:
    return ApiError(401, ErrorCode.AUTHENTICATION_REQUIRED, "A bearer token is required.")


def authentication_failed() -> ApiError:
    return ApiError(401, ErrorCode.AUTHENTICATION_FAILED, "The token is not valid.")


def access_denied() -> ApiError:
    return ApiError(403, ErrorCode.ACCESS_DENIED, "This action is not allowed for the caller.")


def package_not_found() -> ApiError:
    return ApiError(404, ErrorCode.PACKAGE_NOT_FOUND, "The package does not exist.")


def package_not_published() -> ApiError:
    return ApiError(409, ErrorCode.PACKAGE_NOT_PUBLISHED, "The package is a draft and cannot be chosen for a booking.")


def booking_not_found() -> ApiError:
    return ApiError(404, ErrorCode.BOOKING_NOT_FOUND, "The booking does not exist.")


def slot_unavailable() -> ApiError:
    return ApiError(409, ErrorCode.SLOT_UNAVAILABLE, "The slot is already booked.")


def booking_not_changeable() -> ApiError:
    return ApiError(409, ErrorCode.BOOKING_NOT_CHANGEABLE, "A cancelled booking cannot be changed.")


def service_unavailable() -> ApiError:
    return ApiError(503, ErrorCode.SERVICE_UNAVAILABLE, "The service is temporarily unavailable. Try again later.")


def internal_error() -> ApiError:
    return ApiError(500, ErrorCode.INTERNAL_ERROR, "An unexpected error occurred.")
