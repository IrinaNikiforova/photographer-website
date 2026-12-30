"""Expected HTTP statuses and error codes for the user-service API (ADR-0006, decision 9).

This is the only place where the harness states expected status codes and error codes. Each entry names the OpenAPI
operationId it comes from, and the collection check (root conftest.py, support/contract.py) verifies every entry
against docs/architecture/openapi/user-service.yaml.

Responses that the contract does not declare on any path are listed in SPEC_LEVEL_RESPONSES. When OQ-037 is decided,
only this module changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Expect:
    """An expected response.

    status: the HTTP status code.
    error_code: the Error.code for an error response. None for a success. For an error whose code the test case does
        not fix, None means: only the standard Error body is checked.
    operation_id: the OpenAPI operationId the rule comes from, or "spec:<name>" for a spec-level response.
    """

    status: int
    error_code: str | None
    operation_id: str


# Spec-level responses: not declared on any path in the contract, but stated in the description or the Error enum.
UNKNOWN_PATH: Final = Expect(404, "NOT_FOUND", "spec:unknown-path")
METHOD_NOT_ALLOWED: Final = Expect(405, "METHOD_NOT_ALLOWED", "spec:method-not-allowed")
SPEC_LEVEL_RESPONSES: Final[dict[str, tuple[int, str]]] = {
    "spec:unknown-path": (404, "NOT_FOUND"),
    "spec:method-not-allowed": (405, "METHOD_NOT_ALLOWED"),
}

# Health (used by the readiness check of a managed service)
HEALTH_OK: Final = Expect(200, None, "getHealth")

# Create user (self-registration and administrator creation)
USER_CREATED: Final = Expect(201, None, "createUser")
CREATE_VALIDATION_FAILED: Final = Expect(400, "VALIDATION_FAILED", "createUser")
CREATE_UNAUTHENTICATED: Final = Expect(401, None, "createUser")
CREATE_FORBIDDEN: Final = Expect(403, "ACCESS_DENIED", "createUser")
CREATE_EMAIL_TAKEN: Final = Expect(409, "EMAIL_ALREADY_REGISTERED", "createUser")
CREATE_UNSUPPORTED_MEDIA_TYPE: Final = Expect(415, "UNSUPPORTED_MEDIA_TYPE", "createUser")

# Get user details
USER_READ: Final = Expect(200, None, "getUser")
READ_UNAUTHENTICATED: Final = Expect(401, "AUTHENTICATION_REQUIRED", "getUser")
READ_TOKEN_REJECTED: Final = Expect(401, "AUTHENTICATION_FAILED", "getUser")
READ_FORBIDDEN: Final = Expect(403, "ACCESS_DENIED", "getUser")
READ_USER_NOT_FOUND: Final = Expect(404, "USER_NOT_FOUND", "getUser")

# Update user details
USER_UPDATED: Final = Expect(200, None, "updateUser")
UPDATE_VALIDATION_FAILED: Final = Expect(400, "VALIDATION_FAILED", "updateUser")
UPDATE_FORBIDDEN: Final = Expect(403, "ACCESS_DENIED", "updateUser")
UPDATE_USER_NOT_FOUND: Final = Expect(404, "USER_NOT_FOUND", "updateUser")
UPDATE_EMAIL_TAKEN: Final = Expect(409, "EMAIL_ALREADY_REGISTERED", "updateUser")

# Change password
PASSWORD_CHANGED: Final = Expect(200, None, "setUserPassword")
PASSWORD_VALIDATION_FAILED: Final = Expect(400, "VALIDATION_FAILED", "setUserPassword")

# Login
LOGIN_OK: Final = Expect(200, None, "createSession")
LOGIN_REJECTED: Final = Expect(401, "AUTHENTICATION_FAILED", "createSession")

# Detail codes in error bodies (ErrorDetail.code), used in details[].code
DETAIL_POLICY_NOT_MET: Final = "POLICY_NOT_MET"
DETAIL_MINIMUM_AGE_NOT_MET: Final = "MINIMUM_AGE_NOT_MET"
DETAIL_CODES: Final[tuple[str, ...]] = (DETAIL_POLICY_NOT_MET, DETAIL_MINIMUM_AGE_NOT_MET)
