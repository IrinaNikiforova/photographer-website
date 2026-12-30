"""Login and token validation (REQ-001 BR-46, BR-35; ADR-0003; design section 5.2)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.context import ServiceDeps, unwrap
from app.errors import ApiError, DetailCode, ErrorCode, FieldErrorCollector
from app.repository import (
    UserRecord,
    complete_login,
    delete_expired_tokens,
    find_user_by_email,
    find_user_for_token,
    increment_failed_login,
    insert_token,
)
from app.security import generate_token, hash_token
from app.util import NO_STORE_HEADERS, parse_json_object

logger = logging.getLogger("user_service.sessions")

LOGIN_EMAIL_MAX = 254
LOGIN_PASSWORD_MAX = 256
LOCKOUT_THRESHOLD = 3  # BR-35; the value is fixed by the owner (design 6.2)


@dataclass(frozen=True)
class LoginResult:
    access_token: str
    expires_in: int


def auth_failed() -> ApiError:
    """The 401 body for a token or an admin write whose caller is no longer valid (BR-25)."""
    return ApiError(401, ErrorCode.AUTHENTICATION_FAILED, "Authentication failed.")


def login_failed() -> ApiError:
    """The same 401 body and headers for every login failure, so the response does not reveal which case applied.

    Carries Cache-Control: no-store (BR-63, AC-104, AC-87): the wrong-password response, the BLOCKED response and the
    unknown-e-mail response are alike, so the header does not reveal whether an account exists.
    """
    return ApiError(401, ErrorCode.AUTHENTICATION_FAILED, "Authentication failed.", headers=NO_STORE_HEADERS)


def _required_text(
    errors: FieldErrorCollector,
    body: dict[str, Any],
    name: str,
    max_length: int,
    strip: bool,
) -> str | None:
    value = body.get(name)
    if value is None:
        errors.add(name, DetailCode.REQUIRED, f"{name} is required.")
        return None
    if not isinstance(value, str):
        errors.add(name, DetailCode.INVALID, f"{name} must be a string.")
        return None
    text = value.strip() if strip else value
    if not text:
        errors.add(name, DetailCode.REQUIRED, f"{name} must not be empty.")
        return None
    if len(text) > max_length:
        errors.add(name, DetailCode.TOO_LONG, f"{name} is too long.")
        return None
    return text


def parse_login_request(body: dict[str, Any]) -> tuple[str, str]:
    """Validate the login body. The password policy is not checked at login (design 5.2, step 1)."""
    errors = FieldErrorCollector()  # unknown fields are ignored (design 3.4)
    email = _required_text(errors, body, "email", LOGIN_EMAIL_MAX, strip=True)
    password = _required_text(errors, body, "password", LOGIN_PASSWORD_MAX, strip=False)
    errors.raise_if_any()
    return unwrap(email), unwrap(password)


class SessionService:
    """Issues tokens at login and resolves tokens for every protected request."""

    def __init__(self, deps: ServiceDeps) -> None:
        self._deps = deps

    def login(self, raw_body: bytes) -> LoginResult:
        email, password = parse_login_request(parse_json_object(raw_body))
        with self._deps.db.read() as conn:
            user = find_user_by_email(conn, email)
        if user is None:
            # Unknown email: not counted (BR-35, OQ-012); same timing as a wrong password (ADR-0004).
            self._deps.hasher.verify_unknown_user(password)
            raise login_failed()
        if not self._deps.hasher.verify(user.password_hash, password):
            self._record_failed_attempt(user)
            raise login_failed()
        if not user.is_active:
            # Correct password on a BLOCKED account: no token (BR-25, AC-27).
            raise login_failed()
        return self._issue_token(user, password)

    def authenticate(self, token: str) -> UserRecord:
        """Return the account behind a valid token. Expired tokens and BLOCKED accounts get 401 (ADR-0003).

        The account status is read on every call, so a BLOCKED account's token fails at the next request and works
        again after an unblock, until its own expiry. No token row is deleted by a lock (ADR-0016, option A).
        """
        token_hash = hash_token(token)
        with self._deps.db.read() as conn:
            user = find_user_for_token(conn, token_hash, self._deps.now())
        if user is None:
            raise auth_failed()
        return user

    def _record_failed_attempt(self, user: UserRecord) -> None:
        """Atomic counter update; the third failure blocks the account (BR-35). No token is deleted (ADR-0016)."""
        with self._deps.db.write() as conn:
            outcome = increment_failed_login(conn, user.id, self._deps.now(), LOCKOUT_THRESHOLD)
            if outcome is not None and outcome[1] == "BLOCKED":
                logger.warning("Account %s is BLOCKED after %d failed logins", user.id, LOCKOUT_THRESHOLD)

    def _issue_token(self, user: UserRecord, password: str) -> LoginResult:
        new_hash = user.password_hash
        if self._deps.hasher.needs_rehash(user.password_hash):
            new_hash = self._deps.hasher.hash_password(password)
        token = generate_token()
        now = self._deps.now()
        expires = self._deps.expires_at()
        with self._deps.db.write() as conn:
            # Conditional write: fails if the account was blocked or its password changed meanwhile.
            if (
                complete_login(
                    conn,
                    user_id=user.id,
                    expected_hash=user.password_hash,
                    new_hash=new_hash,
                    now=now,
                )
                != 1
            ):
                raise login_failed()
            delete_expired_tokens(conn, now)
            insert_token(
                conn,
                token_hash=hash_token(token),
                user_id=user.id,
                created_at=now,
                expires_at=expires,
            )
        logger.info("Login succeeded for user %s", user.id)
        return LoginResult(access_token=token, expires_in=self._deps.token_ttl_seconds)
