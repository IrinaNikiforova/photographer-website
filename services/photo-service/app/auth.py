"""Caller authentication for protected requests (overview section 4; ADR-0003, decision 8).

The token is validated by user-service on every request. The result is used for this request only and is not cached.
Only id, role and accountStatus are kept. A caller whose accountStatus is not ACTIVE is refused with 401, as a
defence in depth (user-service already answers 401 for a BLOCKED account).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.errors import ApiError, ErrorCode
from app.userclient import UserServiceClient
from app.util import bearer_token


class Role(StrEnum):
    USER = "USER"
    ADMIN = "ADMIN"


@dataclass(frozen=True)
class Caller:
    id: str
    role: Role


class Authenticator:
    def __init__(self, users: UserServiceClient) -> None:
        self._users = users

    def authenticate(self, authorization: str | None) -> Caller:
        """Return the caller for a request. Raises 401 without a token, for a bad token or a non-ACTIVE account.

        The header is forwarded to user-service unchanged. A request without a token makes no outbound call.
        """
        if authorization is None:
            raise ApiError(401, ErrorCode.AUTHENTICATION_REQUIRED, "Authentication is required.")
        bearer_token(authorization)  # raises 401 AUTHENTICATION_FAILED for a header that is not a Bearer credential
        account = self._users.current_user(authorization)
        if account.account_status != "ACTIVE":
            raise ApiError(401, ErrorCode.AUTHENTICATION_FAILED, "Authentication failed.")
        return Caller(id=account.id, role=Role(account.role))
