"""Error model shared by the service layer and the HTTP layer.

Error codes and detail codes are the enums in docs/architecture/openapi/user-service.yaml
(components/schemas/Error and ErrorDetail). Do not add values without updating the contract.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum


class ErrorCode(StrEnum):
    VALIDATION_FAILED = "VALIDATION_FAILED"
    AUTHENTICATION_REQUIRED = "AUTHENTICATION_REQUIRED"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    ACCESS_DENIED = "ACCESS_DENIED"
    USER_NOT_FOUND = "USER_NOT_FOUND"
    EMAIL_ALREADY_REGISTERED = "EMAIL_ALREADY_REGISTERED"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    # Used for unmatched requests (overview 3.4, design 5.8). Both are in the OpenAPI Error.code enum.
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"


class DetailCode(StrEnum):
    REQUIRED = "REQUIRED"
    INVALID = "INVALID"
    TOO_SHORT = "TOO_SHORT"
    TOO_LONG = "TOO_LONG"
    POLICY_NOT_MET = "POLICY_NOT_MET"
    MINIMUM_AGE_NOT_MET = "MINIMUM_AGE_NOT_MET"
    CANNOT_BE_CLEARED = "CANNOT_BE_CLEARED"
    VALUE_NOT_ALLOWED = "VALUE_NOT_ALLOWED"  # e.g. an ADMIN deleting their own account (BR-53, AC-113)
    NO_UPDATABLE_FIELD = "NO_UPDATABLE_FIELD"


@dataclass(frozen=True)
class FieldError:
    """One entry of error.details. Never carries a submitted password or token."""

    field: str
    code: DetailCode
    message: str


class FieldIssue(Exception):
    """Raised by a single field validator. The caller adds the field name."""

    def __init__(self, code: DetailCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ApiError(Exception):
    """An error that maps to one HTTP response with the common error body.

    `headers` carries extra response headers for this error only, for example Allow on a 405.
    """

    def __init__(
        self,
        status: int,
        code: ErrorCode,
        message: str,
        details: list[FieldError] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details: list[FieldError] = details or []
        self.headers: dict[str, str] = dict(headers or {})


@dataclass
class FieldErrorCollector:
    """Collects field issues so that one request reports every invalid field."""

    errors: list[FieldError] = field(default_factory=list)

    def check[T](self, name: str, validator: Callable[..., T], *args: object) -> T | None:
        """Run a validator for one field; record its issue and return None on failure."""
        try:
            return validator(*args)
        except FieldIssue as issue:
            self.errors.append(FieldError(name, issue.code, issue.message))
            return None

    def add(self, name: str, code: DetailCode, message: str) -> None:
        self.errors.append(FieldError(name, code, message))

    def raise_if_any(self) -> None:
        if self.errors:
            raise validation_failed(self.errors)


def validation_failed(details: list[FieldError] | None = None) -> ApiError:
    return ApiError(400, ErrorCode.VALIDATION_FAILED, "The request is not valid.", details)
