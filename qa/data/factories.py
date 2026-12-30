"""Creates members through the API, for tests that need an account.

Every member has a unique email. Setup failures raise HarnessError, not an assertion, so a broken setup is reported as
an error and not as a product failure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from clients.api import ApiClient, HarnessError
from clients.sessions import login
from clients.users import create_user
from data.expected import LOGIN_OK, USER_CREATED
from data.identities import (
    ADULT_DATE_OF_BIRTH,
    DEFAULT_FIRST_NAME,
    DEFAULT_LAST_NAME,
    DEFAULT_PASSWORD,
    email_for,
    unique_tag,
)


@dataclass(frozen=True, repr=False)
class Member:
    """An account created by a test, with a token from a login."""

    user_id: str
    email: str
    tag: str
    password: str
    token: str

    def __repr__(self) -> str:
        return f"Member(user_id={self.user_id}, email={self.email})"


def registration_body(
    *,
    email: str,
    password: str = DEFAULT_PASSWORD,
    date_of_birth: str = ADULT_DATE_OF_BIRTH,
    first_name: str = DEFAULT_FIRST_NAME,
    last_name: str = DEFAULT_LAST_NAME,
    **extra: Any,
) -> dict[str, Any]:
    """The mandatory fields of a create request, plus any extra fields."""
    body: dict[str, Any] = {
        "email": email,
        "password": password,
        "dateOfBirth": date_of_birth,
        "firstName": first_name,
        "lastName": last_name,
    }
    body.update(extra)
    return body


def login_token(api: ApiClient, email: str, password: str) -> str:
    """Log in and return the token. A failed setup login is a harness error."""
    result = login(api, email, password)
    if result.status != LOGIN_OK.status:
        raise HarnessError(f"setup login failed: HTTP {result.status}")
    token = result.json()["accessToken"]
    if not isinstance(token, str) or not token:
        raise HarnessError("setup login returned no token")
    return token


def create_member(api: ApiClient, *, prefix: str = "user.a", password: str = DEFAULT_PASSWORD) -> Member:
    """Self-register a USER with a unique email, then log in. Returns the member and its token."""
    tag = unique_tag()
    email = email_for(prefix, tag)
    result = create_user(api, registration_body(email=email, password=password))
    if result.status != USER_CREATED.status:
        raise HarnessError(f"setup self-registration failed: HTTP {result.status}")
    user_id = result.json()["id"]
    token = login_token(api, email, password)
    return Member(user_id=user_id, email=email, tag=tag, password=password, token=token)
