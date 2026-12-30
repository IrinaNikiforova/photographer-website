"""Accounts for the UI tests. Each test creates its own account through the user-service API (POST /api/v1/users),
so the running web site can sign it in. Emails are unique per run and per test, in the reserved example.com domain.
Names and passwords are placeholders.

The user-service API has no delete (BR-34), so these accounts stay in the user-service database of the running
service. The UI tests therefore must not run against a database that is used for anything else.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from clients.api import ApiClient, HarnessError
from clients.sessions import login
from clients.users import ME_PATH, create_user
from data.expected import LOGIN_OK, USER_CREATED
from data.factories import registration_body
from data.identities import DEFAULT_FIRST_NAME, DEFAULT_LAST_NAME, DEFAULT_PASSWORD, email_for, unique_tag


@dataclass(frozen=True, repr=False)
class Account:
    """A USER account created through the API. The password is a placeholder and is never printed."""

    user_id: str
    email: str
    password: str
    first_name: str
    last_name: str
    date_of_birth: str

    def __repr__(self) -> str:
        return f"Account(user_id={self.user_id}, email={self.email})"


def new_email(prefix: str) -> str:
    """A run-unique email in the reserved domain. It does not create an account."""
    return email_for(prefix, unique_tag())


def years_ago(years: int) -> str:
    """A date of birth this many years before today (ISO format). Used with a wide margin from the 18-year rule."""
    return (date.today() - timedelta(days=365 * years)).isoformat()


def create_account(api: ApiClient, prefix: str = "ui.user") -> Account:
    """Self-register a USER through the user-service API. A failed setup is a harness error, not a product failure."""
    email = new_email(prefix)
    body = registration_body(email=email, password=DEFAULT_PASSWORD)
    result = create_user(api, body)
    if result.status != USER_CREATED.status:
        raise HarnessError(f"setup self-registration failed: HTTP {result.status}")
    user_id = result.json()["id"]
    return Account(
        user_id=user_id,
        email=email,
        password=DEFAULT_PASSWORD,
        first_name=DEFAULT_FIRST_NAME,
        last_name=DEFAULT_LAST_NAME,
        date_of_birth=body["dateOfBirth"],
    )


def can_sign_in(api: ApiClient, email: str, password: str) -> bool:
    """True when the API accepts the e-mail and password. Used to check that an account was or was not created."""
    return login(api, email, password).status == LOGIN_OK.status


def first_name_of(api: ApiClient, email: str, password: str) -> str:
    """The first name of the account, read through the API with its own token. Used to check that nothing changed."""
    result = login(api, email, password)
    if result.status != LOGIN_OK.status:
        raise HarnessError(f"setup login failed: HTTP {result.status}")
    token = result.json()["accessToken"]
    me = api.send("GET", ME_PATH, token=token)
    if me.status != 200:
        raise HarnessError(f"setup read of the current user failed: HTTP {me.status}")
    first_name: str = me.json()["firstName"]
    return first_name
