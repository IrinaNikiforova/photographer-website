"""Helpers shared by the tests: a fake user-service and small request builders.

The fake implements the UserDirectory protocol that the service uses for user-service. It follows the rules of the
real user-service as far as this service depends on them: an unknown token and a BLOCKED account both get 401
(UserTokenRejected), and the lookup of an unknown user ID gets 404 (returns False).
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any, Final

from app.slots import SlotGrid
from app.user_client import UserProfile, UserServiceUnavailable, UserTokenRejected

DEFAULT_GRID = SlotGrid(time_zone_name="America/Toronto", opening_time=time(8), last_start_time=time(15))


class FakeUserDirectory:
    """In-memory user-service. Tokens are issued by add_user; calls are recorded for assertions."""

    def __init__(self) -> None:
        self._by_token: dict[str, UserProfile] = {}
        self._by_id: dict[str, UserProfile] = {}
        self.unavailable = False
        self.me_calls: list[str] = []
        self.lookup_calls: list[str] = []

    def add_user(self, role: str = "USER", account_status: str = "ACTIVE") -> Actor:
        user_id = str(uuid.uuid4())
        token = "tok-" + secrets.token_hex(16)
        profile = UserProfile(id=user_id, role=role, account_status=account_status)
        self._by_token[token] = profile
        self._by_id[user_id] = profile
        return Actor(user_id=user_id, token=token, role=role)

    def block(self, actor: Actor) -> None:
        """Set the account to BLOCKED. The token stays known, as in user-service."""
        profile = self._by_id[actor.user_id]
        blocked = UserProfile(id=profile.id, role=profile.role, account_status="BLOCKED")
        self._by_id[actor.user_id] = blocked
        self._by_token[actor.token] = blocked

    def current_user(self, authorization: str, request_id: str) -> UserProfile:
        del request_id
        self.me_calls.append(authorization)
        if self.unavailable:
            raise UserServiceUnavailable("fake outage")
        profile = self._by_token.get(authorization.removeprefix("Bearer ").strip())
        if profile is None or profile.account_status != "ACTIVE":
            raise UserTokenRejected()
        return profile

    def user_exists(self, authorization: str, user_id: str, request_id: str) -> bool:
        del request_id
        self.lookup_calls.append(user_id)
        if self.unavailable:
            raise UserServiceUnavailable("fake outage")
        if self._by_token.get(authorization.removeprefix("Bearer ").strip()) is None:
            raise UserTokenRejected()
        return user_id in self._by_id


@dataclass(frozen=True)
class Actor:
    user_id: str
    token: str
    role: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


@dataclass
class Catalog:
    """Test-side helper bundling a Flask test client with the request builders the tests use."""

    client: Any
    admin: Actor
    user: Actor
    other_user: Actor
    directory: FakeUserDirectory
    extra: dict[str, Any] = field(default_factory=dict)


def utc_text(day: date, hour: int) -> str:
    """The UTC timestamp of a local slot start in America/Toronto, as the API expects it."""
    instant = DEFAULT_GRID.start_for(day, hour)
    return instant.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


PACKAGE_BODY: dict[str, Any] = {
    "name": "Yoga session",
    "description": "A calm outdoor session for two.",
    "priceCad": "100",
    "durationHours": 1,
    "durationMinutes": 0,
    "state": "PUBLISHED",
}


def package_body(**overrides: Any) -> dict[str, Any]:
    body = dict(PACKAGE_BODY)
    body.update(overrides)
    return body


def error_code(response: Any) -> str:
    return str(response.get_json()["error"]["code"])


def detail_codes(response: Any) -> list[tuple[str, str]]:
    return [(item["field"], item["code"]) for item in response.get_json()["error"].get("details", [])]


TAX_KEY_MARKERS: Final = ("tax", "hst", "gst", "pst", "vat")


def tax_keys(payload: Any) -> list[str]:
    """Every key, at any depth of a JSON value, that names a tax. Tax is not shown until OQ-087 is answered."""
    found: list[str] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            if any(marker in str(key).lower() for marker in TAX_KEY_MARKERS):
                found.append(str(key))
            found.extend(tax_keys(value))
    elif isinstance(payload, list):
        for item in payload:
            found.extend(tax_keys(item))
    return found


DAY_WINTER = date(2027, 1, 18)  # Monday, Eastern Standard Time (UTC-5)
DAY_SUMMER = date(2027, 7, 12)  # Monday, Eastern Daylight Time (UTC-4)
